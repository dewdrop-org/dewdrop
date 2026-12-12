"""Encode Dew source coordinates and shadow locations in COFF CodeView."""

from collections import defaultdict
import struct

from dew_debug_types import VECTOR_ELEMENTS
from dwarf_elf import Line, scope_ranges


S_END = 0x0006
S_BLOCK32 = 0x1103
S_CONSTANT = 0x1107
S_GPROC32_ID = 0x1147
S_LPROC32_ID = 0x1146
S_PROC_ID_END = 0x114F
S_COMPILE3 = 0x113C
S_LOCAL = 0x113E
S_DEFRANGE_REGISTER = 0x1141
S_DEFRANGE_REGISTER_REL = 0x1145
DEBUG_S_SYMBOLS = 0xF1
DEBUG_S_LINES = 0xF2
COLUMN_MAGIC = b"DEWCOL01"
COLUMN_SECTION = ".dewcol"
LF_ENUMERATE = 0x1502
LF_ARRAY = 0x1503
LF_STRUCTURE = 0x1505
LF_ENUM = 0x1507
LF_FIELDLIST = 0x1203
LF_MEMBER = 0x150D
LF_ARGLIST = 0x1201
LF_PROCEDURE = 0x1008
LF_FUNC_ID = 0x1601
U32 = 0x75
SCALARS = {
    (2, 1): 0x30,
    (4, 2): 0x46, (4, 4): 0x40, (4, 8): 0x41,
    (5, 1): 0x68, (5, 2): 0x72, (5, 4): 0x74, (5, 8): 0x76,
    (7, 1): 0x69, (7, 2): 0x73, (7, 4): U32, (7, 8): 0x77,
}
# Machine type, CodeView frame register, and CFA-to-frame-register bias.
MACHINES = {62: (0xD0, 334, 0), 183: (0xF6, 79, 16)}

# DWARF register -> CodeView register IDs for x86-64 GP registers (RAX, RDX, RCX, RBX, RSI, RDI, RBP, RSP, R8..R15).
X64_GP_REGS = {
    1: (1, 3, 2, 4, 326, 327, 325, 324, 344, 345, 346, 347, 348, 349, 350, 351),
    2: (9, 11, 10, 12, 15, 16, 14, 13, 352, 353, 354, 355, 356, 357, 358, 359),
    4: (17, 19, 18, 20, 23, 24, 22, 21, 360, 361, 362, 363, 364, 365, 366, 367),
    8: (328, 331, 330, 329, 333, 332, 334, 335, 336, 337, 338, 339, 340, 341, 342, 343),
}


def cv_register(machine, dwarf_reg, size):
    if machine == 62:
        if 0 <= dwarf_reg < 16:
            table = X64_GP_REGS.get(size, X64_GP_REGS[8])
            return table[dwarf_reg]
        if 17 <= dwarf_reg <= 24:
            return 154 + (dwarf_reg - 17)  # CV_AMD64_XMM0..XMM7
        if 25 <= dwarf_reg <= 32:
            return 252 + (dwarf_reg - 25)  # CV_AMD64_XMM8..XMM15
        return None
    if machine == 183:
        if 0 <= dwarf_reg <= 31:
            if size <= 4 and dwarf_reg <= 30:
                return 18 + dwarf_reg  # CV_ARM64_W0..W30
            return 50 + dwarf_reg      # CV_ARM64_X0..X28, FP(79), LR(80), SP(81)
        if 64 <= dwarf_reg <= 95:
            idx = dwarf_reg - 64
            if size == 2:
                return 124 + idx  # CV_ARM64_H0..H31
            if size == 4:
                return 156 + idx  # CV_ARM64_S0..S31
            if size == 8:
                return 188 + idx  # CV_ARM64_D0..D31
            return 220 + idx      # CV_ARM64_Q0..Q31
        return None
    return None


