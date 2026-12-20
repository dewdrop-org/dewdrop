#!/usr/bin/env python3
"""Formal verification (`--prove`) end-to-end, optimizer-bridge, parity, and adversarial TCB checker."""

import argparse
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd, cwd=ROOT, check=True, env=None):
    return subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=check,
    )


def check_adversarial_tcb(dew_cli: Path, tmp: Path) -> None:
    """Hurdle 1: Feed adversarial forged PROOF_TAPE sequences directly into proof_check_tape."""
    harness = tmp / "tcb_forged_proof_check.dew"
    harness.write_text(
        """
type Words = &Array<U32>

fn module_info(m: Words) -> U32 { m[0] + m[1] }
fn compiler_phase(tag: U32) -> U32 { let _ = tag; 0 }
fn pure_instruction(op: U32) -> Bool { op >= 65 && op < 582 }
fn packed_mem_op(op: U32) -> Bool { op >= OP_PACKED_MEM_FIRST && op <= 594 }
fn native_effect_op(op: U32) -> Bool { op >= 600 && op <= OP_NATIVE_EFFECT_LAST }
fn append_zero_words(words: Words, count: U32) -> U32 {
    var i = 0u32;
    while i < count { words.push(0u32); i = i + 1; }
    0u32
}

fn pf_count(ptape: Words) -> U32 { ptape.length / PF_STRIDE }
fn pf_row_op(ptape: Words, step: U32) -> U32 { ptape[step * PF_STRIDE] }
fn pf_row_dst(ptape: Words, step: U32) -> U32 { ptape[step * PF_STRIDE + 1] }
fn pf_row_a1(ptape: Words, step: U32) -> U32 { ptape[step * PF_STRIDE + 2] }
fn pf_row_a2(ptape: Words, step: U32) -> U32 { ptape[step * PF_STRIDE + 3] }

fn mk_fact(ft: &Array<U32>, k: U32, tgt: U32, aux: U32, lo: U32, hi: U32) -> U32 {
    let id = ft.length / PFACT_REC_STRIDE;
    ft.push(k);
    ft.push(tgt);
    ft.push(aux);
    ft.push(lo);
    ft.push(hi);
    ft.push(0);
    id
}

fn push_step(pt: &Array<U32>, op: U32, dst: U32, a1: U32, a2: U32) -> Unit {
    pt.push(op);
    pt.push(dst);
    pt.push(a1);
    pt.push(a2);
}

fn mk_const_tape(tape: &Array<U32>, val: U32) -> U32 {
    // Minimal 7-word header + 1 OP_CONST row at row 7
    tape.push(0); tape.push(0); tape.push(0); tape.push(0);
    tape.push(0); tape.push(0); tape.push(0);
    let r = tape.length;
    tape.push(OP_CONST); tape.push(val); tape.push(0); tape.push(0);
    tape.push(0); tape.push(0); tape.push(TY_U32);
    r
}

fn run_case_valid(tape: Words, c42: U32, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_UINTERVAL, c42, 0, 42u32, 42u32);
    let f1 = mk_fact(&ft, PFACT_UINTERVAL, c42, 0, 0u32, 100u32);
    push_step(&pt, PF_CONST, f0, c42, U32_MAX);
    push_step(&pt, PF_WEAKEN, f1, f0, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f1, U32_MAX);
    if !proof_check_tape(&pt, &ft, 1u32, tape, err) { return 11u32; }
    0u32
}

fn run_case_forged_const(tape: Words, c42: U32, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_UINTERVAL, c42, 0, 99u32, 99u32);
    push_step(&pt, PF_CONST, f0, c42, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, tape, err) { return 12u32; }
    if err[0] != PCHK_ERR_BAD_CONST { return 13u32; }
    0u32
}

fn run_case_forged_weaken(tape: Words, c42: U32, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_UINTERVAL, c42, 0, 0u32, 100u32);
    let f1 = mk_fact(&ft, PFACT_UINTERVAL, c42, 0, 10u32, 50u32);
    push_step(&pt, PF_ASSUME_PRE, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_WEAKEN, f1, f0, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f1, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, tape, err) { return 14u32; }
    if err[0] != PCHK_ERR_BAD_WEAKEN { return 15u32; }
    0u32
}

fn run_case_forged_trans_mid(tape: Words, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LT, 7u32, 14u32, 0, 0);
    let f1 = mk_fact(&ft, PFACT_REL_LT, 21u32, 28u32, 0, 0);
    let f2 = mk_fact(&ft, PFACT_REL_LT, 7u32, 28u32, 0, 0);
    push_step(&pt, PF_ASSUME_PRE, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, f1, U32_MAX, U32_MAX);
    push_step(&pt, PF_REL_TRANS, f2, f0, f1);
    push_step(&pt, PF_DISCHARGE, 0u32, f2, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, tape, err) { return 16u32; }
    if err[0] != PCHK_ERR_BAD_TRANS { return 17u32; }
    0u32
}

fn run_case_undef_discharge(tape: Words, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LT, 7u32, 14u32, 0, 0);
    push_step(&pt, PF_DISCHARGE, 0u32, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, tape, err) { return 18u32; }
    if err[0] != PCHK_ERR_UNDEF_REF { return 19u32; }
    0u32
}

fn run_case_forged_induct(tape: Words, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, 7u32, 0, 0, 0);
    let f1 = mk_fact(&ft, PFACT_REL_EQ, 7u32, 0, 1, 0);
    let f2 = mk_fact(&ft, PFACT_REL_EQ, 7u32, 0, 2, 0);
    push_step(&pt, PF_ARITH_TRANSFER, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_LOOP_INDUCT, f2, f0, f1);
    push_step(&pt, PF_DISCHARGE, 0u32, f2, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, tape, err) { return 20u32; }
    if err[0] != PCHK_ERR_UNDEF_REF { return 21u32; }
    0u32
}

fn run_case_forged_measure(tape: Words, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LE, 7u32, 0, 0, 0);
    let f1 = mk_fact(&ft, PFACT_REL_LT, 7u32, 0, 0, 0);
    let f2 = mk_fact(&ft, PFACT_REL_LT, 7u32, 0, 1, 0);
    push_step(&pt, PF_ARITH_TRANSFER, f1, U32_MAX, U32_MAX);
    push_step(&pt, PF_MEASURE_DEC, f2, f0, f1);
    push_step(&pt, PF_DISCHARGE, 0u32, f2, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, tape, err) { return 22u32; }
    if err[0] != PCHK_ERR_UNDEF_REF { return 23u32; }
    0u32
}

fn run_case_unclosed_ob(tape: Words, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, 7u32, 0, 0, 0);
    push_step(&pt, PF_ASSUME_PRE, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 2u32, tape, err) { return 24u32; }
    if err[0] != PCHK_ERR_UNCLOSED_OB { return 25u32; }
    0u32
}

fn run_case_bad_op(tape: Words, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, 7u32, 0, 0, 0);
    push_step(&pt, 99u32, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, tape, err) { return 26u32; }
    if err[0] != PCHK_ERR_BAD_OP { return 27u32; }
    0u32
}

fn run_case_valid_trans(tape: Words, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LT, 7u32, 14u32, 0, 0);
    let f1 = mk_fact(&ft, PFACT_REL_LE, 14u32, 21u32, 0, 0);
    let f2 = mk_fact(&ft, PFACT_REL_LT, 7u32, 21u32, 0, 0);
    push_step(&pt, PF_ASSUME_PRE, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, f1, U32_MAX, U32_MAX);
    push_step(&pt, PF_REL_TRANS, f2, f0, f1);
    push_step(&pt, PF_DISCHARGE, 0u32, f2, U32_MAX);
    if !proof_check_tape(&pt, &ft, 1u32, tape, err) { return 28u32; }
    0u32
}

fn run_case_forged_trans_strong(tape: Words, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LE, 7u32, 14u32, 0, 0);
    let f1 = mk_fact(&ft, PFACT_REL_LE, 14u32, 21u32, 0, 0);
    let f2 = mk_fact(&ft, PFACT_REL_LT, 7u32, 21u32, 0, 0);
    push_step(&pt, PF_ASSUME_PRE, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, f1, U32_MAX, U32_MAX);
    push_step(&pt, PF_REL_TRANS, f2, f0, f1);
    push_step(&pt, PF_DISCHARGE, 0u32, f2, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, tape, err) { return 29u32; }
    if err[0] != PCHK_ERR_BAD_TRANS { return 30u32; }
    0u32
}

export fn main() -> U32 {
    let tape: Array<U32> = [];
    let c42 = mk_const_tape(&tape, 42u32);
    let err: Array<U32> = [0, 0];
    var r = run_case_valid(&tape, c42, &err); if r != 0 { return r; }
    r = run_case_forged_const(&tape, c42, &err); if r != 0 { return r; }
    r = run_case_forged_weaken(&tape, c42, &err); if r != 0 { return r; }
    r = run_case_forged_trans_mid(&tape, &err); if r != 0 { return r; }
    r = run_case_undef_discharge(&tape, &err); if r != 0 { return r; }
    r = run_case_forged_induct(&tape, &err); if r != 0 { return r; }
    r = run_case_forged_measure(&tape, &err); if r != 0 { return r; }
    r = run_case_unclosed_ob(&tape, &err); if r != 0 { return r; }
    r = run_case_bad_op(&tape, &err); if r != 0 { return r; }
    r = run_case_valid_trans(&tape, &err); if r != 0 { return r; }
    r = run_case_forged_trans_strong(&tape, &err); if r != 0 { return r; }
    0u32
}
"""
    )
    out_bin = tmp / "tcb_forged_proof_check"
    # Compile minimal 00_schema + proof_check + harness directly into a native binary
    sources = [
        str(ROOT / "self_host/00_schema/ir_opcodes.dew"),
        str(ROOT / "self_host/20_midend/proof_check.dew"),
        str(harness),
    ]
    res = run([str(dew_cli), "build", "-o", str(out_bin)] + sources, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"TCB harness build failed:\n{res.stderr}")
    ex = run([str(out_bin)], check=False)
    if ex.returncode != 0:
        raise RuntimeError(f"Adversarial TCB proof_check test failed with exit {ex.returncode}:\n{ex.stderr}")
    print("  [ok] adversarial TCB forged-proof-tape tests passed (11/11 valid & forged tapes verified)")


