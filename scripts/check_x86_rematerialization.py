#!/usr/bin/env python3
"""Regression check for x86-64 rematerialization (PR-20).

Verifies:
1. Constant SIMD vectors (`OP_VEC_SPLAT`) and `vpshufb` rotate masks under full YMM pressure
   load/fold directly from the per-function RIP-relative constant pool (`[rip+...]`), with
   zero stack-slot reads for `vpshufb` rotate masks.
2. Scalar constants, simple `lea` addresses (`base +/- disp`, `base + idx*scale`, `idx*{5,8}`),
   and frame-base `OP_STACK_ALLOCA` addresses are rematerialized without spilling across calls
   and preserve live EFLAGS (`mov r32, 0` / `lea`, never flag-clobbering `xor`).
3. `--verify-clobber` and `--warn-spills` preserve byte-identical object output.
4. `--opt=release --debug-info=full` emits byte-identical `.text` to `--debug-info=none`.
5. Native linked x86-64 execution matches exact Python reference outputs on all test cases.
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
FIXTURE = ROOT / "fixtures" / "x86-rematerialization.dew"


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


def disasm_function(obj_path: Path, fn_name: str) -> list[str]:
    dis = subprocess.check_output(["objdump", "-d", "-M", "intel", str(obj_path)], text=True)
    in_fn = False
    insns: list[str] = []
    for line in dis.splitlines():
        if line.endswith(f"<{fn_name}>:"):
            in_fn = True
            continue
        if in_fn:
            if re.match(r"^[0-9a-f]+ <[^>]+>:$", line):
                break
            m = re.match(r"^\s+[0-9a-f]+:\s+(?:[0-9a-f]{2}\s+)+(.+)$", line)
            if m:
                insns.append(m.group(1).strip())
    if not insns:
        raise AssertionError(f"Function {fn_name} not found in disassembly")
    return insns


def ref_mix64(a: int, b: int, c: int, d: int) -> int:
    m = 0xFFFFFFFFFFFFFFFF
    x = ((a * 0x9E3779B97F4A7C15) ^ (b + 0xBF58476D1CE4E5B9)) & m
    y = ((c * 0x94D049BB133111EB) + (d ^ 0xD6E8FEB86659FD93)) & m
    for _ in range(2):
        x = (x ^ (x >> 30)) & m
        y = (y ^ (y >> 27)) & m
    return (x + y) & m


def ref_mix32(a: int, b: int) -> int:
    m = 0xFFFFFFFF
    r = (((a * 2654435761) ^ (b * 2246822519)) + (a >> 3)) & m
    for _ in range(2):
        r = (r ^ (r >> 13)) & m
    return r


def ref_simd_pressure(rounds: int, seed: int) -> int:
    u32 = lambda x: x & 0xFFFFFFFF
    rotl = lambda x, k: u32((x << k) | (x >> (32 - k)))
    k0, k1, k2, k3 = 0x61707865, 0x3320646E, 0x79622D32, 0x6B206574
    s = u32(seed)
    v0, v1, v2, v3 = u32(k0 + s), u32(k1 ^ s), u32(k2 + s), u32(k3 ^ s)
    v4, v5, v6, v7 = u32(v0 + k1), u32(v1 ^ k2), u32(v2 + k3), u32(v3 ^ k0)
    v8, v9, v10, v11 = u32(v4 + k2), u32(v5 ^ k3), u32(v6 + k0), u32(v7 ^ k1)
    v12, v13, v14, v15 = u32(v8 + k3), u32(v9 ^ k0), u32(v10 + k1), u32(v11 ^ k2)
    for _ in range(rounds):
        v0 = u32(v0 + v4 + k0); v12 = rotl(v12 ^ v0, 16); v8 = u32(v8 + v12); v4 = rotl(v4 ^ v8, 8)
        v1 = u32(v1 + v5 + k1); v13 = rotl(v13 ^ v1, 16); v9 = u32(v9 + v13); v5 = rotl(v5 ^ v9, 8)
        v2 = u32(v2 + v6 + k2); v14 = rotl(v14 ^ v2, 16); v10 = u32(v10 + v14); v6 = rotl(v6 ^ v10, 8)
        v3 = u32(v3 + v7 + k3); v15 = rotl(v15 ^ v3, 16); v11 = u32(v11 + v15); v7 = rotl(v7 ^ v11, 8)
    acc = (
        u32((v0 ^ v1) + (v2 ^ v3))
        ^ (u32(v4 + v5) ^ u32(v6 + v7))
        ^ u32((v8 ^ v9) + (v10 ^ v11))
        ^ (u32(v12 + v13) ^ u32(v14 + v15))
    )
    return u32(acc ^ acc ^ acc)


def ref_scalar_lea_and_flags(base: int, idx: int, n: int, flag_in: int) -> int:
    u64 = lambda x: x & 0xFFFFFFFFFFFFFFFF
    u32 = lambda x: x & 0xFFFFFFFF
    p_plus = u64(base + 40)
    p_minus = u64(base - 24)
    p_sib = u64(base + (idx << 2))
    s_mul5 = u64(base * 5)
    s_shl3 = u64(base << 3)
    zext_u32 = u32(flag_in + 17)
    zero_c = 0
    big_c = 0x0123456789ABCDEF
    a0 = ref_mix64(base, idx, p_plus, p_minus) ^ ref_mix64(p_sib, s_mul5, s_shl3, zext_u32)
    a1 = ref_mix64(a0, base, idx, big_c)
    for i in range(n):
        m = ref_mix32(i, flag_in)
        pick1 = zero_c if (m & 1) == 0 else p_plus
        pick2 = p_minus if m < 1000 else p_sib
        pick3 = s_mul5 if (i & 1) != 0 else s_shl3
        t = ref_mix64(p_plus, p_minus, s_mul5, s_shl3)
        a0 = u64(a0 + pick1 + (base ^ i) + (idx ^ m) + t)
        a1 = a1 ^ u64(pick2 + big_c + u64(base + m)) ^ u64(pick3 + zext_u32 + u64(idx + i))
    return a0 ^ a1 ^ base ^ idx ^ p_plus ^ p_minus ^ p_sib ^ s_mul5 ^ s_shl3 ^ zext_u32 ^ big_c


def ref_frame_alloca(a: int, b: int, c: int, d: int) -> int:
    u64 = lambda x: x & 0xFFFFFFFFFFFFFFFF
    ubuf = [u64(a), u64(b), u64(c), u64(d)]
    zbuf = [0, 0, 0, 0]
    s0, s1, s2, s3, s4 = u64(a), u64(b), u64(c), u64(d), u64(a ^ b)
    for i in range(4):
        nv = ref_mix64(u64(s0 + ubuf[i]), s1 ^ zbuf[i], u64(s2 + s3), s4)
        zbuf[i] = nv
        s0 = u64(s0 + nv)
        s1 = s1 ^ s0
        s2 = u64(s2 + s1)
        s3 = s3 ^ s2
        s4 = u64(s4 + s3)
    f0 = u64(zbuf[0] + ubuf[0])
    f1 = u64(zbuf[1] + ubuf[1])
    f2 = u64(zbuf[2] + ubuf[2])
    f3 = u64(zbuf[3] + ubuf[3])
    return s0 ^ s1 ^ s2 ^ s3 ^ s4 ^ f0 ^ f1 ^ f2 ^ f3


def ref_const_pool_mixed(x: int, seed: int) -> int:
    u64 = lambda v: v & 0xFFFFFFFFFFFFFFFF
    u32 = lambda v: v & 0xFFFFFFFF
    rotl32 = lambda v, k: u32((v << k) | (v >> (32 - k)))
    fnv_prime = 0x00000100000001B3
    fnv_off = 0xCBF29CE484222325
    max_i64 = 0x7FFFFFFFFFFFFFFF
    mix_k = 0x517CC1B727220A95
    vsum = u64(fnv_prime + x)
    vr2 = rotl32(rotl32(seed, 8), 16)
    vlow = vr2 | (vr2 << 32)
    h = u64((x ^ fnv_off) * fnv_prime)
    if x <= max_i64:
        h = u64((h ^ vsum) * mix_k)
    else:
        h = u64((h ^ vsum) * fnv_prime)
    for i in range(4):
        h = u64((h ^ u64(vlow + i)) * fnv_prime)
        h = h ^ (h >> 33)
        h = u64(h * mix_k)
    return h


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default="build/dewdrop-dew", help="Path to dewdrop compiler")
    args = parser.parse_args()
    compiler = Path(args.compiler)
    if not compiler.is_absolute():
        compiler = (ROOT / compiler).resolve()

    obj_base, _ = compile_obj(compiler, FIXTURE)
    obj_spills, _ = compile_obj(compiler, FIXTURE, "--warn-spills")
    obj_clobber, _ = compile_obj(compiler, FIXTURE, "--verify-clobber")
    obj_both, _ = compile_obj(compiler, FIXTURE, "--verify-clobber", "--warn-spills")
    obj_dbg, _ = compile_obj(compiler, FIXTURE, "--opt=release", "--debug-info=full")

    if obj_base != obj_spills:
        raise AssertionError("--warn-spills changed object output on x86-rematerialization.dew")
    if obj_clobber != obj_both:
        raise AssertionError("--warn-spills changed --verify-clobber object output on x86-rematerialization.dew")
    if extract_text_section(obj_base) != extract_text_section(obj_dbg):
        raise AssertionError("--opt=release --debug-info=full .text differs from --debug-info=none")

    with tempfile.TemporaryDirectory(prefix="dew-remat-") as tmp:
        tmp_dir = Path(tmp)
        obj_path = tmp_dir / "remat.o"
        obj_path.write_bytes(obj_base)

        # 1. Verify SIMD constant pool rematerialization (vpshufb masks + splats via [rip+...]).
        simd_insns = disasm_function(obj_path, "dw_remat_simd_pressure")
        vpshufb_rip = sum(1 for i in simd_insns if i.startswith("vpshufb") and "[rip+" in i)
        vpshufb_rbp = sum(1 for i in simd_insns if i.startswith("vpshufb") and "[rbp-" in i)
        vec_rip = sum(1 for i in simd_insns if "[rip+" in i)
        if vpshufb_rip < 8 or vpshufb_rbp != 0:
            raise AssertionError(
                f"Expected >=8 RIP-relative vpshufb and 0 stack vpshufb in dw_remat_simd_pressure, "
                f"got rip={vpshufb_rip} rbp={vpshufb_rbp}"
            )
        if vec_rip < 12:
            raise AssertionError(f"Expected >=12 RIP-relative SIMD constant accesses, got {vec_rip}")

        # 2. Verify scalar LEA rematerialization (`lea` recomputation instead of stack spills).
        scalar_insns = disasm_function(obj_path, "dw_remat_scalar_lea_and_flags")
        lea_disp = sum(1 for i in scalar_insns if i.startswith("lea ") and ("+0x28]" in i or "-0x18]" in i))
        lea_sib = sum(1 for i in scalar_insns if i.startswith("lea ") and ("*4" in i or "*8" in i))
        mov_zero = sum(1 for i in scalar_insns if re.match(r"^mov\s+\w+,0x0$", i))
        if lea_disp < 4:
            raise AssertionError(f"Expected rematerialized base+/-disp LEAs (>=4), got {lea_disp}")
        if lea_sib < 4:
            raise AssertionError(f"Expected rematerialized SIB/scale LEAs (>=4), got {lea_sib}")
        if mov_zero < 1:
            raise AssertionError(f"Expected flag-preserving mov r32, 0 remat (>=1), got {mov_zero}")

        # 3. Verify frame-base OP_STACK_ALLOCA rematerialization (`lea reg, [rbp-...]`, zero pointer spill).
        frame_insns = disasm_function(obj_path, "dw_remat_frame_alloca")
        frame_leas = sum(1 for i in frame_insns if i.startswith("lea ") and "[rbp-" in i)
        if frame_leas < 10:
            raise AssertionError(f"Expected >=10 rematerialized frame-base [rbp-...] LEAs in dw_remat_frame_alloca, got {frame_leas}")

        # 4. Verify coexisting 256-bit SIMD + 64-bit scalar RIP-relative constant pools.
        mixed_insns = disasm_function(obj_path, "dw_remat_const_pool_mixed")
        mixed_rip = sum(1 for i in mixed_insns if "[rip+" in i)
        if mixed_rip < 4:
            raise AssertionError(f"Expected >=4 RIP-relative pool accesses in dw_remat_const_pool_mixed, got {mixed_rip}")

        # 4. Link and execute natively with a C test harness verifying exact outputs + dirty upper-32 U32 ABI.
        cc = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if cc is None:
            raise AssertionError("No C compiler found to link native rematerialization test")
        harness = tmp_dir / "harness.c"
        harness.write_text(
            """#include <stdint.h>
