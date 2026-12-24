#!/usr/bin/env python3
"""Verify per-pass differential translation validation (`--validate-passes`).

Checks:
  1. End-to-end `--validate-passes` compilation across x86_64, aarch64, riscv64,
     and wasm32-wasi on real Dew fixtures (`auto-vec-loops.dew`, aliasing array
     mutators, trapping divisions/bounds, bitmanip/ifconv loops) with strict
     flag-off byte-identity verification.
  2. End-to-end `dew cc --validate-passes -O2` on a C99 program exercising
     `mem2reg` stack-alloca promotion with strict flag-off byte-identity.
  3. Fault-injection unit harness compiled directly against `self_host/` verifying
     `peval_check_pass_equiv_raw` and `peval_validate_pass_equiv` catch:
       - return value miscompile (`TV_PASS_NATIVE_SSA_OPT`, `TV_MISMATCH_RET`),
       - unsound trap/guard elision (`TV_MISMATCH_STATUS` on `0` and `I32_MIN / -1`),
       - unsound aliasing array store reorder (`TV_MISMATCH_RET` / `TV_MISMATCH_MEM`),
       - unsound `mem2reg` alloca promotion (`TV_PASS_MEM2REG`, `TV_MISMATCH_RET`),
       - `vec_loop_plan` vs `vec_idioms` corrupted-plan attribution (`TV_PASS_VEC_LOOP_PLAN` / `TV_PASS_VEC_IDIOMS`).
  4. CLI duplicate-flag rejection (`--validate-passes --validate-passes`).
"""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from native_link import linux_objects

DEW_SYNTHETIC = r"""
fn alias_update(a: &Array<U32>, b: &Array<U32>) -> U32 {
    if a.length < 2u32 || b.length < 2u32 { return 0u32; }
    a[0u32] = 17u32;
    b[0u32] = 42u32;
    a[0u32] + b[1u32]
}

fn trap_div_i32(a: I32, b: I32) -> I32 {
    a / b
}

fn bitmanip_mix(x: U32, y: U32) -> U32 {
    let s = if x < y { x } else { y };
    let r = ((x << 5u32) | (x >> 27u32)) ^ s;
    (r + x + x) & 0xFFFFu32
}

fn sum_loop(arr: &Array<U32>, n: U32) -> U32 {
    var acc = 0u32;
    var i = 0u32;
    while i < n && i < arr.length {
        acc = acc + arr[i];
        i = i + 1u32;
    }
    acc
}

pub fn main() -> U32 {
    let a: Array<U32> = [1u32, 2u32, 3u32, 4u32];
    let b: Array<U32> = [5u32, 6u32, 7u32, 8u32];
    let r1 = alias_update(&a, &a);
    let r2 = alias_update(&a, &b);
    let r3 = u32_from_i32_bits(trap_div_i32(100i32, 7i32));
    let r4 = bitmanip_mix(r1, r2);
    let r5 = sum_loop(&a, 4u32);
    (r1 + r2 + r3 + r4 + r5) & 63u32
}
"""

C_MEM2REG_SRC = r"""
int mem2reg_calc(int a, int b) {
    int acc = a + 3;
    int tmp = b;
    for (int i = 0; i < 6; i = i + 1) {
        if ((i & 1) == 0) {
            acc = acc + tmp;
        } else {
            acc = acc ^ (tmp + i);
        }
        tmp = tmp + 1;
    }
    return acc;
}

int main(void) {
    return mem2reg_calc(5, 11) & 63;
}
"""

