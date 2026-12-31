"""Shared pure-Python helpers for Dewdrop verification scripts."""

from __future__ import annotations


def strip_comments_and_strings(source: str, *, strip_strings: bool = True) -> str:
    """Replace Dew comments (and optionally string/char literals) with spaces, preserving newlines.

    Matches Dew's lexer (`runtime/driver/scanner.dew`, `self_host/10_frontend/lexer.dew`):
    - `// ...` line comments run until `\\n` or `\\r`.
    - `/* ... */` block comments do NOT nest (close at first `*/`).
    - String (`"..."`, `b"..."`, `w"..."`) and char (`'...'`, `b'...'`) literals
      terminate on unescaped `\\n`/`\\r`.
    """
    out: list[str] = []
    i = 0
    n = len(source)
    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            out.append("  ")
            i += 2
            while i < n and source[i] not in ("\n", "\r"):
                out.append(" ")
                i += 1
        elif ch == "/" and nxt == "*":
            out.append("  ")
            i += 2
            while i < n:
                if source[i] == "*" and i + 1 < n and source[i + 1] == "/":
                    out.append("  ")
                    i += 2
                    break
                out.append("\n" if source[i] == "\n" else " ")
                i += 1
        elif ch == '"' or (
            ch in ("b", "w")
            and nxt == '"'
            and (i == 0 or not (source[i - 1].isalnum() or source[i - 1] == "_"))
        ):
            if ch in ("b", "w"):
                out.append("  " if strip_strings else source[i : i + 2])
                i += 2
            else:
                out.append(" " if strip_strings else ch)
                i += 1
            while i < n:
                c = source[i]
                if c in ("\n", "\r"):
                    out.append(c)
                    i += 1
                    break
                if c == "\\" and i + 1 < n and source[i + 1] not in ("\n", "\r"):
                    out.append("  " if strip_strings else source[i : i + 2])
                    i += 2
                elif c == '"':
                    out.append(" " if strip_strings else c)
                    i += 1
                    break
                else:
                    out.append(" " if strip_strings else c)
                    i += 1
        elif ch == "'" or (
            ch == "b"
            and nxt == "'"
            and (i == 0 or not (source[i - 1].isalnum() or source[i - 1] == "_"))
        ):
            if ch == "b":
                out.append("  " if strip_strings else source[i : i + 2])
                i += 2
            else:
                out.append(" " if strip_strings else ch)
                i += 1
            while i < n:
                c = source[i]
                if c in ("\n", "\r"):
                    out.append(c)
                    i += 1
                    break
                if c == "\\" and i + 1 < n and source[i + 1] not in ("\n", "\r"):
                    out.append("  " if strip_strings else source[i : i + 2])
                    i += 2
                elif c == "'":
                    out.append(" " if strip_strings else c)
                    i += 1
                    break
                else:
                    out.append(" " if strip_strings else c)
                    i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def extract_elf64_section(data: bytes, target_name: bytes) -> bytes:
    """Extract raw bytes of a named section from a 64-bit little-endian ELF object."""
    if len(data) < 64 or data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        raise AssertionError("expected 64-bit little-endian ELF object")
    e_shoff = int.from_bytes(data[40:48], "little")
    e_shentsize = int.from_bytes(data[58:60], "little")
    e_shnum = int.from_bytes(data[60:62], "little")
    e_shstrndx = int.from_bytes(data[62:64], "little")
    if e_shentsize < 64 or e_shnum == 0:
        raise AssertionError("invalid ELF64 section header table")
    if e_shoff > len(data) or e_shoff + e_shnum * e_shentsize > len(data):
        raise AssertionError("truncated ELF64 section header table")
    if e_shstrndx >= e_shnum:
        raise AssertionError("invalid ELF64 section string table index")
    str_hdr = e_shoff + e_shstrndx * e_shentsize
    str_off = int.from_bytes(data[str_hdr + 24 : str_hdr + 32], "little")
    str_size = int.from_bytes(data[str_hdr + 32 : str_hdr + 40], "little")
    if str_off > len(data) or str_off + str_size > len(data):
        raise AssertionError("truncated ELF64 section string table")
    shstr = data[str_off : str_off + str_size]
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        sh_name = int.from_bytes(data[off : off + 4], "little")
        if sh_name >= len(shstr):
            continue
        end = shstr.find(b"\x00", sh_name)
        name = shstr[sh_name:end] if end >= 0 else shstr[sh_name:]
        if name == target_name:
            sec_off = int.from_bytes(data[off + 24 : off + 32], "little")
            sec_size = int.from_bytes(data[off + 32 : off + 40], "little")
            if sec_off > len(data) or sec_off + sec_size > len(data):
                raise AssertionError(f"truncated ELF64 section {target_name!r}")
            return data[sec_off : sec_off + sec_size]
    raise AssertionError(f"ELF section {target_name!r} not found")
