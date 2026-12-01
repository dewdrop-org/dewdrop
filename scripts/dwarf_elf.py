"""Encode Dew's native source model as relocatable DWARF 5."""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field, replace
import hashlib
import struct

from dew_debug_types import encode_types


ELF_HEADER = struct.Struct("<16sHHIQQQIHHHHHH")
SECTION_HEADER = struct.Struct("<IIQQQQIIQQ")
SYMBOL = struct.Struct("<IBBHQQ")
RELA = struct.Struct("<QQq")
DEBUG_INSPECT = 8


@dataclass(frozen=True)
class Architecture:
    stack: int
    return_address: int
    entry_cfa: int
    frame_base: int
    absolute64: int
    absolute32: int


ARCHITECTURES = {
    62: Architecture(7, 16, 8, 0x56, 1, 10),       # x86-64: RBP-relative locations
    183: Architecture(31, 30, 0, 0x9C, 257, 258),   # AArch64: DW_OP_call_frame_cfa
    243: Architecture(2, 1, 0, 0x9C, 2, 1),         # RV64: DW_OP_call_frame_cfa
}


def native_debug_flags(data):
    if len(data) < 9 or data[:8] not in (b"DEWDBG01", b"DEWDBG02"):
        raise ValueError("unrecognized Dew native debug model")
    flags = data[8]
    level = flags & 3
    if flags & ~(3 | DEBUG_INSPECT) or level == 3 or flags == 0:
        raise ValueError("unrecognized Dew native debug profile")
    if data[:8] == b"DEWDBG01" and flags & DEBUG_INSPECT:
        raise ValueError("Dew native debug model version 1 has no inspection profile")
    return flags


@dataclass(frozen=True)
class Source:
    path: str
    fingerprint: int = 0


@dataclass(frozen=True)
class Line:
    pc: int
    file: int
    line: int
    column: int
    statement: bool = True
    prologue_end: bool = False
    epilogue_begin: bool = False


@dataclass(frozen=True)
class Binding:
    name: str
    type_name: str
    width: int
    encoding: int
    file: int
    line: int
    first: int
    end: int
    displacement: int
    parameter: bool = False
    ranges: tuple | None = None
    layout: int = 0


@dataclass
class Scope:
    first: int
    end: int
    bindings: list = field(default_factory=list)
    children: list = field(default_factory=list)
    ranges: tuple | None = None


@dataclass(frozen=True)
class CfaRule:
    pc: int
    operation: int
    reg: int = 0
    value: int = 0


@dataclass(frozen=True)
class Function:
    name: str
    linkage: str
    file: int
    line: int
    first: int
    end: int
    lines: list
    scope: Scope
    unwind: list


@dataclass(frozen=True)
class Fixup:
    offset: int
    section: str
    value: int
    width: int


def uleb(value):
    if value < 0:
        raise ValueError("negative unsigned DWARF operand")
    result = bytearray()
    while value >= 128:
        result.append((value & 127) | 128)
        value >>= 7
    result.append(value)
    return bytes(result)


def sleb(value):
    result = bytearray()
    while True:
        byte = value & 127
        value >>= 7
        if value == (0 if byte < 64 else -1):
            result.append(byte)
            return bytes(result)
        result.append(byte | 128)


class Section:
    def __init__(self):
        self.data = bytearray()
        self.fixups = []

    def tell(self):
        return len(self.data)

    def put(self, *values):
        self.data.extend(values)

    def word(self, value, width=4):
        self.data.extend(value.to_bytes(width, "little"))

    def string(self, value):
        raw = value.encode("utf-8")
        if not raw or b"\0" in raw:
            raise ValueError("invalid DWARF string")
        self.data.extend(raw)
        self.put(0)

    def uleb(self, value):
        self.data.extend(uleb(value))

    def sleb(self, value):
        self.data.extend(sleb(value))

    def reference(self, section, value=0, width=4):
        self.fixups.append(Fixup(self.tell(), section, value, width))
        self.word(0, width)

    def address(self, pc):
        self.reference(".text", pc, 8)

    def finish_length(self, start):
        struct.pack_into("<I", self.data, start, self.tell() - start - 4)


