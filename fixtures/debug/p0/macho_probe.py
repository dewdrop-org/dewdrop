"""Adapt the pinned P0 scalar fixture to test Mach-O DWARF and dSYM linking."""

from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from link_native import translated_assembly


def convert(input_path, output_path):
    source = input_path.read_bytes()
    assembly = "\n".join(translated_assembly(source, 62, "macos"))
    code, _, _ = assembly.partition(".section __DATA_CONST,__const")
    # Stub the checked runtime for this cross-link-only executable.
    stubs = "_dd_mark:\n  xorl %eax, %eax\n  retq\n_dd_restore:\n  retq\n"
    metadata = Path(__file__).with_name("scalar-dwarf.S").read_text()
    metadata = metadata.partition(".section .note.GNU-stack")[0]
    metadata = re.sub(r'\.section \.(debug_\w+),"",@progbits', r".section __DWARF,__\1,regular,debug", metadata)
    metadata = re.sub(r"(?<![_\w])dw_", "_dw_", metadata).replace(".L", "L")
    metadata = metadata.replace(r".long \loc", r".long \loc-Lloc_begin")
    metadata = metadata.replace(".section __DWARF,__debug_loclists,regular,debug\n",
                                ".section __DWARF,__debug_loclists,regular,debug\nLloc_begin:\n")
    metadata = metadata.replace(".long Lcie\n", ".long 0\n")
    # dsymutil rewrites loclists using indexed addresses. It carries the address
    # base from the input unit. LLDB also needs a unit range in the linked image.
    metadata = metadata.replace("0x10, 0x17, 0, 0", "0x10, 0x17, 0x73, 0x17, 0x11, 1, 0x12, 6, 0, 0", 1)
    metadata = metadata.replace(
        '.asciz "fixtures/debug/p0/scalar.dew"\n.long 0\n',
        '.asciz "fixtures/debug/p0/scalar.dew"\n.long 0\n.long 8\n.quad _dw_bump\n.long 0xb7\n',
        1,
    )
    metadata += ".section __DWARF,__debug_addr,regular,debug\n.long 12\n.short 5\n.byte 8, 0\n.quad _dw_bump\n"
    output_path.write_text(code + stubs + metadata)


if __name__ == "__main__":
    convert(*map(Path, sys.argv[1:]))