def cv_numeric(value, encoding, width):
    if encoding not in (2, 5, 7) or width not in (1, 2, 4, 8):
        return None
    bits = width * 8
    raw = value & ((1 << bits) - 1)
    if encoding == 5 and raw >= (1 << (bits - 1)):
        signed = raw - (1 << bits)
        if -128 <= signed <= 127:
            return struct.pack("<Hb", 0x8000, signed)
        if -32768 <= signed <= 32767:
            return struct.pack("<Hh", 0x8001, signed)
        if -(1 << 31) <= signed < (1 << 31):
            return struct.pack("<Hi", 0x8003, signed)
        return struct.pack("<Hq", 0x8009, signed)
    if raw < 0x8000:
        return struct.pack("<H", raw)
    if raw <= 0xFFFF:
        return struct.pack("<HH", 0x8002, raw)
    if raw <= 0xFFFFFFFF:
        return struct.pack("<HI", 0x8004, raw)
    return struct.pack("<HQ", 0x800A, raw)


def record_padding(size):
    count = -size % 4
    return bytes(range(0xF0 + count, 0xF0, -1))


class Types:
    def __init__(self):
        self.records = {}

    def add(self, kind, fields):
        data = struct.pack("<H", kind) + fields
        data += record_padding(len(data) + 2)
        if data not in self.records:
            self.records[data] = 0x1000 + len(self.records)
        return self.records[data]

    def binding(self, binding):
        if scalar := SCALARS.get((binding.encoding, binding.width)):
            return scalar
        name = binding.type_name.encode("utf-8") + b"\0"
        if binding.encoding == 0:
            _, width, encoding = VECTOR_ELEMENTS[binding.type_name]
            lanes = self.add(LF_ARRAY, struct.pack("<IIH", SCALARS[encoding, width], U32, 16) + b"\0")
            # Native PDB readers discard the name on an LF_ARRAY.
            return self.structure(name, 16, lanes, b"lanes\0")
        if binding.encoding == 128:
            unit = struct.pack("<HHH", LF_ENUMERATE, 3, 0) + b"()\0"
            fields = self.add(LF_FIELDLIST, unit + record_padding(len(unit)))
            return self.add(LF_ENUM, struct.pack("<HHII", 1, 0, SCALARS[7, 1], fields) + name)
        if binding.encoding == 256:
            # A checked value is an opaque handle. Its payload is decoded by
            # Dew's reader against the separate runtime and layout descriptor.
            return self.structure(name, binding.width, SCALARS[7, binding.width], b"handle\0")
        raise ValueError("unsupported Dew CodeView binding type")

    def structure(self, name, width, field_type, field_name):
        field = struct.pack("<HHIH", LF_MEMBER, 3, field_type, 0) + field_name
        fields = self.add(LF_FIELDLIST, field + record_padding(len(field)))
        return self.add(LF_STRUCTURE, struct.pack("<HHIIIH", 1, 0, fields, 0, 0, width) + name)

    def assembly(self, assembly_bytes):
        if self.records:
            yield '.section .debug$T,"dr"'
            yield ".long 4"
            for record in self.records:
                yield from assembly_bytes(struct.pack("<H", len(record)) + record)

    def function(self, fn):
        arguments = [self.binding(entry) for entry in fn.scope.bindings if entry.parameter]
        argument_list = self.add(LF_ARGLIST, struct.pack("<I", len(arguments)) +
                                 b"".join(struct.pack("<I", item) for item in arguments))
        prototype = self.add(LF_PROCEDURE, struct.pack("<IBBHI", 3, 0, 0, len(arguments), argument_list))
        return self.add(LF_FUNC_ID, struct.pack("<II", 0, prototype) + fn.name.encode("utf-8") + b"\0")


