"""Read a stopped Dew runtime using the runtime's published ABI."""

from dataclasses import dataclass
import struct

from debug_runtime_layout import ABI, DESCRIPTOR_BYTES, FEATURE_OWNER, FEATURE_TASKS, HEADER, LAYOUT, MAGIC, TABLE, VERSION
from dew_debug_types import decode_aggregate, scalar


U64_LIMIT = 1 << 64
MAX_READ = 65536
MAX_PAGE = 256
MAX_DEPTH = 32


class InspectionError(ValueError):
    """The stopped runtime cannot prove this value is available."""


@dataclass(frozen=True)
class Slot:
    words: int
    capacity: int
    storage: int
    generation: int
    identity: int
    growable: bool
    is_bytes: bool = False


@dataclass(frozen=True)
class ArrayValue:
    length: int
    layout: str
    handle: int
    borrowed: bool


@dataclass(frozen=True)
class Task:
    id: int
    parent: int
    entry: int
    context: int
    boundary: int
    thread: int
    status: int
    input: int
    result: int
    arity: int
    slot: int
    enclosing: int
    site: int


class Runtime:
    def __init__(self, read_memory, descriptor):
        self.read_memory = read_memory
        data = self.bytes(descriptor, HEADER.size)
        magic, size, version, abi, pointer_width, endian, features, owner, state, fault = HEADER.unpack(data)
        if magic != MAGIC or version != VERSION:
            raise InspectionError("unsupported Dew runtime descriptor version")
        if (size, abi, pointer_width, endian) != (DESCRIPTOR_BYTES, ABI, 8, 1):
            raise InspectionError("incompatible Dew checked runtime ABI")
        if not features & FEATURE_OWNER or features & ~(FEATURE_OWNER | FEATURE_TASKS):
            raise InspectionError("unsupported Dew runtime features")
        if TABLE.unpack(self.bytes(descriptor + HEADER.size, TABLE.size)) != tuple(LAYOUT.values()):
            raise InspectionError("Dew runtime layout does not match its ABI")
        self.bound(owner, LAYOUT["context_size"])
        self.bound(state, LAYOUT["state_size"])
        self.bound(fault, 1)
        self.owner = owner
        self.state = state
        self.fault = fault
        self.features = features

    @staticmethod
    def bound(address, count):
        if not 0 < address < U64_LIMIT or not 0 <= count <= U64_LIMIT - address:
            raise InspectionError("invalid Dew target address or extent")

    def bytes(self, address, count):
        self.bound(address, count)
        if count > MAX_READ:
            raise InspectionError("Dew memory read exceeds its limit")
        if count == 0:
            return b""
        try:
            result = self.read_memory(address, count)
        except InspectionError:
            raise
        except (OSError, ValueError) as error:
            raise InspectionError("Dew target memory is unreadable") from error
        if not isinstance(result, bytes) or len(result) != count:
            raise InspectionError("Dew target memory is unreadable")
        return result

    def number(self, base, key, width=4):
        return int.from_bytes(self.bytes(base + LAYOUT[key], width), "little")

    def context(self, thread, cfa):
        if self.features & FEATURE_TASKS:
            active, _, _ = self.tasks(history=False)
            on_thread = [record for record in active if record.thread == thread]
            if any(record.status == 2 for record in on_thread):
                raise InspectionError("Dew activation update in progress")
            nested = [record for record in on_thread if record.status == 3 and 0 < cfa < record.boundary]
            if nested:
                return min(nested, key=lambda record: record.boundary).context
        tid = self.number(self.state, "state_owner_tid", 8)
        owner_boundary = self.number(self.state, "state_owner_boundary", 8)
        if thread == tid and 0 < cfa <= owner_boundary:
            return self.owner
        raise InspectionError("no Dew activation owns this native frame")

    def tasks(self, *, history=True):
        if not self.features & FEATURE_TASKS:
            return (), (), 0
        sequence = self.number(self.state, "state_sequence")
        if sequence & 1:
            raise InspectionError("Dew task publication in progress")
        if self.number(self.state, "state_overflow"):
            raise InspectionError("Dew task inspection capacity exhausted")
        active_count = self.number(self.state, "state_active_watermark")
        historic_count = self.number(self.state, "state_history_used")
        if active_count > LAYOUT["state_active_count"] or historic_count > LAYOUT["state_history_count"]:
            raise InspectionError("corrupt Dew task registry extent")
        active = self.task_records("state_active", active_count, joined=False)
        historic = self.task_records("state_history", historic_count, joined=True) if history else ()
        dropped = self.number(self.state, "state_history_dropped", 8)
        if self.number(self.state, "state_sequence") != sequence:
            raise InspectionError("Dew task publication changed during inspection")
        ids = [record.id for record in (*active, *historic)]
        if len(ids) != len(set(ids)):
            raise InspectionError("duplicate Dew task identity")
        return active, historic, dropped

    def task_records(self, layout, count, *, joined):
        size = LAYOUT["task_size"]
        base = self.state + LAYOUT[layout]
        wide = ("id", "parent", "entry", "context", "boundary", "thread", "enclosing", "site")
        rows = []
        for start in range(0, count, MAX_PAGE):
            data = self.bytes(base + start * size, min(count - start, MAX_PAGE) * size)
            for at in range(0, len(data), size):
                values = {}
                for name in Task.__dataclass_fields__:
                    width = 8 if name in wide else 4
                    field = at + LAYOUT[f"task_{name}"]
                    values[name] = int.from_bytes(data[field:field + width], "little")
                item = Task(**values)
                if not item.id and not joined:
                    continue
                if not item.id or item.arity > 1 or item.parent >= item.id or item.slot > 64:
                    raise InspectionError("corrupt Dew task record")
                if item.status not in ((5,) if joined else (1, 2, 3, 4)):
                    raise InspectionError("corrupt Dew task state")
                if item.status == 3:
                    self.bound(item.context, LAYOUT["context_size"])
                    if not item.thread or not item.boundary:
                        raise InspectionError("corrupt Dew task activation")
                rows.append(item)
        return tuple(sorted(rows, key=lambda item: item.id))

    def stable(self, context):
        if self.number(context, "context_progress"):
            raise InspectionError("Dew checked context update in progress")

    def slot(self, context, handle, *, identity=None):
        if not 0 <= handle <= 0xFFFFFFFF:
            raise InspectionError("invalid Dew aggregate handle")
        self.stable(context)
        category = "arena" if handle & 0x80000000 else "scratch"
        index = handle & 0x7FFFFFFF
        top = self.number(context, f"context_{category}_top")
        if top > LAYOUT[f"{category}_count"]:
            raise InspectionError("corrupt Dew context slot count")
        if index >= top:
            raise InspectionError("Dew aggregate storage is reclaimed")
        offset = LAYOUT[f"{category}_slots"] + index * LAYOUT["slot_size"]
        header = self.bytes(context + offset, LAYOUT["slot_size"])

        def field(name, width=4):
            at = LAYOUT[f"slot_{name}"]
            return int.from_bytes(header[at:at + width], "little")

        words, capacity, storage, extent = field("length"), field("capacity"), field("address", 8), field("extent", 8)
        generation, live = field("generation"), field("identity")
        serial = generation & 0x00FFFFFF
        is_bytes = bool(generation & (1 << 29))
        if identity is not None and (live == 0 or live != (identity ^ 0xFFFFFFFF) or serial != identity >> 8 or serial == 0 or serial > 0xFFFFFE):
            raise InspectionError("stale Dew checked reference")
        max_cap = extent if is_bytes else extent // 4
        if words > capacity or (extent and capacity > max_cap) or storage % 4:
            raise InspectionError("corrupt Dew slot length or storage address")
        self.bound(storage, words if is_bytes else words * 4)
        self.stable(context)
        return Slot(words, capacity, storage, serial, live, bool(generation & (1 << 31)), is_bytes)

    def aggregate(self, context, layouts, key, handle, *, depth=0):
        if depth > MAX_DEPTH:
            raise InspectionError("Dew value nesting exceeds its limit")

        def packed(type_key, item):
            layout = layouts.get(str(type_key))
            if layout is None:
                raise InspectionError("unknown Dew aggregate type")
            slot = self.slot(context, item)
            size = layout["size"]
            if slot.growable or slot.words * 4 != size:
                raise InspectionError("Dew slot disagrees with its aggregate type")
            return self.bytes(slot.storage, size)

        result = decode_aggregate(layouts, key, packed(key, handle), indirect=packed,
                                  checked=lambda nested, value: self.value(context, layouts, nested, value, depth=depth + 1))
        self.stable(context)
        return result

    def elements(self, context, slot, encoding, width, start, count, decode=None):
        if (width != 1 and not (4 <= width <= 1024 and width % 4 == 0)) or not 0 <= count <= MAX_PAGE:
            raise InspectionError("Dew array page exceeds its limit")
        step = 1 if slot.is_bytes else max(4, width)
        size = slot.words if slot.is_bytes else slot.words * 4
        if not slot.growable or size % step:
            raise InspectionError("Dew slot has an invalid array layout")
        length = size // step
        if not 0 <= start <= length or count > length - start:
            raise InspectionError("Dew array page is out of bounds")
        data = self.bytes(slot.storage + start * step, count * step)
        self.stable(context)
        decode = decode or (lambda raw: scalar(encoding, raw))
        return length, [decode(data[at:at + width]) for at in range(0, len(data), step)]

    def reference(self, context, reference, encoding, width):
        if reference == 0:
            raise InspectionError("null Dew checked reference")
        if not 0 < reference < U64_LIMIT:
            raise InspectionError("invalid Dew checked reference")
        identity = reference >> 32
        slot = self.slot(context, identity & 255, identity=identity)
        index = reference & 0xFFFFFFFF
        if index == 0xFFFFFFFF:
            return self.elements(context, slot, encoding, width, 0, 0)[0]
        return self.elements(context, slot, encoding, width, index, 1)[1][0]

    def code(self, context, generation, lease):
        self.stable(context)
        flags = self.number(context, "code_flags")
        current = self.number(context, "code_generation")
        storage = self.number(context, "code_storage", 8)
        if not storage or not generation or generation != current:
            raise InspectionError("stale Dew code handle")
        if flags not in (0, 1, 3, 7):
            raise InspectionError("corrupt Dew code flags")
        if lease and not flags & 4:
            raise InspectionError("expired Dew code lease")
        self.bound(storage, LAYOUT["code_extent"])
        self.stable(context)
        return {"generation": generation, "address": storage, "extent": LAYOUT["code_extent"],
                "state": ("leased" if flags & 4 else "published" if flags & 2 else "writable")}

    def root(self, context, layout, index):
        self.stable(context)
        selector = layout["selector"]
        if not 0 <= selector < LAYOUT["root_count"]:
            raise InspectionError("unknown Dew root")
        address = context + LAYOUT["root_base"] + selector * LAYOUT["root_size"]
        data = self.bytes(address, LAYOUT["root_size"])

        def field(name, width=4):
            at = LAYOUT[f"root_{name}"]
            return int.from_bytes(data[at:at + width], "little")

        storage, length, stride = field("address", 8), field("length"), field("stride")
        capacity, committed, reserved = field("capacity"), field("committed"), field("reserved")
        if (stride != layout["size"] or not length <= capacity or
                not length * stride <= committed <= reserved or capacity * stride > reserved):
            raise InspectionError("corrupt Dew root layout")
        if not 0 <= index < length:
            raise InspectionError("Dew record index is out of bounds")
        reader = self.root_reader(selector, storage, reserved, committed)
        base = storage + index * stride
        values = {}
        for item in layout["forms"][0]["fields"]:
            offset, size = item["offset"], item["size"]
            if not 0 <= offset < stride or not 0 < size <= stride - offset:
                raise InspectionError("Dew record field is out of bounds")
            values[item["name"]] = scalar(item["encoding"], reader(base + offset, size))
        self.stable(context)
        return values

    def root_reader(self, selector, storage, reserved, committed):
        self.bound(storage, reserved)
        return self.bytes

    def value(self, context, layouts, key, bits, *, depth=0):
        if depth > MAX_DEPTH:
            raise InspectionError("Dew value nesting exceeds its limit")
        key = str(key)
        layout = layouts.get(key)
        if layout is None:
            raise InspectionError("unknown Dew checked value type")
        kind = layout["kind"]
        if kind in (1, 2, 3):
            return self.aggregate(context, layouts, key, bits, depth=depth)
        if kind in (4, 5):
            length, _ = self.checked_page(context, layouts, key, bits, 0, 0, depth=depth)
            return ArrayValue(length, key, bits, kind == 5)
        if kind == 6:
            element = layout["forms"][0]["fields"][0]
            return self.reference(context, bits, element["encoding"], element["size"])
        if kind == 7:
            return self.code(context, bits, bool(layout["selector"]))
        if kind == 8:
            return self.root(context, layout, bits)
        raise InspectionError("unsupported Dew checked value type")

    def checked_page(self, context, layouts, key, bits, start, count, *, depth=0):
        if depth > MAX_DEPTH:
            raise InspectionError("Dew value nesting exceeds its limit")
        layout = layouts.get(str(key))
        if layout is None or layout["kind"] not in (4, 5):
            raise InspectionError("expected a Dew array type")
        if layout["kind"] == 5:
            if bits == 0:
                raise InspectionError("null Dew array view")
            if not 0 < bits < U64_LIMIT or (bits & 0xFFFFFFFF) != 0xFFFFFFFF:
                raise InspectionError("invalid Dew array view")
            identity = bits >> 32
            slot = self.slot(context, identity & 255, identity=identity)
        else:
            slot = self.slot(context, bits)
        element = layout["forms"][0]["fields"][0]
        decoder = None
        if element["encoding"] == 258:
            def decoder(raw):
                return self.value(context, layouts, element["type"], int.from_bytes(raw, "little"), depth=depth + 1)
        elif element["encoding"] == 0 and element.get("type"):
            def packed(type_key, item):
                sub_layout = layouts.get(str(type_key))
                if sub_layout is None:
                    raise InspectionError("unknown Dew aggregate type")
                sub_slot = self.slot(context, item)
                size = sub_layout["size"]
                if sub_slot.growable or sub_slot.words * 4 != size:
                    raise InspectionError("Dew slot disagrees with its aggregate type")
                return self.bytes(sub_slot.storage, size)

            def decoder(raw):
                return decode_aggregate(
                    layouts, str(element["type"]), raw, indirect=packed,
                    checked=lambda nested, value: self.value(context, layouts, nested, value, depth=depth + 1),
                )
        return self.elements(context, slot, element["encoding"], element["size"], start, count, decoder)
