"""Extract native proof fixture text and symbols from a checked ELF64 object."""

import re
import struct
from typing import NamedTuple


ELF_HEADER = struct.Struct("<16sHHIQQQIHHHHHH")
SECTION_HEADER = struct.Struct("<IIQQQQIIQQ")
SYMBOL_ENTRY = struct.Struct("<IBBHQQ")
EM_X86_64 = 62
EM_AARCH64 = 183
EM_RISCV = 243
EF_RISCV_FLOAT_ABI_DOUBLE = 4


class Section(NamedTuple):
    name_index: int
    kind: int
    flags: int
    address: int
    offset: int
    size: int
    link: int
    info: int
    alignment: int
    entry_size: int


class Symbol(NamedTuple):
    name: str
    offset: int
    size: int


def lean_bytes(data: bytes) -> str:
    rows = [", ".join(f"0x{byte:02x}" for byte in data[i : i + 16]) for i in range(0, len(data), 16)]
    return "[" + ",\n  ".join(rows) + "]"


def checked_slice(data: bytes, offset: int, extent: int) -> bytes:
    if offset + extent > len(data):
        raise ValueError("ELF data extends past the end of the object")
    return data[offset : offset + extent]


def string_at(table: bytes, index: int) -> str:
    end = table.find(b"\0", index)
    if end < 0:
        raise ValueError("missing ELF string terminator")
    return table[index:end].decode("ascii")


def extract_object(data: bytes, expected_machine: int) -> tuple[bytes, list[Symbol]]:
    expected_flags = EF_RISCV_FLOAT_ABI_DOUBLE if expected_machine == EM_RISCV else 0
    header = ELF_HEADER.unpack(checked_slice(data, 0, ELF_HEADER.size))
    (
        ident, object_type, machine, version, entry, program_headers, section_headers,
        flags, header_size, _, program_count, section_entry_size, section_count, names_index,
    ) = header
    if (
        ident[:7] != b"\x7fELF\x02\x01\x01"
        or (object_type, machine, version) != (1, expected_machine, 1)
        or (entry, program_headers, program_count, flags) != (0, 0, 0, expected_flags)
        or header_size != ELF_HEADER.size
        or section_entry_size != SECTION_HEADER.size
        or not 0 < names_index < section_count
    ):
        raise ValueError("expected a little-endian ELF64 relocatable object for the requested target")

    raw_sections = checked_slice(data, section_headers, section_count * section_entry_size)
    sections = [Section(*fields) for fields in SECTION_HEADER.iter_unpack(raw_sections)]

    def section_bytes(section: Section) -> bytes:
        return checked_slice(data, section.offset, section.size)

    names_section = sections[names_index]
    if names_section.kind != 3:
        raise ValueError("invalid ELF section names table")
    names = section_bytes(names_section)
    section_names = [string_at(names, section.name_index) for section in sections]
    if (
        section_names.count(".text") != 1
        or section_names.count(".symtab") != 1
        or sum(bool(section.flags & 4) for section in sections) != 1
        or any(section.kind in (4, 9, 19) and section.size for section in sections)
    ):
        raise ValueError("expected one executable .text, one symbol table, and no relocation records")

    text_index = section_names.index(".text")
    text = sections[text_index]
    if text.kind != 1 or text.flags != 6 or text.address != 0:
        raise ValueError("expected an executable, allocated .text section at section-relative zero")

    symbols = sections[section_names.index(".symtab")]
    first_global = 2 if expected_machine == EM_AARCH64 else 1
    if (
        symbols.kind != 2
        or symbols.info != first_global
        or not 0 < symbols.link < section_count
        or sections[symbols.link].kind != 3
        or symbols.entry_size != SYMBOL_ENTRY.size
        or symbols.size < first_global * SYMBOL_ENTRY.size
        or symbols.size % symbols.entry_size
    ):
        raise ValueError("invalid ELF fixture symbol table")
    symbol_names = section_bytes(sections[symbols.link])
    raw_symbols = iter(SYMBOL_ENTRY.iter_unpack(section_bytes(symbols)))
    if next(raw_symbols) != (0, 0, 0, 0, 0, 0):
        raise ValueError("symbol table must start with the ELF undefined symbol")

    if expected_machine == EM_AARCH64:
        name_index, info, visibility, section_index, offset, size = next(raw_symbols)
        if (
            string_at(symbol_names, name_index) != "$x"
            or (info, visibility, section_index, offset, size) != (0, 0, text_index, 0, 0)
        ):
            raise ValueError("expected the AArch64 code mapping symbol at .text offset zero")

    exports = []
    for name_index, info, visibility, section_index, offset, size in raw_symbols:
        name = string_at(symbol_names, name_index)
        if (
            expected_machine != EM_X86_64
            and name in {"dd_mark", "dd_restore"}
            and (info, visibility, section_index, offset, size) == (0x12, 0, 0, 0, 0)
        ):
            continue
        if (
            info != 0x12  # STB_GLOBAL | STT_FUNC
            or visibility != 0
            or section_index != text_index
            or offset + size > text.size
            or not re.fullmatch(r"[a-zA-Z_][a-zA-Z_0-9]*", name)
        ):
            raise ValueError(f"invalid ELF fixture export {name!r}")
        exports.append(Symbol(name, offset, size))
    return section_bytes(text), exports