class CodeView:
    def __init__(self, sources, functions, machine, assembly_bytes):
        self.sources = sources
        self.functions = functions
        self.machine = machine
        self.cpu, self.frame_register, self.frame_bias = MACHINES[machine]
        self.assembly_bytes = assembly_bytes
        self.types = Types()
        self.points = defaultdict(list)
        self.record_index = 0

    def point(self, address):
        label = f".Ldew_pc_{address}"
        if label + ":" not in self.points[address]:
            self.points[address].append(label + ":")
        return label

    def string(self, value):
        return self.assembly_bytes(value.encode("utf-8") + b"\0")

    def record(self, kind, fields=()):
        self.record_index += 1
        label = f".Ldew_cv_{self.record_index}"
        yield f".short {label}_end-{label}"
        yield f"{label}:"
        yield f".short {kind}"
        yield from fields
        yield ".p2align 2, 0"
        yield f"{label}_end:"

    def subsection(self, label, kind, records):
        yield f".long {kind}, {label}_end-{label}"
        yield f"{label}:"
        yield from records
        yield f"{label}_end:"

    def address(self, pc):
        target = self.point(pc)
        yield f".secrel32 {target}"
        yield f".secidx {target}"

    def variable(self, binding, first, end):
        if binding.constant is not None:
            if not binding.parameter:
                leaf = cv_numeric(binding.constant, binding.encoding, binding.width)
                if leaf is not None:
                    yield from self.record(S_CONSTANT, (
                        f".long {self.types.binding(binding)}",
                        *self.assembly_bytes(leaf),
                        *self.string(binding.name),
                    ))
                    return
            flags = int(binding.parameter) | 0x100
            yield from self.record(S_LOCAL, (
                f".long {self.types.binding(binding)}", f".short {flags}", *self.string(binding.name),
            ))
            return

        if binding.locations is not None:
            clipped = []
            for entry in binding.locations:
                lo, hi = max(first, entry.first), min(end, entry.end)
                if lo < hi:
                    clipped.append((lo, hi, entry.pieces))
            if (not binding.parameter and clipped and
                    all(len(pieces) == 1 and pieces[0].kind == 1 for _, _, pieces in clipped)):
                values = {pieces[0].value for _, _, pieces in clipped}
                if len(values) == 1:
                    leaf = cv_numeric(next(iter(values)), binding.encoding, binding.width)
                    if leaf is not None:
                        yield from self.record(S_CONSTANT, (
                            f".long {self.types.binding(binding)}",
                            *self.assembly_bytes(leaf),
                            *self.string(binding.name),
                        ))
                        return
            defranges = []
            for begin, stop, pieces in clipped:
                if len(pieces) != 1:
                    continue
                piece = pieces[0]
                if piece.kind == 2:
                    reg = cv_register(self.machine, piece.value, piece.size or binding.width)
                    if reg is None:
                        continue
                    for start in range(begin, stop, 0xFFFC):
                        defranges.append((S_DEFRANGE_REGISTER, (
                            f".short {reg}, 0",
                            *self.address(start), f".short {min(0xFFFC, stop - start)}",
                        )))
                elif piece.kind == 3:
                    for start in range(begin, stop, 0xFFFC):
                        defranges.append((S_DEFRANGE_REGISTER_REL, (
                            f".short {self.frame_register}, 0",
                            f".long {piece.offset + self.frame_bias}",
                            *self.address(start), f".short {min(0xFFFC, stop - start)}",
                        )))
                elif piece.kind == 4:
                    reg = cv_register(self.machine, piece.value, 8)
                    if reg is None:
                        continue
                    for start in range(begin, stop, 0xFFFC):
                        defranges.append((S_DEFRANGE_REGISTER_REL, (
                            f".short {reg}, 0",
                            f".long {piece.offset}",
                            *self.address(start), f".short {min(0xFFFC, stop - start)}",
                        )))
            flags = int(binding.parameter) | (0 if defranges else 0x100)
            yield from self.record(S_LOCAL, (
                f".long {self.types.binding(binding)}", f".short {flags}", *self.string(binding.name),
            ))
            for kind, fields in defranges:
                yield from self.record(kind, fields)
            return

        ranges = binding.ranges if binding.ranges is not None else ((binding.first, binding.end),)
        ranges = [(max(first, a), min(end, b)) for a, b in ranges if a < end and b > first]
        flags = int(binding.parameter) | (0 if ranges else 0x100)
        yield from self.record(S_LOCAL, (
            f".long {self.types.binding(binding)}", f".short {flags}", *self.string(binding.name),
        ))
        for begin, stop in ranges:
            # CodeView stores the range size in sixteen bits.
            for start in range(begin, stop, 0xFFFC):
                yield from self.record(S_DEFRANGE_REGISTER_REL, (
                    f".short {self.frame_register}, 0",
                    f".long {binding.displacement + self.frame_bias}",
                    *self.address(start), f".short {min(0xFFFC, stop - start)}",
                ))

    def scope(self, scope, first, end):
        for binding in scope.bindings:
            yield from self.variable(binding, first, end)
        for child in scope.children:
            for start, stop in scope_ranges(child):
                if start >= end or stop <= first:
                    continue
                start, stop = max(start, first), min(stop, end)
                yield from self.record(S_BLOCK32, (
                    f".long 0, 0, {stop - start}", *self.address(start), ".byte 0",
                ))
                yield from self.scope(child, start, stop)
                yield from self.record(S_END)

    def function(self, fn, public):
        first_statement = next((line.pc for line in fn.lines if line.statement), fn.first)
        epilogue = next((line.pc for line in reversed(fn.lines) if line.epilogue_begin), fn.end)
        signature = self.types.function(fn)
        yield from self.record(S_GPROC32_ID if public else S_LPROC32_ID, (
            f".long 0, 0, 0, {fn.end - fn.first}, {first_statement - fn.first}, {epilogue - fn.first}, {signature}",
            *self.address(fn.first), ".byte 0", *self.string(fn.name),
        ))
        yield from self.scope(fn.scope, fn.first, fn.end)
        yield from self.record(S_PROC_ID_END)

    def lines(self, fn):
        rows = defaultdict(list)
        for row in fn.lines:
            if row.statement:
                rows[row.file + 1].append(row)
        if not rows:
            return
        if not any(lines[0].pc == fn.first for lines in rows.values()):
            # LLDB needs a source row at the callee entry to step through its prologue.
            rows[fn.file + 1].insert(0, Line(fn.first, fn.file, fn.line, 0, statement=False))
        length = 12 + sum(12 + 12 * len(lines) for lines in rows.values())
        yield f".long {DEBUG_S_LINES}, {length}"
        yield from self.address(fn.first)
        yield ".short 1"  # Columns are present.
        yield f".long {fn.end - fn.first}"
        for file, lines in rows.items():
            yield f".cv_filechecksumoffset {file}"
            yield f".long {len(lines)}, {12 + 12 * len(lines)}"
            for line in lines:
                if line.line >= (1 << 24) or line.column >= (1 << 16):
                    raise ValueError("Dew source position exceeds CodeView limits")
                flags = line.line | (int(line.statement) << 31)
                yield f".long {line.pc - fn.first}, {flags}"
            for line in lines:
                yield f".short {line.column}, 0"

    def assembly(self, public):
        yield '.section .debug$S,"dr"'
        yield ".long 4"
        for index, source in enumerate(self.sources, 1):
            if any(ord(char) < 32 for char in source.path):
                raise ValueError("invalid CodeView source path")
            path = source.path.replace("\\", "\\\\").replace('"', '\\"')
            yield f'.cv_file {index} "{path}"'
        yield from self.subsection(".Ldew_cv_compiler", DEBUG_S_SYMBOLS, self.record(S_COMPILE3, (
            ".long 0", f".short {self.cpu}", ".short 1, 0, 0, 0, 1, 0, 0, 0", *self.string("Dewdrop"),
        )))
        for index, fn in enumerate(self.functions):
            yield from self.subsection(f".Ldew_cv_function_{index}", DEBUG_S_SYMBOLS,
                                       self.function(fn, fn.linkage in public))
            yield from self.lines(fn)
        yield ".cv_filechecksums"
        yield ".cv_stringtable"
        yield from self.types.assembly(self.assembly_bytes)
        # LLDB's NativePDB line reader omits CodeView columns.
        columns = [(line.pc, line.column) for fn in self.functions for line in fn.lines
                   if line.statement and line.column]
        if columns:
            yield f'.section {COLUMN_SECTION},"dr"'
            yield ".p2align 2"
            yield from self.assembly_bytes(COLUMN_MAGIC)
            yield f".long {len(columns)}"
            for address, column in columns:
                yield f".rva {self.point(address)}"
                yield f".long {column}"