# Abbreviation entries use fixed forms and inline strings. This avoids
# references into a shared .debug_str section for first-profile objects.
ABBREVIATIONS = (
    # DW_TAG_compile_unit
    (0x11, True, ((0x25, 8), (3, 8), (0x10, 0x17), (0x11, 1), (0x12, 6))),
    # DW_TAG_base_type
    (0x24, False, ((3, 8), (0x3E, 0x0B), (0x0B, 0x0B))),
    # DW_TAG_subprogram
    (0x2E, True, ((3, 8), (0x6E, 8), (0x3A, 0x0F), (0x3B, 0x0F), (0x11, 1), (0x12, 6), (0x40, 0x18))),
    # DW_TAG_formal_parameter / DW_TAG_variable
    (5, False, ((3, 8), (0x3A, 0x0F), (0x3B, 0x0F), (0x49, 0x13), (2, 0x17))),
    (0x34, False, ((3, 8), (0x3A, 0x0F), (0x3B, 0x0F), (0x49, 0x13), (2, 0x17))),
    # DW_TAG_lexical_block
    (0x0B, True, ((0x11, 1), (0x12, 6))),
    (0x2E, False, ((3, 8), (0x6E, 8), (0x3A, 0x0F), (0x3B, 0x0F), (0x11, 1), (0x12, 6), (0x40, 0x18))),
    # DW_TAG_array_type / DW_TAG_subrange_type for fixed-width SIMD values.
    (1, True, ((3, 8), (0x49, 0x13), (0x0B, 0x0B), (0x2107, 0x19))),
    (0x21, False, ((0x37, 0x0B),)),
    # DW_TAG_lexical_block with DW_AT_ranges for disjoint machine ranges.
    (0x0B, True, ((0x55, 0x17),)),
    # DW_TAG_typedef for Dew checked handles. The underlying type is U32.
    (0x16, False, ((3, 8), (0x49, 0x13))),
    # DW_TAG_enumeration_type / DW_TAG_enumerator for the sole Unit value.
    (4, True, ((3, 8), (0x49, 0x13), (0x0B, 0x0B))),
    (0x28, False, ((3, 8), (0x1C, 0x0B))),
)

VECTOR_ELEMENTS = {
    "V128": ("U8", 1, 7), "I8x16": ("I8", 1, 5), "U8x16": ("U8", 1, 7),
    "I16x8": ("I16", 2, 5), "U16x8": ("U16", 2, 7), "F16x8": ("F16", 2, 4),
    "I32x4": ("I32", 4, 5), "U32x4": ("U32", 4, 7), "F32x4": ("F32", 4, 4),
    "I64x2": ("I64", 8, 5), "U64x2": ("U64", 8, 7), "F64x2": ("F64", 8, 4),
}


def abbreviations(*, address_base=False):
    out = Section()
    for code, (tag, children, attributes) in enumerate(ABBREVIATIONS, start=1):
        if code == 1 and address_base:
            attributes += ((0x73, 0x17),)  # DW_AT_addr_base / DW_FORM_sec_offset
        out.uleb(code)
        out.uleb(tag)
        out.put(children)
        for attribute, form in attributes:
            out.uleb(attribute)
            out.uleb(form)
        out.put(0, 0)
    out.put(0)
    return out


def line_table(sources, functions):
    out = Section()
    out.word(0)
    out.word(5, 2)
    out.put(8, 0)
    header_offset = out.tell()
    out.word(0)
    out.put(1, 1, 1, 251, 14, 13)
    out.put(0, 1, 1, 1, 1, 0, 0, 0, 1, 0, 0, 1)
    out.put(1, 1, 8, 1)  # DW_LNCT_path / DW_FORM_string, one directory
    out.string(".")
    out.put(2, 1, 8, 2, 0x0F)
    out.uleb(len(sources))
    for source in sources:
        out.string(source.path)
        out.uleb(0)
    out.finish_length(header_offset)

    for fn in functions:
        file, line, column, is_statement = 1, 1, 0, True
        pc = fn.first
        out.put(0, 9, 2)  # DW_LNE_set_address
        out.address(pc)
        for row in fn.lines:
            if row.pc != pc:
                out.put(2)
                out.uleb(row.pc - pc)
                pc = row.pc
            if row.file != file:
                out.put(4)
                out.uleb(row.file)
                file = row.file
            # LLDB can bind source breakpoints to non-statement rows. An
            # epilogue has unwind rules and a line flag, but no user action.
            row_line = 0 if row.epilogue_begin else row.line
            if row_line != line:
                out.put(3)
                out.sleb(row_line - line)
                line = row_line
            if row.column != column:
                out.put(5)
                out.uleb(row.column)
                column = row.column
            if row.statement != is_statement:
                out.put(6)
                is_statement = row.statement
            if row.prologue_end:
                out.put(10)
            if row.epilogue_begin:
                out.put(11)
            out.put(1)
        out.put(2)
        out.uleb(fn.end - pc)
        out.put(0, 1, 1)  # DW_LNE_end_sequence
    out.finish_length(0)
    return out