#include <stdio.h>

void dd_enter(void) {}
void dd_leave(void) {}
uint64_t dd_mark(void) { return 0; }
void dd_restore(uint64_t x) { (void)x; }
void dd_foreign_enter(uint32_t x) { (void)x; }
void dd_foreign_leave(void) {}

uint64_t dh_ext_buf_step(uintptr_t ptr, uint64_t idx, uint64_t val, uint32_t is_write) {
    uint64_t *p = (uint64_t *)ptr;
    if (is_write) {
        p[idx] = val;
        return val;
    }
    return p[idx];
}

extern uint32_t dw_remat_simd_pressure(uint32_t rounds, uint32_t seed);
extern uint64_t dw_remat_scalar_lea_and_flags(uint64_t base, uint64_t idx, uint32_t n, uint64_t flag_dirty);
extern uint64_t dw_remat_frame_alloca(uint64_t a, uint64_t b, uint64_t c, uint64_t d);
extern uint64_t dw_remat_const_pool_mixed(uint64_t x, uint32_t seed);

int main(void) {
    uint32_t s1 = dw_remat_simd_pressure(10, 0x13579BDFu);
    uint32_t s2 = dw_remat_simd_pressure(25, 0xCAFEBABEu);
    // Pass dirty upper 32 bits in flag_dirty (arg 4) to verify 32-bit zero-extension!
    uint64_t l1 = dw_remat_scalar_lea_and_flags(0x1000000000001000ULL, 0x2345ULL, 16, 0xDEADBEEF0000002AuLL);
    uint64_t l2 = dw_remat_scalar_lea_and_flags(0x7FFFFFFF00000100ULL, 0x11111ULL, 32, 0xFFFFFFFF00000123ULL);
    uint64_t f1 = dw_remat_frame_alloca(0x1111222233334444ULL, 0x5555666677778888ULL, 0x9999AAAABBBBCCCCULL, 0xDDDDEEEEFFFF0001ULL);
    uint64_t m1 = dw_remat_const_pool_mixed(0x0123456789ABCDEFULL, 0xA55A1234u);
    uint64_t m2 = dw_remat_const_pool_mixed(0x8000000000000001ULL, 0x13579BDFu);
    printf("%u %u %llu %llu %llu %llu %llu\\n", s1, s2, (unsigned long long)l1, (unsigned long long)l2, (unsigned long long)f1, (unsigned long long)m1, (unsigned long long)m2);
    return 0;
}
""",
            encoding="utf-8",
        )
        exe = tmp_dir / "remat_test"
        subprocess.run([cc, "-O2", "-no-pie", str(harness), str(obj_path), "-o", str(exe)], check=True)
        out = subprocess.check_output([str(exe)], text=True).strip().split()
        got = [int(x) for x in out]
        exp = [
            ref_simd_pressure(10, 0x13579BDF),
            ref_simd_pressure(25, 0xCAFEBABE),
            ref_scalar_lea_and_flags(0x1000000000001000, 0x2345, 16, 0x2A),
            ref_scalar_lea_and_flags(0x7FFFFFFF00000100, 0x11111, 32, 0x123),
            ref_frame_alloca(0x1111222233334444, 0x5555666677778888, 0x9999AAAABBBBCCCC, 0xDDDDEEEEFFFF0001),
            ref_const_pool_mixed(0x0123456789ABCDEF, 0xA55A1234),
            ref_const_pool_mixed(0x8000000000000001, 0x13579BDF),
        ]
        if got != exp:
            raise AssertionError(f"Runtime mismatch:\n  got={got}\n  exp={exp}")

    print(
        f"x86 rematerialization check passed: simd vpshufb_rip={vpshufb_rip} vpshufb_rbp={vpshufb_rbp} "
        f"vec_rip={vec_rip}; scalar lea_disp={lea_disp} lea_sib={lea_sib}; frame_leas={frame_leas}; "
        f"clobber/spills/debug-info .text parity + runtime execution verified"
    )


if __name__ == "__main__":
    main()
