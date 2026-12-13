#!/usr/bin/env python3
"""Regression check for 100% x86-64 backward codegen coverage (PR-24b).

Verifies:
1. `x86_legacy_fwd.dew` is deleted and unreferenced in `self_host/sources.txt`.
2. Every x86-64 compilation mode routes 100% of functions through `x86_emit_backward_function`
   (`encode_native.bw_phase1_forward`, `bw_phase2_backward`, `bw_phase3_finalize` all match
   the function count, with ZERO `encode_native.rv_arm_emit` fallback) across:
   - `--opt=release` (default AVX2/v3, `--debug-info=line`, `--debug-info=full`,
     `-Dno_simd=true`, `-Dclobber=true`)
   - `--opt=debug` (`--debug-info=none`, `--debug-info=line`, `--debug-info=full`,
     `-Dno_simd=true`, `-Dclobber=true`)
   - `freestanding;` x86-64 modules (`--opt=release`, `--opt=debug`, `--opt=debug --debug-info=full`,
     `-Dno_simd=true`)
   - Cross-OS x86-64 ABI lowering (`-Dos=windows` Win64 ABI, `-Dos=macos` macOS ABI; relocatable
     ELF64 objects before `dewlink` PE32+/Mach-O packaging) in both `--opt=release` and
     `--opt=debug --debug-info=full`.
3. `--opt=release --debug-info=full` and `--opt=release --debug-info=line` emit byte-identical
   `.text` to `--opt=release --debug-info=none`.
4. Linked native Linux x86-64 executables produce identical runtime results across
   `--opt=release`, `--opt=release -Dno_simd=true`, `--opt=debug --debug-info=full`, and
   `--opt=debug -Dno_simd=true`.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "x86-rematerialization.dew"

CHECKED_PROGRAM = r"""
recursive fn fib_rec(n: I32) -> I32 {
    if n <= 1 { return n; }
    fib_rec(n - 1) + fib_rec(n - 2)
}

fn wide_params(a: I64, b: I64, c: I64, d: I64, e: I64, f: I64, g: I64, h: I64, i: I64) -> I64 {
    var acc = (a + b) * (c - d);
    acc = acc + (e ^ f) + (g * 3i64) - h + i;
    acc
}

fn float_and_select(x: F64, y: F64, flag: Bool) -> I64 {
    var v = if flag { x * y + 1.5f64 } else { x - y + 2.5f64 };
    v = v + 0.25f64;
    if v > 10.0f64 { 100i64 } else { 42i64 }
}

fn array_and_loop(n: U32) -> U32 {
    var arr: Array<U32> = [];
    var i = 0u32;
    while i < n {
        arr.push(i * 3u32 + 1u32);
        i = i + 1u32;
    }
    var sum = 0u32;
    var j = 0u32;
    while j < arr.length {
        sum = sum + arr[j];
        j = j + 1u32;
    }
    sum
}

enum Meters { M(I32) }

fn unwrap_meters(m: Meters) -> I32 {
    match m {
        Meters::M(v) => v;
    }
}

fn narrow_and_simd(a: I8, b: U16, scale: F32) -> I32 {
    var x: I8 = a + 3i8;
    var y: U16 = b + 5u16;
    let v1 = simd_splat<F32x4>(scale);
    let v2 = simd_splat<F32x4>(2.0f32);
    let v3 = simd_add(v1, v2);
    let lane = simd_extract(v3, 0);
    i32_from_i8(x) + i32_from_u16(y) + (if lane > 5.0f32 { 10 } else { 0 })
}

pub fn main() -> I32 {
    let r1 = fib_rec(10);
    let r2 = wide_params(1, 2, 10, 4, 7, 3, 5, 2, 9);
    let r3 = float_and_select(3.0f64, 4.0f64, true);
    let r4 = float_and_select(3.0f64, 4.0f64, false);
    let r5 = array_and_loop(16u32);
    let r6 = unwrap_meters(Meters::M(19)) + narrow_and_simd(4i8, 10u16, 4.0f32);
    // r1 = 55, r2 = (3*6) + (7^3=4) + 15 - 2 + 9 = 44, r3 = 100, r4 = 42, r5 = sum_{i=0..15}(3i+1) = 376
    // r6 = 19 + (7 + 15 + 10) = 51
    if r1 != 55 { return 1; }
    if r2 != 44i64 { return 2; }
    if r3 != 100i64 { return 3; }
    if r4 != 42i64 { return 4; }
    if r5 != 376u32 { return 5; }
    if r6 != 51 { return 6; }
    0
}
"""

FREESTANDING_PROGRAM = r"""
freestanding;