def type_key(binding):
    return binding.type_name, binding.width, binding.encoding


def write_type(info, types, key):
    if key in types:
        return
    name, width, encoding = key
    if encoding == 0:
        element = VECTOR_ELEMENTS[name]
        write_type(info, types, element)
        types[key] = info.tell()
        info.put(8)
        info.string(name)
        info.word(types[element])
        info.put(width, 9, width // element[1], 0)
    elif encoding == 256:
        underlying = ("U32", 4, 7) if width == 4 else ("U64", 8, 7)
        write_type(info, types, underlying)
        types[key] = info.tell()
        info.put(11)
        info.string(name)
        info.word(types[underlying])
    elif encoding == 128:
        underlying = ("U8", 1, 7)
        write_type(info, types, underlying)
        types[key] = info.tell()
        info.put(12)
        info.string(name)
        info.word(types[underlying])
        info.put(1, 13)
        info.string("()")
        info.put(0, 0)
    else:
        types[key] = info.tell()
        info.put(2)
        info.string(name)
        info.put(encoding, width)


def all_bindings(scope):
    yield from scope.bindings
    for child in scope.children:
        yield from all_bindings(child)


def write_binding(info, locations, types, binding):
    info.put(4 if binding.parameter else 5)
    info.string(binding.name)
    info.uleb(binding.file)
    info.uleb(binding.line)
    info.word(types[type_key(binding)])
    info.reference(".debug_loclists", locations.tell())
    expression = bytes((0x91,)) + sleb(binding.displacement)  # DW_OP_fbreg
    intervals = binding.ranges if binding.ranges is not None else ((binding.first, binding.end),)
    for begin, end in intervals:
        locations.put(7)  # DW_LLE_start_end
        locations.address(begin)
        locations.address(end)
        locations.uleb(len(expression))
        locations.data.extend(expression)
    locations.put(0)


def write_scope(info, locations, ranges, types, scope, subprogram=False):
    if not subprogram:
        if scope.ranges and len(scope.ranges) > 1:
            info.put(10)
            info.reference(".debug_rnglists", ranges.tell())
            for begin, end in scope.ranges:
                ranges.put(6)  # DW_RLE_start_end
                ranges.address(begin)
                ranges.address(end)
            ranges.put(0)
        else:
            info.put(6)
            info.address(scope.first)
            info.word(scope.end - scope.first)
    for binding in scope.bindings:
        write_binding(info, locations, types, binding)
    for child in scope.children:
        write_scope(info, locations, ranges, types, child)
    info.put(0)


def dwarf_list():
    out = Section()
    out.word(0)
    out.word(5, 2)
    out.put(8, 0)
    out.word(0)  # No offset table. DIEs use DW_FORM_sec_offset.
    return out


def debug_info(sources, functions, architecture, *, address_base=False):
    info = Section()
    info.word(0)
    info.word(5, 2)
    info.put(1, 8)  # DW_UT_compile, address size
    info.reference(".debug_abbrev")
    info.put(1)
    info.string("Dewdrop")
    info.string(sources[0].path)
    info.reference(".debug_line")
    info.address(functions[0].first)
    info.word(functions[-1].end - functions[0].first)
    if address_base:
        info.reference(".debug_addr", 8)

    types = {}
    for fn in functions:
        for binding in all_bindings(fn.scope):
            write_type(info, types, type_key(binding))

    locations = dwarf_list()
    ranges = dwarf_list()
    for fn in functions:
        has_bindings = bool(fn.scope.bindings or fn.scope.children)
        info.put(3 if has_bindings else 7)
        info.string(fn.name)
        info.string(fn.linkage)
        info.uleb(fn.file)
        info.uleb(fn.line)
        info.address(fn.first)
        info.word(fn.end - fn.first)
        info.put(1, architecture.frame_base)
        if has_bindings:
            write_scope(info, locations, ranges, types, fn.scope, subprogram=True)
    info.put(0)
    info.finish_length(0)
    locations.finish_length(0)
    ranges.finish_length(0)
    return info, locations, ranges


def debug_frames(functions, architecture):
    out = Section()
    out.word(0)
    out.word(0xFFFFFFFF)
    out.put(4, 0, 8, 0, 1, 0x78, architecture.return_address)
    out.put(0x0C, architecture.stack, architecture.entry_cfa)
    if architecture.entry_cfa:
        out.put(0x80 | architecture.return_address, 1)
    else:
        out.put(8, architecture.return_address)  # DW_CFA_same_value, live link register
    while out.tell() % 8:
        out.put(0)
    out.finish_length(0)
    for fn in functions:
        frame = out.tell()
        out.word(0)
        out.reference(".debug_frame")
        out.address(fn.first)
        out.word(fn.end - fn.first, 8)
        pc = fn.first
        for rule in fn.unwind:
            delta = rule.pc - pc
            if delta:
                if delta < 64:
                    out.put(0x40 | delta)
                else:
                    out.put(4)  # DW_CFA_advance_loc4
                    out.word(delta)
                pc = rule.pc
            if rule.operation == 0x0C:  # def_cfa
                out.put(rule.operation)
                out.uleb(rule.reg)
                out.uleb(rule.value)
            elif rule.operation == 0x80:  # offset from CFA, given in bytes
                if not 0 <= rule.reg < 128 or rule.value < 0 or rule.value % 8:
                    raise ValueError("invalid native saved register rule")
                if rule.reg < 64:
                    out.put(rule.operation | rule.reg)
                else:
                    out.put(5)  # DW_CFA_offset_extended
                    out.uleb(rule.reg)
                out.uleb(rule.value // 8)
            elif rule.operation == 0xC0:  # restore
                if not 0 <= rule.reg < 128:
                    raise ValueError("invalid native restored register")
                if rule.reg < 64:
                    out.put(rule.operation | rule.reg)
                else:
                    out.put(6)  # DW_CFA_restore_extended
                    out.uleb(rule.reg)
            elif rule.operation in (0x0A, 0x0B):  # remember_state, restore_state
                out.put(rule.operation)
            else:
                raise ValueError("unsupported DWARF frame operation")
        while out.tell() % 8:
            out.put(0)
        out.finish_length(frame)
    return out


def check_ranges(ranges, parent):
    previous = -1
    containing = iter(parent)
    outer = next(containing, None)
    for begin, end in ranges:
        while outer is not None and outer[1] <= begin:
            outer = next(containing, None)
        if previous > begin or outer is None or not outer[0] <= begin < end <= outer[1]:
            raise ValueError("invalid or overlapping native debug ranges")
        previous = end


def scope_ranges(scope):
    return scope.ranges or ((scope.first, scope.end),)


def validate_scope(scope, sources, parent, depth=0):
    if depth > 128:
        raise ValueError("invalid native debug scope")
    intervals = scope_ranges(scope)
    check_ranges(intervals, parent)
    for binding in scope.bindings:
        is_vector = binding.encoding == 0 and binding.width == 16 and binding.type_name in VECTOR_ELEMENTS
        is_scalar = binding.encoding in (2, 4, 5, 7) and binding.width in (1, 2, 4, 8)
        is_handle = binding.encoding == 256 and binding.width in (4, 8) and binding.layout != 0
        is_unit = binding.encoding == 128 and binding.width == 1 and binding.type_name == "Unit"
        if (not 0 <= binding.file < len(sources) or binding.line < 1 or
                not (is_vector or is_scalar or is_handle or is_unit) or binding.displacement >= 0):
            raise ValueError("invalid native debug binding")
        locations = binding.ranges if binding.ranges is not None else ((binding.first, binding.end),)
        check_ranges(locations, intervals)
    children = sorted(interval for child in scope.children for interval in scope_ranges(child))
    check_ranges(children, intervals)
    for child in scope.children:
        validate_scope(child, sources, intervals, depth + 1)


def validate_debug_model(sources, functions, text_size):
    if not sources or not functions:
        raise ValueError("native debug information has no sources or functions")
    previous = 0
    for fn in functions:
        if not previous <= fn.first < fn.end <= text_size or not 0 <= fn.file < len(sources) or fn.line < 1:
            raise ValueError("invalid native function range")
        previous = fn.end
        pc = fn.first - 1
        for line in fn.lines:
            if (not pc < line.pc < fn.end or not 0 <= line.file < len(sources) or
                    line.line < 1 or line.column < 0):
                raise ValueError("invalid native line table")
            pc = line.pc
        pc = fn.first
        for rule in fn.unwind:
            if not pc <= rule.pc < fn.end:
                raise ValueError("invalid native call frame rule address")
            pc = rule.pc
        validate_scope(fn.scope, sources, ((fn.first, fn.end),))


def debug_sections(sources, functions, text_size, machine, *, address_base=False):
    validate_debug_model(sources, functions, text_size)
    architecture = ARCHITECTURES[machine]
    info, locations, ranges = debug_info(sources, functions, architecture, address_base=address_base)
    sections = {
        ".debug_abbrev": abbreviations(address_base=address_base),
        ".debug_info": info,
        ".debug_line": line_table(sources, functions),
        ".debug_loclists": locations,
        ".debug_frame": debug_frames(functions, architecture),
    }
    if ranges.tell() > 12:
        sections[".debug_rnglists"] = ranges
    if address_base:
        addresses = Section()
        addresses.word(0)
        addresses.word(5, 2)
        addresses.put(8, 0)
        addresses.address(functions[0].first)
        addresses.finish_length(0)
        sections[".debug_addr"] = addresses
    return sections


class DebugElf:
    """Extend a Dew ELF relocatable without rewriting its allocated sections."""

    def __init__(self, data):
        self.data = bytearray(data)
        self.header = list(ELF_HEADER.unpack_from(data))
        identity, kind, machine = self.header[:3]
        if identity[:7] != b"\x7fELF\x02\x01\x01" or kind != 1 or machine not in ARCHITECTURES:
            raise ValueError("Dew native DWARF requires a supported ELF64 relocatable input")
        self.machine = machine
        headers = self.header[6]
        entry_size, count, self.string_index = self.header[11:]
        if entry_size != SECTION_HEADER.size or not 0 < self.string_index < count:
            raise ValueError("invalid ELF section table")
        self.sections = [
            list(SECTION_HEADER.unpack_from(data, headers + index * entry_size))
            for index in range(count)
        ]
        self.names = bytearray(self.contents(self.string_index))
        self.by_name = {}
        for index, header in enumerate(self.sections):
            first = header[0]
            end = self.names.index(0, first)
            self.by_name[self.names[first:end].decode()] = index

    def contents(self, index):
        header = self.sections[index]
        start, size = header[4:6]
        return self.data[start:start + size]

    def linkage_names(self):
        symtab = self.by_name[".symtab"]
        string_table = self.contents(self.sections[symtab][6])
        text = self.by_name[".text"]
        result = {}
        for name, info, _, section, value, size in SYMBOL.iter_unpack(self.contents(symtab)):
            if name and info & 15 == 2 and section == text and size:
                result[value] = string_table[name:string_table.index(0, name)].decode("utf-8")
        return result

    def wrap_functions(self, names):
        symtab = self.by_name[".symtab"]
        strtab = self.sections[symtab][6]
        strings = bytearray(self.contents(strtab))
        table = bytearray(self.contents(symtab))
        pending = set(names)
        for index, (name, info, other, section, _, length) in enumerate(SYMBOL.iter_unpack(table)):
            if not name or info != 0x12 or section != self.by_name[".text"] or not length:
                continue
            label = strings[name:strings.index(0, name)].decode("utf-8")
            if label in pending:
                symbol = index * SYMBOL.size
                struct.pack_into("<I", table, symbol, len(strings))
                table[symbol + 5] = (other & ~3) | 2  # STV_HIDDEN
                strings.extend(f"dew_debug_impl_{label}\0".encode("ascii"))
                pending.remove(label)
        if pending:
            raise ValueError(f"Dew inspection wrappers lack runtime functions: {', '.join(sorted(pending))}")
        self.replace(symtab, table)
        self.replace(strtab, strings)

    def append_data(self, data, alignment):
        self.data.extend(bytes((-len(self.data)) % alignment))
        offset = len(self.data)
        self.data.extend(data)
        return offset

    def replace(self, index, data):
        header = self.sections[index]
        alignment = max(1, header[8])
        header[4:6] = self.append_data(data, alignment), len(data)

    def add(self, name, kind=1, alignment=1, link=0, info=0, table_entry=0):
        if name in self.by_name:
            raise ValueError(f"ELF object already has section {name}")
        index = len(self.sections)
        self.by_name[name] = index
        self.sections.append([len(self.names), kind, 0, 0, 0, 0, link, info, alignment, table_entry])
        self.names.extend(name.encode("ascii") + b"\0")
        return index

    def extend(self, dwarf):
        symtab = self.by_name[".symtab"]
        original_first_global = self.sections[symtab][7]
        old_symbols = self.contents(symtab)
        boundary = original_first_global * SYMBOL.size
        sections = {name: self.add(name, alignment=8 if name == ".debug_frame" else 1) for name in dwarf}
        relocated = {".text": self.by_name[".text"], **sections}
        symbol_index = {}
        added = bytearray()
        for name, index in relocated.items():
            symbol_index[name] = original_first_global + len(added) // SYMBOL.size
            added.extend(SYMBOL.pack(0, 3, 0, index, 0, 0))  # STB_LOCAL, STT_SECTION
        count = len(added) // SYMBOL.size
        self.replace(symtab, old_symbols[:boundary] + added + old_symbols[boundary:])
        self.sections[symtab][7] += count

        for index, header in enumerate(self.sections):
            if header[1] != 4 or header[6] != symtab:
                continue
            table = bytearray(self.contents(index))
            for offset in range(0, len(table), RELA.size):
                reloc_info = struct.unpack_from("<Q", table, offset + 8)[0]
                if reloc_info >> 32 >= original_first_global:
                    struct.pack_into("<Q", table, offset + 8, reloc_info + (count << 32))
            self.replace(index, table)

        for name, section in dwarf.items():
            index = sections[name]
            self.replace(index, section.data)
            if section.fixups:
                table = bytearray()
                for fixup in section.fixups:
                    architecture = ARCHITECTURES[self.machine]
                    kind = architecture.absolute64 if fixup.width == 8 else architecture.absolute32
                    info = (symbol_index[fixup.section] << 32) | kind
                    table.extend(RELA.pack(fixup.offset, info, fixup.value))
                relocs = self.add(".rela" + name, kind=4, alignment=8, link=symtab,
                                  info=index, table_entry=RELA.size)
                self.replace(relocs, table)
        self.replace(self.string_index, self.names)
        self.header[6] = self.append_data(b"".join(SECTION_HEADER.pack(*row) for row in self.sections), 8)
        self.header[12] = len(self.sections)
        ELF_HEADER.pack_into(self.data, 0, *self.header)
        return bytes(self.data)


def add_dwarf(data, sources, functions):
    elf = DebugElf(data)
    text_size = elf.sections[elf.by_name[".text"]][5]
    return elf.extend(debug_sections(sources, functions, text_size, elf.machine))


class DebugRecords:
    def __init__(self, data):
        self.data = data
        self.offset = 0
        self.flags = native_debug_flags(data)
        magic = self.take(8)
        self.source_ranges = magic == b"DEWDBG02"
        self.layout_namespace = hashlib.sha256(data).hexdigest()[:16] if self.source_ranges else ""
        self.layouts = {}
        self.byte()

    def take(self, count):
        end = self.offset + count
        if end > len(self.data):
            raise ValueError("truncated Dew native debug model")
        result = self.data[self.offset:end]
        self.offset = end
        return result

    def byte(self):
        return self.take(1)[0]

    def words(self, count):
        return tuple(value[0] for value in struct.iter_unpack("<I", self.take(count * 4)))

    def string(self):
        size, = self.words(1)
        if size > 65536:
            raise ValueError("Dew native debug string exceeds its limit")
        return self.take(size).decode("utf-8")

    def sources(self):
        result = []
        while self.offset < len(self.data) and self.data[self.offset] == 1:
            self.byte()
            result.append(Source(self.string(), int.from_bytes(self.take(8), "little")))
        return result

    def layout(self):
        key, kind, size = self.words(3)
        name = self.string()
        count, = self.words(1)
        if key == 0 or not 1 <= kind <= 8 or size > 2097152 or count > 256:
            raise ValueError("invalid Dew aggregate type")
        if kind <= 6 and (size > 1024 or size % 4) or kind == 7 and size != 0 or kind == 8 and not size:
            raise ValueError("invalid Dew type extent")
        if kind == 2 and (not name or not count or size < 4) or kind != 2 and count != 1:
            raise ValueError("invalid Dew aggregate form count")
        detail = None
        if kind in (7, 8):
            detail, = self.words(1)
            if detail >= (2 if kind == 7 else 8):
                raise ValueError("invalid Dew checked type selector")
        forms = []
        for _ in range(count):
            form = self.string()
            fields, = self.words(1)
            if (fields > 256 or bool(form) != (kind == 2) or
                    (4 <= kind <= 6 and (fields != 1 or size not in (4, 8))) or kind == 7 and fields):
                raise ValueError("invalid Dew aggregate fields")
            members = []
            end = 4 if kind == 2 else 0
            for index in range(fields):
                field_name = self.string() or str(index)
                offset, encoding, width, nested, flags = self.words(5)
                if ((kind != 8 and (offset < end or offset % 4)) or width > size - offset or
                        flags not in (0, 1) or flags and (width != 4 or nested == 0) or
                        (encoding in (0, 258)) != bool(nested) or
                        encoding not in (0, 2, 4, 5, 7, 128, 257, 258) or
                        (encoding != 0 and width not in (1, 2, 4, 8))):
                    raise ValueError("invalid Dew aggregate field layout")
                members.append({"name": field_name, "offset": offset, "encoding": encoding,
                                "size": width, "type": nested, "indirect": bool(flags)})
                end = offset + width
            if kind == 8:
                end = 0
                for member in sorted(members, key=lambda field: field["offset"]):
                    if member["offset"] < end:
                        raise ValueError("overlapping Dew root fields")
                    end = member["offset"] + member["size"]
            forms.append({"name": form, "fields": members})
        layout = {"name": name, "kind": kind, "size": size, "forms": forms}
        if detail is not None:
            layout["selector"] = detail
        if self.layouts.setdefault(key, layout) != layout:
            raise ValueError("conflicting layouts for one Dew type identity")

    def layout_section(self, functions):
        for fn in functions:
            for binding in all_bindings(fn.scope):
                if binding.layout:
                    layout = self.layouts.get(binding.layout)
                    if layout is None or binding.width != (8 if layout["kind"] in (5, 6) else 4):
                        raise ValueError("Dew local references an incompatible checked type")
        for layout in self.layouts.values():
            for form in layout["forms"]:
                for field in form["fields"]:
                    if field["type"]:
                        nested = self.layouts.get(field["type"])
                        if nested is None or (field["encoding"] == 0 and not field["indirect"] and
                                              nested["size"] != field["size"]):
                            raise ValueError("Dew aggregate references an incompatible member type")
        if not self.layouts:
            return None
        section = Section()
        section.data.extend(encode_types(self.layout_namespace, self.layouts))
        return section

    def function(self, linkage_names):
        if self.byte() != 2:
            raise ValueError("expected a Dew debug function record")
        first, end, file, line = self.words(4)
        name = self.string()
        if first not in linkage_names:
            raise ValueError(f"missing native function symbol for {name}")
        lines, bindings, unwind, anchors, changes = [], [], [], [], {}
        while self.offset < len(self.data) and self.data[self.offset] != 2:
            tag = self.byte()
            if tag == 3:
                pc, source, row, column, flags = self.words(5)
                if flags & ~7:
                    raise ValueError("unrecognized Dew debug line flags")
                lines.append(Line(pc, source, row, column, bool(flags & 1), bool(flags & 2), bool(flags & 4)))
            elif tag == 4:
                binding_name, type_name = self.string(), self.string()
                width, encoding, source, row, begin = self.words(5)
                if self.source_ranges:
                    visible, limit = self.words(2)
                    stop = end
                else:
                    stop, = self.words(1)
                bias, role = self.words(2)
                if role not in (0, 1):
                    raise ValueError("unrecognized Dew debug binding role")
                displacement = bias - (1 << 32) if bias & (1 << 31) else bias
                if self.source_ranges:
                    key, shape = self.words(2)
                    if (encoding == 256) != bool(shape):
                        raise ValueError("invalid Dew aggregate binding reference")
                    if shape:
                        type_name = f"DewHandle_{self.layout_namespace}_{shape}"
                    binding = Binding(binding_name, type_name, width, encoding, source, row,
                                      begin, stop, displacement, bool(role), layout=shape)
                    bindings.append((key, binding, visible, limit))
                else:
                    bindings.append(Binding(binding_name, type_name, width, encoding, source, row,
                                            begin, stop, displacement, bool(role)))
            elif tag == 5:
                rule = CfaRule(*self.words(4))
                if rule.pc != end or rule.operation != 0x0B:
                    unwind.append(rule)
            elif tag == 6 and self.source_ranges:
                pc, position = self.words(2)
                if not first <= pc <= end or anchors and pc < anchors[-1][0]:
                    raise ValueError("invalid native source anchor address")
                if anchors and pc == anchors[-1][0]:
                    anchors[-1] = pc, position
                else:
                    anchors.append((pc, position))
            elif tag == 7 and self.source_ranges:
                pc, key = self.words(2)
                history = changes.setdefault(key, [])
                if not first <= pc <= end or history and pc <= history[-1]:
                    raise ValueError("invalid native binding write address")
                history.append(pc)
            elif tag == 8 and self.source_ranges:
                self.layout()
            else:
                raise ValueError(f"unrecognized Dew debug record {tag}")
        if self.source_ranges:
            scope = source_scopes(first, end, bindings, anchors, changes)
        else:
            scope = binding_scopes(first, end, bindings)
        return Function(name, linkage_names[first], file, line, first, end, lines, scope, unwind)


def binding_scopes(first, end, bindings):
    # A declaration starts its own lexical interval after initialization.
    # Starting the range of a DW_AT_location alone can hide an outer name
    # while LLDB considers the inner binding active but unavailable.
    root = Scope(first, end, [binding for binding in bindings if binding.parameter])
    stack = [root]
    locals_ = sorted((binding for binding in bindings if not binding.parameter),
                     key=lambda binding: (binding.first, -binding.end))
    for local in locals_:
        while len(stack) > 1 and stack[-1].end <= local.first:
            stack.pop()
        parent = stack[-1]
        if (local.first, local.end) == (parent.first, parent.end):
            parent.bindings.append(local)
            continue
        if local.end > parent.end:
            raise ValueError(f"overlapping lifetimes for source binding {local.name}")
        scope = Scope(local.first, local.end, [local])
        parent.children.append(scope)
        stack.append(scope)
    return root


def binding_locations(binding, ranges, changes):
    locations = []
    for begin, end in ranges:
        begin = max(begin, binding.first)
        if begin >= end:
            continue
        writes = changes[bisect_right(changes, begin):bisect_left(changes, end)]
        locations.extend(zip((begin, *writes), (*writes, end), strict=True))
    return replace(binding, ranges=tuple(locations))


def source_scopes(first, end, declarations, anchors, changes):
    root = Scope(first, end)
    locals_ = []
    keys = set()
    for key, binding, visible, limit in declarations:
        if key in keys:
            raise ValueError("duplicate native binding identity")
        keys.add(key)
        if binding.first != 0xFFFFFFFF and not first <= binding.first <= end:
            raise ValueError(f"invalid initialization address for {binding.name}")
        if binding.parameter:
            root.bindings.append(binding_locations(binding, ((first, end),), changes.get(key, ())))
        elif visible < limit:
            locals_.append((key, binding, visible, limit))
    if changes.keys() - keys:
        raise ValueError("native binding write refers to an unknown declaration")
    if not locals_ or not anchors:
        return root

    # A machine interval has one lexical environment. Put declarations into
    # nested DWARF blocks so the debugger can distinguish shadowed names and
    # can omit declarations while their initializer is still executing.
    blocks = {(): (root, [])}
    stops = anchors[1:] + [(end, 0)]
    for (pc, position), (stop, _) in zip(anchors, stops, strict=True):
        if pc == stop:
            continue
        environment = ()
        for index, (_, _, visible, limit) in enumerate(locals_):
            if not visible <= position < limit:
                continue
            inner = environment + (index,)
            if inner not in blocks:
                child = Scope(pc, stop)
                blocks[environment][0].children.append(child)
                blocks[inner] = child, []
            child, intervals = blocks[inner]
            if child.end == pc and intervals:
                intervals[-1] = intervals[-1][0], stop
            else:
                intervals.append((pc, stop))
            child.end = stop
            environment = inner
    for environment, (child, intervals) in blocks.items():
        if environment:
            key, binding, _, _ = locals_[environment[-1]]
            child.ranges = tuple(intervals)
            child.bindings.append(binding_locations(binding, intervals, changes.get(key, ())))
    return root


def object_debug_model(elf, records):
    sources = records.sources()
    linkage = elf.linkage_names()
    functions = []
    while records.offset < len(records.data):
        functions.append(records.function(linkage))
    text_size = elf.sections[elf.by_name[".text"]][5]
    return sources, functions, text_size


def object_debug_sections(elf, records, *, address_base=False):
    sources, functions, text_size = object_debug_model(elf, records)
    if not functions and not text_size:
        return functions, {}
    sections = debug_sections(sources, functions, text_size, elf.machine, address_base=address_base)
    if layouts := records.layout_section(functions):
        sections[".debug_dew_types"] = layouts
    return functions, sections


def materialize_dwarf(data, *, wrap=()):
    elf = DebugElf(data)
    index = elf.by_name.get(".dew.debug")
    if index is None:
        raise ValueError("Dew ELF object has no native debug model")
    records = DebugRecords(elf.contents(index))
    if wrap:
        elf.wrap_functions(wrap)
    elf.sections[index][2] |= 0x80000000  # SHF_EXCLUDE, the link uses standard DWARF.
    if (records.flags & 3) == 0:
        if records.offset != len(records.data):
            raise ValueError("inspection-only Dew marker contains unexpected static debug records")
        return elf.extend({})
    _, sections = object_debug_sections(elf, records)
    return elf.extend(sections) if sections else data
