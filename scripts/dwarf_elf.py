"""Encode Dew's Linux x86-64 source model as relocatable DWARF 5."""

from dataclasses import dataclass, field
import struct


ELF_HEADER = struct.Struct("<16sHHIQQQIHHHHHH")
SECTION_HEADER = struct.Struct("<IIQQQQIIQQ")
SYMBOL = struct.Struct("<IBBHQQ")
RELA = struct.Struct("<QQq")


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


@dataclass
class Scope:
    first: int
    end: int
    bindings: list = field(default_factory=list)
    children: list = field(default_factory=list)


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
)


def abbreviations():
    out = Section()
    for code, (tag, children, attributes) in enumerate(ABBREVIATIONS, start=1):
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
            if row.line != line:
                out.put(3)
                out.sleb(row.line - line)
                line = row.line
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
    locations.put(7)  # DW_LLE_start_end
    locations.address(binding.first)
    locations.address(binding.end)
    locations.uleb(len(expression))
    locations.data.extend(expression)
    locations.put(0)


def write_scope(info, locations, types, scope, subprogram=False):
    if not subprogram:
        info.put(6)
        info.address(scope.first)
        info.word(scope.end - scope.first)
    for binding in scope.bindings:
        write_binding(info, locations, types, binding)
    for child in scope.children:
        write_scope(info, locations, types, child)
    info.put(0)


def debug_info(sources, functions):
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

    types = {}
    for fn in functions:
        for binding in all_bindings(fn.scope):
            key = type_key(binding)
            if key not in types:
                types[key] = info.tell()
                info.put(2)
                info.string(binding.type_name)
                info.put(binding.encoding, binding.width)

    locations = Section()
    locations.word(0)
    locations.word(5, 2)
    locations.put(8, 0)
    locations.word(0)  # No offset table. DIEs use DW_FORM_sec_offset.
    for fn in functions:
        has_bindings = bool(fn.scope.bindings or fn.scope.children)
        info.put(3 if has_bindings else 7)
        info.string(fn.name)
        info.string(fn.linkage)
        info.uleb(fn.file)
        info.uleb(fn.line)
        info.address(fn.first)
        info.word(fn.end - fn.first)
        info.put(1, 0x56)  # DW_OP_reg6, x86-64 RBP
        if has_bindings:
            write_scope(info, locations, types, fn.scope, subprogram=True)
    info.put(0)
    info.finish_length(0)
    locations.finish_length(0)
    return info, locations


def debug_frames(functions):
    out = Section()
    out.word(0)
    out.word(0xFFFFFFFF)
    out.put(4, 0, 8, 0, 1, 0x78, 16)
    # DW_CFA_def_cfa RSP+8, DW_CFA_offset RIP -8.
    out.put(0x0C, 7, 8, 0x90, 1)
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
                if rule.reg >= 64 or rule.value < 0 or rule.value % 8:
                    raise ValueError("invalid x86-64 saved register rule")
                out.put(rule.operation | rule.reg)
                out.uleb(rule.value // 8)
            elif rule.operation == 0xC0:  # restore
                if rule.reg >= 64:
                    raise ValueError("invalid x86-64 restored register")
                out.put(rule.operation | rule.reg)
            elif rule.operation in (0x0A, 0x0B):  # remember_state, restore_state
                out.put(rule.operation)
            else:
                raise ValueError("unsupported DWARF frame operation")
        while out.tell() % 8:
            out.put(0)
        out.finish_length(frame)
    return out


def validate_scope(scope, sources, parent, depth=0):
    if depth > 128 or not parent.first <= scope.first < scope.end <= parent.end:
        raise ValueError("invalid native debug scope")
    for binding in scope.bindings:
        if (not scope.first <= binding.first < binding.end <= scope.end or
                not 0 <= binding.file < len(sources) or binding.line < 1 or
                binding.width not in (1, 2, 4, 8) or binding.displacement >= 0):
            raise ValueError("invalid native debug binding")
    previous = scope.first
    for child in scope.children:
        if child.first < previous:
            raise ValueError("overlapping native debug scopes")
        validate_scope(child, sources, scope, depth + 1)
        previous = child.end


def debug_sections(sources, functions, text_size):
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
        validate_scope(fn.scope, sources, fn)
    info, locations = debug_info(sources, functions)
    return {
        ".debug_abbrev": abbreviations(),
        ".debug_info": info,
        ".debug_line": line_table(sources, functions),
        ".debug_loclists": locations,
        ".debug_frame": debug_frames(functions),
    }


class DebugElf:
    """Extend a Dew ELF relocatable without rewriting its allocated sections."""

    def __init__(self, data):
        self.data = bytearray(data)
        self.header = list(ELF_HEADER.unpack_from(data))
        identity, kind, machine = self.header[:3]
        if identity[:7] != b"\x7fELF\x02\x01\x01" or kind != 1 or machine != 62:
            raise ValueError("Dew native DWARF requires x86-64 ELF relocatable input")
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
                    kind = 1 if fixup.width == 8 else 10  # R_X86_64_64 or R_X86_64_32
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
    return elf.extend(debug_sections(sources, functions, text_size))


class DebugRecords:
    def __init__(self, data):
        self.data = data
        self.offset = 0
        if self.take(8) != b"DEWDBG01":
            raise ValueError("unrecognized Dew native debug model")
        level = self.byte()
        if level not in (1, 2):
            raise ValueError("unrecognized Dew native debug level")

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

    def function(self, linkage_names):
        if self.byte() != 2:
            raise ValueError("expected a Dew debug function record")
        first, end, file, line = self.words(4)
        name = self.string()
        if first not in linkage_names:
            raise ValueError(f"missing native function symbol for {name}")
        lines, bindings, unwind = [], [], []
        while self.offset < len(self.data) and self.data[self.offset] != 2:
            tag = self.byte()
            if tag == 3:
                pc, source, row, column, flags = self.words(5)
                if flags & ~7:
                    raise ValueError("unrecognized Dew debug line flags")
                lines.append(Line(pc, source, row, column, bool(flags & 1), bool(flags & 2), bool(flags & 4)))
            elif tag == 4:
                binding_name, type_name = self.string(), self.string()
                width, encoding, source, row, begin, stop, bias, role = self.words(8)
                if role not in (0, 1):
                    raise ValueError("unrecognized Dew debug binding role")
                displacement = bias - (1 << 32) if bias & (1 << 31) else bias
                bindings.append(Binding(binding_name, type_name, width, encoding, source, row,
                                        begin, stop, displacement, bool(role)))
            elif tag == 5:
                rule = CfaRule(*self.words(4))
                if rule.pc != end or rule.operation != 0x0B:
                    unwind.append(rule)
            else:
                raise ValueError(f"unrecognized Dew debug record {tag}")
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


def materialize_dwarf(data):
    elf = DebugElf(data)
    index = elf.by_name.get(".dew.debug")
    if index is None:
        raise ValueError("Dew ELF object has no native debug model")
    records = DebugRecords(elf.contents(index))
    sources = records.sources()
    linkage = elf.linkage_names()
    functions = []
    while records.offset < len(records.data):
        functions.append(records.function(linkage))
    text_size = elf.sections[elf.by_name[".text"]][5]
    if not functions and not text_size:
        return data
    elf.sections[index][2] |= 0x80000000  # SHF_EXCLUDE, the link uses standard DWARF.
    return elf.extend(debug_sections(sources, functions, text_size))