def check_positive_and_optimizer_parity(compiler: Path, dew_cli: Path, tmp: Path) -> None:
    suite = ROOT / "fixtures/formal/verified_suite.dew"

    # 1. Verify --prove --no-optimize vs --prove IR guard elision
    ir_noopt = run([str(dew_cli), "dump", "ir", "--guards", "--prove", "--no-optimize", str(suite)])
    ir_opt = run([str(dew_cli), "dump", "ir", "--guards", "--prove", str(suite)])

    if "guard.zero" not in ir_noopt.stdout:
        raise RuntimeError("expected guard.zero in --prove --no-optimize IR")
    if "guard.zero" in ir_opt.stdout:
        raise RuntimeError("expected guard.zero to be elided in --prove optimized IR")
    if ir_opt.stdout.count("guard.bounds") >= ir_noopt.stdout.count("guard.bounds"):
        raise RuntimeError(
            f"expected fewer guard.bounds under --prove optimization "
            f"(noopt={ir_noopt.stdout.count('guard.bounds')}, opt={ir_opt.stdout.count('guard.bounds')})"
        )

    # 2. Native execution parity: plain vs --prove --no-optimize vs --prove --opt=release
    bin_plain = tmp / "suite_plain"
    bin_noopt = tmp / "suite_noopt"
    bin_opt = tmp / "suite_opt"
    run([str(dew_cli), "build", "--opt=release", "-o", str(bin_plain), str(suite)])
    run([str(dew_cli), "build", "--no-optimize", "--prove", "-o", str(bin_noopt), str(suite)])
    run([str(dew_cli), "build", "--opt=release", "--prove", "-o", str(bin_opt), str(suite)])

    r_plain = run([str(bin_plain)], check=False).returncode
    r_noopt = run([str(bin_noopt)], check=False).returncode
    r_opt = run([str(bin_opt)], check=False).returncode
    expected = 20 + 22 + 60 + 6 + 10 + 20  # 138
    if (r_plain, r_noopt, r_opt) != (expected, expected, expected):
        raise RuntimeError(f"runtime parity mismatch: plain={r_plain}, noopt={r_noopt}, opt={r_opt}, expected={expected}")

    # 3. Release --debug-info=full .text byte-identity with --prove
    obj_rel = tmp / "suite_rel.o"
    obj_dbg = tmp / "suite_dbg.o"
    with obj_rel.open("wb") as f:
        subprocess.run([str(compiler), "--prove", "--target=x86_64", str(suite)], stdout=f, check=True)
    with obj_dbg.open("wb") as f:
        subprocess.run([str(compiler), "--prove", "--debug-info=full", "--target=x86_64", str(suite)], stdout=f, check=True)
    sec_rel = run(["objcopy", "-O", "binary", "--only-section=.text", str(obj_rel), str(tmp / "rel.text")])
    sec_dbg = run(["objcopy", "-O", "binary", "--only-section=.text", str(obj_dbg), str(tmp / "dbg.text")])
    _ = (sec_rel, sec_dbg)
    if (tmp / "rel.text").read_bytes() != (tmp / "dbg.text").read_bytes():
        raise RuntimeError("--prove --debug-info=full .text differs from --prove release .text!")

    print(
        f"  [ok] positive suite + optimizer bridge parity passed "
        f"(exit={expected}, guard.zero=1->0, guard.bounds={ir_noopt.stdout.count('guard.bounds')}->{ir_opt.stdout.count('guard.bounds')}, debug-info=full .text byte-identical)"
    )


