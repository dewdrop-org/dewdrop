"""Read architecture and Dew layout bytes from a linked native image."""

import struct

from link_native import object_sections


ELF_MACHINES = {62, 183, 243}
MACH_CPU_TYPES = {0x01000007: 62, 0x0100000C: 183}
PE_MACHINES = {0x8664: 62, 0xAA64: 183}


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


def pe_layout(data, header):
    machine, count, _, _, _, optional, characteristics = struct.unpack_from("<HHIIIHH", data, header + 4)
    if machine not in PE_MACHINES or not characteristics & 2 or optional < 2:
        raise ValueError("unsupported Windows executable")
    if struct.unpack_from("<H", data, header + 24)[0] != 0x20B:
        raise ValueError("expected a PE32+ executable")
    sections = header + 24 + optional
    file_bytes(data, sections, count * 40)
    for offset in range(sections, sections + count * 40, 40):
        name, extent, _, raw_size, first = struct.unpack_from("<8sIIII", data, offset)
        if name.rstrip(b"\0") == b".dewdbg":
            if extent > raw_size:
                raise ValueError("truncated Dew layout in Windows image")
            return PE_MACHINES[machine], file_bytes(data, first, extent)
    return PE_MACHINES[machine], b""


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
                machine, layout = pe_layout(data, header)
                return "windows", machine, layout
    except struct.error as error:
        raise ValueError("truncated native image header") from error
    raise ValueError("expected a supported native Dew executable")