pub fn fs_sum_wide(a: U64, b: U64, c: U64, d: U64, e: U64, f: U64, g: U64, h: U64) -> U64 {
    var acc = a + b + c + d + e + f + g + h;
    var i = 0u64;
    while i < 8u64 {
        acc = acc + (i * 3u64);
        i = i + 1u64;
    }
    acc
}

pub fn fs_float_branch(x: F64, y: F64) -> I32 {
    let z = x * 2.0f64 + y;
    if z > 5.0f64 { 1 } else { 0 }
}
"""


def extract_text_section(obj_bytes: bytes) -> bytes:
    if len(obj_bytes) < 64 or obj_bytes[:4] != b"\x7fELF" or obj_bytes[4] != 2 or obj_bytes[5] != 1:
        raise AssertionError("Expected 64-bit little-endian ELF object")
    e_shoff = struct.unpack_from("<Q", obj_bytes, 40)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", obj_bytes, 58)
    str_hdr = e_shoff + e_shstrndx * e_shentsize
    str_off, str_size = struct.unpack_from("<QQ", obj_bytes, str_hdr + 24)
    shstrtab = obj_bytes[str_off : str_off + str_size]
    for idx in range(e_shnum):
        hdr = e_shoff + idx * e_shentsize
        sh_name = struct.unpack_from("<I", obj_bytes, hdr)[0]
        end = shstrtab.index(b"\x00", sh_name)
        if shstrtab[sh_name:end] == b".text":
            sh_off, sh_size = struct.unpack_from("<QQ", obj_bytes, hdr + 24)
            return obj_bytes[sh_off : sh_off + sh_size]
    raise AssertionError(".text section not found in ELF object")


def parse_detail_calls(stderr: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for line in stderr.splitlines():
        m = re.match(r"^\s+([A-Za-z0-9_.]+):\s+[0-9.]+\s+ms\s+\((\d+)\s+calls?\)\s*$", line)
        if m:
            counts[m.group(1)] = int(m.group(2))
    return counts


def compile_and_check_backward(
    compiler: Path,
    source: Path,
    os_name: str,
    flags: list[str],
    expected_magic: bytes,
    label: str,
) -> bytes:
    cmd = [
        str(compiler),
        "-Dtarget=x86_64",
        f"-Dos={os_name}",
        "--time-passes=detail",
        *flags,
        str(source),
    ]
    proc = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        raise AssertionError(
            f"[{label}] compile failed (exit={proc.returncode}):\n{proc.stderr.decode('utf-8', 'replace')}"
        )
    if not proc.stdout.startswith(expected_magic):
        raise AssertionError(
            f"[{label}] unexpected object magic {proc.stdout[:4]!r} != {expected_magic!r}"
        )
    stderr_text = proc.stderr.decode("utf-8", "replace")
    counts = parse_detail_calls(stderr_text)
    p1 = counts.get("encode_native.bw_phase1_forward", 0)
    p2 = counts.get("encode_native.bw_phase2_backward", 0)
    p3 = counts.get("encode_native.bw_phase3_finalize", 0)
    fwd = counts.get("encode_native.rv_arm_emit", 0)
    if p1 <= 0 or p2 != p1 or p3 != p1:
        raise AssertionError(
            f"[{label}] expected matching non-zero backward phase calls, got p1={p1} p2={p2} p3={p3}\n{stderr_text}"
        )
    if fwd != 0:
        raise AssertionError(
            f"[{label}] unexpected legacy/forward emission fallback: rv_arm_emit={fwd}\n{stderr_text}"
        )
    return proc.stdout


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify 100% x86-64 backward coverage")
    parser.add_argument("--compiler", default=str(ROOT / "build" / "dewdrop-dew"))
    args = parser.parse_args()
    compiler = Path(args.compiler).resolve()
    if not compiler.exists():
        raise SystemExit(f"Compiler not found: {compiler}")

    if (ROOT / "self_host" / "x86_legacy_fwd.dew").exists() or (ROOT / "self_host" / "30_backends" / "x86_legacy_fwd.dew").exists():
        raise AssertionError("x86_legacy_fwd.dew must remain deleted")
    sources_txt = (ROOT / "self_host" / "sources.txt").read_text(encoding="utf-8")
    if "x86_legacy_fwd.dew" in sources_txt:
        raise AssertionError("self_host/sources.txt must not reference x86_legacy_fwd.dew")

    elf_magic = b"\x7fELF"

    with tempfile.TemporaryDirectory(prefix="dew-x86-bw-cov-") as tmp:
        tmp_path = Path(tmp)
        checked_src = tmp_path / "checked_cov.dew"
        checked_src.write_text(CHECKED_PROGRAM, encoding="utf-8")
        fs_src = tmp_path / "freestanding_cov.dew"
        fs_src.write_text(FREESTANDING_PROGRAM, encoding="utf-8")

        # 1. Verify 100% backward coverage on checked fixture across all x86-64 modes and OSes.
        rel_none = compile_and_check_backward(
            compiler, checked_src, "linux", ["--opt=release"], elf_magic, "checked release"
        )
        rel_line = compile_and_check_backward(
            compiler,
            checked_src,
            "linux",
            ["--opt=release", "--debug-info=line"],
            elf_magic,
            "checked release line",
        )
        rel_full = compile_and_check_backward(
            compiler,
            checked_src,
            "linux",
            ["--opt=release", "--debug-info=full"],
            elf_magic,
            "checked release full",
        )
        if extract_text_section(rel_none) != extract_text_section(rel_line):
            raise AssertionError("checked release --debug-info=line .text diverged from release")
        if extract_text_section(rel_none) != extract_text_section(rel_full):
            raise AssertionError("checked release --debug-info=full .text diverged from release")

        for label, os_name, magic, flags in [
            ("checked release no_simd", "linux", elf_magic, ["--opt=release", "-Dno_simd=true"]),
            ("checked release clobber", "linux", elf_magic, ["--opt=release", "-Dclobber=true"]),
            ("checked debug", "linux", elf_magic, ["--opt=debug"]),
            ("checked debug line", "linux", elf_magic, ["--opt=debug", "--debug-info=line"]),
            ("checked debug full", "linux", elf_magic, ["--opt=debug", "--debug-info=full"]),
            ("checked debug no_simd", "linux", elf_magic, ["--opt=debug", "-Dno_simd=true"]),
            ("checked debug clobber", "linux", elf_magic, ["--opt=debug", "-Dclobber=true"]),
            ("checked win64 release", "windows", elf_magic, ["--opt=release"]),
            ("checked win64 debug full", "windows", elf_magic, ["--opt=debug", "--debug-info=full"]),
            ("checked macos release", "macos", elf_magic, ["--opt=release"]),
            ("checked macos debug full", "macos", elf_magic, ["--opt=debug", "--debug-info=full"]),
            ("remat fixture debug full", "linux", elf_magic, ["--opt=debug", "--debug-info=full"]),
        ]:
            src = FIXTURE if label.startswith("remat") else checked_src
            compile_and_check_backward(compiler, src, os_name, flags, magic, label)

        # 2. Verify 100% backward coverage on freestanding x86-64 modules.
        for label, flags in [
            ("freestanding release", ["--opt=release"]),
            ("freestanding release no_simd", ["--opt=release", "-Dno_simd=true"]),
            ("freestanding debug", ["--opt=debug"]),
            ("freestanding debug full", ["--opt=debug", "--debug-info=full"]),
            ("freestanding debug no_simd", ["--opt=debug", "-Dno_simd=true"]),
        ]:
            compile_and_check_backward(compiler, fs_src, "linux", flags, elf_magic, label)

        # 3. Verify linked native execution parity across release, debug+full, and -Dno_simd=true.
        dew_cli = ROOT / "dew"
        for label, extra in [
            ("exec release", ["--opt=release"]),
            ("exec release no_simd", ["--opt=release", "-Dno_simd=true"]),
            ("exec debug full", ["--opt=debug", "--debug-info=full"]),
            ("exec debug no_simd", ["--opt=debug", "-Dno_simd=true"]),
        ]:
            exe = tmp_path / label.replace(" ", "_")
            subprocess.run(
                [str(dew_cli), "build", *extra, "-o", str(exe), str(checked_src)],
                cwd=ROOT,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            run = subprocess.run([str(exe)], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if run.returncode != 0:
                raise AssertionError(f"[{label}] native execution failed with exit={run.returncode}")

    print("x86-64 100% backward coverage check passed (release, debug, freestanding, no_simd, clobber, win64, macos).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
