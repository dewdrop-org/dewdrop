"""Encode Dew's native source model as relocatable DWARF 5."""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field, replace
import hashlib
import heapq
import struct

from dew_debug_types import VECTOR_ELEMENTS, encode_types


ELF_HEADER = struct.Struct("<16sHHIQQQIHHHHHH")
SECTION_HEADER = struct.Struct("<IIQQQQIIQQ")
SYMBOL = struct.Struct("<IBBHQQ")
RELA = struct.Struct("<QQq")
DEBUG_INSPECT = 8
DEBUG_OPTIMIZED = 16
SOURCE_MAGIC = b"DEWSRC01"
MAX_METADATA_BYTES = 16 * 1024 * 1024
MAX_LAYOUTS = 4096
MAX_ELF_SECTIONS = 65536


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
    if flags & ~(3 | DEBUG_INSPECT | DEBUG_OPTIMIZED) or level == 3 or flags == 0 or (
            flags & DEBUG_OPTIMIZED and not level):
        raise ValueError("unrecognized Dew native debug profile")
    if data[:8] == b"DEWDBG01" and flags & (DEBUG_INSPECT | DEBUG_OPTIMIZED):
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
class LocationPiece:
    kind: int   # 0=empty, 1=constant, 2=register, 3=fbreg, 4=breg
    size: int
    value: int = 0
    offset: int = 0


@dataclass(frozen=True)
class LocationRange:
    first: int
    end: int
    pieces: tuple