def check_flag_off_byte_identity(compiler: Path, tmp: Path) -> None:
    plain = tmp / "plain_equiv.dew"
    annotated = tmp / "annotated_equiv.dew"
    plain.write_text(
        "fn clamp_add(a: U32, b: U32) -> U32 { a + b }\n"
        "export fn main() -> U32 { clamp_add(10u32, 20u32) }\n"
    )
    annotated.write_text(
        "fn clamp_add(a: U32, b: U32) -> U32 {\n"
        "    requires a <= 100u32\n"
        "    requires b <= 100u32\n"
        "    returns(t => t <= 200u32)\n"
        "    a + b\n"
        "}\n"
        "export fn main() -> U32 { clamp_add(10u32, 20u32) }\n"
    )
    for target_args in ([], ["--target=x86_64"]):
        o1 = subprocess.run([str(compiler)] + target_args + [str(plain)], stdout=subprocess.PIPE, check=True).stdout
        o2 = subprocess.run([str(compiler)] + target_args + [str(annotated)], stdout=subprocess.PIPE, check=True).stdout
        if o1 != o2:
            raise RuntimeError(f"flag-off byte-identity failed for target_args={target_args}")
    print("  [ok] flag-off byte-identity verified (wasm32 + x86_64)")


def check_negative_proofs(compiler: Path, tmp: Path) -> None:
    cases = [
        (
            "bad_returns_cex",
            "fn bad_add(a: U32, b: U32) -> U32 {\n"
            "    requires a <= 100u32\n"
            "    requires b <= 100u32\n"
            "    returns(t => t <= 50u32)\n"
            "    a + b\n"
            "}\n"
            "export fn main() -> U32 { bad_add(10u32, 20u32) }\n",
            ["[REFUTED]", "counterexample: arg0 =", "counterexample: arg1 ="],
        ),
        (
            "bad_call_requires",
            "fn need_small(x: U32) -> U32 {\n"
            "    requires x <= 100u32\n"
            "    x + 1u32\n"
            "}\n"
            "export fn main() -> U32 { need_small(500u32) }\n",
            ["[REFUTED]", "call requires"],
        ),
        (
            "bad_loop_decreases",
            "fn bad_loop(n: U32) -> U32 {\n"
            "    var i = 0u32;\n"
            "    while i < n {\n"
            "        decreases i\n"
            "        i = i + 1u32;\n"
            "    }\n"
            "    i\n"
            "}\n"
            "export fn main() -> U32 { bad_loop(5u32) }\n",
            ["decreases"],
        ),
        (
            "bad_loop_invariant",
            "fn bad_inv(n: U32) -> U32 {\n"
            "    var i = 10u32;\n"
            "    while i < n {\n"
            "        invariant i <= 5u32\n"
            "        i = i + 1u32;\n"
            "    }\n"
            "    i\n"
            "}\n"
            "export fn main() -> U32 { bad_inv(20u32) }\n",
            ["[REFUTED]", "invariant"],
        ),
        (
            "bad_concrete_proof_jit",
            "fn dbl(x: U32) -> U32 { x + x }\n"
            'proof "bad concrete" {\n'
            "    prove dbl(10u32) == 21u32\n"
            "}\n"
            "export fn main() -> U32 { dbl(10u32) }\n",
            ["[REFUTED]", "prove"],
        ),
    ]
    for name, src, expected_tokens in cases:
        p = tmp / f"{name}.dew"
        p.write_text(src)
        res = run([str(compiler), "--prove", "--target=x86_64", str(p)], check=False)
        if res.returncode != 4:
            raise RuntimeError(f"negative case {name} expected exit 4, got {res.returncode}:\n{res.stderr}")
        for tok in expected_tokens:
            if tok not in res.stderr:
                raise RuntimeError(f"negative case {name} missing {tok!r} in stderr:\n{res.stderr}")
    print(f"  [ok] negative proof cases passed ({len(cases)}/{len(cases)} exit 4 with expected diagnostics & counterexamples)")


