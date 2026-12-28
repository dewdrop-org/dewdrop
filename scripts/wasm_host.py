"""Wasmtime host for the Stage 1 Dewdrop profile."""

import argparse
import sys
import threading
from array import array
from dataclasses import dataclass, field
from itertools import repeat

import wasmtime

PAGE = 65_536
MAX_ROOT_BYTES = 16_384 * PAGE
MAX_OUTPUT_BYTES = 16_384 * PAGE
ARRAYS = 256
SCRATCH_BITS = 8
SCRATCH_MASK = (1 << SCRATCH_BITS) - 1
MAX_SERIAL = (1 << (32 - SCRATCH_BITS)) - 2
ITEMS = 256
MAX_DEPTH = 32
ARENA_SLOTS = 256
ARENA_HANDLE = 1 << 31
RECURSION_LIMIT = 256
U32_MAX = (1 << 32) - 1


@dataclass
class Root:
    name: str
    count: int = 0
    stride: int = 0
    capacity: int = 0


@dataclass
class Slot:
    words: array = field(default_factory=lambda: array("I"))
    serial: int = 0
    has_references: bool = False
    growable: bool = False
    is_bytes: bool = False

    def identity(self, handle, scratch_bits=SCRATCH_BITS):
        if self.serial == 0:
            self.serial = 1
        self.has_references = True
        return ((self.serial << scratch_bits) | handle) << 32

    def invalidate_references(self, max_serial=MAX_SERIAL):
        if not self.has_references:
            return
        if self.serial >= max_serial:
            trap("array reference identity exhausted")
        self.serial += 1
        self.has_references = False


def _read_wasm_caps(path):
    data = open(path, "rb").read()
    if len(data) < 8 or data[:4] != b"\x00asm":
        return ARRAYS, RECURSION_LIMIT
    pos = 8
    while pos < len(data):
        kind = data[pos]
        pos += 1
        size = 0
        shift = 0
        while pos < len(data):
            b = data[pos]
            pos += 1
            size |= (b & 0x7F) << shift
            if not (b & 0x80):
                break
            shift += 7
        end = pos + size
        if kind == 0:
            nlen = 0
            shift = 0
            p = pos
            while p < end:
                b = data[p]
                p += 1
                nlen |= (b & 0x7F) << shift
                if not (b & 0x80):
                    break
                shift += 7
            if data[p:p + nlen] == b"dew.caps":
                body = data[p + nlen:end]
                if len(body) != 12 or int.from_bytes(body[0:4], "little") != 0x50414344:
                    raise ValueError("malformed dew.caps custom section")
                scratch = int.from_bytes(body[4:8], "little")
                recur = int.from_bytes(body[8:12], "little")
                if not (1 <= scratch <= 4096) or not (1 <= recur <= 65536):
                    raise ValueError(f"out-of-range dew.caps values: scratch={scratch}, recur={recur}")
                return scratch, recur
        pos = end
    return ARRAYS, RECURSION_LIMIT


def trap(reason):
    raise wasmtime.Trap(reason)