@dataclass(frozen=True)
class InlineSite:
    parent: int
    first: int
    end: int
    call_file: int
    call_line: int
    callee_file: int
    callee_line: int
    callee_name: str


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
    constant: int | None = None
    locations: tuple | None = None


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
    inlines: tuple = ()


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
    (1, True, ((0x49, 0x13), (0x0B, 0x0B), (0x2107, 0x19))),
    (0x21, False, ((0x37, 0x0B),)),
    # DW_TAG_lexical_block with DW_AT_ranges for disjoint machine ranges.
    (0x0B, True, ((0x55, 0x17),)),
    # DW_TAG_typedef for named vectors and checked handles.
    (0x16, False, ((3, 8), (0x49, 0x13))),
    # DW_TAG_enumeration_type / DW_TAG_enumerator for the sole Unit value.
    (4, True, ((3, 8), (0x49, 0x13), (0x0B, 0x0B))),
    (0x28, False, ((3, 8), (0x1C, 0x0B))),
    # Abstract DW_TAG_subprogram for inlined callees (abbrev 14).
    (0x2E, False, ((3, 8), (0x3A, 0x0F), (0x3B, 0x0F), (0x20, 0x0B))),
    # DW_TAG_inlined_subroutine without and with nested children (abbrevs 15, 16).
    (0x1D, False, ((0x31, 0x13), (0x11, 1), (0x12, 6), (0x58, 0x0F), (0x59, 0x0F))),
    (0x1D, True, ((0x31, 0x13), (0x11, 1), (0x12, 6), (0x58, 0x0F), (0x59, 0x0F))),
    # Optimized-out DW_TAG_formal_parameter / DW_TAG_variable without DW_AT_location (abbrevs 17, 18).
    (5, False, ((3, 8), (0x3A, 0x0F), (0x3B, 0x0F), (0x49, 0x13))),
    (0x34, False, ((3, 8), (0x3A, 0x0F), (0x3B, 0x0F), (0x49, 0x13))),
)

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
        array = info.tell()
        info.put(8)
        info.word(types[element])
        info.put(width, 9, width // element[1], 0)
        types[key] = info.tell()
        info.put(11)
        info.string(name)
        info.word(array)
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


def encode_piece(piece, *, composite=False):
    if piece.kind == 0:
        return b""
    if piece.kind == 1:
        masked = piece.value & ((1 << (piece.size * 8)) - 1)
        if composite and piece.size <= 8:
            return b"\x10" + uleb(masked) + b"\x9f"  # DW_OP_constu + DW_OP_stack_value
        raw = masked.to_bytes(piece.size, "little")
        return b"\x9e" + uleb(piece.size) + raw  # DW_OP_implicit_value
    if piece.kind == 2:
        if piece.value < 32:
            return bytes((0x50 + piece.value,))  # DW_OP_reg0..31
        return b"\x90" + uleb(piece.value)  # DW_OP_regx
    if piece.kind == 3:
        return b"\x91" + sleb(piece.offset)  # DW_OP_fbreg
    if piece.kind == 4:
        op = bytes((0x70 + piece.value,)) if piece.value < 32 else b"\x92" + uleb(piece.value)
        return op + sleb(piece.offset)  # DW_OP_breg0..31 / DW_OP_bregx
    raise ValueError(f"unsupported Dew location piece kind {piece.kind}")


def encode_pieces(pieces):
    if len(pieces) == 1:
        return encode_piece(pieces[0])
    out = bytearray()
    for piece in pieces:
        out.extend(encode_piece(piece, composite=True))
        out.append(0x93)  # DW_OP_piece
        out.extend(uleb(piece.size))
    return bytes(out)


def write_binding(info, locations, types, binding):
    if binding.locations is not None:
        encoded = [(entry.first, entry.end, encode_pieces(entry.pieces)) for entry in binding.locations]
        encoded = [(begin, end, expr) for begin, end, expr in encoded if expr]
        if not encoded:
            info.put(17 if binding.parameter else 18)
            info.string(binding.name)
            info.uleb(binding.file)
            info.uleb(binding.line)
            info.word(types[type_key(binding)])
            return
        info.put(4 if binding.parameter else 5)
        info.string(binding.name)
        info.uleb(binding.file)
        info.uleb(binding.line)
        info.word(types[type_key(binding)])
        info.reference(".debug_loclists", locations.tell())
        for begin, end, expression in encoded:
            locations.put(7)  # DW_LLE_start_end
            locations.address(begin)
            locations.address(end)
            locations.uleb(len(expression))
            locations.data.extend(expression)
        locations.put(0)
        return
    intervals = binding.ranges if binding.ranges is not None else ((binding.first, binding.end),)
    if not intervals:
        info.put(17 if binding.parameter else 18)
        info.string(binding.name)
        info.uleb(binding.file)
        info.uleb(binding.line)
        info.word(types[type_key(binding)])
        return
    info.put(4 if binding.parameter else 5)
    info.string(binding.name)
    info.uleb(binding.file)
    info.uleb(binding.line)
    info.word(types[type_key(binding)])
    info.reference(".debug_loclists", locations.tell())
    if binding.constant is None:
        expression = bytes((0x91,)) + sleb(binding.displacement)  # DW_OP_fbreg
    else:
        width = binding.width
        value = (binding.constant & ((1 << (width * 8)) - 1)).to_bytes(width, "little")
        expression = b"\x9e" + uleb(width) + value  # DW_OP_implicit_value
    for begin, end in intervals:
        locations.put(7)  # DW_LLE_start_end
        locations.address(begin)
        locations.address(end)
        locations.uleb(len(expression))
        locations.data.extend(expression)
    locations.put(0)


def range_contained(intervals, first, end):
    return any(begin <= first and end <= stop for begin, stop in intervals)


def range_overlaps(intervals, first, end):
    return any(begin < end and first < stop for begin, stop in intervals)


def place_inlines(scope, inlines):
    by_scope = {}

    def attach(node, site_index):
        site = inlines[site_index]
        for child in node.children:
            if range_contained(scope_ranges(child), site.first, site.end):
                attach(child, site_index)
                return
        # Only emit if this inline does not overlap any sibling lexical block.
        if any(range_overlaps(scope_ranges(child), site.first, site.end) for child in node.children):
            return
        by_scope.setdefault(id(node), []).append(site_index)

    for index, site in enumerate(inlines):
        if site.parent == -1:
            attach(scope, index)
    return by_scope


def write_inline_tree(info, inlines, origins, index):
    site = inlines[index]
    children = [i for i, child in enumerate(inlines) if child.parent == index]
    info.put(16 if children else 15)
    info.word(origins[(site.callee_name, site.callee_file, site.callee_line)])
    info.address(site.first)
    info.word(site.end - site.first)
    info.uleb(site.call_file)
    info.uleb(site.call_line)
    if children:
        for child_index in children:
            write_inline_tree(info, inlines, origins, child_index)
        info.put(0)


def write_scope(info, locations, ranges, types, scope, subprogram=False, inlines=(), origins=None, inline_map=None):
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
        write_scope(info, locations, ranges, types, child, inlines=inlines, origins=origins, inline_map=inline_map)
    if inline_map:
        for site_index in inline_map.get(id(scope), ()):
            write_inline_tree(info, inlines, origins, site_index)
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

    origins = {}
    for fn in functions:
        for site in fn.inlines:
            key = (site.callee_name, site.callee_file, site.callee_line)
            if key not in origins:
                origins[key] = info.tell()
                info.put(14)
                info.string(site.callee_name)
                info.uleb(site.callee_file)
                info.uleb(site.callee_line)
                info.put(1)  # DW_INL_inlined

    locations = dwarf_list()
    ranges = dwarf_list()
    for fn in functions:
        inline_map = place_inlines(fn.scope, fn.inlines) if fn.inlines else {}
        has_children = bool(fn.scope.bindings or fn.scope.children or inline_map)
        info.put(3 if has_children else 7)
        info.string(fn.name)
        info.string(fn.linkage)
        info.uleb(fn.file)
        info.uleb(fn.line)
        info.address(fn.first)
        info.word(fn.end - fn.first)
        info.put(1, architecture.frame_base)
        if has_children:
            write_scope(info, locations, ranges, types, fn.scope, subprogram=True,
                        inlines=fn.inlines, origins=origins, inline_map=inline_map)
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
        locations = (tuple((entry.first, entry.end) for entry in binding.locations)
                     if binding.locations is not None
                     else (binding.ranges if binding.ranges is not None else ((binding.first, binding.end),)))
        if (not 0 <= binding.file < len(sources) or binding.line < 1 or
                not (is_vector or is_scalar or is_handle or is_unit) or binding.displacement > 0 or
                binding.displacement == 0 and binding.constant is None and binding.locations is None and bool(locations)):
            raise ValueError("invalid native debug binding")
        if binding.locations is not None:
            for entry in binding.locations:
                if not entry.pieces or sum(piece.size for piece in entry.pieces) != binding.width:
                    raise ValueError("invalid Dew optimized location pieces")
                for piece in entry.pieces:
                    if piece.kind not in (0, 1, 2, 3, 4) or piece.size <= 0:
                        raise ValueError("invalid Dew optimized location piece")
                    if piece.kind == 2 and piece.value < 0 or piece.kind == 4 and piece.value < 0:
                        raise ValueError("invalid Dew register location")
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
        for index, site in enumerate(fn.inlines):
            if (not fn.first <= site.first < site.end <= fn.end or
                    not 0 <= site.call_file < len(sources) or site.call_line < 1 or
                    not 0 <= site.callee_file < len(sources) or site.callee_line < 1 or
                    not site.callee_name):
                raise ValueError("invalid native inline site")
            if site.parent != -1:
                if not 0 <= site.parent < index:
                    raise ValueError("invalid native inline parent")
                parent_site = fn.inlines[site.parent]
                if not parent_site.first <= site.first < site.end <= parent_site.end:
                    raise ValueError("inline child range escapes parent inline site")


def debug_sources_section(sources):
    out = Section()
    out.data.extend(SOURCE_MAGIC)
    out.word(len(sources), 4)
    for source in sources:
        out.word(source.fingerprint & 0xFFFFFFFFFFFFFFFF, 8)
        raw = source.path.encode("utf-8")
        out.word(len(raw), 4)
        out.data.extend(raw)
    return out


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
        ".debug_dew_sources": debug_sources_section(sources),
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
        if len(data) < ELF_HEADER.size:
            raise ValueError("truncated ELF64 header")
        self.data = bytearray(data)
        self.header = list(ELF_HEADER.unpack_from(data))
        identity, kind, machine = self.header[:3]
        if identity[:7] != b"\x7fELF\x02\x01\x01" or kind != 1 or machine not in ARCHITECTURES:
            raise ValueError("Dew native DWARF requires a supported ELF64 relocatable input")
        self.machine = machine
        headers = self.header[6]
        entry_size, count, self.string_index = self.header[11:]
        if (entry_size != SECTION_HEADER.size or not 0 < self.string_index < count or
                count > MAX_ELF_SECTIONS or headers > len(data) or
                count * entry_size > len(data) - headers):
            raise ValueError("invalid ELF section table")
        self.sections = [
            list(SECTION_HEADER.unpack_from(data, headers + index * entry_size))
            for index in range(count)
        ]
        self.names = bytearray(self.contents(self.string_index))
        self.by_name = {}
        for index, header in enumerate(self.sections):
            first = header[0]
            if first >= len(self.names):
                raise ValueError("invalid ELF section name offset")
            end = self.names.find(0, first)
            if end < 0:
                raise ValueError("unterminated ELF section name")
            try:
                self.by_name[self.names[first:end].decode("utf-8")] = index
            except UnicodeDecodeError as error:
                raise ValueError("invalid UTF-8 in ELF section name") from error

    def contents(self, index):
        if not 0 <= index < len(self.sections):
            raise ValueError("invalid ELF section index")
        header = self.sections[index]
        start, size = header[4:6]
        if header[1] == 8:  # SHT_NOBITS
            return bytearray()
        if start > len(self.data) or size > len(self.data) - start:
            raise ValueError("ELF section exceeds object bounds")
        return self.data[start:start + size]

    def linkage_names(self):
        if ".symtab" not in self.by_name or ".text" not in self.by_name:
            raise ValueError("ELF object is missing .symtab or .text")
        symtab = self.by_name[".symtab"]
        symtab_bytes = self.contents(symtab)
        if len(symtab_bytes) % SYMBOL.size:
            raise ValueError("invalid ELF symbol table extent")
        string_table = self.contents(self.sections[symtab][6])
        text = self.by_name[".text"]
        result = {}
        for name, info, _, section, value, size in SYMBOL.iter_unpack(symtab_bytes):
            if name and info & 15 == 2 and section == text and size:
                if name >= len(string_table):
                    raise ValueError("invalid ELF symbol name offset")
                end = string_table.find(0, name)
                if end < 0:
                    raise ValueError("unterminated ELF symbol name")
                result[value] = string_table[name:end].decode("utf-8")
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
    def __init__(self, data, *, layout_stream=False):
        if len(data) > MAX_METADATA_BYTES:
            raise ValueError("Dew native debug metadata exceeds its size limit")
        self.data = data
        self.offset = 0
        self.layouts = {}
        if layout_stream:
            self.layout_namespace = hashlib.sha256(data).hexdigest()[:16]
            return
        self.flags = native_debug_flags(data)
        magic = self.take(8)
        self.source_ranges = magic == b"DEWDBG02"
        self.layout_namespace = hashlib.sha256(data).hexdigest()[:16] if self.source_ranges else ""
        self.byte()

    def take(self, count):
        if count < 0 or count > len(self.data) - self.offset:
            raise ValueError("truncated Dew native debug model")
        end = self.offset + count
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
        if key not in self.layouts and len(self.layouts) >= MAX_LAYOUTS:
            raise ValueError("Dew type table exceeds its limit")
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
        constants, location_lists, inlines = {}, {}, []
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
            elif tag == 9 and self.flags & DEBUG_OPTIMIZED:
                key, low, high = self.words(3)
                if key in constants:
                    raise ValueError("duplicate Dew optimized constant location")
                constants[key] = low | (high << 32)
            elif tag == 10 and self.flags & DEBUG_OPTIMIZED:
                key, loc_begin, loc_end = self.words(3)
                piece_count = self.byte()
                if not 1 <= piece_count <= 4:
                    raise ValueError("invalid Dew optimized piece count")
                pieces = []
                for _ in range(piece_count):
                    pkind = self.byte()
                    psize = self.byte()
                    lo, hi = self.words(2)
                    if pkind == 1:
                        pieces.append(LocationPiece(1, psize, value=lo | (hi << 32)))
                    elif pkind == 2:
                        pieces.append(LocationPiece(2, psize, value=lo))
                    elif pkind == 3:
                        disp = lo - (1 << 32) if lo & (1 << 31) else lo
                        pieces.append(LocationPiece(3, psize, offset=disp))
                    elif pkind == 4:
                        disp = hi - (1 << 32) if hi & (1 << 31) else hi
                        pieces.append(LocationPiece(4, psize, value=lo, offset=disp))
                    elif pkind == 0:
                        pieces.append(LocationPiece(0, psize))
                    else:
                        raise ValueError(f"unrecognized Dew location piece kind {pkind}")
                if first <= loc_begin < loc_end <= end:
                    location_lists.setdefault(key, []).append(LocationRange(loc_begin, loc_end, tuple(pieces)))
            elif tag == 11 and self.flags & DEBUG_OPTIMIZED:
                parent_raw, inl_begin, inl_end, call_file, call_line, callee_file, callee_line = self.words(7)
                callee_name = self.string()
                parent = -1 if parent_raw == 0xFFFFFFFF else parent_raw
                if first <= inl_begin < inl_end <= end:
                    inlines.append(InlineSite(parent, inl_begin, inl_end, call_file, call_line,
                                              callee_file, callee_line, callee_name))
            else:
                raise ValueError(f"unrecognized Dew debug record {tag}")
        if self.source_ranges:
            known_keys = {key for key, _, _, _ in bindings}
            if (constants.keys() | location_lists.keys()) - known_keys:
                raise ValueError("optimized location refers to an unknown Dew binding")
            bindings = [(key, replace(binding, constant=constants.get(key),
                                      locations=tuple(location_lists[key]) if key in location_lists else None),
                         begin, end)
                        for key, binding, begin, end in bindings]
            scope = source_scopes(first, end, bindings, anchors, changes)
        else:
            scope = binding_scopes(first, end, bindings)
        if self.flags & DEBUG_OPTIMIZED:
            # Several erased statements may have the same address. Keep the
            # last statement at that address, with declaration/epilogue rows
            # supplying a location only when there is no source statement.
            unique = {}
            for line_row in lines:
                if line_row.pc < end and (line_row.statement or line_row.pc not in unique):
                    unique[line_row.pc] = line_row
            lines = list(unique.values())
        return Function(name, linkage_names[first], file, line, first, end, lines, scope, unwind, tuple(inlines))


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
    if binding.locations is not None:
        clipped = []
        sorted_ranges = sorted(ranges)
        n_ranges = len(sorted_ranges)
        ri = 0
        for entry in sorted(binding.locations, key=lambda item: (item.first, item.end)):
            while ri < n_ranges and sorted_ranges[ri][1] <= entry.first:
                ri += 1
            j = ri
            while j < n_ranges and sorted_ranges[j][0] < entry.end:
                begin, end = sorted_ranges[j]
                lo = max(begin, entry.first)
                hi = min(end, entry.end)
                if lo < hi:
                    if clipped and lo < clipped[-1].end:
                        lo = clipped[-1].end
                    if lo < hi:
                        clipped.append(LocationRange(lo, hi, entry.pieces))
                j += 1
        return replace(binding, locations=tuple(clipped), ranges=None)
    locations = []
    if binding.constant is None and binding.displacement == 0:
        return replace(binding, ranges=())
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

    # Precompute active local indices for each anchor via an O((A + L) log(A + L) + active)
    # sweep-line over source position while preserving exact declaration order per anchor.
    stops = anchors[1:] + [(end, 0)]
    active_by_anchor = [() for _ in range(len(anchors))]
    local_events = sorted(((visible, limit, idx) for idx, (_, _, visible, limit) in enumerate(locals_)),
                          key=lambda item: item[0])
    anchor_order = sorted((i for i, ((pc, _), (stop, _)) in enumerate(zip(anchors, stops, strict=True)) if pc != stop),
                          key=lambda i: anchors[i][1])
    active_heap = []  # (limit, local_index)
    active_set = set()
    ev_i = 0
    n_events = len(local_events)
    for ai in anchor_order:
        position = anchors[ai][1]
        while ev_i < n_events and local_events[ev_i][0] <= position:
            _, lim, idx = local_events[ev_i]
            if position < lim:
                heapq.heappush(active_heap, (lim, idx))
                active_set.add(idx)
            ev_i += 1
        while active_heap and active_heap[0][0] <= position:
            _, expired = heapq.heappop(active_heap)
            active_set.discard(expired)
        if active_set:
            active_by_anchor[ai] = tuple(sorted(active_set))

    # A machine interval has one lexical environment. Put declarations into
    # nested DWARF blocks so the debugger can distinguish shadowed names and
    # can omit declarations while their initializer is still executing.
    blocks = {(): (root, [])}
    for ai, ((pc, _), (stop, _)) in enumerate(zip(anchors, stops, strict=True)):
        if pc == stop:
            continue
        environment = ()
        for index in active_by_anchor[ai]:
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
