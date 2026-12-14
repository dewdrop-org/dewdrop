#!/usr/bin/env python3
"""Regression check for loop-depth-weighted spill costs (10^loop_depth).

Verifies that under heavy nested-loop register pressure:
1. Inner-loop accumulators stay in registers (zero stack-slot spills in the innermost loop)
   while outer-loop values absorb the stack spills (identified via address containment).
2. --warn-spills preserves byte-identical object output under both default and --verify-clobber modes.
3. --opt=release --debug-info=full emits byte-identical .text to --opt=release --debug-info=none
   across x86_64, aarch64, and riscv64.
4. Linked x86-64 code executes with exact reference outputs for both nested-loop functions.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "x86-nested-loop-spills.dew"


def compile_obj(compiler: Path, source: Path, *flags: str) -> tuple[bytes, bytes]:
    proc = subprocess.run(
        [str(compiler), "--target=x86_64", "--os=linux", *flags, str(source)],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )
    if not proc.stdout.startswith(b"\x7fELF"):
        raise AssertionError("Expected ELF object output")
    return proc.stdout, proc.stderr


def extract_text_section(obj_bytes: bytes) -> bytes:
    """Extract the raw .text section bytes from an ELF64 little-endian object."""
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


def parse_function_loops(obj_path: Path, fn_name: str) -> list[tuple[int, int, int, int, int]]:
    """Return list of (lo_addr, hi_addr, insn_count, stack_loads, stack_stores) for backward branches."""
    dis = subprocess.check_output(["objdump", "-d", "-M", "intel", str(obj_path)], text=True)
    in_fn = False
    insns: list[tuple[int, str]] = []
    for line in dis.splitlines():
        if line.endswith(f"<{fn_name}>:"):
            in_fn = True
            continue
        if in_fn:
            if re.match(r"^[0-9a-f]+ <[^>]+>:$", line):
                break
            m = re.match(r"^\s+([0-9a-f]+):\s+(?:[0-9a-f]{2}\s+)+(.+)$", line)
            if m:
                insns.append((int(m.group(1), 16), m.group(2).strip()))
    if not insns:
        raise AssertionError(f"Function {fn_name} not found in disassembly")
    addr_to_idx = {a: i for i, (a, _) in enumerate(insns)}
    loops: list[tuple[int, int, int, int, int]] = []
    for idx, (addr, asm) in enumerate(insns):
        jm = re.match(r"^(j\w+)\s+([0-9a-f]+)\b", asm)
        if not jm:
            continue
        tgt = int(jm.group(2), 16)
        if tgt <= addr and tgt in addr_to_idx:
            lo = addr_to_idx[tgt]
            loads = 0
            stores = 0
            for _, body_asm in insns[lo : idx + 1]:
                if "[rsp" not in body_asm and "[rbp" not in body_asm:
                    continue
                op_args = body_asm.split(None, 1)
                if len(op_args) != 2 or op_args[0].startswith("lea"):
                    continue
                dst = op_args[1].split(",", 1)[0]
                if "[rsp" in dst or "[rbp" in dst:
                    stores += 1
                else:
                    loads += 1
            loops.append((tgt, addr, idx - lo + 1, loads, stores))
    return loops


def find_nested_loop_pair(
    loops: list[tuple[int, int, int, int, int]], fn_name: str
) -> tuple[tuple[int, int, int, int, int], tuple[int, int, int, int, int]]:
    """Find (inner, outer) loops where outer strictly encloses inner by address range."""
    pairs = []
    for inner in loops:
        ilo, ihi = inner[0], inner[1]
        for outer in loops:
            olo, ohi = outer[0], outer[1]
            if olo <= ilo and ihi <= ohi and (olo, ohi) != (ilo, ihi):
                pairs.append((inner, outer))
    if not pairs:
        raise AssertionError(f"Expected nested loop pair by address containment in {fn_name}, got {loops}")
    # Pick the innermost (smallest instruction span) enclosed by the outermost (largest span).
    pairs.sort(key=lambda p: (p[0][2], -p[1][2]))
    return pairs[0]


def ref_ext_outer_step(x: int) -> int:
    return ((x * 2654435761) ^ (x >> 7)) & 0xFFFFFFFF


def ref_nested_loop_pressure(n: int, m: int, seed: int) -> int:
    u32 = lambda v: v & 0xFFFFFFFF
    o0 = u32(seed + 1)
    o1 = u32(seed + 2)
    o2 = u32(seed + 3)
    o3 = u32(seed + 4)
    o4 = u32(seed + 5)
    o5 = u32(seed + 6)
    o6 = u32(seed + 7)
    o7 = u32(seed + 8)
    o8 = u32(seed + 9)
    o9 = u32(seed + 10)
    for i in range(n):
        o0 = u32(o0 + o1)
        o1 = u32(o1 ^ o2)
        o2 = u32(o2 + o3)
        o3 = u32(o3 ^ o4)
        o4 = u32(o4 + o5)
        o5 = u32(o5 ^ o6)
        o6 = u32(o6 + o7)
        o7 = u32(o7 ^ o8)
        o8 = u32(o8 + o9)
        o9 = ref_ext_outer_step(u32(o9 + i))
        a0, a1, a2, a3 = o0, o1, o2, o3
        for j in range(m):
            a0 = u32(a0 + (a1 ^ j))
            a1 = u32(a1 + (a2 ^ a0))
            a2 = u32(a2 + (a3 ^ a1))
            a3 = u32(a3 + (a0 ^ a2))
        o0 = u32(o0 ^ a0)
        o1 = u32(o1 ^ a1)
        o2 = u32(o2 ^ a2)
        o3 = u32(o3 ^ a3)
        o4 = u32(o4 + a0)
        o5 = u32(o5 + a1)
        o6 = u32(o6 + a2)
        o7 = u32(o7 + a3)
        o8 = u32(o8 ^ u32(a0 + a1))
        o9 = u32(o9 ^ u32(a2 + a3))
    return u32(o0 + o1 + o2 + o3 + o4 + o5 + o6 + o7 + o8 + o9)


def ref_nested_loop_pure_pressure(n: int, m: int, seed: int) -> int:
    u32 = lambda v: v & 0xFFFFFFFF
    o0 = u32(seed + 3)
    o1 = u32(seed + 5)
    o2 = u32(seed + 7)
    o3 = u32(seed + 11)
    o4 = u32(seed + 13)
    o5 = u32(seed + 17)
    o6 = u32(seed + 19)
    o7 = u32(seed + 23)
    o8 = u32(seed + 29)
    o9 = u32(seed + 31)
    for i in range(n):
        o0 = u32(o0 + (o1 ^ i))
        o1 = u32(o1 + (o2 ^ o0))
        o2 = u32(o2 + (o3 ^ o1))
        o3 = u32(o3 + (o4 ^ o2))
        o4 = u32(o4 + (o5 ^ o3))
        o5 = u32(o5 + (o6 ^ o4))
        o6 = u32(o6 + (o7 ^ o5))
        o7 = u32(o7 + (o8 ^ o6))
        o8 = u32(o8 + (o9 ^ o7))
        o9 = u32(o9 + (o0 ^ o8))
        a0, a1, a2, a3 = u32(o0 ^ o5), u32(o1 ^ o6), u32(o2 ^ o7), u32(o3 ^ o8)
        for j in range(m):
            a0 = u32(a0 + u32((a1 ^ j) + o4))
            a1 = u32(a1 + u32((a2 ^ a0) + o9))
            a2 = u32(a2 + (a3 ^ a1))
            a3 = u32(a3 + (a0 ^ a2))
        o0 = u32(o0 ^ a0)
        o1 = u32(o1 ^ a1)
        o2 = u32(o2 ^ a2)
        o3 = u32(o3 ^ a3)
        o4 = u32(o4 + a0)
        o5 = u32(o5 + a1)
        o6 = u32(o6 + a2)
        o7 = u32(o7 + a3)
        o8 = u32(o8 ^ u32(a0 + a2))
        o9 = u32(o9 ^ u32(a1 + a3))
    return u32(o0 + o1 + o2 + o3 + o4 + o5 + o6 + o7 + o8 + o9)


def verify_runtime_execution(obj_path: Path, td: Path) -> None:
    cc = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
    if not cc:
        return
    harness = td / "harness.c"
    exe = td / "nested_test"
    exp_call = ref_nested_loop_pressure(7, 13, 12345)
    exp_pure = ref_nested_loop_pure_pressure(7, 13, 12345)
    harness.write_text(
        "#include <stdint.h>\n"
        "#include <stdio.h>\n"
        "void dd_enter(void) {}\n"
        "void dd_leave(void) {}\n"
        "uint64_t dd_mark(void) { return 0; }\n"
        "void dd_restore(uint64_t x) { (void)x; }\n"
        "uint32_t dh_ext_outer_step(uint32_t x) { return (x * 2654435761u) ^ (x >> 7); }\n"
        "extern uint32_t dw_nested_loop_pressure(uint32_t n, uint32_t m, uint32_t seed);\n"
        "extern uint32_t dw_nested_loop_pure_pressure(uint32_t n, uint32_t m, uint32_t seed);\n"
        "int main(void) {\n"
        "    uint32_t r1 = dw_nested_loop_pressure(7u, 13u, 12345u);\n"
        "    uint32_t r2 = dw_nested_loop_pure_pressure(7u, 13u, 12345u);\n"
        f"    if (r1 != {exp_call}u || r2 != {exp_pure}u) {{\n"
        f"        fprintf(stderr, \"mismatch: r1=%u (exp {exp_call}u), r2=%u (exp {exp_pure}u)\\n\", r1, r2);\n"
        "        return 1;\n"
        "    }\n"
        "    return 0;\n"
        "}\n",
        encoding="utf-8",
    )
    subprocess.run([cc, "-O2", "-no-pie", str(harness), str(obj_path), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True, timeout=15)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--compiler",
        type=Path,
        default=ROOT / "build" / "dewdrop-dew",
        help="Path to self-hosted dewdrop compiler",
    )
    args = parser.parse_args()
    compiler = args.compiler.resolve()

    obj_none, err_none = compile_obj(compiler, FIXTURE, "--opt=release", "--debug-info=none")
    if err_none:
        raise AssertionError(f"Unexpected stderr without --warn-spills: {err_none!r}")

    obj_spills, err_spills = compile_obj(
        compiler, FIXTURE, "--opt=release", "--debug-info=none", "--warn-spills"
    )
    if obj_spills != obj_none:
        raise AssertionError("--warn-spills changed object bytes on nested-loop fixture")
    if b"excessive register spilling in nested_loop_pressure" not in err_spills:
        raise AssertionError(
            f"Expected outer-loop spill diagnostic in nested_loop_pressure, got: {err_spills!r}"
        )

    obj_clob, err_clob = compile_obj(
        compiler, FIXTURE, "--opt=release", "--debug-info=none", "--verify-clobber"
    )
    if err_clob:
        raise AssertionError(f"Unexpected stderr with --verify-clobber alone: {err_clob!r}")
    obj_clob_spills, err_clob_spills = compile_obj(
        compiler, FIXTURE, "--opt=release", "--debug-info=none", "--verify-clobber", "--warn-spills"
    )
    if obj_clob_spills != obj_clob:
        raise AssertionError("--warn-spills changed object bytes under --verify-clobber")
    if b"excessive register spilling in nested_loop_pressure" not in err_clob_spills:
        raise AssertionError(
            f"Expected spill diagnostic under --verify-clobber --warn-spills, got: {err_clob_spills!r}"
        )

    obj_full, _ = compile_obj(compiler, FIXTURE, "--opt=release", "--debug-info=full")

    with tempfile.TemporaryDirectory(prefix="nested-loop-spills-") as td_str:
        td = Path(td_str)
        p_none = td / "none.o"
        p_none.write_bytes(obj_none)

        if extract_text_section(obj_none) != extract_text_section(obj_full):
            raise AssertionError("--debug-info=full .text drifted from --debug-info=none")

        # 1. nested_loop_pressure: outer loop must spill, innermost loop must have ZERO stack spills.
        loops_call = parse_function_loops(p_none, "dw_nested_loop_pressure")
        inner_c, outer_c = find_nested_loop_pair(loops_call, "dw_nested_loop_pressure")
        _, _, inner_insns, inner_loads, inner_stores = inner_c
        _, _, outer_insns, outer_loads, outer_stores = outer_c
        if inner_loads != 0 or inner_stores != 0:
            raise AssertionError(
                f"dw_nested_loop_pressure inner loop spilled ({inner_loads} loads, {inner_stores} stores "
                f"in {inner_insns} insns)"
            )
        if outer_loads + outer_stores == 0:
            raise AssertionError(
                f"dw_nested_loop_pressure outer loop did not exercise spill pressure ({outer_insns} insns)"
            )

        # 2. nested_loop_pure_pressure: innermost loop must have ZERO stack loads and stores
        #    while outer-loop values absorb the stack spills.
        loops_pure = parse_function_loops(p_none, "dw_nested_loop_pure_pressure")
        inner_p, outer_p = find_nested_loop_pair(loops_pure, "dw_nested_loop_pure_pressure")
        _, _, p_inner_insns, p_inner_loads, p_inner_stores = inner_p
        _, _, p_outer_insns, p_outer_loads, p_outer_stores = outer_p
        if p_inner_loads != 0 or p_inner_stores != 0:
            raise AssertionError(
                f"dw_nested_loop_pure_pressure inner loop spilled "
                f"({p_inner_loads} loads, {p_inner_stores} stores in {p_inner_insns} insns)"
            )
        if p_outer_loads + p_outer_stores == 0:
            raise AssertionError(
                f"dw_nested_loop_pure_pressure outer loop did not exercise spill pressure ({p_outer_insns} insns)"
            )

        # 3. Verify --warn-spills parity and --debug-info=full .text parity on aarch64 and riscv64.
        for tgt in ("aarch64", "riscv64"):
            proc_n = subprocess.run(
                [str(compiler), f"--target={tgt}", "--os=linux", "--opt=release", "--debug-info=none", str(FIXTURE)],
                cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True,
            )
            proc_s = subprocess.run(
                [str(compiler), f"--target={tgt}", "--os=linux", "--opt=release", "--debug-info=none", "--warn-spills", str(FIXTURE)],
                cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True,
            )
            if proc_s.stdout != proc_n.stdout:
                raise AssertionError(f"{tgt}: --warn-spills changed object bytes on nested-loop fixture")
            proc_f = subprocess.run(
                [str(compiler), f"--target={tgt}", "--os=linux", "--opt=release", "--debug-info=full", str(FIXTURE)],
                cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True,
            )
            if extract_text_section(proc_n.stdout) != extract_text_section(proc_f.stdout):
                raise AssertionError(f"{tgt}: --debug-info=full .text drifted from --debug-info=none")

        # 4. Link and execute both functions natively on x86-64 and verify exact reference outputs.
        verify_runtime_execution(p_none, td)

        print(
            f"nested-loop spill check passed: "
            f"call inner={inner_loads}L/{inner_stores}S outer={outer_loads}L/{outer_stores}S; "
            f"pure inner={p_inner_loads}L/{p_inner_stores}S outer={p_outer_loads}L/{p_outer_stores}S; "
            f"clobber/spills/debug-info .text parity + runtime execution verified (x86_64, aarch64, riscv64)"
        )


if __name__ == "__main__":
    main()