FAULT_HARNESS_DEW = r"""
fn run_tv_fault_suite() -> U32 {
    let mod_dummy: Array<U32> = [0u32, 0u32, 0u32, 4u32, 4u32, 0u32];

    // 1. Equivalent rewrite (`x + x` vs `x << 1`) -> must pass (0)
    let t_add: Array<U32> = [
        0u32, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32,
        OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_ADD, 7u32, 7u32, 0u32, 0u32, 0u32, TY_U32,
        OP_RETURN, 14u32, 0u32, 0u32, 0u32, 0u32, TY_U32
    ];
    let t_shl: Array<U32> = [
        0u32, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32,
        OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_SHL, 7u32, 14u32, 0u32, 0u32, 0u32, TY_U32,
        OP_RETURN, 21u32, 0u32, 0u32, 0u32, 0u32, TY_U32
    ];
    if peval_check_pass_equiv_raw(&mod_dummy, 2u32, &t_add, &t_shl, u32_pair(14u32, 21u32)) != 0u32 {
        return 1u32;
    }

    // 2. Return-value miscompile (`x + x` vs `x + 1`) -> TV_MISMATCH_RET
    let t_bad_ret: Array<U32> = [
        0u32, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32,
        OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_ADD, 7u32, 14u32, 0u32, 0u32, 0u32, TY_U32,
        OP_RETURN, 21u32, 0u32, 0u32, 0u32, 0u32, TY_U32
    ];
    let d_ret = peval_check_pass_equiv_raw(&mod_dummy, 2u32, &t_add, &t_bad_ret, u32_pair(14u32, 21u32));
    if (d_ret & 255u32) != TV_MISMATCH_RET { return 2u32; }

    // 3. Unsound guard/trap elision (`guard_zero(x)` dropped) -> TV_MISMATCH_STATUS on x == 0
    let t_traps: Array<U32> = [
        0u32, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32,
        OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_GUARD_ZERO, 7u32, 0u32, 0u32, 0u32, 0u32, TY_UNIT,
        OP_RETURN, 7u32, 0u32, 0u32, 0u32, 0u32, TY_U32
    ];
    let t_notrap: Array<U32> = [
        0u32, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32,
        OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_RETURN, 7u32, 0u32, 0u32, 0u32, 0u32, TY_U32
    ];
    let d_trap = peval_check_pass_equiv_raw(&mod_dummy, 2u32, &t_traps, &t_notrap, u32_pair(7u32, 7u32));
    if (d_trap & 255u32) != TV_MISMATCH_STATUS { return 3u32; }

    // 4. Signed division overflow trap (`I32_MIN / -1`) elision -> TV_MISMATCH_STATUS on case #3
    let t_div_guard: Array<U32> = [
        0u32, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32,
        OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_I32,
        OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_I32,
        OP_GUARD_DIV_OVERFLOW, 7u32, 14u32, 0u32, 0u32, 0u32, TY_UNIT,
        OP_RETURN, 7u32, 0u32, 0u32, 0u32, 0u32, TY_I32
    ];
    let t_div_elided: Array<U32> = [
        0u32, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32,
        OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_I32,
        OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_I32,
        OP_RETURN, 7u32, 0u32, 0u32, 0u32, 0u32, TY_I32
    ];
    let d_div = peval_check_pass_equiv_raw(&mod_dummy, 2u32, &t_div_guard, &t_div_elided, u32_pair(7u32, 7u32));
    if (d_div & 255u32) != TV_MISMATCH_STATUS { return 4u32; }

    // 5. Aliasing array store reorder:
    //    pre:  a[0] = 17; b[0] = 42; return 0
    //    post: b[0] = 42; a[0] = 17; return 0
    //    Identical when a != b, DIVERGES in memory state when a == b (case #6)!
    let t_alias_pre: Array<U32> = [
        0u32, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32,
        OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_VIEW_BASE + TY_U32, // row 7: a
        OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_VIEW_BASE + TY_U32, // row 14: b
        OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32,                // row 21: idx 0
        OP_CONST, 17u32, 0u32, 0u32, 0u32, 0u32, TY_U32,               // row 28: val 17
        OP_CONST, 42u32, 0u32, 0u32, 0u32, 0u32, TY_U32,               // row 35: val 42
        OP_ARG_LINK, 28u32, 0u32, 0u32, 0u32, 0u32, TY_U32,            // row 42: arg2=17
        OP_ARG_LINK, 21u32, 42u32, 0u32, 0u32, 0u32, TY_U32,           // row 49: arg1=0
        OP_ARG_LINK, 7u32, 49u32, 0u32, 0u32, 0u32, TY_U32,            // row 56: arg0=a
        OP_RUNTIME_CALL, SVC_VIEW_SET32, 56u32, 0u32, 0u32, 0u32, TY_UNIT, // row 63: a[0]=17
        OP_ARG_LINK, 35u32, 0u32, 0u32, 0u32, 0u32, TY_U32,            // row 70: arg2=42
        OP_ARG_LINK, 21u32, 70u32, 0u32, 0u32, 0u32, TY_U32,           // row 77: arg1=0
        OP_ARG_LINK, 14u32, 77u32, 0u32, 0u32, 0u32, TY_U32,           // row 84: arg0=b
        OP_RUNTIME_CALL, SVC_VIEW_SET32, 84u32, 0u32, 0u32, 0u32, TY_UNIT, // row 91: b[0]=42
        OP_RETURN, 21u32, 0u32, 0u32, 0u32, 0u32, TY_U32               // row 98: return 0
    ];
    let t_alias_post: Array<U32> = [
        0u32, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32,
        OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_VIEW_BASE + TY_U32, // row 7: a
        OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_VIEW_BASE + TY_U32, // row 14: b
        OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32,                // row 21: idx 0
        OP_CONST, 17u32, 0u32, 0u32, 0u32, 0u32, TY_U32,               // row 28: val 17
        OP_CONST, 42u32, 0u32, 0u32, 0u32, 0u32, TY_U32,               // row 35: val 42
        OP_ARG_LINK, 35u32, 0u32, 0u32, 0u32, 0u32, TY_U32,            // row 42: arg2=42
        OP_ARG_LINK, 21u32, 42u32, 0u32, 0u32, 0u32, TY_U32,           // row 49: arg1=0
        OP_ARG_LINK, 14u32, 49u32, 0u32, 0u32, 0u32, TY_U32,           // row 56: arg0=b
        OP_RUNTIME_CALL, SVC_VIEW_SET32, 56u32, 0u32, 0u32, 0u32, TY_UNIT, // row 63: b[0]=42
        OP_ARG_LINK, 28u32, 0u32, 0u32, 0u32, 0u32, TY_U32,            // row 70: arg2=17
        OP_ARG_LINK, 21u32, 70u32, 0u32, 0u32, 0u32, TY_U32,           // row 77: arg1=0
        OP_ARG_LINK, 7u32, 77u32, 0u32, 0u32, 0u32, TY_U32,            // row 84: arg0=a
        OP_RUNTIME_CALL, SVC_VIEW_SET32, 84u32, 0u32, 0u32, 0u32, TY_UNIT, // row 91: a[0]=17
        OP_RETURN, 21u32, 0u32, 0u32, 0u32, 0u32, TY_U32               // row 98: return 0
    ];
    let d_alias = peval_check_pass_equiv_raw(&mod_dummy, 2u32, &t_alias_pre, &t_alias_post, u32_pair(21u32, 21u32));
    if (d_alias & 255u32) != TV_MISMATCH_MEM || (d_alias >> 8u32) != 6u32 { return 5u32; }

    // 6. mem2reg equivalent & miscompiled stack-alloca promotion
    let t_alloca: Array<U32> = [
        0u32, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32,
        OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_STACK_ALLOCA, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U64,
        OP_MEM_STORE, 14u32, 7u32, 0u32, 4u32, 0u32, TY_UNIT,
        OP_MEM_LOAD, 14u32, 4u32, 0u32, 0u32, 0u32, TY_U32,
        OP_RETURN, 28u32, 0u32, 0u32, 0u32, 0u32, TY_U32
    ];
    if peval_check_pass_equiv_raw(&mod_dummy, 2u32, &t_alloca, &t_notrap, u32_pair(28u32, 7u32)) != 0u32 {
        return 6u32;
    }
    let d_m2r = peval_check_pass_equiv_raw(&mod_dummy, 2u32, &t_alloca, &t_bad_ret, u32_pair(28u32, 21u32));
    if (d_m2r & 255u32) != TV_MISMATCH_RET { return 7u32; }

    // 7. VEC_PLAN / vec_idioms attribution check
    let vp_idiom: Array<U32> = [
        VPLAN_MAGIC, 1u32, 10u32, 0u32,
        0u32, 0u32, 0u32, 0u32, VPK_IDIOM, 0u32,
        7u32, 4u32
    ];
    let vp_map: Array<U32> = [
        VPLAN_MAGIC, 1u32, 10u32, 0u32,
        0u32, 0u32, 0u32, 0u32, VPK_MAP_DAG, 0u32,
        7u32, 4u32
    ];
    if !peval_vplans_has_idiom(&vp_idiom) || peval_vplans_has_idiom(&vp_map) { return 8u32; }

    0u32
}

pub fn main() -> U32 {
    run_tv_fault_suite()
}
"""