class Host:
    def __init__(self, path):
        config = wasmtime.Config()
        config.wasm_multi_memory = True
        config.memory_reservation = 8 * 1024 * 1024
        config.memory_guard_size = 0
        engine = wasmtime.Engine(config)
        module = wasmtime.Module.from_file(engine, path)
        self.store = wasmtime.Store(engine)
        self.roots = [
            Root(export.name)
            for export in module.exports
            if isinstance(export.type, wasmtime.MemoryType) and not export.name.startswith("$")
        ]
        self.max_scratch, self.max_recur = _read_wasm_caps(path)
        self.scratch_bits = 8 if self.max_scratch <= 256 else 12
        self.scratch_mask = (1 << self.scratch_bits) - 1
        self.max_serial = (1 << (32 - self.scratch_bits)) - 2
        self.top = 0
        self.recursion = 0
        self.exit_code = 0
        self.scratch = [Slot() for _ in range(self.max_scratch)]
        self.arena = []
        self.armed = []
        self.output = bytearray()
        self.owner = threading.get_ident()
        self.running = False
        self.poisoned = False
        linker = wasmtime.Linker(engine)
        for item in module.imports:
            if isinstance(item.type, wasmtime.MemoryType) and item.module == "rt" and item.name == "memory":
                min_pages = max(1, item.type.limits.min)
                rt_mem = wasmtime.Memory(self.store, wasmtime.MemoryType(wasmtime.Limits(min_pages, item.type.limits.max)))
                linker.define(self.store, item.module, item.name, rt_mem)
                continue
            prefix = {"rt": "rt_", "host": "host_"}[item.module]
            implementation = getattr(self, prefix + item.name)
            linker.define_func(
                item.module, item.name, item.type, self.wrap(implementation, item.type), access_caller=True
            )
        self.instance = linker.instantiate(self.store, module)
        example_callback = self.instance.exports(self.store).get("on_event")
        if example_callback is not None and example_callback(self.store, 99) != -1:
            trap("idle callback gate failed")

    @staticmethod
    def wrap(implementation, signature):
        def width(ty):
            if ty == wasmtime.ValType.i32():
                return 32
            if ty == wasmtime.ValType.i64():
                return 64
            return 0

        widths = tuple(width(ty) for ty in signature.params)
        result_width = width(signature.results[0]) if signature.results else None

        def invoke(caller, *args):
            value = implementation(caller, *(arg & ((1 << bits) - 1) if bits else arg
                                             for arg, bits in zip(args, widths)))
            if result_width is None:
                return None
            if not result_width:
                return value
            value &= (1 << result_width) - 1
            return value if value < (1 << (result_width - 1)) else value - (1 << result_width)

        return invoke

    @staticmethod
    def rt_power64(caller, base, exponent, signed):
        if signed and exponent >= 1 << 63:
            trap("negative integer exponent")
        return pow(base, exponent, 1 << 64)

    @staticmethod
    def rt_slot_probe(_caller, _handle):
        # Python mock host stores arrays in Python Slot objects rather than Wasm linear memory;
        # returning 0 causes Wasm SIMD VEC_PLAN preheaders to fall back cleanly to scalar rt.* calls.
        return 0

    @staticmethod
    def rt_view_probe(_caller, _reference):
        return 0

    @staticmethod
    def rt_numeric_trap(caller, reason):
        messages = ("division by zero", "signed division overflow", "null reference", "byte index out of bounds",
                    "assertion failed")
        trap(messages[reason] if reason < len(messages) else "invalid check failure")

    def run(self, mode=0):
        if self.poisoned:
            raise RuntimeError("cannot reuse a trapped context")
        if self.running or threading.get_ident() != self.owner:
            raise RuntimeError("invalid invocation context")
        self.running = True
        self.arena.clear()
        try:
            exports = self.instance.exports(self.store)
            entry = exports.get("run")
            if entry is not None:
                result = entry(self.store, mode)
            elif mode:
                trap("missing executable entry")
            else:
                result = exports["main"](self.store)
            if (entry is not None and result) or self.top or self.armed or self.recursion:
                trap("top-level activation failed or leaked storage")
        except BaseException:
            self.poisoned = True
            self.output.clear()
            raise
        finally:
            self.running = False
        self.exit_code = result & 255
        output = bytes(self.output)
        self.output.clear()
        return output

    def root(self, index):
        if index >= len(self.roots):
            trap("invalid root")
        return self.roots[index]

    def rt_reserve(self, caller, root, stride, capacity):
        tape = self.root(root)
        if not stride or not capacity or stride * capacity > MAX_ROOT_BYTES:
            trap("root extent overflow")
        if tape.stride and (tape.stride != stride or tape.capacity != capacity):
            trap("root layout changed")
        if tape.count >= capacity:
            trap("root capacity exhausted")
        memory = caller[tape.name]
        offset = tape.count * stride
        pages = (offset + stride + PAGE - 1) // PAGE
        if pages > memory.size(caller):
            memory.grow(caller, pages - memory.size(caller))
        memory.write(caller, bytes(stride), offset)
        tape.stride = stride
        tape.capacity = capacity
        tape.count += 1
        return tape.count - 1

    def rt_check(self, caller, root, index):
        if index >= self.root(root).count:
            trap("invalid record ID")
        return index

    def record(self, caller, root, index, stride):
        self.rt_check(caller, root, index)
        tape = self.root(root)
        if stride != tape.stride:
            trap("root stride mismatch")
        return caller[tape.name], index * stride

    def rt_length(self, _caller, root):
        return self.root(root).count

    def rt_emit(self, caller, root, index, stride):
        memory, offset = self.record(caller, root, index, stride)
        if len(self.output) + stride > MAX_OUTPUT_BYTES:
            trap("output capacity exhausted")
        self.output.extend(memory.read(caller, offset, offset + stride))
        return 0

    def rt_recur_enter(self, _caller):
        if self.recursion >= self.max_recur:
            trap("recursion limit exhausted")
        self.recursion += 1
        return self.recursion

    def rt_recur_leave(self, _caller):
        if not self.recursion:
            trap("unmatched recursive frame")
        self.recursion -= 1
        return self.recursion

    def rt_mark(self, _caller):
        return self.top

    def rt_restore(self, _caller, mark):
        if mark > self.top:
            trap("invalid scratch mark")
        while self.top != mark:
            self.top -= 1
            self.scratch[self.top].words = array("I")
        return 0

    def rt_array(self, _caller):
        if self.top >= self.max_scratch:
            trap("scratch capacity exhausted")
        handle = self.top
        slot = self.scratch[handle]
        slot.invalidate_references(self.max_serial)
        slot.growable = True
        slot.is_bytes = False
        self.top += 1
        return handle

    def rt_array_u8(self, caller):
        handle = self.rt_array(caller)
        self.scratch[handle].is_bytes = True
        return handle

    def slot(self, handle):
        arena = bool(handle & ARENA_HANDLE)
        index = handle & (ARENA_HANDLE - 1)
        if index >= (len(self.arena) if arena else self.top):
            trap("expired aggregate handle" if arena else "expired array handle")
        return (self.arena if arena else self.scratch)[index]

    def rt_object(self, caller, words, arena):
        if words > ITEMS:
            trap("aggregate is too large")
        if arena:
            if len(self.arena) == ARENA_SLOTS:
                trap("recursive aggregate arena exhausted")
            handle = ARENA_HANDLE | len(self.arena)
            self.arena.append(Slot())
        else:
            handle = self.rt_array(caller)
        slot = self.slot(handle)
        slot.growable = False
        slot.is_bytes = False
        slot.words = array("I", [0]) * words
        return handle

    def rt_region(self, _caller, dest, offset, src, origin, words):
        target, source = self.slot(dest).words, self.slot(src).words
        if offset + words > len(target) or origin + words > len(source):
            trap("invalid aggregate field extent")
        target[offset:offset + words] = source[origin:origin + words]
        return 0

    @staticmethod
    def divide(left, right, signed):
        if not right:
            trap("division by zero")
        if signed:
            left = left if left < (1 << 31) else left - (1 << 32)
            right = right if right < (1 << 31) else right - (1 << 32)
        quotient = abs(left) // abs(right)
        return (-quotient if (left < 0) != (right < 0) else quotient), left, right

    def rt_div(self, _caller, left, right, signed):
        quotient, _, _ = self.divide(left, right, signed)
        if signed and quotient > (1 << 31) - 1:
            trap("signed division overflow")
        return quotient & U32_MAX

    def rt_rem(self, _caller, left, right, signed):
        quotient, dividend, divisor = self.divide(left, right, signed)
        return (dividend - quotient * divisor) & U32_MAX

    def rt_power(self, _caller, base, exponent, signed):
        if signed and exponent >= 1 << 31:
            trap("negative integer exponent")
        return pow(base, exponent, 1 << 32)

    def rt_array_length(self, _caller, handle):
        return len(self.slot(handle).words)

    def rt_array_length64(self, _caller, handle):
        return len(self.slot(handle).words) // 2

    def rt_replace(self, _caller, dest, src):
        target, source = self.slot(dest), self.slot(src)
        if dest != src:
            if target.growable:
                target.invalidate_references(self.max_serial)
            try:
                target.words = source.words[:]
            except (MemoryError, OverflowError):
                trap("array storage exhausted")
        return dest

    def rt_copy(self, caller, src):
        source = self.slot(src)
        if source.growable:
            dest = self.rt_array_u8(caller) if source.is_bytes else self.rt_array(caller)
        else:
            dest = self.rt_object(caller, len(source.words), src & ARENA_HANDLE)
        return self.rt_replace(caller, dest, src)

    @staticmethod
    def word_offset(slot, index, width):
        if index >= len(slot.words) // width:
            trap("array index out of bounds")
        return index * width

    @staticmethod
    def read_element(slot, offset, width):
        value = slot.words[offset]
        return value if width == 1 else value | (slot.words[offset + 1] << 32)

    @staticmethod
    def write_element(slot, offset, value, width):
        slot.words[offset] = value & U32_MAX
        if width == 2:
            slot.words[offset + 1] = value >> 32
        return value

    def rt_get(self, _caller, handle, index):
        slot = self.slot(handle)
        return self.read_element(slot, self.word_offset(slot, index, 1), 1)

    def rt_set(self, _caller, handle, index, value):
        slot = self.slot(handle)
        if slot.growable and index == len(slot.words) // 1:
            self.push(handle, value, 1)
            return value
        return self.write_element(slot, self.word_offset(slot, index, 1), value, 1)

    def rt_get64(self, _caller, handle, index):
        slot = self.slot(handle)
        return self.read_element(slot, self.word_offset(slot, index, 2), 2)

    def rt_set64(self, _caller, handle, index, value):
        slot = self.slot(handle)
        if slot.growable and index == len(slot.words) // 2:
            self.push(handle, value, 2)
            return value
        return self.write_element(slot, self.word_offset(slot, index, 2), value, 2)

    def push(self, handle, value, width):
        slot = self.slot(handle)
        offset = len(slot.words)
        if not slot.growable or offset > U32_MAX - width:
            trap("array storage exhausted")
        try:
            slot.words.append(value & U32_MAX)
            if width == 2:
                slot.words.append(value >> 32)
        except MemoryError:
            trap("array storage exhausted")
        return offset // width

    def rt_push(self, _caller, handle, value):
        return self.push(handle, value, 1)

    def rt_push64(self, _caller, handle, value):
        return self.push(handle, value, 2)

    def rt_push_words(self, _caller, handle, src, src_off, words):
        slot = self.slot(handle)
        source = self.slot(src)
        if not slot.growable:
            trap("array storage exhausted")
        src_words = len(source.words)
        if src_off > src_words or words > src_words - src_off:
            trap("invalid aggregate field extent")
        old_words = len(slot.words)
        if words > U32_MAX - old_words:
            trap("array storage exhausted")
        try:
            if words:
                slot.words.extend(source.words[src_off:src_off + words])
        except (MemoryError, OverflowError):
            del slot.words[old_words:]
            trap("array storage exhausted")
        return old_words

    def rt_get_words(self, _caller, handle, index, dst, words):
        slot = self.slot(handle)
        target = self.slot(dst)
        if words == 0 or words > len(target.words):
            trap("invalid aggregate field extent")
        total = len(slot.words)
        off = index * words
        if off >= total or words > total - off:
            trap("array index out of bounds")
        target.words[0:words] = slot.words[off:off + words]
        return dst

    def rt_set_words(self, _caller, handle, index, src, src_off, words):
        slot = self.slot(handle)
        source = self.slot(src)
        src_words = len(source.words)
        if words == 0 or src_off > src_words or words > src_words - src_off:
            trap("invalid aggregate field extent")
        total = len(slot.words)
        off = index * words
        if off < total and words <= total - off:
            slot.words[off:off + words] = source.words[src_off:src_off + words]
            return 0
        if off == total and slot.growable:
            if words > U32_MAX - total:
                trap("array storage exhausted")
            try:
                slot.words.extend(source.words[src_off:src_off + words])
            except (MemoryError, OverflowError):
                del slot.words[total:]
                trap("array storage exhausted")
            return 0
        trap("array index out of bounds")

    def rt_array_truncate(self, _caller, handle, new_len, stride):
        slot = self.slot(handle)
        if not slot.growable:
            trap("array storage exhausted")
        s = 1 if stride == 0 else stride
        old_units = len(slot.words)
        target = new_len * s
        if target < old_units:
            del slot.words[target:]
        return len(slot.words)

    def rt_array_reserve(self, _caller, handle, capacity, stride):
        slot = self.slot(handle)
        if not slot.growable:
            trap("array storage exhausted")
        s = 1 if stride == 0 else stride
        need = capacity * s
        max_units = 4294967231 if slot.is_bytes else 1073741823
        if need > max_units:
            return 0
        return 1

    def rt_borrow_array(self, _caller, handle):
        slot = self.slot(handle)
        if not slot.growable:
            trap("invalid array reference")
        return slot.identity(handle, self.scratch_bits) | U32_MAX

    def rt_open_array(self, _caller, reference):
        if reference & U32_MAX != U32_MAX:
            trap("expected an array borrow")
        slot, handle = self.reference_slot(reference)
        if not slot.growable:
            trap("expired array reference")
        return handle

    def rt_view_len(self, caller, reference):
        return self.rt_array_length(caller, self.rt_open_array(caller, reference))

    def rt_ds_compiler_append_code(self, caller, reference, bits, count):
        data = self.slot(self.rt_open_array(caller, reference)).words
        if len(data) < 2 or not 1 <= count <= 4:
            trap("invalid packed code buffer")
        extent = data[0]
        if extent > U32_MAX - count or len(data) != 2 + (extent + 3) // 4:
            trap("invalid packed code buffer")
        bits &= (1 << (8 * count)) - 1
        word, lane = divmod(extent, 4)
        if lane == 0:
            data.append(bits)
        else:
            data[word + 2] |= (bits << (lane * 8)) & U32_MAX
            if lane + count > 4:
                data.append(bits >> ((4 - lane) * 8))
        data[0] = extent + count
        return extent

    def rt_ds_compiler_append_tape_row(self, caller, reference, first, second, third, last):
        words = self.slot(self.rt_open_array(caller, reference)).words
        start = len(words)
        if start > U32_MAX - 7:
            trap("invalid compiler word range")
        try:
            for pair in (first, second, third):
                words.extend((pair & U32_MAX, pair >> 32))
            words.append(last)
        except (MemoryError, OverflowError):
            del words[start:]
            trap("array storage exhausted")
        return start

    def rt_ds_compiler_append_tape_item(self, caller, reference, w0, w1, w2, w3):
        slot = self.slot(self.rt_open_array(caller, reference))
        if slot.is_bytes:
            trap("invalid array reference")
        words = slot.words
        start = len(words)
        if (start & 7) != 0 or start > U32_MAX - 8:
            trap("invalid compiler word range")
        try:
            for pair in (w0, w1, w2, w3):
                words.extend((pair & U32_MAX, pair >> 32))
        except (MemoryError, OverflowError):
            del words[start:]
            trap("array storage exhausted")
        return start >> 3

    def rt_ds_compiler_item_mask(self, caller, reference, first_id, low, high, above):
        slot = self.slot(self.rt_open_array(caller, reference))
        if slot.is_bytes:
            trap("invalid array reference")
        words = slot.words
        if (len(words) & 7) != 0:
            trap("invalid compiler word range")
        first = (first_id & U32_MAX) << 3
        if first > len(words):
            trap("array index out of bounds")
        mask = 0
        for bit, op in enumerate(words[first:first + 32 * 8:8]):
            if op < 64:
                selected = (low >> op) & 1
            elif op < 128:
                selected = (high >> (op - 64)) & 1
            else:
                selected = above != U32_MAX and op >= above
            if selected:
                mask |= 1 << bit
        return mask

    def rt_ds_compiler_row_mask(self, caller, reference, first, low, high, above):
        words = self.slot(self.rt_open_array(caller, reference)).words
        if first > len(words):
            trap("array index out of bounds")
        mask = 0
        for bit, op in enumerate(words[first:first + 32 * 7:7]):
            if op < 64:
                selected = (low >> op) & 1
            elif op < 128:
                selected = (high >> (op - 64)) & 1
            else:
                selected = above != U32_MAX and op >= above
            if selected:
                mask |= 1 << bit
        return mask

    def rt_ds_compiler_word_pair(self, caller, reference, index):
        words = self.slot(self.rt_open_array(caller, reference)).words
        index &= U32_MAX
        if index + 1 >= len(words):
            trap("array index out of bounds")
        return words[index] | (words[index + 1] << 32)

    def rt_ds_compiler_copy_words(self, caller, dest, first, src, start, count):
        output = self.slot(self.rt_open_array(caller, dest)).words
        incoming = self.slot(self.rt_open_array(caller, src)).words
        if first > len(output) or count > U32_MAX - first or start + count > len(incoming):
            trap("invalid compiler copy range")
        try:
            output[first:first + count] = incoming[start:start + count]
        except (MemoryError, OverflowError):
            trap("array storage exhausted")
        return 0

    def rt_ds_compiler_append_zeros(self, caller, reference, count):
        words = self.slot(self.rt_open_array(caller, reference)).words
        if count > U32_MAX - len(words):
            trap("invalid compiler word range")
        try:
            words.extend(repeat(0, count))
        except (MemoryError, OverflowError):
            trap("array storage exhausted")
        return 0

    def _bytes_view(self, caller, reference):
        return self.slot(self.rt_open_array(caller, reference)).words

    def rt_ds_bytes_reserve(self, caller, output, capacity):
        self._bytes_view(caller, output)
        return 1 if (capacity & U32_MAX) <= 1073741824 else 0

    def rt_ds_bytes_truncate(self, caller, buf_ref, new_len):
        words = self._bytes_view(caller, buf_ref)
        n = new_len & U32_MAX
        if n < len(words):
            del words[n:]
        return len(words)

    def rt_ds_bytes_append_zeros(self, caller, output, count):
        words = self._bytes_view(caller, output)
        c = count & U32_MAX
        if c > U32_MAX - len(words):
            trap("array storage exhausted")
        words.extend(repeat(0, c))
        return len(words)

    def rt_ds_bytes_equal(self, caller, a_ref, a_start, b_ref, b_start, count):
        a = self._bytes_view(caller, a_ref)
        b = self._bytes_view(caller, b_ref)
        as_, bs_, n = a_start & U32_MAX, b_start & U32_MAX, count & U32_MAX
        if as_ > len(a) or n > len(a) - as_ or bs_ > len(b) or n > len(b) - bs_:
            return 0
        for i in range(n):
            if (a[as_ + i] & 0xff) != (b[bs_ + i] & 0xff):
                return 0
        return 1

    def rt_ds_bytes_compare(self, caller, a_ref, a_off, a_cnt, b_ref, b_off, b_cnt):
        a = self._bytes_view(caller, a_ref)
        b = self._bytes_view(caller, b_ref)
        ao, ac = a_off & U32_MAX, a_cnt & U32_MAX
        bo, bc = b_off & U32_MAX, b_cnt & U32_MAX
        la = 0 if ao >= len(a) else min(ac, len(a) - ao)
        lb = 0 if bo >= len(b) else min(bc, len(b) - bo)
        for i in range(min(la, lb)):
            ba, bb = a[ao + i] & 0xff, b[bo + i] & 0xff
            if ba != bb:
                return (-1 if ba < bb else 1) & U32_MAX
        if la < lb:
            return (-1) & U32_MAX
        return 1 if la > lb else 0

    def rt_ds_bytes_find_byte(self, caller, hay_ref, start, end, needle):
        h = self._bytes_view(caller, hay_ref)
        s = start & U32_MAX
        stop = min(end & U32_MAX, len(h))
        nb = needle & 0xff
        if s >= stop:
            return U32_MAX
        for i in range(s, stop):
            if (h[i] & 0xff) == nb:
                return i
        return U32_MAX

    def rt_ds_bytes_rfind_byte(self, caller, buf_ref, end_arg, needle):
        h = self._bytes_view(caller, buf_ref)
        stop = min(end_arg & U32_MAX, len(h))
        nb = needle & 0xff
        for i in range(stop - 1, -1, -1):
            if (h[i] & 0xff) == nb:
                return i
        return U32_MAX

    def rt_ds_bytes_find_slice(self, caller, hay_ref, first, needle_ref):
        h = self._bytes_view(caller, hay_ref)
        nd = self._bytes_view(caller, needle_ref)
        f = first & U32_MAX
        if f > len(h):
            return U32_MAX
        if not nd:
            return f
        if len(nd) > len(h) - f:
            return U32_MAX
        hb = bytes(x & 0xff for x in h[f:])
        nb = bytes(x & 0xff for x in nd)
        idx = hb.find(nb)
        return (f + idx) if idx >= 0 else U32_MAX

    def rt_ds_bytes_append_slice(self, caller, dst_ref, src_ref, start, end):
        dst = self._bytes_view(caller, dst_ref)
        src = self._bytes_view(caller, src_ref)
        s = start & U32_MAX
        lim = min(end & U32_MAX, len(src))
        if s >= lim:
            return len(dst)
        count = lim - s
        if count > 4294967231 - len(dst):
            trap("array storage exhausted")
        chunk = [x & 0xff for x in src[s:lim]]
        dst.extend(chunk)
        return len(dst)

    def rt_ds_bytes_fill(self, caller, dst_ref, byte, count):
        dst = self._bytes_view(caller, dst_ref)
        b, c = byte & 0xff, count & U32_MAX
        if c == 0:
            return len(dst)
        if c > 4294967231 - len(dst):
            trap("array storage exhausted")
        dst.extend(repeat(b, c))
        return len(dst)

    def rt_ds_bytes_patch_slice(self, caller, dst_ref, dst_off, src_ref, src_off, count):
        n = count & U32_MAX
        if n == 0:
            return 0
        dst = self._bytes_view(caller, dst_ref)
        src = self._bytes_view(caller, src_ref)
        off, s = dst_off & U32_MAX, src_off & U32_MAX
        if off > len(dst) or n > len(dst) - off or s > len(src) or n > len(src) - s:
            trap("array index out of bounds")
        chunk = array("I", (x & 0xff for x in src[s:s + n]))
        dst[off:off + n] = chunk
        return 0

    def rt_ds_bytes_ascii_case(self, caller, buf_ref, to_upper):
        buf = self._bytes_view(caller, buf_ref)
        if to_upper:
            for i, x in enumerate(buf):
                b = x & 0xff
                if 97 <= b <= 122:
                    buf[i] = b - 32
        else:
            for i, x in enumerate(buf):
                b = x & 0xff
                if 65 <= b <= 90:
                    buf[i] = b + 32
        return len(buf)

    def rt_ds_bytes_eq_ci(self, caller, a_ref, a_start, b_ref, b_start, count):
        a = self._bytes_view(caller, a_ref)
        b = self._bytes_view(caller, b_ref)
        as_, bs_, n = a_start & U32_MAX, b_start & U32_MAX, count & U32_MAX
        if as_ > len(a) or n > len(a) - as_ or bs_ > len(b) or n > len(b) - bs_:
            return 0
        for i in range(n):
            ba, bb = a[as_ + i] & 0xff, b[bs_ + i] & 0xff
            if 65 <= ba <= 90:
                ba += 32
            if 65 <= bb <= 90:
                bb += 32
            if ba != bb:
                return 0
        return 1

    def rt_ds_bytes_ascii_prefix(self, caller, src_ref, start):
        src = self._bytes_view(caller, src_ref)
        s = start & U32_MAX
        if s >= len(src):
            return 0
        i = s
        while i < len(src) and (src[i] & 0xff) < 128:
            i += 1
        return i - s

    def rt_ds_utf8_valid(self, caller, src_ref):
        src = self._bytes_view(caller, src_ref)
        if len(src) > 1073741824:
            return 0
        try:
            bytes(x & 0xff for x in src).decode("utf-8")
            return 1
        except UnicodeDecodeError:
            return 0

    def rt_ds_utf8_char_count(self, caller, src_ref):
        src = self._bytes_view(caller, src_ref)
        if len(src) > 1073741824:
            return U32_MAX
        try:
            return len(bytes(x & 0xff for x in src).decode("utf-8"))
        except UnicodeDecodeError:
            return U32_MAX

    def rt_view_len64(self, caller, reference):
        return self.rt_array_length64(caller, self.rt_open_array(caller, reference))

    def rt_view_get(self, caller, reference, index):
        return self.rt_get(caller, self.rt_open_array(caller, reference), index)

    def rt_view_get64(self, caller, reference, index):
        return self.rt_get64(caller, self.rt_open_array(caller, reference), index)

    def rt_view_set(self, caller, reference, index, value):
        return self.rt_set(caller, self.rt_open_array(caller, reference), index, value)

    def rt_view_set64(self, caller, reference, index, value):
        return self.rt_set64(caller, self.rt_open_array(caller, reference), index, value)

    def rt_view_push(self, caller, reference, value):
        return self.rt_push(caller, self.rt_open_array(caller, reference), value)

    def rt_view_push64(self, caller, reference, value):
        return self.rt_push64(caller, self.rt_open_array(caller, reference), value)

    def rt_array_ref(self, _caller, handle, index, width):
        if width == 0:
            if handle & ARENA_HANDLE:
                slot = self.slot(handle)
                if index > len(slot.words) or index >= ARENA_HANDLE:
                    trap("array index out of bounds")
                aidx = handle & (ARENA_HANDLE - 1)
                return slot.identity(aidx, self.scratch_bits) | (index | ARENA_HANDLE)
            slot = self.slot(handle)
            if slot.is_bytes:
                trap("invalid array reference")
            if index > len(slot.words) or index >= ARENA_HANDLE:
                trap("array index out of bounds")
            return slot.identity(handle, self.scratch_bits) | index
        if width & ARENA_HANDLE:
            words = width & (ARENA_HANDLE - 1)
            if handle & ARENA_HANDLE:
                trap("expired array handle")
            slot = self.slot(handle)
            if not slot.growable or slot.is_bytes or words == 0:
                trap("invalid array reference")
            total = len(slot.words)
            off = index * words
            if off >= total or words > total - off or off >= ARENA_HANDLE:
                trap("array index out of bounds")
            return slot.identity(handle, self.scratch_bits) | off
        if handle & ARENA_HANDLE:
            trap("expired array handle")
        slot = self.slot(handle)
        if not slot.growable or width not in (1, 2):
            trap("invalid array reference")
        if width == 2 and slot.is_bytes:
            trap("array index out of bounds")
        self.word_offset(slot, index, width)
        if index >= ARENA_HANDLE:
            trap("array index out of bounds")
        return slot.identity(handle, self.scratch_bits) | index

    def reference_slot(self, reference):
        identity = reference >> 32
        if identity == U32_MAX:
            trap("expired array reference")
        idx = reference & U32_MAX
        if idx != U32_MAX and (idx & ARENA_HANDLE):
            aidx = identity & self.scratch_mask
            if aidx >= len(self.arena):
                trap("expired array reference")
            slot = self.arena[aidx]
            if not slot.has_references or slot.serial != identity >> self.scratch_bits:
                trap("expired array reference")
            return slot, ARENA_HANDLE | aidx
        handle = identity & self.scratch_mask
        if handle >= self.top:
            trap("expired array reference")
        slot = self.scratch[handle]
        if not slot.has_references or slot.serial != identity >> self.scratch_bits:
            trap("expired array reference")
        return slot, handle

    def reference(self, reference, width):
        idx = reference & U32_MAX
        if idx & ARENA_HANDLE:
            trap("expired array reference")
        slot, _ = self.reference_slot(reference)
        if width == 2 and slot.is_bytes:
            trap("array index out of bounds")
        return slot, self.word_offset(slot, idx, width)

    def rt_ref_get(self, _caller, reference):
        idx = reference & U32_MAX
        if idx == U32_MAX:
            trap("expired array reference")
        slot, _ = self.reference_slot(reference)
        off = idx & (ARENA_HANDLE - 1) if (idx & ARENA_HANDLE) else idx
        val = self.read_element(slot, self.word_offset(slot, off, 1), 1)
        return val & 0xFF if slot.is_bytes else val

    def rt_ref_set(self, _caller, reference, value):
        idx = reference & U32_MAX
        if idx == U32_MAX:
            trap("expired array reference")
        slot, _ = self.reference_slot(reference)
        off = idx & (ARENA_HANDLE - 1) if (idx & ARENA_HANDLE) else idx
        stored = value & 0xFF if slot.is_bytes else value
        self.write_element(slot, self.word_offset(slot, off, 1), stored, 1)
        return value & U32_MAX

    def rt_ref_get64(self, _caller, reference):
        slot, offset = self.reference(reference, 2)
        return self.read_element(slot, offset, 2)

    def rt_ref_set64(self, _caller, reference, value):
        slot, offset = self.reference(reference, 2)
        return self.write_element(slot, offset, value, 2)

    def rt_assert(self, _caller, condition):
        if not condition:
            trap("assertion failed")
        return condition

    def rt_enter(self, _caller, permit):
        if len(self.armed) == MAX_DEPTH:
            trap("callback depth exhausted")
        self.armed.append(bool(permit))
        return 0

    def rt_leave(self, _caller):
        if not self.armed:
            trap("unmatched host return")
        self.armed.pop()
        return 0

    def rt_callback(self, _caller):
        if (
            threading.get_ident() != self.owner
            or not self.running
            or self.poisoned
            or not self.armed
            or not self.armed[-1]
        ):
            return 0
        self.armed[-1] = False
        return 1

    def rt_depth(self, _caller):
        return len(self.armed)

    def host_host_event(self, caller, level):
        before = self.top, len(self.armed)
        result = caller["on_event"](caller, level)
        if before != (self.top, len(self.armed)):
            trap("callback leaked scratch or entry state")
        if caller["on_event"](caller, 99) != -1:
            trap("host entry permit reused")
        return result & U32_MAX

    def host_denied_probe(self, caller, level):
        return caller["on_event"](caller, level) & U32_MAX

    def host_host_abi(self, _caller, a, b, c, d, e, f):
        return (a + 10 * b + 100 * c + 1000 * d + 10000 * e + 100000 * f) & U32_MAX


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("artifact")
    parser.add_argument("--trap", choices=(1, 2), type=int)
    parser.add_argument("--stats", action="store_true")
    args = parser.parse_args()
    host = Host(args.artifact)
    if args.trap:
        try:
            host.run(args.trap)
        except wasmtime.Trap as error:
            if "assertion failed" not in str(error) or host.output:
                raise
            try:
                host.run()
            except RuntimeError as state:
                print(f"trap: {error}. {state}", file=sys.stderr)
                return 70
        raise RuntimeError("runtime accepted a failed invocation")
    try:
        sys.stdout.buffer.write(host.run())
    except wasmtime.Trap as error:
        print(f"trap: {error}", file=sys.stderr)
        return 70
    if args.stats:
        exports = host.instance.exports(host.store)
        live = sum(root.count * root.stride for root in host.roots)
        addressable = sum(exports[root.name].size(host.store) * PAGE for root in host.roots)
        print(f"root live {live} B, addressable {addressable} B, scratch extents {PAGE} B",
              file=sys.stderr)
    return host.exit_code


if __name__ == "__main__":
    sys.exit(main())
