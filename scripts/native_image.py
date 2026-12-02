"""Read architecture and Dew layout bytes from a linked native image."""

import struct
from uuid import UUID

from codeview import COLUMN_MAGIC, COLUMN_SECTION
from dwarf_elf import SOURCE_MAGIC
from link_native import object_sections


ELF_MACHINES = {62, 183, 243}
MACH_CPU_TYPES = {0x01000007: 62, 0x0100000C: 183}
PE_MACHINES = {0x8664: 62, 0xAA64: 183}


def fnv1a64(data):
    value = 14695981039346656037
    for byte in data:
        value = ((value ^ byte) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return value


def decode_debug_sources(contents):
    if len(contents) > 16 * 1024 * 1024:
        raise ValueError("Dew source fingerprint table exceeds its size limit")
    sources = {}
    offset = 0
    while offset < len(contents):
        if len(contents) - offset < 12:
            raise ValueError("truncated Dew source fingerprint header")
        magic, count = struct.unpack_from("<8sI", contents, offset)
        offset += 12
        if magic != SOURCE_MAGIC or count > 65536:
            raise ValueError("invalid Dew source fingerprint table")
        for _ in range(count):
            if len(contents) - offset < 12:
                raise ValueError("truncated Dew source fingerprint entry")
            fingerprint, length = struct.unpack_from("<QI", contents, offset)
            offset += 12
            if length > 65536 or length > len(contents) - offset:
                raise ValueError("invalid Dew source fingerprint path")
            path = contents[offset:offset + length].decode("utf-8")
            offset += length
            if fingerprint:
                sources[path] = fingerprint
    return sources


def elf_debug_sources(data):
    if not data.startswith(b"\x7fELF\x02\x01\x01"):
        return {}
    machine, = struct.unpack_from("<H", data, 18)
    if machine not in ELF_MACHINES:
        return {}
    parts = object_sections(data, machine, kind=2)
    raw = parts.get(".debug_dew_sources", (0, b""))[1]
    return decode_debug_sources(raw) if raw else {}


def file_bytes(data, offset, size):
    if not 0 <= offset <= len(data) or not 0 <= size <= len(data) - offset:
        raise ValueError("Dew native section is outside the image")
    return data[offset:offset + size]


def mach_layout(data, commands, length):
    table = memoryview(file_bytes(data, 32, length))
    offset = 0
    for _ in range(commands):
        command, size = struct.unpack_from("<II", table, offset)
        if size < 8 or size > len(table) - offset:
            raise ValueError("invalid Mach-O load command")
        if command == 0x19:  # LC_SEGMENT_64
            count, = struct.unpack_from("<I", table, offset + 64)
            if 72 + count * 80 > size:
                raise ValueError("invalid Mach-O section table")
            for entry in range(offset + 72, offset + 72 + count * 80, 80):
                name, _, _, extent, first = struct.unpack_from("<16s16sQQI", table, entry)
                if name.rstrip(b"\0") == b"__dew_debug_type":
                    return file_bytes(data, first, extent)
        offset += size
    return b""


def pe_section(data, header, wanted):
    machine, count, _, _, _, optional, characteristics = struct.unpack_from("<HHIIIHH", data, header + 4)
    if machine not in PE_MACHINES or not characteristics & 2 or optional < 2:
        raise ValueError("unsupported Windows executable")
    if struct.unpack_from("<H", data, header + 24)[0] != 0x20B:
        raise ValueError("expected a PE32+ executable")
    sections = header + 24 + optional
    file_bytes(data, sections, count * 40)
    for offset in range(sections, sections + count * 40, 40):
        name, extent, _, raw_size, first = struct.unpack_from("<8sIIII", data, offset)
        if name.rstrip(b"\0") == wanted:
            if extent > raw_size:
                raise ValueError("truncated Dew section in Windows image")
            return PE_MACHINES[machine], file_bytes(data, first, extent)
    return PE_MACHINES[machine], b""


def pe_columns(data):
    header, = struct.unpack_from("<I", data, 60)
    _, contents = pe_section(data, header, COLUMN_SECTION.encode("ascii"))
    if len(contents) > 16 * 1024 * 1024:
        raise ValueError("Dew column table exceeds its size limit")
    columns = {}
    offset = 0
    while offset < len(contents):
        if len(contents) - offset < 12:
            raise ValueError("truncated Dew column header")
        magic, count = struct.unpack_from("<8sI", contents, offset)
        offset += 12
        end = offset + count * 8
        if magic != COLUMN_MAGIC or not count or end > len(contents):
            raise ValueError("invalid Dew column table extent")
        for address, column in struct.iter_unpack("<II", memoryview(contents)[offset:end]):
            if not address or not 0 < column < 65536 or address in columns:
                raise ValueError("invalid Dew column table entry")
            columns[address] = column
        offset = end
    return columns


def mapped_pe_identity(read):
    dos = read(0, 64)
    if dos[:2] != b"MZ":
        raise ValueError("running image has no PE header")
    offset, = struct.unpack_from("<I", dos, 60)
    header = read(offset, 24)
    machine, = struct.unpack_from("<H", header, 4)
    optional_size, = struct.unpack_from("<H", header, 20)
    if header[:4] != b"PE\0\0" or machine not in PE_MACHINES or optional_size < 168:
        raise ValueError("invalid running PE header")
    optional = read(offset + 24, 168)
    magic, = struct.unpack_from("<H", optional)
    directories, = struct.unpack_from("<I", optional, 108)
    start, size = struct.unpack_from("<II", optional, 160)
    if magic != 0x20B or directories < 7 or not start or not 0 < size <= 28 * 64 or size % 28:
        raise ValueError("invalid running PE debug directory")
    for kind, length, record in struct.iter_unpack("<12xIII4x", read(start, size)):
        if kind != 2 or length < 24 or not record:
            continue
        data = read(record, 24)
        if data[:4] == b"RSDS":
            guid = str(UUID(bytes_le=data[4:20])).upper()
            age, = struct.unpack_from("<I", data, 20)
            return f"{guid}-{age:08X}" if age else guid
    raise ValueError("running PE has no CodeView build identity")


def debug_image(data):
    try:
        if data.startswith(b"\x7fELF\x02\x01\x01"):
            machine, = struct.unpack_from("<H", data, 18)
            if machine not in ELF_MACHINES:
                raise ValueError("unsupported Linux debug architecture")
            parts = object_sections(data, machine, kind=2)
            return "linux", machine, parts.get(".debug_dew_types", (0, b""))[1]
        if data.startswith(b"\xcf\xfa\xed\xfe"):
            _, cpu, _, kind, commands, length = struct.unpack_from("<6I", data)
            if cpu not in MACH_CPU_TYPES or kind != 2:  # MH_EXECUTE
                raise ValueError("unsupported macOS executable")
            return "macos", MACH_CPU_TYPES[cpu], mach_layout(data, commands, length)
        if data.startswith(b"MZ"):
            header, = struct.unpack_from("<I", data, 60)
            if file_bytes(data, header, 4) == b"PE\0\0":
                machine, layout = pe_section(data, header, b".dewdbg")
                return "windows", machine, layout
    except struct.error as error:
        raise ValueError("truncated native image header") from error
    raise ValueError("expected a supported native Dew executable")