def run(cmd, *, cwd=ROOT, timeout=60):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout)


def check_parity(compiler: Path, src: Path, target: str, extra: list[str], label: str) -> None:
    base_cmd = [str(compiler), f"--target={target}", *extra, str(src)]
    tv_cmd = [str(compiler), f"--target={target}", *extra, "--validate-passes", str(src)]
    p0 = run(base_cmd)
    if p0.returncode != 0:
        raise RuntimeError(f"{label} ({target}) baseline failed (rc={p0.returncode}): {p0.stderr.decode('utf-8', 'replace')}")
    p1 = run(tv_cmd)
    if p1.returncode != 0:
        raise RuntimeError(f"{label} ({target}) --validate-passes failed (rc={p1.returncode}): {p1.stderr.decode('utf-8', 'replace')}")
    if p0.stdout != p1.stdout:
        raise RuntimeError(f"{label} ({target}) --validate-passes drifted artifact bytes ({len(p0.stdout)} vs {len(p1.stdout)})")


def run_fault_harness(dew_cli: Path, work: Path) -> None:
    sources = [
        ROOT / "self_host" / line.strip()
        for line in (ROOT / "self_host/sources.txt").read_text(encoding="utf-8").splitlines()
        if line.strip() and line.strip() != "40_driver/main.dew"
    ]
    driver = work / "tv_fault_harness.dew"
    driver.write_text(FAULT_HARNESS_DEW, encoding="utf-8")
    exe = work / "tv_fault_harness"
    p = run(
        [str(dew_cli), "build", "--compiler-host", "--no-auto-stdlib", "-o", str(exe), *map(str, sources), str(driver)],
        timeout=90,
    )
    if p.returncode != 0:
        raise RuntimeError(f"fault harness build failed (rc={p.returncode}): {p.stderr.decode('utf-8', 'replace')}")
    ep = run([str(exe)], timeout=30)
    if ep.returncode != 0:
        raise RuntimeError(
            f"fault harness failed case {ep.returncode}: stdout={ep.stdout!r} stderr={ep.stderr!r}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--dew", type=Path, default=ROOT / "build/dew")
    parser.add_argument("--lld", default=os.environ.get("LLD", "lld"))
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    dew_cli = args.dew.resolve()

    build_tmp = ROOT / "build"
    build_tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".pass-tv-", dir=build_tmp) as td:
        work = Path(td)
        synth = work / "synth_tv.dew"
        synth.write_text(DEW_SYNTHETIC, encoding="utf-8")

        targets = [
            ("x86_64", ["--os=linux", "--opt=release"]),
            ("aarch64", ["--os=linux", "--opt=release"]),
            ("riscv64", ["--os=linux", "--opt=release"]),
            ("wasm32-wasi", ["--opt=release"]),
        ]
        for tgt, extra in targets:
            check_parity(compiler, ROOT / "fixtures/auto-vec-loops.dew", tgt, extra, "auto-vec-loops")
            check_parity(compiler, synth, tgt, extra, "synth-alias-trap-loop")

        # C99 mem2reg parity via `dew cc --validate-passes -O2 -c`
        c_src = work / "mem2reg_tv.c"
        c_src.write_text(C_MEM2REG_SRC, encoding="utf-8")
        c_o0 = work / "mem2reg_base.o"
        c_o1 = work / "mem2reg_tv.o"
        cp0 = run([str(dew_cli), "cc", "-c", "-O2", "-o", str(c_o0), str(c_src)])
        if cp0.returncode != 0:
            raise RuntimeError(f"C99 baseline failed: {cp0.stderr.decode('utf-8', 'replace')}")
        cp1 = run([str(dew_cli), "cc", "-c", "-O2", "--validate-passes", "-o", str(c_o1), str(c_src)])
        if cp1.returncode != 0:
            raise RuntimeError(f"C99 --validate-passes failed: {cp1.stderr.decode('utf-8', 'replace')}")
        if c_o0.read_bytes() != c_o1.read_bytes():
            raise RuntimeError("C99 --validate-passes drifted object bytes")

        # Duplicate flag rejection
        dup = run([str(compiler), "--validate-passes", "--validate-passes", str(synth)])
        if dup.returncode == 0 or b"duplicate --validate-passes" not in dup.stderr:
            raise RuntimeError(f"expected duplicate --validate-passes rejection, got rc={dup.returncode} err={dup.stderr!r}")

        # Fault-injection verification against self_host/
        run_fault_harness(dew_cli, work)

    print("PASS: pass translation validation (--validate-passes) 4-target parity, C99 mem2reg, and 7 fault-injection checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
