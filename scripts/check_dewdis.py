#!/usr/bin/env python3
"""Verify `dewdis` native and Wasm disassembly of embedded literal pools and `.rodata`."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]

MULTI_SRC = """\
#noinline
fn sink_str(s: String) -> U32 {
    if s.len == 0 { return 0 }
    u32_from_u8(s[0])
}

const TABLE: [U32; 3] = [10, 20, 30]

pub fn main() -> U32 {
    let a = sink_str("100 / 4 = ")
    let b = sink_str("Hello, \\"world\\"!\\n# not a comment // ;")
    let c = sink_str("")
    let d = sink_str("This is a deliberately very long string literal exceeding forty-eight characters for truncation testing!")
    let e = sink_str("café")
    let w = w"wide"
    let bin = b"\\x00\\x01\\xfe\\xff"
    let t = TABLE[1]
    a + b + c + d + e + w.len + bin.len + t
}
"""

NOLIT_SRC = """\
pub fn main() -> U32 {
    let x: U32 = 40
    x + 2
}
"""

RODATA_STATIC_SRC = """\
freestanding;
static MAGIC: U64 = 0x1122334455667788u64;
pub fn read_magic() -> U64 {
    MAGIC
}
"""


def run(cmd: list[str], *, stdout_path: Path | None = None) -> subprocess.CompletedProcess[bytes]:
    if stdout_path is not None:
        with stdout_path.open("wb") as fp:
            proc = subprocess.run(cmd, cwd=ROOT, stdout=fp, stderr=subprocess.PIPE)
    else:
        proc = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace")
        raise RuntimeError(f"command failed ({proc.returncode}): {' '.join(cmd)}\n{err}")
    return proc


def check_target(
    compiler: Path,
    dewdis: Path,
    work: Path,
    arch: str,
    multi_path: Path,
    nolit_path: Path,
) -> Path:
    multi_obj = work / f"multi_{arch}.o"
    run([str(compiler), f"--target={arch}", "--os=linux", "--opt=release", str(multi_path)], stdout_path=multi_obj)
    dis = run([str(dewdis), str(multi_obj)]).stdout.decode("utf-8")

    cmt = "//" if arch == "aarch64" else "#"
    word_dir = ".long" if arch == "x86_64" else ".word"

    required_snippets = [
        f'{cmt} .rodata (literal pool)',
        '-> .L',
        '"100 / 4 = "',
        '.ascii "100 / 4 = "',
        '.ascii "Hello, \\"world\\"!\\n# not a comment // ;"',
        f'{word_dir} 0    {cmt} ""',
        '"This is a deliberately very long string literal ..."',
        '.ascii "This is a deliberately very long string literal exceeding forty-eight characters for truncation testing!"',
        '.ascii "café"',
        f'{cmt} w"wide"',
        '.byte 0x4, 0x0, 0x0, 0x0, 0x0, 0x1, 0xfe, 0xff',
    ]
    for snippet in required_snippets:
        if snippet not in dis:
            raise AssertionError(f"[{arch}] missing expected snippet {snippet!r} in dewdis output:\n{dis}")

    if arch == "aarch64" and "adr x" not in dis:
        raise AssertionError(f"[aarch64] expected decoded `adr` instruction in dewdis output:\n{dis}")

    # Literal-free object must not emit a spurious literal pool section.
    nolit_obj = work / f"nolit_{arch}.o"
    run([str(compiler), f"--target={arch}", "--os=linux", "--opt=release", str(nolit_path)], stdout_path=nolit_obj)
    nolit_dis = run([str(dewdis), str(nolit_obj)]).stdout.decode("utf-8")
    if ".rodata (literal pool)" in nolit_dis:
        raise AssertionError(f"[{arch}] unexpected literal pool in literal-free object:\n{nolit_dis}")

    return multi_obj


def check_rodata_static(compiler: Path, dewdis: Path, work: Path) -> None:
    src = work / "rodata_static.dew"
    src.write_text(RODATA_STATIC_SRC, encoding="utf-8")
    obj = work / "rodata_static.o"
    run([str(compiler), "--target=x86_64", "--os=linux", "--opt=release", str(src)], stdout_path=obj)
    dis = run([str(dewdis), str(obj)]).stdout.decode("utf-8")
    for snippet in ("-> dw_MAGIC", ".section .rodata", "dw_MAGIC:", ".byte 0x88, 0x77, 0x66, 0x55, 0x44, 0x33, 0x22, 0x11"):
        if snippet not in dis:
            raise AssertionError(f"[x86_64 static .rodata] missing {snippet!r} in:\n{dis}")


def check_corrupt_elf64_no_trap(dewdis: Path, work: Path) -> None:
    """Audit #27: wrap-around ELF64 offsets/sizes must never trap (exit 70)."""
    # Case 1: e_shoff + e_shstrndx * e_shentsize wraps modulo 2^32 to 0xffff_ffe0
    # so shstr_hdr + 24 == 0xffff_fff8 (previously triggered dis_rd_u64 wrap -> trap 70).
    hdr1 = bytearray(128)
    hdr1[0:6] = b"\x7fELF\x02\x01"
    struct.pack_into("<H", hdr1, 18, 62)
    struct.pack_into("<Q", hdr1, 40, 0x7F80_FFE0)
    struct.pack_into("<HHH", hdr1, 58, 0xFF00, 0x8101, 0x8100)
    bad1 = work / "corrupt_shstr_wrap.o"
    bad1.write_bytes(hdr1)

    # Case 2: 64-bit sh_offset > U32_MAX (0x1_0000_0000) and wrap-around sh_name/st_name.
    hdr2 = bytearray(320)
    hdr2[0:6] = b"\x7fELF\x02\x01"
    struct.pack_into("<H", hdr2, 18, 62)
    struct.pack_into("<Q", hdr2, 40, 64)
    struct.pack_into("<HHH", hdr2, 58, 64, 3, 1)
    # Section 1 (.shstrtab) at offset 256, size 64
    hdr2[256:263] = b"\x00.text\x00"
    struct.pack_into("<IIQQQQIIQQ", hdr2, 64 + 64, 0, 3, 0, 0, 256, 64, 0, 0, 1, 0)
    # Section 2 (.text) with sh_offset = (1 << 32) | 64, sh_size = 0xffff_ffff
    struct.pack_into("<IIQQQQIIQQ", hdr2, 64 + 128, 1, 1, 6, 0, (1 << 32) | 64, 0xFFFF_FFFF, 0, 0, 1, 0)
    bad2 = work / "corrupt_u64_trunc.o"
    bad2.write_bytes(hdr2)

    for p in (bad1, bad2):
        proc = subprocess.run([str(dewdis), str(p)], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if proc.returncode == 70 or proc.returncode < 0:
            raise AssertionError(
                f"dewdis trapped/crashed (rc={proc.returncode}) on {p.name}: "
                f"{proc.stderr.decode('utf-8', errors='replace')}"
            )


def check_wasm_parity(dewdis: Path, wasm_mjs: Path, objs: dict[str, tuple[int, Path]]) -> None:
    wasm_bin = wasm_mjs.with_suffix(".wasm")
    if not (wasm_mjs.is_file() and wasm_bin.is_file() and shutil.which("node")):
        return
    mjs_text = wasm_mjs.read_text(encoding="utf-8")
    if "await instantiate(" in mjs_text:
        raise AssertionError(
            f"{wasm_mjs} contains top-level `await instantiate(`; rebuild with `--no-top-level-await` "
            "so browser Blob imports do not fail resolving relative URLs against `blob:`"
        )
    js = """
import fs from "node:fs";
import { pathToFileURL } from "node:url";
const [mjsPath, wasmPath, ...pairs] = process.argv.slice(1);
const mod = await import(pathToFileURL(mjsPath).href);
const eng = await mod.instantiate(fs.readFileSync(wasmPath));
for (let i = 0; i < pairs.length; i += 3) {
  const kind = Number(pairs[i]);
  const objPath = pairs[i + 1];
  const expectedPath = pairs[i + 2];
  const got = Buffer.from(eng.dewdis_disassemble(fs.readFileSync(objPath), kind)).toString("utf8");
  const want = fs.readFileSync(expectedPath, "utf8");
  if (got !== want) {
    console.error(`Wasm dewdis mismatch for ${objPath}`);
    process.exit(1);
  }
}
"""
    args = ["node", "--input-type=module", "-e", js, "--", str(wasm_mjs), str(wasm_bin)]
    for arch, (kind, obj_path) in objs.items():
        expected_path = obj_path.with_suffix(".s")
        run([str(dewdis), str(obj_path)], stdout_path=expected_path)
        args.extend([str(kind), str(obj_path), str(expected_path)])
    run(args)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--dewdis", type=Path, default=ROOT / "build" / "dewdis")
    parser.add_argument("--wasm-mjs", type=Path, default=ROOT / "build" / "language-service" / "dewdis.mjs")
    args = parser.parse_args(argv)

    with tempfile.TemporaryDirectory(prefix="dewdis-check-") as work_str:
        work = Path(work_str)
        multi_path = work / "multi.dew"
        nolit_path = work / "nolit.dew"
        multi_path.write_text(MULTI_SRC, encoding="utf-8")
        nolit_path.write_text(NOLIT_SRC, encoding="utf-8")

        objs: dict[str, tuple[int, Path]] = {}
        for arch, kind in (("x86_64", 2), ("aarch64", 3), ("riscv64", 4)):
            objs[arch] = (kind, check_target(args.compiler, args.dewdis, work, arch, multi_path, nolit_path))
        check_rodata_static(args.compiler, args.dewdis, work)
        check_corrupt_elf64_no_trap(args.dewdis, work)
        check_wave3c_disasm_regressions(args.dewdis, work)
        check_wasm_parity(args.dewdis, args.wasm_mjs, objs)

    print("check_dewdis: x86_64, aarch64, riscv64 literal-pool + .rodata + wasm parity PASSED")
    return 0


def _build_minimal_elf64(machine: int, text: bytes) -> bytes:
    import struct
    shstr = b"\x00.text\x00.shstrtab\x00"
    text_off = 64
    shstr_off = text_off + len(text)
    shoff = (shstr_off + len(shstr) + 7) & ~7
    pad = b"\x00" * (shoff - (shstr_off + len(shstr)))
    ehdr = struct.pack(
        "<16sHHIQQQIHHHHHH",
        b"\x7fELF\x02\x01\x01" + b"\x00" * 9,
        1, machine, 1, 0, 0, shoff, 0, 64, 0, 0, 64, 3, 2,
    )
    sh_null = struct.pack("<IIQQQQIIQQ", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    sh_text = struct.pack("<IIQQQQIIQQ", 1, 1, 6, 0, text_off, len(text), 0, 0, 4, 0)
    sh_shstr = struct.pack("<IIQQQQIIQQ", 7, 3, 0, 0, shstr_off, len(shstr), 0, 0, 1, 0)
    return ehdr + text + shstr + pad + sh_null + sh_text + sh_shstr


def check_wave3c_disasm_regressions(dewdis: Path, work: Path) -> None:
    import struct

    # Bug #47: RISC-V Zbb andn, orn, xnor (funct7=0x20)
    rv_words = struct.pack("<III", 0x40C5F533, 0x40C5E533, 0x40C5C533)
    rv_obj = work / "rv_zbb.o"
    rv_obj.write_bytes(_build_minimal_elf64(243, rv_words))
    rv_out = run([str(dewdis), str(rv_obj)]).stdout.decode("utf-8")
    assert "andn a0, a1, a2" in rv_out, f"missing Zbb andn:\n{rv_out}"
    assert "orn a0, a1, a2" in rv_out, f"missing Zbb orn:\n{rv_out}"
    assert "xnor a0, a1, a2" in rv_out, f"missing Zbb xnor:\n{rv_out}"

    # Bug #48: Truncated x86-64 ALU eax, imm32 (0x05 + 2 bytes) must not fall through to ModRM
    x86_obj = work / "x86_trunc_alu.o"
    x86_obj.write_bytes(_build_minimal_elf64(62, bytes([0x05, 0xC0, 0x11])))
    x86_out = run([str(dewdis), str(x86_obj)]).stdout.decode("utf-8")
    assert "add eax," not in x86_out and "add eax, eax" not in x86_out, f"truncated 0x05 fell through:\n{x86_out}"
    assert ".byte 0x5" in x86_out, f"expected .byte 0x5 fallback:\n{x86_out}"

    # Bug #49 & #50: Wasm table+tag imports before func import + Wasm 2.0 select t*, table.get/set, ref.*
    def sec(sid: int, payload: bytes) -> bytes:
        return bytes([sid, len(payload)]) + payload

    type_sec = sec(1, bytes([
        2,
        0x60, 0, 0,               # type 0: () -> ()
        0x60, 0, 1, 0x7F,         # type 1: () -> i32
    ]))
    imp_payload = bytes([
        3,
        1, ord("m"), 1, ord("t"), 1, 0x70, 1, 1, 4,  # table 1 4 funcref
        1, ord("m"), 1, ord("e"), 4, 0, 0,           # tag (type 0)
        1, ord("m"), 1, ord("f"), 0, 0,              # func (;0;) (type 0)
    ])
    import_sec = sec(2, imp_payload)
    func_sec = sec(3, bytes([1, 1]))
    body = bytes([
        0,                  # 0 locals
        0x41, 1,            # i32.const 1
        0x41, 2,            # i32.const 2
        0x41, 1,            # i32.const 1
        0x1C, 1, 0x7F,      # select (result i32)
        0x1A,               # drop
        0x41, 0,            # i32.const 0
        0x25, 0,            # table.get 0
        0x1A,               # drop
        0x41, 0,            # i32.const 0
        0xD0, 0x70,         # ref.null func
        0x26, 0,            # table.set 0
        0xD2, 0,            # ref.func 0
        0xD1,               # ref.is_null
        0x1A,               # drop
        0x41, 42,           # i32.const 42
        0x0B,               # end
    ])
    code_sec = sec(10, bytes([1, len(body)]) + body)
    wasm_path = work / "wasm20.wasm"
    wasm_path.write_bytes(b"\x00asm\x01\x00\x00\x00" + type_sec + import_sec + func_sec + code_sec)
    wat_out = run([str(dewdis), str(wasm_path)]).stdout.decode("utf-8")
    assert '(import "m" "t" (table 1 4 funcref))' in wat_out, f"missing table import:\n{wat_out}"
    assert '(import "m" "e" (tag (type 0)))' in wat_out, f"missing tag import:\n{wat_out}"
    assert '(import "m" "f" (func (;0;) (type 0)))' in wat_out, f"missing func import after table/tag:\n{wat_out}"
    assert "(func (;1;) (type 1)" in wat_out, f"defined func index shifted:\n{wat_out}"
    assert "select (result i32)" in wat_out, f"missing typed select:\n{wat_out}"
    assert "table.get 0" in wat_out and "table.set 0" in wat_out, f"missing table.get/set:\n{wat_out}"
    assert "ref.null func" in wat_out and "ref.func 0" in wat_out and "ref.is_null" in wat_out, f"missing ref ops:\n{wat_out}"
    assert "i32.const 42" in wat_out and "unknown opcode" not in wat_out, f"stream desynced:\n{wat_out}"


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