def check_prover_regressions(compiler: Path, tmp: Path) -> None:
    """Verify soundness and precision regressions fixed while formally verifying self_host/."""
    pos = tmp / "prover_regressions_pos.dew"
    pos.write_text(
        """
fn min_u64(a: U64, b: U64) -> U64 {
    returns(m => m <= a && m <= b)
    if a < b { a } else { b }
}

fn max_u64(a: U64, b: U64) -> U64 {
    returns(m => m >= a && m >= b)
    if a > b { a } else { b }
}

fn classify_cse(x: U32, flag: Bool) -> Bool {
    if x == 10u32 { return true; }
    if x == 20u32 { return flag; }
    let z = if flag { 1u32 } else { 2u32 };
    z == 1u32 && x == 30u32
}

fn bounded_steps(xs: &Array<U32>) -> U32 {
    var i = 0u32;
    var acc = 0u32;
    while i < 64u32 && i < xs.length {
        invariant i <= 64u32
        decreases 64u32 - i
        acc = acc + xs[i];
        i = i + 1u32;
    }
    acc
}

fn helper_called_eagerly(x: U32) -> U32 {
    returns(r => r <= 15u32)
    x & 15u32
}

lemma bmc_stripped_param_lemma(x: U32) {
    requires x <= 15u32
    prove helper_called_eagerly(x) == x && helper_called_eagerly(x) <= 15u32
    by bmc(16)
}

proof "cross-block CSE const + select + min/max" {
    prove !classify_cse(99u32, false)
    prove classify_cse(10u32, false)
    prove classify_cse(20u32, true)
    prove !classify_cse(20u32, false)
    prove classify_cse(30u32, true)
    prove min_u64(10u64, 25u64) == 10u64
    prove max_u64(10u64, 25u64) == 25u64
}

export fn main() -> U32 {
    let arr: Array<U32> = [1u32, 2u32, 3u32];
    let _ = min_u64(1u64, 2u64);
    let _ = max_u64(1u64, 2u64);
    let _ = classify_cse(10u32, true);
    helper_called_eagerly(bounded_steps(&arr))
}
"""
    )
    res = subprocess.run(
        [str(compiler), "--prove", "--target=x86_64", str(pos)],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"prover regression positive suite failed (rc={res.returncode}):\n{res.stderr}")

    # Negative: multi-return soundness (one valid return + one invalid return MUST fail)
    neg_multi = tmp / "prover_neg_multi_return.dew"
    neg_multi.write_text(
        """
fn bad_multi_ret(x: U32) -> U32 {
    returns(r => r <= 10u32)
    if x == 0u32 { return 5u32; }
    99u32
}
export fn main() -> U32 { bad_multi_ret(1u32) }
"""
    )
    res_m = subprocess.run(
        [str(compiler), "--prove", "--target=x86_64", str(neg_multi)],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if res_m.returncode != 4:
        raise RuntimeError(f"multi-return soundness case expected exit 4, got {res_m.returncode}:\n{res_m.stderr}")

    # Negative: BMC lemma counterexample detection on false property
    neg_bmc = tmp / "prover_neg_bmc.dew"
    neg_bmc.write_text(
        """
lemma bad_bmc(x: U32) {
    requires x <= 10u32
    prove x != 7u32
    by bmc(16)
}
export fn main() -> U32 { 0u32 }
"""
    )
    res_b = subprocess.run(
        [str(compiler), "--prove", "--target=x86_64", str(neg_bmc)],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if res_b.returncode != 4 or "[REFUTED]" not in res_b.stderr:
        raise RuntimeError(f"BMC refutation case expected exit 4 + [REFUTED], got {res_b.returncode}:\n{res_b.stderr}")

    # Verify --prove-only emits 0 bytes on stdout and rejects invalid proofs with exit 4
    r_po_ok = subprocess.run(
        [str(compiler), "--prove-only", str(pos)],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if r_po_ok.returncode != 0 or len(r_po_ok.stdout) != 0:
        raise RuntimeError(
            f"--prove-only positive failed (rc={r_po_ok.returncode}, stdout_bytes={len(r_po_ok.stdout)}):\n"
            f"{r_po_ok.stderr.decode('utf-8', 'replace')}"
        )
    r_po_bad = subprocess.run(
        [str(compiler), "--prove-only", str(neg_bmc)],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if r_po_bad.returncode != 4 or "[REFUTED]" not in r_po_bad.stderr:
        raise RuntimeError(f"--prove-only negative expected exit 4 + [REFUTED], got rc={r_po_bad.returncode}:\n{r_po_bad.stderr}")

    print("  [ok] prover soundness & regression tests passed (min/max, CSE const, BMC, K-i decreases, multi-return, --prove-only)")


def check_self_host_prove(compiler: Path, tmp: Path) -> None:
    """Formally verify all 98 self_host/ compiler sources with `--prove` across x86_64 + wasm32."""
    manifest = ROOT / "self_host/sources.txt"
    rel_files = [
        line.strip()
        for line in manifest.read_text().splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    sources = [str(ROOT / "self_host" / rel) for rel in rel_files]

    # Audit: zero `assume` shortcuts anywhere in self_host/
    assume_re = re.compile(r"^\s*assume\b")
    for rel, src_path in zip(rel_files, sources):
        for lineno, line in enumerate(Path(src_path).read_text().splitlines(), 1):
            if assume_re.match(line):
                raise RuntimeError(f"forbidden `assume` shortcut in self_host/{rel}:{lineno}: {line.strip()}")

    t0 = time.monotonic()
    obj_rel = tmp / "self_host_prove_rel.o"
    with obj_rel.open("wb") as f:
        r_x86 = subprocess.run(
            [str(compiler), "--opt=release", "--prove", "--target=x86_64"] + sources,
            stdout=f,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
    if r_x86.returncode != 0:
        raise RuntimeError(f"self_host --prove --target=x86_64 failed (rc={r_x86.returncode}):\n{r_x86.stderr}")
    dt_x86 = time.monotonic() - t0

    t1 = time.monotonic()
    r_wasm = subprocess.run(
        [str(compiler), "--opt=release", "--prove"] + sources,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if r_wasm.returncode != 0:
        raise RuntimeError(f"self_host --prove (wasm32) failed (rc={r_wasm.returncode}):\n{r_wasm.stderr}")
    dt_wasm = time.monotonic() - t1

    # Verify --opt=release --prove --debug-info=full emits byte-identical .text to --opt=release --prove
    obj_dbg = tmp / "self_host_prove_dbg.o"
    with obj_dbg.open("wb") as f:
        r_dbg = subprocess.run(
            [str(compiler), "--opt=release", "--prove", "--debug-info=full", "--target=x86_64"] + sources,
            stdout=f,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
    if r_dbg.returncode != 0:
        raise RuntimeError(f"self_host --prove --debug-info=full failed (rc={r_dbg.returncode}):\n{r_dbg.stderr}")
    run(["objcopy", "-O", "binary", "--only-section=.text", str(obj_rel), str(tmp / "sh_rel.text")])
    run(["objcopy", "-O", "binary", "--only-section=.text", str(obj_dbg), str(tmp / "sh_dbg.text")])
    rel_bytes = (tmp / "sh_rel.text").read_bytes()
    dbg_bytes = (tmp / "sh_dbg.text").read_bytes()
    if rel_bytes != dbg_bytes:
        raise RuntimeError("self_host --prove --debug-info=full .text differs from --prove release .text!")

    print(
        f"  [ok] self_host --prove verified ({len(sources)} files, 0 assumes; "
        f"x86_64={dt_x86:.2f}s, wasm32={dt_wasm:.2f}s, debug-info=full .text={len(rel_bytes)} bytes identical)"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", default=str(ROOT / "build/dewdrop-dew"))
    ap.add_argument("--dew", default=str(ROOT / "build/dew"))
    ap.add_argument("--self-host-only", action="store_true")
    args = ap.parse_args()
    compiler = Path(args.compiler).resolve()
    dew_cli = Path(args.dew).resolve()

    print(f"Running formal verification (`--prove`) checks with {compiler}")
    with tempfile.TemporaryDirectory(dir=ROOT / "build", prefix="tmp_fv_") as td:
        tmp = Path(td)
        if not args.self_host_only:
            check_adversarial_tcb(dew_cli, tmp)
            check_positive_and_optimizer_parity(compiler, dew_cli, tmp)
            check_flag_off_byte_identity(compiler, tmp)
            check_negative_proofs(compiler, tmp)
            check_prover_regressions(compiler, tmp)
        check_self_host_prove(compiler, tmp)
    print("All formal verification (`--prove`) checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
