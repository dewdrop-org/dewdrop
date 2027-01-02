#!/usr/bin/env python3
"""Formal verification (`--prove`) end-to-end, optimizer-bridge, parity, and adversarial TCB checker."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
from check_common import strip_comments_and_strings  # noqa: E402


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


def _objcopy_bin() -> str:
    env_bin = os.environ.get("LLVM_OBJCOPY")
    if env_bin:
        resolved = shutil.which(env_bin) or (env_bin if Path(env_bin).is_file() else None)
        if resolved:
            return resolved
        raise RuntimeError(f"LLVM_OBJCOPY={env_bin!r} not found")
    found = shutil.which("llvm-objcopy")
    if not found:
        raise RuntimeError("llvm-objcopy not found on PATH (set LLVM_OBJCOPY or install llvm)")
    return found


def _objdump_bin() -> str:
    env_bin = os.environ.get("LLVM_OBJDUMP") or os.environ.get("OBJDUMP")
    if env_bin:
        resolved = shutil.which(env_bin) or (env_bin if Path(env_bin).is_file() else None)
        if resolved:
            return resolved
        raise RuntimeError(f"LLVM_OBJDUMP/OBJDUMP={env_bin!r} not found")
    found = shutil.which("llvm-objdump")
    if not found:
        raise RuntimeError("llvm-objdump not found on PATH (set LLVM_OBJDUMP/OBJDUMP or install llvm)")
    return found


_ASSUME_KW_RE = re.compile(r"\bassume\b")


def assert_no_assume_statements(src_path: Path, rel_label: str) -> None:
    """Reject any `assume` statement anywhere in Dew source (including inline `{ assume ... }`)."""
    # Split strictly on `\n` (never `str.splitlines()`, which splits on `\x0c`/`\x0b`/`\u2028`
    # inside valid Dew string literals and would desynchronize line numbers or allow bypasses).
    raw_text = src_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    raw_lines = raw_text.split("\n")
    stripped_lines = strip_comments_and_strings(raw_text).split("\n")
    for lineno, (sline, rline) in enumerate(zip(stripped_lines, raw_lines), 1):
        if _ASSUME_KW_RE.search(sline):
            raise RuntimeError(f"forbidden `assume` shortcut in {rel_label}:{lineno}: {rline.strip()}")


_TCB_PROOF_CHECK_SOURCES = [
    str(ROOT / "self_host/00_schema/host_abi.dew"),
    str(ROOT / "self_host/00_schema/ir_opcodes.dew"),
    str(ROOT / "self_host/00_schema/module_table.dew"),
    str(ROOT / "self_host/00_schema/native_bytes.dew"),
    str(ROOT / "self_host/00_schema/tape_core.dew"),
    str(ROOT / "self_host/00_schema/instruction_tape.dew"),
    str(ROOT / "self_host/00_schema/eval_semantics.dew"),
    str(ROOT / "self_host/20_midend/proof_check.dew"),
]


_TCB_HARNESS_PREAMBLE = """
fn eval_kind_from_ty(ty: U32) -> U32 {
    if ty == TY_BOOL { return 1u32; }
    if ty == TY_U8 { return 2u32; }
    if ty == TY_I32 || ty == TY_ISIZE32 { return 3u32; }
    if ty == TY_U32 || ty == TY_USIZE32 { return 4u32; }
    if ty == TY_I64 || ty == TY_ISIZE64 { return 5u32; }
    if ty == TY_U64 || ty == TY_USIZE64 { return 6u32; }
    if ty == TY_F32 { return 10u32; }
    if ty == TY_F64 { return 11u32; }
    if ty == TY_I8 { return 13u32; }
    if ty == TY_I16 { return 14u32; }
    if ty == TY_U16 { return 15u32; }
    0u32
}

fn tcb_push_row(tape: &InstructionTape, op: U32, a: U32, b: U32, c: U32, d: U32, e: U32, w6: U32) -> U32 {
    let is_nonval = op == OP_BRANCH || op == OP_EDGE || op == OP_EDGE_MOVE || op == OP_BLOCK ||
        op == OP_DEBUG || op == OP_BINDING || op == OP_MUTABLE_SNAPSHOT || op == OP_LOOP_CONTEXT ||
        op == OP_TAG_FACT || op == OP_RANGE_FACT || op == OP_RANGE_SCOPE || op == OP_PATTERN_STATE ||
        op == OP_GENERIC_BINDINGS || op == OP_OBJECT_STORE || op == OP_OBJECT_REGION;
    let is_p6_imm = op == OP_SELECT || op == OP_BYTES_COUNT || op == OP_VEC_REPLACE || op == OP_VEC_SHUFFLE;
    let p6 = if is_nonval { w6 } else if is_p6_imm { c } else { 0u32 };
    let ity = if is_nonval { TY_VOID } else { w6 };
    tape.push_item(u32_pair(op, a), u32_pair(b, c), u32_pair(d, e), u32_pair(p6, ity))
}

fn mk_fact(ft: &Array<U32>, k: U32, tgt: U32, aux: U32, lo: U32, hi: U32) -> U32 {
    let id = ft.length / PFACT_REC_STRIDE;
    ft.push(k);
    ft.push(tgt);
    ft.push(aux);
    ft.push(lo);
    ft.push(hi);
    ft.push(0u32);
    id
}

fn push_step(pt: &Array<U32>, op: U32, dst: U32, a1: U32, a2: U32) -> Unit {
    pt.push(op);
    pt.push(dst);
    pt.push(a1);
    pt.push(a2);
}
"""


def check_adversarial_tcb(dew_cli: Path, tmp: Path) -> None:
    """Hurdle 1: Feed adversarial forged PROOF_TAPE sequences directly into proof_check_tape."""
    harness = tmp / "tcb_forged_proof_check.dew"
    harness.write_text(
        _TCB_HARNESS_PREAMBLE
        + """
fn mk_const_tape(tape: &InstructionTape, val: U32) -> U32 {
    tcb_push_row(tape, OP_CONST, val, 0u32, 0u32, 0u32, 0u32, TY_U32)
}

fn run_case_valid(tape: &InstructionTape, c42: U32, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_UINTERVAL, c42, 0, 42u32, 42u32);
    let f1 = mk_fact(&ft, PFACT_UINTERVAL, c42, 0, 0u32, 100u32);
    push_step(&pt, PF_CONST, f0, c42, U32_MAX);
    push_step(&pt, PF_WEAKEN, f1, f0, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f1, U32_MAX);
    if !proof_check_tape(&pt, &ft, 1u32, tape, err) { return 11u32; }
    if err[0] != PCHK_OK { return 111u32; }
    0u32
}

fn run_case_forged_const(tape: &InstructionTape, c42: U32, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_UINTERVAL, c42, 0, 99u32, 99u32);
    push_step(&pt, PF_CONST, f0, c42, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, tape, err) { return 12u32; }
    if err[0] != PCHK_ERR_BAD_CONST { return 13u32; }
    0u32
}

fn run_case_forged_weaken(tape: &InstructionTape, c42: U32, err: Words) -> U32 {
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

fn run_case_forged_trans_mid(tape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LT, 2u32, 3u32, 0, 0);
    let f1 = mk_fact(&ft, PFACT_REL_LT, 4u32, 5u32, 0, 0);
    let f2 = mk_fact(&ft, PFACT_REL_LT, 2u32, 5u32, 0, 0);
    push_step(&pt, PF_ASSUME_PRE, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, f1, U32_MAX, U32_MAX);
    push_step(&pt, PF_REL_TRANS, f2, f0, f1);
    push_step(&pt, PF_DISCHARGE, 0u32, f2, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, tape, err) { return 16u32; }
    if err[0] != PCHK_ERR_BAD_TRANS { return 17u32; }
    0u32
}

fn run_case_undef_discharge(tape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LT, 2u32, 3u32, 0, 0);
    push_step(&pt, PF_DISCHARGE, 0u32, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, tape, err) { return 18u32; }
    if err[0] != PCHK_ERR_UNDEF_REF { return 19u32; }
    0u32
}

fn run_case_forged_induct(tape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, 2u32, 0, 0, 0);
    let f1 = mk_fact(&ft, PFACT_REL_EQ, 2u32, 0, 1, 0);
    let f2 = mk_fact(&ft, PFACT_REL_EQ, 2u32, 0, 2, 0);
    push_step(&pt, PF_ARITH_TRANSFER, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_LOOP_INDUCT, f2, f0, f1);
    push_step(&pt, PF_DISCHARGE, 0u32, f2, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, tape, err) { return 20u32; }
    if err[0] != PCHK_ERR_UNDEF_REF { return 21u32; }
    0u32
}

fn run_case_forged_measure(tape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LE, 2u32, 0, 0, 0);
    let f1 = mk_fact(&ft, PFACT_REL_LT, 2u32, 0, 0, 0);
    let f2 = mk_fact(&ft, PFACT_REL_LT, 2u32, 0, 1, 0);
    push_step(&pt, PF_ARITH_TRANSFER, f1, U32_MAX, U32_MAX);
    push_step(&pt, PF_MEASURE_DEC, f2, f0, f1);
    push_step(&pt, PF_DISCHARGE, 0u32, f2, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, tape, err) { return 22u32; }
    if err[0] != PCHK_ERR_UNDEF_REF { return 23u32; }
    0u32
}

fn run_case_unclosed_ob(tape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, 2u32, 0, 0, 0);
    push_step(&pt, PF_ASSUME_PRE, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 2u32, tape, err) { return 24u32; }
    if err[0] != PCHK_ERR_UNCLOSED_OB { return 25u32; }
    0u32
}

fn run_case_bad_op(tape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, 2u32, 0, 0, 0);
    push_step(&pt, 99u32, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, tape, err) { return 26u32; }
    if err[0] != PCHK_ERR_BAD_OP { return 27u32; }
    0u32
}

fn run_case_valid_trans(tape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LT, 2u32, 3u32, 0, 0);
    let f1 = mk_fact(&ft, PFACT_REL_LE, 3u32, 4u32, 0, 0);
    let f2 = mk_fact(&ft, PFACT_REL_LT, 2u32, 4u32, 0, 0);
    push_step(&pt, PF_ASSUME_PRE, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, f1, U32_MAX, U32_MAX);
    push_step(&pt, PF_REL_TRANS, f2, f0, f1);
    push_step(&pt, PF_DISCHARGE, 0u32, f2, U32_MAX);
    if !proof_check_tape(&pt, &ft, 1u32, tape, err) { return 28u32; }
    if err[0] != PCHK_OK { return 128u32; }
    0u32
}

fn run_case_forged_trans_strong(tape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LE, 2u32, 3u32, 0, 0);
    let f1 = mk_fact(&ft, PFACT_REL_LE, 3u32, 4u32, 0, 0);
    let f2 = mk_fact(&ft, PFACT_REL_LT, 2u32, 4u32, 0, 0);
    push_step(&pt, PF_ASSUME_PRE, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, f1, U32_MAX, U32_MAX);
    push_step(&pt, PF_REL_TRANS, f2, f0, f1);
    push_step(&pt, PF_DISCHARGE, 0u32, f2, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, tape, err) { return 29u32; }
    if err[0] != PCHK_ERR_BAD_TRANS { return 30u32; }
    0u32
}

fn mk_arith_tape(tape: &InstructionTape) -> U32 {
    // n2=OP_PARAM(0), n3=OP_CONST(42), n4=OP_I32_ADD(n3,n3), n5=OP_CONST(U32_MAX), n6=OP_I32_ADD(n5,n3)
    let r_p0 = tcb_push_row(tape, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32);
    let r_c42 = tcb_push_row(tape, OP_CONST, 42u32, 0u32, 0u32, 0u32, 0u32, TY_U32);
    let r_add = tcb_push_row(tape, OP_I32_ADD, r_c42, r_c42, 0u32, 0u32, 0u32, TY_U32);
    let r_cmax = tcb_push_row(tape, OP_CONST, U32_MAX, 0u32, 0u32, 0u32, 0u32, TY_U32);
    let r_ovf = tcb_push_row(tape, OP_I32_ADD, r_cmax, r_c42, 0u32, 0u32, 0u32, TY_U32);
    let _ = (r_p0, r_add, r_ovf);
    r_c42
}

fn run_case_forged_const_nonconst(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_UINTERVAL, 2u32, 0, 42u32, 42u32);
    push_step(&pt, PF_CONST, f0, 2u32, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, atape, err) { return 31u32; }
    if err[0] != PCHK_ERR_BAD_CONST { return 32u32; }
    0u32
}

fn run_case_forged_const_badkind(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LT, 3u32, 2u32, 0, 0);
    push_step(&pt, PF_CONST, f0, 3u32, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, atape, err) { return 33u32; }
    if err[0] != PCHK_ERR_BAD_CONST { return 34u32; }
    0u32
}

fn run_case_forged_const_misaligned(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_UINTERVAL, 1u32, 0, 0u32, 0u32);
    push_step(&pt, PF_CONST, f0, 1u32, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, atape, err) { return 35u32; }
    if err[0] != PCHK_ERR_BAD_CONST { return 36u32; }
    0u32
}

fn run_case_forged_discharge_nowitness(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    push_step(&pt, PF_DISCHARGE, 0u32, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, atape, err) { return 37u32; }
    if err[0] != PCHK_ERR_UNDEF_REF { return 38u32; }
    0u32
}

fn run_case_forged_weaken_rel_swap(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LT, 2u32, 3u32, 0, 0);
    let f1 = mk_fact(&ft, PFACT_REL_LT, 3u32, 2u32, 0, 0);
    push_step(&pt, PF_ASSUME_PRE, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_WEAKEN, f1, f0, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f1, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, atape, err) { return 39u32; }
    if err[0] != PCHK_ERR_BAD_WEAKEN { return 40u32; }
    0u32
}

fn run_case_forged_join_narrow(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_UINTERVAL, 2u32, 0, 0u32, 10u32);
    let f1 = mk_fact(&ft, PFACT_UINTERVAL, 2u32, 0, 20u32, 30u32);
    let f2 = mk_fact(&ft, PFACT_UINTERVAL, 2u32, 0, 5u32, 25u32);
    push_step(&pt, PF_ASSUME_PRE, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, f1, U32_MAX, U32_MAX);
    push_step(&pt, PF_JOIN, f2, f0, f1);
    push_step(&pt, PF_DISCHARGE, 0u32, f2, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, atape, err) { return 41u32; }
    if err[0] != PCHK_ERR_BAD_JOIN { return 42u32; }
    0u32
}

fn run_case_forged_arith_noprem(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_UINTERVAL, 4u32, 0, 0u32, 0u32);
    push_step(&pt, PF_ARITH_TRANSFER, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, atape, err) { return 43u32; }
    if err[0] != PCHK_ERR_BAD_ARITH { return 44u32; }
    0u32
}

fn run_case_unary_bitcount_kcore(err: Words) -> U32 {
    let t_clz = InstructionTape::new();
    let _ = tcb_push_row(&t_clz, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t_clz, OP_I32_CLZ, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    // 1. Valid CLZ [0..32] for full U32 input.
    let ft1: Array<U32> = [];
    let pt1: Array<U32> = [];
    let p0 = mk_fact(&ft1, PFACT_UINTERVAL, 2u32, 0u32, 0u32, U32_MAX);
    let r0 = mk_fact(&ft1, PFACT_UINTERVAL, 3u32, 0u32, 0u32, 32u32);
    push_step(&pt1, PF_ASSUME_PRE, p0, U32_MAX, U32_MAX);
    push_step(&pt1, PF_ARITH_TRANSFER, r0, p0, U32_MAX);
    push_step(&pt1, PF_DISCHARGE, 0u32, r0, U32_MAX);
    if !proof_check_tape(&pt1, &ft1, 1u32, &t_clz, err) || err[0] != PCHK_OK { return 241u32; }
    // 2. Forged CLZ [0..31] when input can be 0 MUST fail with PCHK_ERR_BAD_ARITH.
    let ft2: Array<U32> = [];
    let pt2: Array<U32> = [];
    let p1 = mk_fact(&ft2, PFACT_UINTERVAL, 2u32, 0u32, 0u32, U32_MAX);
    let r1 = mk_fact(&ft2, PFACT_UINTERVAL, 3u32, 0u32, 0u32, 31u32);
    push_step(&pt2, PF_ASSUME_PRE, p1, U32_MAX, U32_MAX);
    push_step(&pt2, PF_ARITH_TRANSFER, r1, p1, U32_MAX);
    push_step(&pt2, PF_DISCHARGE, 0u32, r1, U32_MAX);
    if proof_check_tape(&pt2, &ft2, 1u32, &t_clz, err) || err[0] != PCHK_ERR_BAD_ARITH { return 242u32; }
    // 3. Valid CLZ [0..31] when input is [1..U32_MAX].
    let ft3: Array<U32> = [];
    let pt3: Array<U32> = [];
    let p2 = mk_fact(&ft3, PFACT_UINTERVAL, 2u32, 0u32, 1u32, U32_MAX);
    let r2 = mk_fact(&ft3, PFACT_UINTERVAL, 3u32, 0u32, 0u32, 31u32);
    push_step(&pt3, PF_ASSUME_PRE, p2, U32_MAX, U32_MAX);
    push_step(&pt3, PF_ARITH_TRANSFER, r2, p2, U32_MAX);
    push_step(&pt3, PF_DISCHARGE, 0u32, r2, U32_MAX);
    if !proof_check_tape(&pt3, &ft3, 1u32, &t_clz, err) || err[0] != PCHK_OK { return 243u32; }
    // 4. Forged POPCNT [1..32] when input can be 0 MUST fail with PCHK_ERR_BAD_ARITH.
    let t_pop = InstructionTape::new();
    let _ = tcb_push_row(&t_pop, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t_pop, OP_I32_POPCNT, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let ft4: Array<U32> = [];
    let pt4: Array<U32> = [];
    let p3 = mk_fact(&ft4, PFACT_UINTERVAL, 2u32, 0u32, 0u32, U32_MAX);
    let r3 = mk_fact(&ft4, PFACT_UINTERVAL, 3u32, 0u32, 1u32, 32u32);
    push_step(&pt4, PF_ASSUME_PRE, p3, U32_MAX, U32_MAX);
    push_step(&pt4, PF_ARITH_TRANSFER, r3, p3, U32_MAX);
    push_step(&pt4, PF_DISCHARGE, 0u32, r3, U32_MAX);
    if proof_check_tape(&pt4, &ft4, 1u32, &t_pop, err) || err[0] != PCHK_ERR_BAD_ARITH { return 244u32; }
    // 5. Forged CTZ [0..31] when input can be 0 MUST fail with PCHK_ERR_BAD_ARITH.
    let t_ctz = InstructionTape::new();
    let _ = tcb_push_row(&t_ctz, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t_ctz, OP_I32_CTZ, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    if proof_check_tape(&pt2, &ft2, 1u32, &t_ctz, err) || err[0] != PCHK_ERR_BAD_ARITH { return 245u32; }
    0u32
}

fn run_case_forged_arith_tight(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_UINTERVAL, 3u32, 0, 42u32, 42u32);
    let f1 = mk_fact(&ft, PFACT_UINTERVAL, 4u32, 0, 0u32, 80u32);
    push_step(&pt, PF_CONST, f0, 3u32, U32_MAX);
    push_step(&pt, PF_ARITH_TRANSFER, f1, f0, f0);
    push_step(&pt, PF_DISCHARGE, 0u32, f1, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, atape, err) { return 45u32; }
    if err[0] != PCHK_ERR_BAD_ARITH { return 46u32; }
    0u32
}

fn run_case_forged_arith_overflow(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_UINTERVAL, 5u32, 0, U32_MAX, U32_MAX);
    let f1 = mk_fact(&ft, PFACT_UINTERVAL, 3u32, 0, 42u32, 42u32);
    let f2 = mk_fact(&ft, PFACT_UINTERVAL, 6u32, 0, 0u32, 100u32);
    push_step(&pt, PF_CONST, f0, 5u32, U32_MAX);
    push_step(&pt, PF_CONST, f1, 3u32, U32_MAX);
    push_step(&pt, PF_ARITH_TRANSFER, f2, f0, f1);
    push_step(&pt, PF_DISCHARGE, 0u32, f2, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, atape, err) { return 47u32; }
    if err[0] != PCHK_ERR_BAD_ARITH { return 48u32; }
    0u32
}

fn run_case_forged_induct_phase(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_base = mk_fact(&ft, PFACT_REL_EQ, 2u32, 0u32, 0u32, 0u32);
    let f_inv = mk_fact(&ft, PFACT_REL_EQ, 2u32, 0u32, 2u32, 0u32);
    push_step(&pt, PF_ARITH_TRANSFER, f_base, U32_MAX, U32_MAX);
    push_step(&pt, PF_LOOP_INDUCT, f_inv, f_base, f_base);
    push_step(&pt, PF_DISCHARGE, 0u32, f_inv, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, atape, err) { return 49u32; }
    if err[0] != PCHK_ERR_BAD_INDUCT { return 50u32; }
    0u32
}

fn run_case_forged_measure_no_lt(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_lb = mk_fact(&ft, PFACT_REL_LE, 2u32, 0u32, 0u32, 0u32);
    let f_not_lt = mk_fact(&ft, PFACT_REL_LE, 2u32, 0u32, 0u32, 0u32);
    let f_term = mk_fact(&ft, PFACT_REL_LT, 2u32, 0u32, 1u32, 0u32);
    push_step(&pt, PF_ARITH_TRANSFER, f_lb, U32_MAX, U32_MAX);
    push_step(&pt, PF_ARITH_TRANSFER, f_not_lt, U32_MAX, U32_MAX);
    push_step(&pt, PF_MEASURE_DEC, f_term, f_lb, f_not_lt);
    push_step(&pt, PF_DISCHARGE, 0u32, f_term, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, atape, err) { return 51u32; }
    if err[0] != PCHK_ERR_BAD_MEASURE { return 52u32; }
    0u32
}

fn run_case_forged_empty_interval(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_UINTERVAL, 2u32, 0, 100u32, 10u32);
    push_step(&pt, PF_ASSUME_PRE, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, atape, err) { return 53u32; }
    if err[0] != PCHK_ERR_MALFORMED_FACT { return 54u32; }
    0u32
}

fn run_case_valid_kcore_chain(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_UINTERVAL, 3u32, 0, 42u32, 42u32);
    let f1 = mk_fact(&ft, PFACT_UINTERVAL, 4u32, 0, 84u32, 84u32);
    let f1b = mk_fact(&ft, PFACT_UINTERVAL, 4u32, 0, 42u32, 84u32);
    let f2 = mk_fact(&ft, PFACT_UINTERVAL, 4u32, 0, 42u32, 84u32);
    let f3 = mk_fact(&ft, PFACT_UINTERVAL, 4u32, 0, 0u32, 100u32);
    push_step(&pt, PF_CONST, f0, 3u32, U32_MAX);
    push_step(&pt, PF_ARITH_TRANSFER, f1, f0, f0);
    push_step(&pt, PF_WEAKEN, f1b, f1, U32_MAX);
    push_step(&pt, PF_JOIN, f2, f1, f1b);
    push_step(&pt, PF_WEAKEN, f3, f2, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f3, U32_MAX);
    if !proof_check_tape(&pt, &ft, 1u32, atape, err) { return 55u32; }
    if err[0] != PCHK_OK { return 56u32; }
    0u32
}

fn run_case_bad_shape_pt(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [PF_CONST, 0u32];
    if proof_check_tape(&pt, &ft, 0u32, atape, err) { return 57u32; }
    if err[0] != PCHK_ERR_BAD_SHAPE { return 58u32; }
    0u32
}

fn run_case_bad_shape_ft(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [PFACT_UINTERVAL, 7u32];
    let pt: Array<U32> = [];
    if proof_check_tape(&pt, &ft, 0u32, atape, err) { return 59u32; }
    if err[0] != PCHK_ERR_BAD_SHAPE { return 60u32; }
    0u32
}

fn run_case_bad_dst(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let _ = mk_fact(&ft, PFACT_UINTERVAL, 3u32, 0, 42u32, 42u32);
    push_step(&pt, PF_CONST, 9u32, 3u32, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, atape, err) { return 61u32; }
    if err[0] != PCHK_ERR_BAD_DST { return 62u32; }
    0u32
}

fn run_case_bad_ob_oob(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_UINTERVAL, 3u32, 0, 42u32, 42u32);
    push_step(&pt, PF_CONST, f0, 3u32, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 1u32, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, atape, err) { return 63u32; }
    if err[0] != PCHK_ERR_BAD_OB { return 64u32; }
    0u32
}

fn run_case_bad_ob_double_discharge(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_UINTERVAL, 3u32, 0, 42u32, 42u32);
    push_step(&pt, PF_CONST, f0, 3u32, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f0, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, atape, err) { return 65u32; }
    if err[0] != PCHK_ERR_BAD_OB { return 66u32; }
    0u32
}

fn run_case_budget_obs(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    if proof_check_tape(&pt, &ft, 70000u32, atape, err) { return 67u32; }
    if err[0] != PCHK_ERR_BUDGET { return 68u32; }
    0u32
}

fn run_case_forged_join_diff_tgt(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_UINTERVAL, 2u32, 0, 10u32, 10u32);
    let f1 = mk_fact(&ft, PFACT_UINTERVAL, 3u32, 0, 42u32, 42u32);
    let f2 = mk_fact(&ft, PFACT_UINTERVAL, 2u32, 0, 10u32, 42u32);
    push_step(&pt, PF_ASSUME_PRE, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_CONST, f1, 3u32, U32_MAX);
    push_step(&pt, PF_JOIN, f2, f0, f1);
    push_step(&pt, PF_DISCHARGE, 0u32, f2, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, atape, err) { return 69u32; }
    if err[0] != PCHK_ERR_BAD_JOIN { return 70u32; }
    0u32
}

fn run_case_forged_induct_non_eq(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_base = mk_fact(&ft, PFACT_UINTERVAL, 3u32, 0u32, 42u32, 42u32);
    let f_step = mk_fact(&ft, PFACT_UINTERVAL, 3u32, 0u32, 1u32, 100u32);
    let f_inv = mk_fact(&ft, PFACT_UINTERVAL, 3u32, 0u32, 2u32, 2u32);
    push_step(&pt, PF_CONST, f_base, 3u32, U32_MAX);
    push_step(&pt, PF_WEAKEN, f_step, f_base, U32_MAX);
    push_step(&pt, PF_LOOP_INDUCT, f_inv, f_base, f_step);
    push_step(&pt, PF_DISCHARGE, 0u32, f_inv, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, atape, err) { return 71u32; }
    if err[0] != PCHK_ERR_BAD_INDUCT { return 72u32; }
    0u32
}

fn run_case_forged_const_bad_types(err: Words) -> U32 {
    let t = InstructionTape::new();
    // n2: TY_F32, n3: TY_I64, n4: TY_BOOL with 2, n5: TY_I8 with 255
    let _ = tcb_push_row(&t, OP_CONST, 0x3F80_0000u32, 0u32, 0u32, 0u32, 0u32, TY_F32);
    let _ = tcb_push_row(&t, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_I64);
    let _ = tcb_push_row(&t, OP_CONST, 2u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL);
    let _ = tcb_push_row(&t, OP_CONST, 255u32, 0u32, 0u32, 0u32, 0u32, TY_I8);
    // Reject TY_F32
    let ft0: Array<U32> = []; let pt0: Array<U32> = [];
    let f0 = mk_fact(&ft0, PFACT_UINTERVAL, 2u32, 0, 0x3F80_0000u32, 0x3F80_0000u32);
    push_step(&pt0, PF_CONST, f0, 2u32, U32_MAX);
    if proof_check_tape(&pt0, &ft0, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_CONST { return 73u32; }
    // Reject TY_I64 as 32-bit PFACT_SINTERVAL
    let ft1: Array<U32> = []; let pt1: Array<U32> = [];
    let f1 = mk_fact(&ft1, PFACT_SINTERVAL, 3u32, 0, 1u32, 1u32);
    push_step(&pt1, PF_CONST, f1, 3u32, U32_MAX);
    if proof_check_tape(&pt1, &ft1, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_CONST { return 74u32; }
    // Reject TY_BOOL with imm=2
    let ft2: Array<U32> = []; let pt2: Array<U32> = [];
    let f2 = mk_fact(&ft2, PFACT_UINTERVAL, 4u32, 0, 2u32, 2u32);
    push_step(&pt2, PF_CONST, f2, 4u32, U32_MAX);
    if proof_check_tape(&pt2, &ft2, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_CONST { return 75u32; }
    // Reject TY_I8(255) claimed as +255 instead of -1 (0xFFFF_FFFF)
    let ft3: Array<U32> = []; let pt3: Array<U32> = [];
    let f3 = mk_fact(&ft3, PFACT_SINTERVAL, 5u32, 0, 255u32, 255u32);
    push_step(&pt3, PF_CONST, f3, 5u32, U32_MAX);
    if proof_check_tape(&pt3, &ft3, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_CONST { return 76u32; }
    0u32
}

fn run_case_forged_const_row_wrap(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_UINTERVAL, 0xFFFF_FFFCu32, 0, 0u32, 0u32);
    push_step(&pt, PF_CONST, f0, 0xFFFF_FFFCu32, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, atape, err) { return 77u32; }
    if err[0] != PCHK_ERR_BAD_CONST { return 78u32; }
    0u32
}

fn run_case_forged_rel_irrefl(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LT, 2u32, 2u32, 0, 0);
    push_step(&pt, PF_REL_INTRO, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, atape, err) { return 79u32; }
    if err[0] != PCHK_ERR_MALFORMED_FACT { return 80u32; }
    0u32
}

fn run_case_forged_sinterval_wrap(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_SINTERVAL, 2u32, 0, 1u32, 0xFFFF_FFFFu32);
    push_step(&pt, PF_ASSUME_PRE, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, atape, err) { return 81u32; }
    if err[0] != PCHK_ERR_MALFORMED_FACT { return 82u32; }
    0u32
}

fn run_case_forged_arith_swapped(err: Words) -> U32 {
    let t = InstructionTape::new();
    let c10 = tcb_push_row(&t, OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32);
    let c3 = tcb_push_row(&t, OP_CONST, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32);
    let sub = tcb_push_row(&t, OP_I32_SUB, c10, c3, 0u32, 0u32, 0u32, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_a = mk_fact(&ft, PFACT_UINTERVAL, c10, 0, 10u32, 10u32);
    let f_b = mk_fact(&ft, PFACT_UINTERVAL, c3, 0, 3u32, 3u32);
    let f_sub = mk_fact(&ft, PFACT_UINTERVAL, sub, 0, 0u32, 0xFFFF_FFFFu32);
    push_step(&pt, PF_CONST, f_a, c10, U32_MAX);
    push_step(&pt, PF_CONST, f_b, c3, U32_MAX);
    // Swapped premise order (f_b, f_a) must be rejected!
    push_step(&pt, PF_ARITH_TRANSFER, f_sub, f_b, f_a);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) { return 83u32; }
    if err[0] != PCHK_ERR_BAD_ARITH { return 84u32; }
    0u32
}

fn run_case_forged_arith_div0(err: Words) -> U32 {
    let t = InstructionTape::new();
    let c10 = tcb_push_row(&t, OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32);
    let p0 = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32);
    let dv = tcb_push_row(&t, OP_I32_DIV_U, c10, p0, 0u32, 0u32, 0u32, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_a = mk_fact(&ft, PFACT_UINTERVAL, c10, 0, 10u32, 10u32);
    let f_b = mk_fact(&ft, PFACT_UINTERVAL, p0, 0, 0u32, 5u32);
    let f_div = mk_fact(&ft, PFACT_UINTERVAL, dv, 0, 0u32, 10u32);
    push_step(&pt, PF_CONST, f_a, c10, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, f_b, U32_MAX, U32_MAX);
    push_step(&pt, PF_ARITH_TRANSFER, f_div, f_a, f_b);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) { return 85u32; }
    if err[0] != PCHK_ERR_BAD_ARITH { return 86u32; }
    0u32
}

fn run_case_forged_const_scoped_flags(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [PFACT_UINTERVAL, 3u32, 0u32, 42u32, 42u32, PFACT_SCOPE_RETURN];
    let pt: Array<U32> = [PF_CONST, 0u32, 3u32, U32_MAX];
    if proof_check_tape(&pt, &ft, 0u32, atape, err) { return 87u32; }
    if err[0] != PCHK_ERR_BAD_CONST { return 88u32; }
    0u32
}

fn run_case_forged_arith_premise_flags(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 3u32, 0u32, 42u32, 42u32, PFACT_SCOPE_SOME_PAYLOAD,
        PFACT_UINTERVAL, 4u32, 0u32, 84u32, 84u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 1u32, 0u32, 0u32
    ];
    if proof_check_tape(&pt, &ft, 0u32, atape, err) { return 89u32; }
    if err[0] != PCHK_ERR_BAD_ARITH { return 90u32; }
    0u32
}

fn run_case_forged_arith_bool_rty(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_I32_ADD, 2u32, 2u32, 0u32, 0u32, 0u32, TY_BOOL); // n3
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 2u32, 0u32, 1u32, 1u32, 0u32,
        PFACT_UINTERVAL, 3u32, 0u32, 2u32, 2u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_ARITH_TRANSFER, 1u32, 0u32, 0u32
    ];
    if proof_check_tape(&pt, &ft, 0u32, &t, err) { return 91u32; }
    if err[0] != PCHK_ERR_BAD_ARITH { return 92u32; }
    0u32
}

fn run_case_forged_arith_cyclic(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_I32_ADD, 2u32, 3u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 2u32, 0u32, 0u32, 0u32, 0u32,
        PFACT_UINTERVAL, 3u32, 0u32, 1u32, 1u32, 0u32,
        PFACT_UINTERVAL, 2u32, 0u32, 1u32, 1u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_CONST, 1u32, 3u32, U32_MAX,
        PF_ARITH_TRANSFER, 2u32, 0u32, 1u32
    ];
    if proof_check_tape(&pt, &ft, 0u32, &t, err) { return 93u32; }
    if err[0] != PCHK_ERR_BAD_ARITH { return 94u32; }
    0u32
}

fn run_case_forged_weaken_phase_tag(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [
        PFACT_REL_EQ, 2u32, 3u32, 0u32, 0u32, 0u32,
        PFACT_REL_EQ, 2u32, 3u32, 2u32, 0u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_WEAKEN, 1u32, 0u32, U32_MAX
    ];
    if proof_check_tape(&pt, &ft, 0u32, atape, err) { return 95u32; }
    if err[0] != PCHK_ERR_BAD_WEAKEN { return 96u32; }
    0u32
}

fn run_case_forged_double_def_dst(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [PFACT_UINTERVAL, 3u32, 0u32, 42u32, 42u32, 0u32];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 3u32, U32_MAX,
        PF_CONST, 0u32, 3u32, U32_MAX
    ];
    if proof_check_tape(&pt, &ft, 0u32, atape, err) { return 97u32; }
    if err[0] != PCHK_ERR_BAD_DST { return 98u32; }
    0u32
}

fn run_case_forged_bad_a2_unary(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [PFACT_UINTERVAL, 3u32, 0u32, 42u32, 42u32, 0u32];
    let pt: Array<U32> = [PF_CONST, 0u32, 3u32, 12345u32];
    if proof_check_tape(&pt, &ft, 0u32, atape, err) { return 99u32; }
    if err[0] != PCHK_ERR_UNDEF_REF { return 100u32; }
    0u32
}

fn run_case_forged_known_bits_contradict(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [PFACT_KNOWN_BITS, 3u32, 0u32, 0xFFu32, 0x01u32, 0u32];
    let pt: Array<U32> = [PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX];
    if proof_check_tape(&pt, &ft, 0u32, atape, err) { return 101u32; }
    if err[0] != PCHK_ERR_MALFORMED_FACT { return 102u32; }
    0u32
}

fn run_case_forged_measure_weaken_lb(atape: &InstructionTape, err: Words) -> U32 {
    // Forging `f_lb` (REL_LE) by weakening `f_dec` (REL_LT, phase 1) MUST be rejected by phase tags!
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_dec = mk_fact(&ft, PFACT_REL_LT, 2u32, 3u32, 1u32, 0u32);
    let f_lb_fake = mk_fact(&ft, PFACT_REL_LE, 2u32, 3u32, 1u32, 0u32);
    let f_term = mk_fact(&ft, PFACT_REL_LT, 2u32, 3u32, 2u32, 0u32);
    push_step(&pt, PF_ARITH_TRANSFER, f_dec, U32_MAX, U32_MAX);
    push_step(&pt, PF_WEAKEN, f_lb_fake, f_dec, U32_MAX);
    push_step(&pt, PF_MEASURE_DEC, f_term, f_lb_fake, f_dec);
    push_step(&pt, PF_DISCHARGE, 0u32, f_term, U32_MAX);
    if proof_check_tape(&pt, &ft, 1u32, atape, err) { return 103u32; }
    if err[0] != PCHK_ERR_BAD_MEASURE { return 104u32; }
    0u32
}

fn run_case_forged_const_noncanon_u8(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 0x105u32, 0u32, 0u32, 0u32, 0u32, TY_U8); // n2
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 5u32, 5u32, 0u32];
    let pt: Array<U32> = [PF_CONST, 0u32, 2u32, U32_MAX];
    if proof_check_tape(&pt, &ft, 0u32, &t, err) { return 105u32; }
    if err[0] != PCHK_ERR_BAD_CONST { return 106u32; }
    0u32
}

fn run_case_forged_arith_bool_add(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL); // n2
    let _ = tcb_push_row(&t, OP_I32_ADD, 2u32, 2u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 2u32, 0u32, 1u32, 1u32, 0u32,
        PFACT_UINTERVAL, 3u32, 0u32, 2u32, 2u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_ARITH_TRANSFER, 1u32, 0u32, 0u32
    ];
    if proof_check_tape(&pt, &ft, 0u32, &t, err) { return 107u32; }
    if err[0] != PCHK_ERR_BAD_ARITH { return 108u32; }
    0u32
}

fn run_case_forged_interval_aux_and_flags(atape: &InstructionTape, err: Words) -> U32 {
    // Reject non-zero aux_row on PFACT_UINTERVAL
    let ft1: Array<U32> = [PFACT_UINTERVAL, 3u32, 2u32, 42u32, 42u32, 0u32];
    let pt1: Array<U32> = [PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX];
    if proof_check_tape(&pt1, &ft1, 0u32, atape, err) || err[0] != PCHK_ERR_MALFORMED_FACT { return 109u32; }
    // Reject unknown high flag bits (> 0xF)
    let ft2: Array<U32> = [PFACT_REL_EQ, 2u32, 3u32, 0u32, 0u32, 16u32];
    let pt2: Array<U32> = [PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX];
    if proof_check_tape(&pt2, &ft2, 0u32, atape, err) || err[0] != PCHK_ERR_MALFORMED_FACT { return 110u32; }
    0u32
}

fn run_case_forged_sarith_overflow(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 0x7FFF_FFFFu32, 0u32, 0u32, 0u32, 0u32, TY_I32); // n2
    let _ = tcb_push_row(&t, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_I32); // n3
    let _ = tcb_push_row(&t, OP_I32_ADD, 2u32, 3u32, 0u32, 0u32, 0u32, TY_I32); // n4
    let ft: Array<U32> = [
        PFACT_SINTERVAL, 2u32, 0u32, 0x7FFF_FFFFu32, 0x7FFF_FFFFu32, 0u32,
        PFACT_SINTERVAL, 3u32, 0u32, 1u32, 1u32, 0u32,
        PFACT_SINTERVAL, 4u32, 0u32, 0u32, 0x7FFF_FFFFu32, 0u32
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_CONST, 1u32, 3u32, U32_MAX,
        PF_ARITH_TRANSFER, 2u32, 0u32, 1u32
    ];
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 111u32; }
    0u32
}

fn run_case_forged_rel_intro_overlap(atape: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 2u32, 0u32, 0u32, 5u32, 0u32,
        PFACT_UINTERVAL, 3u32, 0u32, 5u32, 10u32, 0u32,
        PFACT_REL_LT, 2u32, 3u32, 0u32, 0u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_ASSUME_PRE, 1u32, U32_MAX, U32_MAX,
        PF_REL_INTRO, 2u32, 0u32, 1u32
    ];
    if proof_check_tape(&pt, &ft, 0u32, atape, err) || err[0] != PCHK_ERR_BAD_TRANS { return 112u32; }
    0u32
}

fn run_case_forged_phi_join_backedge(err: Words) -> U32 {
    // 2-arm OP_PHI where BOTH values (c0, c1) are defined before blk28,
    // so rejection strictly tests the loop-backedge guard (`e1 >= blk28`)!
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: c0
    let _ = tcb_push_row(&t, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: c1
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, 2u32, 0u32, 0u32, 5u32, 8u32, 7u32); // 21: mv0 (c0 -> phi42, edge=28, next_phi=49)
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 6u32, 4u32, 0u32, 4u32, 0u32); // 28: e0 (-> blk35)
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 2u32, 0u32, 0u32, 0u32); // 35: blk35
    let _ = tcb_push_row(&t, OP_PHI, 4u32, 6u32, 0u32, 0u32, 0u32, TY_U32); // 42: phi42
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, 3u32, 0u32, 0u32, 9u32, 0u32, 7u32); // 49: mv1 (c1 -> phi42, edge=56)
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 6u32, 8u32, 0u32, 8u32, 0u32); // 56: e1 (backedge >= blk35!)
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 2u32, 0u32, 0u32, 0u32, 0u32,
        PFACT_UINTERVAL, 3u32, 0u32, 1u32, 1u32, 0u32,
        PFACT_UINTERVAL, 7u32, 0u32, 0u32, 1u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_CONST, 1u32, 3u32, U32_MAX,
        PF_JOIN, 2u32, 0u32, 1u32
    ];
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_JOIN { return 113u32; }
    0u32
}

fn run_case_forged_bound_discharge_mismatch(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 42u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    // Obligation 0: `prove r7 < 10u32` (false for 42!)
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        2u32, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 2u32, 14u32, 0u32,
        OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_LT_U, 2u32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 42u32, 42u32, 0u32];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_OB { return 114u32; }
    0u32
}

fn run_case_forged_select_wrong_slot(err: Words) -> U32 {
    // OP_SELECT has canonical slots [cond=word1, yes=word2, no=word3];
    // forging PF_JOIN using word1 (cond) & word2 (yes) instead of word2 & word3 MUST fail!
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL); // 7: cond
    let _ = tcb_push_row(&t, OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: yes=5
    let _ = tcb_push_row(&t, OP_CONST, 99u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 21: no=99
    let _ = tcb_push_row(&t, OP_SELECT, 2u32, 3u32, 4u32, 0u32, 0u32, TY_U32); // 28: select(7, 14, 21)
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 2u32, 0u32, 1u32, 1u32, 0u32,
        PFACT_UINTERVAL, 3u32, 0u32, 5u32, 5u32, 0u32,
        PFACT_UINTERVAL, 5u32, 0u32, 1u32, 5u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_CONST, 1u32, 3u32, U32_MAX,
        PF_JOIN, 2u32, 0u32, 1u32
    ];
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_JOIN { return 115u32; }
    0u32
}

fn run_case_forged_bound_unverified_pre(err: Words) -> U32 {
    // PF_ASSUME_PRE on param r7 claiming [0, 5] WITHOUT a backing POB_REQUIRES MUST NOT stay K_CORE!
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        2u32, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 2u32, 14u32, 0u32,
        OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_LE_U, 2u32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 0u32, 5u32, 0u32];
    let pt: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX
    ];
    let err6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let ok = proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, &err6);
    if ok && err6[4] == 1u32 { return 116u32; }
    0u32
}

fn run_case_forged_bound_early_and_tail_ret(err: Words) -> U32 {
    // Function with early OP_RETURN(c1) AND tail fallthrough (c99) MUST NOT verify POB_RETURNS(ret <= 10) via single_ret!
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: c1
    let _ = tcb_push_row(&t, OP_RETURN, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: early return c1
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 21: blk
    let _ = tcb_push_row(&t, OP_CONST, 99u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 28: tail fallthrough c99
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        5u32, POB_RETURNS, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 5u32, 14u32, 0u32,
        OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_LE_U, PSIDE_PARAM_TAG | PSIDE_RET_BINDER_ORD, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 1u32, 1u32, 0u32];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX
    ];
    let err6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, &err6) { return 117u32; }
    0u32
}

fn run_case_forged_bound_pside_wrap(err: Words) -> U32 {
    // Overflowing `mlen = 0xFFFF_FFF8` in pside MUST fail closed cleanly without U32 wraparound trap!
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        2u32, POB_PROVE, 0u32, 0u32, 2u32, 2u32, 0xFFFF_FFF8u32, 0u32
    ];
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 1u32, 1u32, 0u32];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX
    ];
    let err6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, &err6) { return 118u32; }
    0u32
}

fn run_case_forged_phi_3pred(err: Words) -> U32 {
    // 3-predecessor OP_PHI trying a 2-arm PF_JOIN MUST be rejected (`PCHK_ERR_BAD_JOIN`)!
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: c0
    let _ = tcb_push_row(&t, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: c1
    let _ = tcb_push_row(&t, OP_CONST, 99u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 21: c99
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, 2u32, 0u32, 0u32, 6u32, 7u32, 12u32); // 28: mv0
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 11u32, 5u32, 0u32, 5u32, 0u32); // 35: e0 -> blk70
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, 3u32, 0u32, 0u32, 8u32, 9u32, 12u32); // 42: mv1
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 11u32, 7u32, 0u32, 7u32, 0u32); // 49: e1 -> blk70
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, 4u32, 0u32, 0u32, 10u32, 0u32, 12u32); // 56: mv2 (third pred!)
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 11u32, 9u32, 0u32, 9u32, 0u32); // 63: e2 -> blk70
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 3u32, 0u32, 0u32, 0u32); // 70: blk70 (3 preds!)
    let _ = tcb_push_row(&t, OP_PHI, 5u32, 11u32, 0u32, 0u32, 0u32, TY_U32); // 77: phi77
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 2u32, 0u32, 0u32, 0u32, 0u32,
        PFACT_UINTERVAL, 3u32, 0u32, 1u32, 1u32, 0u32,
        PFACT_UINTERVAL, 12u32, 0u32, 0u32, 1u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_CONST, 1u32, 3u32, U32_MAX,
        PF_JOIN, 2u32, 0u32, 1u32
    ];
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_JOIN { return 119u32; }
    0u32
}

fn run_case_forged_bound_witness_trap(err: Words) -> U32 {
    // Mini-tape containing an explicit `OP_TRAP` MUST NOT be discharged by `proof_check_tape_bound`!
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        2u32, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 14u32, 2u32, 21u32, 0u32,
        OP_TRAP, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32,
        OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_LT_U, 2u32, PSIDE_LOCAL_TAG | 7u32, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 5u32, 5u32, 0u32];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX
    ];
    let err6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, &err6) { return 120u32; }
    0u32
}

fn run_case_forged_bound_div0_mini(err: Words) -> U32 {
    // R5-K1a: Mini-tape containing trapping `OP_I32_DIV_U(1, 0)` MUST NOT pass `proof_check_tape_bound`!
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        2u32, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 21u32, 2u32, 28u32, 0u32,
        OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_DIV_U, PSIDE_LOCAL_TAG, PSIDE_LOCAL_TAG | 7u32, 0u32, 0u32, 0u32, TY_U32,
        OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 1u32, 1u32, 0u32];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX
    ];
    let err6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, &err6) { return 121u32; }
    0u32
}

fn run_case_forged_bound_unreachable_cond(err: Words) -> U32 {
    // R5-K1b: Straight-line `cond = OP_CONST 1` inside an unreachable branch block MUST NOT pass!
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        2u32, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 21u32, 2u32, 35u32, 0u32,
        OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL,
        OP_BRANCH, PSIDE_LOCAL_TAG, PSIDE_LOCAL_TAG | 14u32, 0u32, 0u32, 0u32, PSIDE_LOCAL_TAG | 28u32,
        OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32,
        OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL,
        OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32
    ];
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 1u32, 1u32, 0u32];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX
    ];
    let err6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, &err6) { return 122u32; }
    0u32
}

fn run_case_unbound_kcore_obs_zero(err: Words) -> U32 {
    // R5-K3: Unbound `proof_check_tape` (`pside = []`) MUST report `kcore_obs == 0` (never > 0)!
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 0u32, 0u32, 0u32];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX
    ];
    let empty_ps: Array<U32> = [];
    let err6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_bound(&pt, &ft, 1u32, &t, &empty_ps, &err6) { return 123u32; }
    if err6[4] != 0u32 || err6[5] != 1u32 { return 124u32; }
    0u32
}

fn mk_branch_clamp_tape(t: &InstructionTape) -> Unit {
    // r7=param x, r14=c10, r21=(x<10), r28=br(yes=35,no=56), r35=yes_blk, r42=mv0, r49=e0,
    // r56=no_blk, r63=mv1, r70=e1, r77=join_blk, r84=phi84, r91=ret
    let _ = tcb_push_row(t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32);
    let _ = tcb_push_row(t, OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32);
    let _ = tcb_push_row(t, OP_I32_LT_U, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL);
    let _ = tcb_push_row(t, OP_BRANCH, 4u32, 6u32, 0u32, 0u32, 0u32, 9u32);
    let _ = tcb_push_row(t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32);
    let _ = tcb_push_row(t, OP_EDGE_MOVE, 2u32, 0u32, 0u32, 8u32, 10u32, 13u32);
    let _ = tcb_push_row(t, OP_EDGE, 0u32, 12u32, 7u32, 0u32, 7u32, 0u32);
    let _ = tcb_push_row(t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32);
    let _ = tcb_push_row(t, OP_EDGE_MOVE, 3u32, 0u32, 0u32, 11u32, 0u32, 13u32);
    let _ = tcb_push_row(t, OP_EDGE, 0u32, 12u32, 10u32, 0u32, 10u32, 0u32);
    let _ = tcb_push_row(t, OP_BLOCK, 0u32, 0u32, 2u32, 0u32, 0u32, 0u32);
    let _ = tcb_push_row(t, OP_PHI, 7u32, 12u32, 0u32, 0u32, 0u32, TY_U32);
    let _ = tcb_push_row(t, OP_RETURN, 13u32, 0u32, 0u32, 0u32, 0u32, TY_U32);
}

fn run_case_valid_branch_refine_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    mk_branch_clamp_tape(&t);
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        14u32, POB_RETURNS, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 14u32, 14u32, 0u32,
        OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_LE_U, PSIDE_PARAM_TAG | PSIDE_RET_BINDER_ORD, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 3u32, 0u32, 10u32, 10u32, 0u32,
        PFACT_UINTERVAL, 2u32, 6u32, 0u32, 9u32, PFACT_SCOPE_ROW,
        PFACT_UINTERVAL, 13u32, 0u32, 0u32, 10u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 3u32, U32_MAX,
        PF_BRANCH_REFINE, 1u32, U32_MAX, 5u32 | U32_SIGN_BIT,
        PF_JOIN, 2u32, 1u32, 0u32,
        PF_DISCHARGE, 0u32, 2u32, U32_MAX
    ];
    let err6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_certify(&pt, &ft, 1u32, &t, &pside, &err6) { return 125u32; }
    if err6[2] != 3u32 || err6[3] != 0u32 || err6[4] != 1u32 || err6.length != 24u32 { return 126u32; }
    0u32
}

fn run_case_forged_branch_wrong_polarity(err: Words) -> U32 {
    // Forging `x in [0, 9]` on the FALSE (`no_blk=56`) arm of `x < 10` MUST fail with PCHK_ERR_BAD_BRANCH!
    let t = InstructionTape::new();
    mk_branch_clamp_tape(&t);
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 9u32, 0u32, 9u32, PFACT_SCOPE_ROW];
    let pt: Array<U32> = [PF_BRANCH_REFINE, 0u32, U32_MAX, 5u32];
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_BRANCH { return 127u32; }
    0u32
}

fn run_case_forged_branch_global_leak(err: Words) -> U32 {
    // Forging `PF_BRANCH_REFINE` with global `flags == 0` instead of `PFACT_SCOPE_ROW` MUST fail!
    let t = InstructionTape::new();
    mk_branch_clamp_tape(&t);
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 0u32, 9u32, 0u32];
    let pt: Array<U32> = [PF_BRANCH_REFINE, 0u32, U32_MAX, 5u32 | U32_SIGN_BIT];
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_BRANCH { return 128u32; }
    0u32
}

fn run_case_forged_branch_cross_blk_discharge(err: Words) -> U32 {
    // Using a `yes_blk(35)`-scoped fact to discharge a `POB_PROVE` anchored inside `no_blk(63)` MUST fail!
    let t = InstructionTape::new();
    mk_branch_clamp_tape(&t);
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        10u32, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 10u32, 14u32, 0u32,
        OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_LT_U, 2u32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 6u32, 0u32, 9u32, PFACT_SCOPE_ROW];
    let pt: Array<U32> = [
        PF_BRANCH_REFINE, 0u32, U32_MAX, 5u32 | U32_SIGN_BIT,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_OB { return 129u32; }
    0u32
}

fn run_case_forged_branch_returns_leak(err: Words) -> U32 {
    // Using a `yes_blk(35)`-scoped fact to discharge `POB_RETURNS` directly MUST fail!
    let t = InstructionTape::new();
    mk_branch_clamp_tape(&t);
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        14u32, POB_RETURNS, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 14u32, 14u32, 0u32,
        OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_LE_U, 2u32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 6u32, 0u32, 9u32, PFACT_SCOPE_ROW];
    let pt: Array<U32> = [
        PF_BRANCH_REFINE, 0u32, U32_MAX, 5u32 | U32_SIGN_BIT,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_OB { return 130u32; }
    0u32
}

fn run_case_forged_branch_multipred_target(err: Words) -> U32 {
    // Branch targeting a block with 2 incoming predecessors MUST be rejected with PCHK_ERR_BAD_BRANCH!
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: x
    let _ = tcb_push_row(&t, OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: c10
    let _ = tcb_push_row(&t, OP_I32_LT_U, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // 21: x < 10
    let _ = tcb_push_row(&t, OP_BRANCH, 4u32, 6u32, 0u32, 0u32, 0u32, 7u32); // 28: br(yes=35, no=42)
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 2u32, 0u32, 0u32, 0u32); // 35: blk35 (2 preds: br28 + e49!)
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 42: blk42
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 6u32, 0u32, 0u32, 0u32, 0u32); // 49: edge -> blk35!
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 6u32, 0u32, 9u32, PFACT_SCOPE_ROW];
    let pt: Array<U32> = [PF_BRANCH_REFINE, 0u32, U32_MAX, 5u32 | U32_SIGN_BIT];
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_BRANCH { return 131u32; }
    0u32
}

fn run_case_forged_branch_not_branch_row(err: Words) -> U32 {
    let t = InstructionTape::new();
    mk_branch_clamp_tape(&t);
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 6u32, 0u32, 9u32, PFACT_SCOPE_ROW];
    let pt: Array<U32> = [PF_BRANCH_REFINE, 0u32, U32_MAX, 4u32 | U32_SIGN_BIT];
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_BRANCH { return 132u32; }
    0u32
}

fn run_case_forged_branch_idx_after_truncate(err: Words) -> U32 {
    // Forging `PFACT_IDX_LT_LEN(i, xs)` when `SVC_ARRAY_TRUNCATE` occurs between `SVC_ARRAY_LEN32` and `OP_BRANCH` MUST fail!
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // 7: xs
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: idx
    let _ = tcb_push_row(&t, OP_ARG_LINK, 2u32, 0u32, 0u32, 0u32, 0u32, 0u32); // 21: arg(xs)
    let _ = tcb_push_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_LEN32, 4u32, 0u32, 0u32, 0u32, TY_U32); // 28: len = xs.length
    let _ = tcb_push_row(&t, OP_I32_LT_U, 3u32, 5u32, 0u32, 0u32, 0u32, TY_BOOL); // 35: idx < len
    let _ = tcb_push_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_TRUNCATE, 4u32, 0u32, 0u32, 0u32, TY_VOID); // 42: truncate!
    let _ = tcb_push_row(&t, OP_BRANCH, 6u32, 9u32, 0u32, 0u32, 0u32, 10u32); // 49: br(yes=56, no=63)
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 56: yes_blk
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 63: no_blk
    let ft: Array<U32> = [PFACT_IDX_LT_LEN, 3u32, 2u32, 9u32, 0u32, PFACT_SCOPE_ROW];
    let pt: Array<U32> = [PF_BRANCH_REFINE, 0u32, U32_MAX, 8u32 | U32_SIGN_BIT];
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_BRANCH { return 133u32; }
    0u32
}

fn run_case_forged_branch_phi_wrong_arm_scope(err: Words) -> U32 {
    // Forging `PF_JOIN` on `OP_PHI` using a `no_blk(56)`-scoped fact on the `yes_blk(35)` arm MUST fail!
    let t = InstructionTape::new();
    mk_branch_clamp_tape(&t);
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 3u32, 0u32, 10u32, 10u32, 0u32,
        PFACT_UINTERVAL, 2u32, 9u32, 10u32, U32_MAX, PFACT_SCOPE_ROW,
        PFACT_UINTERVAL, 13u32, 0u32, 10u32, U32_MAX, 0u32
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 3u32, U32_MAX,
        PF_BRANCH_REFINE, 1u32, U32_MAX, 5u32,
        PF_JOIN, 2u32, 1u32, 0u32
    ];
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_JOIN { return 134u32; }
    0u32
}

fn run_case_forged_branch_arith_global_launder(err: Words) -> U32 {
    // Laundering a `yes_blk(35)`-scoped interval through `PF_ARITH_TRANSFER` into a global fact MUST fail!
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: x
    let _ = tcb_push_row(&t, OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: c10
    let _ = tcb_push_row(&t, OP_I32_LT_U, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // 21: x < 10
    let _ = tcb_push_row(&t, OP_BRANCH, 4u32, 6u32, 0u32, 0u32, 0u32, 8u32); // 28: br(yes=35, no=49)
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 35: yes_blk
    let _ = tcb_push_row(&t, OP_I32_ADD, 2u32, 3u32, 0u32, 0u32, 0u32, TY_U32); // 42: x + 10
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 49: no_blk
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 3u32, 0u32, 10u32, 10u32, 0u32,
        PFACT_UINTERVAL, 2u32, 6u32, 0u32, 9u32, PFACT_SCOPE_ROW,
        PFACT_UINTERVAL, 7u32, 0u32, 10u32, 19u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 3u32, U32_MAX,
        PF_BRANCH_REFINE, 1u32, U32_MAX, 5u32 | U32_SIGN_BIT,
        PF_ARITH_TRANSFER, 2u32, 1u32, 0u32
    ];
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 135u32; }
    0u32
}

fn mk_countup_loop_tape(t: &InstructionTape, init_c: U32, step_c: U32, cmp_op: U32) -> Unit {
    let _ = tcb_push_row(t, OP_CONST, init_c, 0u32, 0u32, 0u32, 0u32, TY_U32);
    let _ = tcb_push_row(t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32);
    let _ = tcb_push_row(t, OP_CONST, step_c, 0u32, 0u32, 0u32, 0u32, TY_U32);
    let _ = tcb_push_row(t, OP_EDGE_MOVE, 2u32, 0u32, 0u32, 6u32, 13u32, 8u32);
    let _ = tcb_push_row(t, OP_EDGE, 0u32, 7u32, 5u32, 0u32, 5u32, 0u32);
    let _ = tcb_push_row(t, OP_BLOCK, 0u32, 0u32, 2u32, 0u32, 0u32, 0u32);
    let _ = tcb_push_row(t, OP_PHI, 5u32, 7u32, 0u32, 0u32, 0u32, TY_U32);
    let _ = tcb_push_row(t, cmp_op, 8u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL);
    let _ = tcb_push_row(t, OP_BRANCH, 9u32, 11u32, 0u32, 0u32, 0u32, 15u32);
    let _ = tcb_push_row(t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32);
    let _ = tcb_push_row(t, OP_I32_ADD, 8u32, 4u32, 0u32, 0u32, 0u32, TY_U32);
    let _ = tcb_push_row(t, OP_EDGE_MOVE, 12u32, 0u32, 0u32, 14u32, 0u32, 8u32);
    let _ = tcb_push_row(t, OP_EDGE, 0u32, 7u32, 13u32, 0u32, 13u32, 0u32);
    let _ = tcb_push_row(t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32);
    let _ = tcb_push_row(t, OP_RETURN, 8u32, 0u32, 0u32, 0u32, 0u32, TY_U32);
}

fn run_case_valid_loop_induct_and_measure_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    mk_countup_loop_tape(&t, 0u32, 1u32, OP_I32_LT_U);
    let pside: Array<U32> = [
        2u32, 0u32, 2u32, 0u32,
        7u32, POB_INVARIANT, 0u32, 0u32, PSIDE_LOCAL_TAG, 7u32, 7u32, 0u32,
        OP_I32_LE_U, 8u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL,
        7u32, POB_DECREASES, 0u32, 0u32, PSIDE_LOCAL_TAG, 7u32, 7u32, 0u32,
        OP_I32_SUB, 3u32, 8u32, 0u32, 0u32, 0u32, TY_U32
    ];
    let ft: Array<U32> = [
        PFACT_REL_EQ, 7u32, 0u32, 0u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 7u32, 0u32, 1u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 7u32, 0u32, 2u32, 1u32, PFACT_SCOPE_ROW,
        PFACT_REL_LE, 7u32, 1u32 | U32_SIGN_BIT, 0u32, 0u32, 0u32,
        PFACT_REL_LT, 7u32, 1u32 | U32_SIGN_BIT, 1u32, 0u32, 0u32,
        PFACT_REL_LT, 7u32, 1u32 | U32_SIGN_BIT, 2u32, 1u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_ARITH_TRANSFER, 0u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 1u32, U32_MAX, U32_MAX,
        PF_LOOP_INDUCT, 2u32, 0u32, 1u32,
        PF_DISCHARGE, 0u32, 2u32, U32_MAX,
        PF_ARITH_TRANSFER, 3u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 4u32, U32_MAX, U32_MAX,
        PF_MEASURE_DEC, 5u32, 3u32, 4u32,
        PF_DISCHARGE, 1u32, 5u32, U32_MAX
    ];
    let err6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_bound(&pt, &ft, 2u32, &t, &pside, &err6) { return 136u32; }
    if err6[2] != 2u32 || err6[4] != 2u32 { return 137u32; }
    0u32
}

fn run_case_valid_measure_countdown_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let _ = tcb_push_row(&t, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n4
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, 2u32, 0u32, 0u32, 6u32, 13u32, 8u32); // n5
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 7u32, 5u32, 0u32, 5u32, 0u32); // n6
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 2u32, 0u32, 0u32, 0u32); // n7
    let _ = tcb_push_row(&t, OP_PHI, 5u32, 7u32, 0u32, 0u32, 0u32, TY_U32); // n8
    let _ = tcb_push_row(&t, OP_I32_GT_U, 8u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // n9
    let _ = tcb_push_row(&t, OP_BRANCH, 9u32, 11u32, 0u32, 0u32, 0u32, 15u32); // n10
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n11
    let _ = tcb_push_row(&t, OP_I32_SUB, 8u32, 4u32, 0u32, 0u32, 0u32, TY_U32); // n12
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, 12u32, 0u32, 0u32, 14u32, 0u32, 8u32); // n13
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 7u32, 13u32, 0u32, 13u32, 0u32); // n14
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n15
    let _ = tcb_push_row(&t, OP_RETURN, 8u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n16
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        7u32, POB_DECREASES, 0u32, 0u32, 8u32, 7u32, 0u32, 0u32
    ];
    let ft: Array<U32> = [
        PFACT_REL_LE, 7u32, 0u32 | U32_SIGN_BIT, 0u32, 0u32, 0u32,
        PFACT_REL_LT, 7u32, 0u32 | U32_SIGN_BIT, 1u32, 0u32, 0u32,
        PFACT_REL_LT, 7u32, 0u32 | U32_SIGN_BIT, 2u32, 1u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_ARITH_TRANSFER, 0u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 1u32, U32_MAX, U32_MAX,
        PF_MEASURE_DEC, 2u32, 0u32, 1u32,
        PF_DISCHARGE, 0u32, 2u32, U32_MAX
    ];
    let err6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, &err6) { return 138u32; }
    if err6[2] != 1u32 || err6[4] != 1u32 { return 139u32; }
    0u32
}

fn run_case_forged_loop_induct_bad_init(err: Words) -> U32 {
    let t = InstructionTape::new();
    mk_countup_loop_tape(&t, 10u32, 1u32, OP_I32_LT_U);
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        7u32, POB_INVARIANT, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 7u32, 14u32, 0u32,
        OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_LE_U, 8u32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [
        PFACT_REL_EQ, 7u32, 0u32, 0u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 7u32, 0u32, 1u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 7u32, 0u32, 2u32, 1u32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_ARITH_TRANSFER, 0u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 1u32, U32_MAX, U32_MAX,
        PF_LOOP_INDUCT, 2u32, 0u32, 1u32,
        PF_DISCHARGE, 0u32, 2u32, U32_MAX
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_INDUCT { return 140u32; }
    0u32
}

fn run_case_forged_loop_induct_bad_backedge(err: Words) -> U32 {
    let t = InstructionTape::new();
    mk_countup_loop_tape(&t, 0u32, 2u32, OP_I32_LT_U);
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        7u32, POB_INVARIANT, 0u32, 0u32, PSIDE_LOCAL_TAG, 7u32, 7u32, 0u32,
        OP_I32_LE_U, 8u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [
        PFACT_REL_EQ, 7u32, 0u32, 0u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 7u32, 0u32, 1u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 7u32, 0u32, 2u32, 1u32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_ARITH_TRANSFER, 0u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 1u32, U32_MAX, U32_MAX,
        PF_LOOP_INDUCT, 2u32, 0u32, 1u32,
        PF_DISCHARGE, 0u32, 2u32, U32_MAX
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_INDUCT { return 141u32; }
    0u32
}

fn run_case_forged_loop_induct_bad_guard(err: Words) -> U32 {
    let t = InstructionTape::new();
    mk_countup_loop_tape(&t, 0u32, 1u32, OP_I32_LE_U);
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        7u32, POB_INVARIANT, 0u32, 0u32, PSIDE_LOCAL_TAG, 7u32, 7u32, 0u32,
        OP_I32_LE_U, 8u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [
        PFACT_REL_EQ, 7u32, 0u32, 0u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 7u32, 0u32, 1u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 7u32, 0u32, 2u32, 1u32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_ARITH_TRANSFER, 0u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 1u32, U32_MAX, U32_MAX,
        PF_LOOP_INDUCT, 2u32, 0u32, 1u32,
        PF_DISCHARGE, 0u32, 2u32, U32_MAX
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_INDUCT { return 142u32; }
    0u32
}

fn run_case_forged_loop_induct_arr_mutated(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // n3
    let _ = tcb_push_row(&t, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n4
    let _ = tcb_push_row(&t, OP_ARG_LINK, 3u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n5
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, 2u32, 0u32, 0u32, 7u32, 16u32, 9u32); // n6
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 8u32, 6u32, 0u32, 6u32, 0u32); // n7
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 2u32, 0u32, 0u32, 0u32); // n8
    let _ = tcb_push_row(&t, OP_PHI, 6u32, 8u32, 0u32, 0u32, 0u32, TY_U32); // n9
    let _ = tcb_push_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_LEN32, 5u32, 0u32, 0u32, 0u32, TY_U32); // n10
    let _ = tcb_push_row(&t, OP_I32_LT_U, 9u32, 10u32, 0u32, 0u32, 0u32, TY_BOOL); // n11
    let _ = tcb_push_row(&t, OP_BRANCH, 11u32, 13u32, 0u32, 0u32, 0u32, 18u32); // n12
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n13
    let _ = tcb_push_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_TRUNCATE, 5u32, 0u32, 0u32, 0u32, TY_VOID); // n14
    let _ = tcb_push_row(&t, OP_I32_ADD, 9u32, 4u32, 0u32, 0u32, 0u32, TY_U32); // n15
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, 15u32, 0u32, 0u32, 17u32, 0u32, 9u32); // n16
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 8u32, 16u32, 0u32, 16u32, 0u32); // n17
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n18
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        8u32, POB_INVARIANT, 0u32, 0u32, PSIDE_LOCAL_TAG, 8u32, 7u32, 0u32,
        OP_I32_LE_U, 9u32, 10u32, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [
        PFACT_REL_EQ, 8u32, 0u32, 0u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 8u32, 0u32, 1u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 8u32, 0u32, 2u32, 1u32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_ARITH_TRANSFER, 0u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 1u32, U32_MAX, U32_MAX,
        PF_LOOP_INDUCT, 2u32, 0u32, 1u32,
        PF_DISCHARGE, 0u32, 2u32, U32_MAX
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_INDUCT { return 143u32; }
    0u32
}

fn run_case_forged_measure_wrong_dir(err: Words) -> U32 {
    let t = InstructionTape::new();
    mk_countup_loop_tape(&t, 0u32, 1u32, OP_I32_LT_U);
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        7u32, POB_DECREASES, 0u32, 0u32, 8u32, 7u32, 0u32, 0u32
    ];
    let ft: Array<U32> = [
        PFACT_REL_LE, 7u32, 0u32 | U32_SIGN_BIT, 0u32, 0u32, 0u32,
        PFACT_REL_LT, 7u32, 0u32 | U32_SIGN_BIT, 1u32, 0u32, 0u32,
        PFACT_REL_LT, 7u32, 0u32 | U32_SIGN_BIT, 2u32, 1u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_ARITH_TRANSFER, 0u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 1u32, U32_MAX, U32_MAX,
        PF_MEASURE_DEC, 2u32, 0u32, 1u32,
        PF_DISCHARGE, 0u32, 2u32, U32_MAX
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_MEASURE { return 144u32; }
    0u32
}

fn run_case_forged_measure_unguarded_sub(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_CONST, 99u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let _ = tcb_push_row(&t, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n4
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, 2u32, 0u32, 0u32, 6u32, 13u32, 8u32); // n5
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 7u32, 5u32, 0u32, 5u32, 0u32); // n6
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 2u32, 0u32, 0u32, 0u32); // n7
    let _ = tcb_push_row(&t, OP_PHI, 5u32, 7u32, 0u32, 0u32, 0u32, TY_U32); // n8
    let _ = tcb_push_row(&t, OP_I32_NE, 8u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // n9
    let _ = tcb_push_row(&t, OP_BRANCH, 9u32, 11u32, 0u32, 0u32, 0u32, 15u32); // n10
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n11
    let _ = tcb_push_row(&t, OP_I32_SUB, 8u32, 4u32, 0u32, 0u32, 0u32, TY_U32); // n12
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, 12u32, 0u32, 0u32, 14u32, 0u32, 8u32); // n13
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 7u32, 13u32, 0u32, 13u32, 0u32); // n14
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n15
    let _ = tcb_push_row(&t, OP_RETURN, 8u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n16
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        7u32, POB_DECREASES, 0u32, 0u32, 8u32, 7u32, 0u32, 0u32
    ];
    let ft: Array<U32> = [
        PFACT_REL_LE, 7u32, 0u32 | U32_SIGN_BIT, 0u32, 0u32, 0u32,
        PFACT_REL_LT, 7u32, 0u32 | U32_SIGN_BIT, 1u32, 0u32, 0u32,
        PFACT_REL_LT, 7u32, 0u32 | U32_SIGN_BIT, 2u32, 1u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_ARITH_TRANSFER, 0u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 1u32, U32_MAX, U32_MAX,
        PF_MEASURE_DEC, 2u32, 0u32, 1u32,
        PF_DISCHARGE, 0u32, 2u32, U32_MAX
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_MEASURE { return 145u32; }
    0u32
}

fn run_case_valid_import_call_scalar_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CALL, 77u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_RETURN, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 26u32,
        2u32, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 2u32, 14u32, 0u32,
        OP_CONST, 200u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_LE_U, 2u32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL,
        77u32, 0u32, PFACT_UINTERVAL, 7u32, 0u32, 0u32, 200u32, PFACT_SCOPE_RETURN
    ];
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 0u32, 200u32, 0u32];
    let pt: Array<U32> = [
        PF_IMPORT_CALL_FACT, 0u32, 2u32, 0u32,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX
    ];
    let err6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, &err6) { return 146u32; }
    if err6[2] != 1u32 || err6[4] != 1u32 { return 147u32; }
    0u32
}

fn run_case_forged_import_call_wrong_callee(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CALL, 77u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let pside: Array<U32> = [
        2u32, 0u32, 0u32, 4u32,
        88u32, 0u32, PFACT_UINTERVAL, 7u32, 0u32, 0u32, 200u32, PFACT_SCOPE_RETURN
    ];
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 0u32, 200u32, 0u32];
    let pt: Array<U32> = [PF_IMPORT_CALL_FACT, 0u32, 2u32, 0u32];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_CALL { return 148u32; }
    0u32
}

fn run_case_forged_import_call_tight_interval(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CALL, 77u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let pside: Array<U32> = [
        2u32, 0u32, 0u32, 4u32,
        77u32, 0u32, PFACT_UINTERVAL, 7u32, 0u32, 0u32, 200u32, PFACT_SCOPE_RETURN
    ];
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 0u32, 100u32, 0u32];
    let pt: Array<U32> = [PF_IMPORT_CALL_FACT, 0u32, 2u32, 0u32];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_CALL { return 149u32; }
    0u32
}

fn run_case_forged_import_call_non_return_contract(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CALL, 77u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let pside: Array<U32> = [
        2u32, 0u32, 0u32, 4u32,
        77u32, 0u32, PFACT_UINTERVAL, 7u32, 0u32, 0u32, 200u32, PFACT_SCOPE_PARAM
    ];
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 0u32, 200u32, 0u32];
    let pt: Array<U32> = [PF_IMPORT_CALL_FACT, 0u32, 2u32, 0u32];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_SHAPE { return 150u32; }
    0u32
}

fn run_case_valid_and_forged_import_call_enum_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // n2
    let _ = tcb_push_row(&t, OP_OBJECT_ALLOC, 0u32, 2u32, 0u32, 0u32, 0u32, 16385u32); // n3
    let _ = tcb_push_row(&t, OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n4
    let _ = tcb_push_row(&t, OP_ARG_LINK, 2u32, 6u32, 0u32, 0u32, 0u32, 0u32); // n5
    let _ = tcb_push_row(&t, OP_ARG_LINK, 3u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n6
    let _ = tcb_push_row(&t, OP_CALL, 55u32, 5u32, 0u32, 0u32, 0u32, TY_VOID); // n7
    let _ = tcb_push_row(&t, OP_OBJECT_LOAD, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n8
    let _ = tcb_push_row(&t, OP_I32_EQ, 8u32, 4u32, 0u32, 0u32, 0u32, TY_BOOL); // n9
    let _ = tcb_push_row(&t, OP_BRANCH, 9u32, 11u32, 0u32, 0u32, 0u32, 13u32); // n10
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n11
    let _ = tcb_push_row(&t, OP_OBJECT_LOAD, 3u32, 1u32, 0u32, 0u32, 0u32, TY_U32); // n12
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n13
    let pside: Array<U32> = [
        2u32, 0u32, 0u32, 4u32,
        55u32, 1u32, PFACT_TAG_IDX_LT_LEN, 0u32, 1u32, 0u32, 0u32, PFACT_SCOPE_RETURN
    ];
    let ft_ok: Array<U32> = [PFACT_IDX_LT_LEN, 12u32, 2u32, 11u32, 0u32, PFACT_SCOPE_ROW];
    let pt_ok: Array<U32> = [PF_IMPORT_CALL_FACT, 0u32, 7u32, 0u32];
    let err6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_bound(&pt_ok, &ft_ok, 0u32, &t, &pside, &err6) { return 151u32; }
    if err6[2] != 1u32 { return 152u32; }
    let pside_badtag: Array<U32> = [
        2u32, 0u32, 0u32, 4u32,
        55u32, 1u32, PFACT_TAG_IDX_LT_LEN, 1u32, 1u32, 0u32, 0u32, PFACT_SCOPE_RETURN
    ];
    if proof_check_tape_bound(&pt_ok, &ft_ok, 0u32, &t, &pside_badtag, err) || err[0] != PCHK_ERR_BAD_CALL { return 153u32; }
    let t_trunc = InstructionTape::new();
    let _ = tcb_push_row(&t_trunc, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // n2
    let _ = tcb_push_row(&t_trunc, OP_OBJECT_ALLOC, 0u32, 2u32, 0u32, 0u32, 0u32, 16385u32); // n3
    let _ = tcb_push_row(&t_trunc, OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n4
    let _ = tcb_push_row(&t_trunc, OP_ARG_LINK, 2u32, 6u32, 0u32, 0u32, 0u32, 0u32); // n5
    let _ = tcb_push_row(&t_trunc, OP_ARG_LINK, 3u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n6
    let _ = tcb_push_row(&t_trunc, OP_CALL, 55u32, 5u32, 0u32, 0u32, 0u32, TY_VOID); // n7
    let _ = tcb_push_row(&t_trunc, OP_OBJECT_LOAD, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n8
    let _ = tcb_push_row(&t_trunc, OP_I32_EQ, 8u32, 4u32, 0u32, 0u32, 0u32, TY_BOOL); // n9
    let _ = tcb_push_row(&t_trunc, OP_BRANCH, 9u32, 11u32, 0u32, 0u32, 0u32, 14u32); // n10
    let _ = tcb_push_row(&t_trunc, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n11
    let _ = tcb_push_row(&t_trunc, OP_RUNTIME_CALL, SVC_ARRAY_TRUNCATE, 5u32, 0u32, 0u32, 0u32, TY_VOID); // n12
    let _ = tcb_push_row(&t_trunc, OP_OBJECT_LOAD, 3u32, 1u32, 0u32, 0u32, 0u32, TY_U32); // n13
    let _ = tcb_push_row(&t_trunc, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n14
    let ft_tr: Array<U32> = [PFACT_IDX_LT_LEN, 13u32, 2u32, 11u32, 0u32, PFACT_SCOPE_ROW];
    if proof_check_tape_bound(&pt_ok, &ft_tr, 0u32, &t_trunc, &pside, err) || err[0] != PCHK_ERR_BAD_CALL { return 154u32; }
    0u32
}

fn run_case_forged_idx_lt_len_after_truncate_discharge(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // n2
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let _ = tcb_push_row(&t, OP_ARG_LINK, 2u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n4
    let _ = tcb_push_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_LEN32, 4u32, 0u32, 0u32, 0u32, TY_U32); // n5
    let _ = tcb_push_row(&t, OP_I32_LT_U, 3u32, 5u32, 0u32, 0u32, 0u32, TY_BOOL); // n6
    let _ = tcb_push_row(&t, OP_BRANCH, 6u32, 8u32, 0u32, 0u32, 0u32, 11u32); // n7
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n8
    let _ = tcb_push_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_TRUNCATE, 4u32, 0u32, 0u32, 0u32, TY_VOID); // n9
    let _ = tcb_push_row(&t, OP_RETURN, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n10
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n11
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        10u32, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 14u32, 10u32, 21u32, 0u32,
        OP_ARG_LINK, 2u32, 0u32, 0u32, 0u32, 0u32, 0u32,
        OP_RUNTIME_CALL, SVC_ARRAY_LEN32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_LT_U, 3u32, PSIDE_LOCAL_TAG | 7u32, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [PFACT_IDX_LT_LEN, 3u32, 2u32, 8u32, 0u32, PFACT_SCOPE_ROW];
    let pt: Array<U32> = [
        PF_BRANCH_REFINE, 0u32, U32_MAX, 7u32 | U32_SIGN_BIT,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_OB { return 155u32; }
    0u32
}

fn run_case_valid_and_forged_rel_arith_kcore(err: Words) -> U32 {
    // r7=a(U32), r14=b(U32), r21=a&b, r28=a|b, r35=a>>b, r42=a%b, r49=a-b
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let _ = tcb_push_row(&t, OP_I32_AND, 2u32, 3u32, 0u32, 0u32, 0u32, TY_U32); // n4
    let _ = tcb_push_row(&t, OP_I32_OR, 2u32, 3u32, 0u32, 0u32, 0u32, TY_U32); // n5
    let _ = tcb_push_row(&t, OP_I32_SHR_U, 2u32, 3u32, 0u32, 0u32, 0u32, TY_U32); // n6
    let _ = tcb_push_row(&t, OP_I32_REM_U, 2u32, 3u32, 0u32, 0u32, 0u32, TY_U32); // n7
    let _ = tcb_push_row(&t, OP_I32_SUB, 2u32, 3u32, 0u32, 0u32, 0u32, TY_U32); // n8
    let ps: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        3u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 3u32, 14u32, 0u32,
        OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_GE_U, 3u32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let ft: Array<U32> = [
        PFACT_REL_EQ, 2u32, 0u32, 0u32, 0u32, PFACT_SCOPE_PARAM,
        PFACT_UINTERVAL, 3u32, 0u32, 1u32, U32_MAX, 0u32,
        PFACT_REL_LE, 4u32, 2u32, 0u32, 1u32, 0u32,
        PFACT_REL_LE, 2u32, 5u32, 0u32, 1u32, 0u32,
        PFACT_REL_LE, 6u32, 2u32, 0u32, 1u32, 0u32,
        PFACT_REL_LT, 7u32, 3u32, 0u32, 1u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX,
        PF_ASSUME_PRE, 1u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 2u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 3u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 4u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 5u32, 1u32, U32_MAX
    ];
    if !proof_check_tape_bound(&pt, &ft, 1u32, &t, &ps, &e6) || e6[2] != 5u32 { return 156u32; }
    // Forged 1: REM_U without b >= 1 premise -> PCHK_ERR_BAD_ARITH
    let ft_bad1: Array<U32> = [PFACT_REL_LT, 7u32, 3u32, 0u32, 1u32, 0u32];
    let pt_bad1: Array<U32> = [PF_ARITH_TRANSFER, 0u32, U32_MAX, U32_MAX];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt_bad1, &ft_bad1, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_ARITH { return 157u32; }
    // Forged 2: flipped OR direction `(a | b) <= a` -> PCHK_ERR_BAD_ARITH
    let ft_bad2: Array<U32> = [PFACT_REL_LE, 5u32, 2u32, 0u32, 1u32, 0u32];
    if proof_check_tape_bound(&pt_bad1, &ft_bad2, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_ARITH { return 158u32; }
    // Forged 3: SUB without `b <= a` premise -> PCHK_ERR_BAD_ARITH
    let ft_bad3: Array<U32> = [PFACT_REL_LE, 8u32, 2u32, 0u32, 1u32, 0u32];
    if proof_check_tape_bound(&pt_bad1, &ft_bad3, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_ARITH { return 159u32; }
    0u32
}

fn run_case_valid_and_forged_loop64_kcore(err: Words) -> U32 {
    // 64-bit unsigned loop: var i: U64 = 0; while i < n { invariant i <= n; decreases n - i; i = i + 1u64; }
    let t64 = InstructionTape::new();
    let _ = tcb_push_row(&t64, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U64); // 7: n
    let _ = tcb_push_row(&t64, OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U64); // 14: 0
    let _ = tcb_push_row(&t64, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U64); // 21: 1
    let _ = tcb_push_row(&t64, OP_EDGE_MOVE, 3u32, 0u32, 0u32, 6u32, 13u32, 8u32); // 28: mv0
    let _ = tcb_push_row(&t64, OP_EDGE, 0u32, 7u32, 5u32, 0u32, 5u32, 0u32); // 35: e_pre
    let _ = tcb_push_row(&t64, OP_BLOCK, 0u32, 0u32, 2u32, 0u32, 0u32, 0u32); // 42: b_hdr
    let _ = tcb_push_row(&t64, OP_PHI, 5u32, 7u32, 0u32, 0u32, 0u32, TY_U64); // 49: phi i
    let _ = tcb_push_row(&t64, OP_I64_LT_U, 8u32, 2u32, 0u32, 0u32, 0u32, TY_BOOL); // 56: i < n
    let _ = tcb_push_row(&t64, OP_BRANCH, 9u32, 11u32, 0u32, 0u32, 0u32, 15u32); // 63: br
    let _ = tcb_push_row(&t64, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 70: b_body
    let _ = tcb_push_row(&t64, OP_I64_ADD, 8u32, 4u32, 0u32, 0u32, 0u32, TY_U64); // 77: i + 1
    let _ = tcb_push_row(&t64, OP_EDGE_MOVE, 12u32, 0u32, 0u32, 14u32, 0u32, 8u32); // 84: mv1
    let _ = tcb_push_row(&t64, OP_EDGE, 0u32, 7u32, 13u32, 0u32, 13u32, 0u32); // 91: e_back
    let _ = tcb_push_row(&t64, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 98: b_exit
    let _ = tcb_push_row(&t64, OP_RETURN, 8u32, 0u32, 0u32, 0u32, 0u32, TY_U64); // 105: ret
    let pside: Array<U32> = [
        2u32, 0u32, 2u32, 0u32,
        7u32, POB_INVARIANT, 0u32, 0u32, PSIDE_LOCAL_TAG, 7u32, 7u32, 0u32,
        OP_I64_LE_U, 8u32, 2u32, 0u32, 0u32, 0u32, TY_BOOL,
        7u32, POB_DECREASES, 0u32, 0u32, PSIDE_LOCAL_TAG, 7u32, 7u32, 0u32,
        OP_I64_SUB, 2u32, 8u32, 0u32, 0u32, 0u32, TY_U64
    ];
    let ft: Array<U32> = [
        PFACT_REL_EQ, 7u32, 0u32, 0u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 7u32, 0u32, 1u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 7u32, 0u32, 2u32, 1u32, PFACT_SCOPE_ROW,
        PFACT_REL_LE, 7u32, 1u32 | U32_SIGN_BIT, 0u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_LT, 7u32, 1u32 | U32_SIGN_BIT, 1u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_LT, 7u32, 1u32 | U32_SIGN_BIT, 2u32, 1u32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_ARITH_TRANSFER, 0u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 1u32, U32_MAX, U32_MAX,
        PF_LOOP_INDUCT, 2u32, 0u32, 1u32,
        PF_DISCHARGE, 0u32, 2u32, U32_MAX,
        PF_ARITH_TRANSFER, 3u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 4u32, U32_MAX, U32_MAX,
        PF_MEASURE_DEC, 5u32, 3u32, 4u32,
        PF_DISCHARGE, 1u32, 5u32, U32_MAX
    ];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_bound(&pt, &ft, 2u32, &t64, &pside, &e6) || e6[4] != 2u32 { return 160u32; }
    // Forged: wrong 32-bit OP_I32_ADD on 64-bit loop -> PCHK_ERR_BAD_INDUCT
    (&t64.items[12u32]).kind = ItemKind::ItemKind(OP_I32_ADD);
    if proof_check_tape_bound(&pt, &ft, 2u32, &t64, &pside, err) || err[0] != PCHK_ERR_BAD_INDUCT { return 161u32; }
    // Forged: step +2 on 64-bit loop -> PCHK_ERR_BAD_INDUCT
    (&t64.items[12u32]).kind = ItemKind::ItemKind(OP_I64_ADD);
    (&t64.items[4u32]).prop_1 = 2u32;
    if proof_check_tape_bound(&pt, &ft, 2u32, &t64, &pside, err) || err[0] != PCHK_ERR_BAD_INDUCT { return 162u32; }
    0u32
}

fn run_case_valid_and_forged_case_split_kcore(err: Words) -> U32 {
    // if x < 10 { [0..9] } else { [10..20] } => PF_CASE_SPLIT yields global [0..20] in K_CORE!
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: x
    let _ = tcb_push_row(&t, OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: 10
    let _ = tcb_push_row(&t, OP_I32_LT_U, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // 21: x < 10
    let _ = tcb_push_row(&t, OP_BRANCH, 4u32, 6u32, 0u32, 0u32, 0u32, 8u32); // 28: br
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 35: b_yes
    let _ = tcb_push_row(&t, OP_RETURN, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 42: return x
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 49: b_no
    let _ = tcb_push_row(&t, OP_RETURN, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 56: return x
    let ps: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        2u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 2u32, 14u32, 0u32,
        OP_CONST, 20u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_LE_U, 2u32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [
        PFACT_REL_EQ, 2u32, 0u32, 0u32, 0u32, PFACT_SCOPE_PARAM,
        PFACT_UINTERVAL, 2u32, 0u32, 0u32, 20u32, 0u32,
        PFACT_UINTERVAL, 2u32, 6u32, 0u32, 9u32, PFACT_SCOPE_ROW,
        PFACT_UINTERVAL, 2u32, 8u32, 10u32, 20u32, PFACT_SCOPE_ROW,
        PFACT_UINTERVAL, 2u32, 0u32, 0u32, 20u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX,
        PF_ASSUME_PRE, 1u32, U32_MAX, U32_MAX,
        PF_BRANCH_REFINE, 2u32, 1u32, 5u32 | U32_SIGN_BIT,
        PF_BRANCH_REFINE, 3u32, 1u32, 5u32,
        PF_CASE_SPLIT, 4u32, 2u32, 3u32
    ];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_bound(&pt, &ft, 1u32, &t, &ps, &e6) || e6[2] != 4u32 { return 163u32; }
    // Forged 1: both arms from SAME block (2, 2) -> PCHK_ERR_BAD_JOIN
    let pt_same: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX,
        PF_ASSUME_PRE, 1u32, U32_MAX, U32_MAX,
        PF_BRANCH_REFINE, 2u32, 1u32, 5u32 | U32_SIGN_BIT,
        PF_BRANCH_REFINE, 3u32, 1u32, 5u32,
        PF_CASE_SPLIT, 4u32, 2u32, 2u32
    ];
    if proof_check_tape_bound(&pt_same, &ft, 1u32, &t, &ps, err) || err[0] != PCHK_ERR_BAD_JOIN { return 164u32; }
    // Forged 2: tightened hull [0..15] excluding arm 2's [10..20] -> PCHK_ERR_BAD_JOIN
    ft[4u32 * PFACT_REC_STRIDE + 4u32] = 15u32;
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &ps, err) || err[0] != PCHK_ERR_BAD_JOIN { return 165u32; }
    0u32
}

fn run_case_valid_and_forged_post_join_kcore(err: Words) -> U32 {
    // 2-return function returning const 5 or const 12 -> PF_POST_JOIN yields [5..12] in K_CORE!
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL); // 7: cond
    let _ = tcb_push_row(&t, OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: 5
    let _ = tcb_push_row(&t, OP_CONST, 12u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 21: 12
    let _ = tcb_push_row(&t, OP_BRANCH, 2u32, 6u32, 0u32, 0u32, 0u32, 8u32); // 28: br
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 35: b_yes
    let _ = tcb_push_row(&t, OP_RETURN, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 42: return 5
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 49: b_no
    let _ = tcb_push_row(&t, OP_RETURN, 4u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 56: return 12
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 3u32, 0u32, 5u32, 5u32, 0u32,
        PFACT_UINTERVAL, 4u32, 0u32, 12u32, 12u32, 0u32,
        PFACT_UINTERVAL, 3u32, 0u32, 5u32, 12u32, PFACT_SCOPE_RETURN
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 3u32, U32_MAX,
        PF_CONST, 1u32, 4u32, U32_MAX,
        PF_POST_JOIN, 2u32, 0u32, 1u32
    ];
    let empty: Array<U32> = [];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, &e6) || e6[2] != 3u32 { return 166u32; }
    // Forged 1: tightened hull [5..10] -> PCHK_ERR_BAD_JOIN
    ft[2u32 * PFACT_REC_STRIDE + 4u32] = 10u32;
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_JOIN { return 167u32; }
    // Forged 2: 3-return function with uncovered 3rd OP_RETURN -> PCHK_ERR_BAD_JOIN
    ft[2u32 * PFACT_REC_STRIDE + 4u32] = 12u32;
    let t3 = InstructionTape::new();
    let _ = tcb_push_row(&t3, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL); // n2
    let _ = tcb_push_row(&t3, OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let _ = tcb_push_row(&t3, OP_CONST, 12u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n4
    let _ = tcb_push_row(&t3, OP_BRANCH, 2u32, 6u32, 0u32, 0u32, 0u32, 8u32); // n5
    let _ = tcb_push_row(&t3, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n6
    let _ = tcb_push_row(&t3, OP_RETURN, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n7
    let _ = tcb_push_row(&t3, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n8
    let _ = tcb_push_row(&t3, OP_RETURN, 4u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n9
    let _ = tcb_push_row(&t3, OP_RETURN, 4u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n10
    if proof_check_tape_bound(&pt, &ft, 0u32, &t3, &empty, err) || err[0] != PCHK_ERR_BAD_JOIN { return 168u32; }
    0u32
}

// Wave E (#1): external OP_EDGE in a later block (> lb) jumping back into loop body must fail K_CORE!
fn run_case_forged_loop_external_reentry(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: 0
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: n
    let _ = tcb_push_row(&t, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 21: 1
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, 2u32, 0u32, 0u32, 6u32, 13u32, 8u32); // 28: mv0
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 7u32, 5u32, 0u32, 5u32, 0u32); // 35: e_pre
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 2u32, 0u32, 0u32, 0u32); // 42: b_hdr
    let _ = tcb_push_row(&t, OP_PHI, 5u32, 7u32, 0u32, 0u32, 0u32, TY_U32); // 49: phi i
    let _ = tcb_push_row(&t, OP_I32_LT_U, 8u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // 56: i < n
    let _ = tcb_push_row(&t, OP_BRANCH, 9u32, 11u32, 0u32, 0u32, 0u32, 15u32); // 63: br
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 70: b_body
    let _ = tcb_push_row(&t, OP_I32_ADD, 8u32, 4u32, 0u32, 0u32, 0u32, TY_U32); // 77: i + 1
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, 12u32, 0u32, 0u32, 14u32, 0u32, 8u32); // 84: mv1
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 7u32, 13u32, 0u32, 13u32, 0u32); // 91: e_back
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 98: b_exit
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 11u32, 0u32, 0u32, 0u32, 0u32); // 105: forged jump into b_body!
    let _ = tcb_push_row(&t, OP_RETURN, 8u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 112: ret
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        7u32, POB_INVARIANT, 0u32, 0u32, PSIDE_LOCAL_TAG, 7u32, 7u32, 0u32,
        OP_I32_LE_U, 8u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [
        PFACT_REL_EQ, 7u32, 0u32, 0u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 7u32, 0u32, 1u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 7u32, 0u32, 2u32, 1u32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_ARITH_TRANSFER, 0u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 1u32, U32_MAX, U32_MAX,
        PF_LOOP_INDUCT, 2u32, 0u32, 1u32,
        PF_DISCHARGE, 0u32, 2u32, U32_MAX
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_INDUCT { return 169u32; }
    0u32
}

// Wave E (#2): PF_POST_JOIN reusing a single branch-scoped premise for both OP_RETURNs must fail!
fn run_case_forged_post_join_wrong_arm_scope(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: x
    let _ = tcb_push_row(&t, OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: 10
    let _ = tcb_push_row(&t, OP_I32_LT_U, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // 21: x < 10
    let _ = tcb_push_row(&t, OP_BRANCH, 4u32, 6u32, 0u32, 0u32, 0u32, 8u32); // 28: br
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 35: b_yes
    let _ = tcb_push_row(&t, OP_RETURN, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 42: return x (x < 10)
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 49: b_no
    let _ = tcb_push_row(&t, OP_RETURN, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 56: return x (x >= 10!)
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 2u32, 0u32, 0u32, U32_MAX, 0u32,
        PFACT_UINTERVAL, 2u32, 6u32, 0u32, 9u32, PFACT_SCOPE_ROW,
        PFACT_UINTERVAL, 2u32, 0u32, 0u32, 9u32, PFACT_SCOPE_RETURN
    ];
    let pt: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_BRANCH_REFINE, 1u32, 0u32, 5u32 | U32_SIGN_BIT,
        PF_POST_JOIN, 2u32, 1u32, 1u32
    ];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_JOIN { return 170u32; }
    0u32
}

// Wave E (#3): array truncated AFTER pre-loop arr.length and BEFORE loop header must fail PF_LOOP_INDUCT!
fn run_case_forged_loop_pre_header_arr_mut(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: 0
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // 14: arr
    let _ = tcb_push_row(&t, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 21: 1
    let _ = tcb_push_row(&t, OP_ARG_LINK, 3u32, 0u32, 0u32, 0u32, 0u32, 0u32); // 28: arg(arr)
    let _ = tcb_push_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_LEN32, 5u32, 0u32, 0u32, 0u32, TY_U32); // 35: stale len!
    let _ = tcb_push_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_TRUNCATE, 5u32, 0u32, 0u32, 0u32, TY_VOID); // 42: truncate BEFORE loop!
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, 2u32, 0u32, 0u32, 9u32, 17u32, 11u32); // 49: mv0
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 10u32, 8u32, 0u32, 8u32, 0u32); // 56: e_pre
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 2u32, 0u32, 0u32, 0u32); // 63: b_hdr
    let _ = tcb_push_row(&t, OP_PHI, 8u32, 10u32, 0u32, 0u32, 0u32, TY_U32); // 70: phi i
    let _ = tcb_push_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_LEN32, 5u32, 0u32, 0u32, 0u32, TY_U32); // 77: fresh len
    let _ = tcb_push_row(&t, OP_I32_LT_U, 11u32, 6u32, 0u32, 0u32, 0u32, TY_BOOL); // 84: i < stale_len
    let _ = tcb_push_row(&t, OP_BRANCH, 13u32, 15u32, 0u32, 0u32, 0u32, 19u32); // 91: br
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 98: b_body
    let _ = tcb_push_row(&t, OP_I32_ADD, 11u32, 4u32, 0u32, 0u32, 0u32, TY_U32); // 105: i + 1
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, 16u32, 0u32, 0u32, 18u32, 0u32, 11u32); // 112: mv1
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 10u32, 17u32, 0u32, 17u32, 0u32); // 119: e_back
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 126: b_exit
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        10u32, POB_INVARIANT, 0u32, 0u32, PSIDE_LOCAL_TAG, 10u32, 7u32, 0u32,
        OP_I32_LE_U, 11u32, 12u32, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [
        PFACT_REL_EQ, 10u32, 0u32, 0u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 10u32, 0u32, 1u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 10u32, 0u32, 2u32, 1u32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_ARITH_TRANSFER, 0u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 1u32, U32_MAX, U32_MAX,
        PF_LOOP_INDUCT, 2u32, 0u32, 1u32,
        PF_DISCHARGE, 0u32, 2u32, U32_MAX
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_INDUCT { return 171u32; }
    0u32
}

// Wave E (#4): proof_check_tape_certify MUST export ONLY K_CORE (state_buf == 2) facts, never K_EXT!
fn run_case_certify_excludes_kext_facts() -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: x
    let _ = tcb_push_row(&t, OP_CONST, 42u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: 42
    let empty: Array<U32> = [];
    // Case A: unbacked PF_ASSUME_PRE [1..10] -> K_EXT (state == 1), MUST export 0 facts!
    let ft_ext: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 1u32, 10u32, 0u32];
    let pt_ext: Array<U32> = [PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX];
    let cert_ext: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_certify(&pt_ext, &ft_ext, 0u32, &t, &empty, &cert_ext) { return 172u32; }
    if cert_ext[2] != 0u32 || cert_ext.length != 6u32 { return 173u32; }
    // Case B: PF_CONST [42..42] -> K_CORE (state == 2), MUST export 1 fact (6 + 6 = 12 words)!
    let ft_core: Array<U32> = [PFACT_UINTERVAL, 3u32, 0u32, 42u32, 42u32, 0u32];
    let pt_core: Array<U32> = [PF_CONST, 0u32, 3u32, U32_MAX];
    let cert_core: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_certify(&pt_core, &ft_core, 0u32, &t, &empty, &cert_core) { return 174u32; }
    if cert_core[2] != 1u32 || cert_core.length != 12u32 { return 175u32; }
    0u32
}

// Wave E (#9 + #32): PF_ASSUME_PRE PFACT_ARR_MIN_LEN with float const OR mutated host len MUST NOT get K_CORE!
fn run_case_forged_arr_pre_float_and_mutated_host() -> U32 {
    // #9: float 1.0f32 constant in POB_REQUIRES comparing against arr.length
    let t_flt = InstructionTape::new();
    let _ = tcb_push_row(&t_flt, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // 7: arr
    let _ = tcb_push_row(&t_flt, OP_ARG_LINK, 2u32, 0u32, 0u32, 0u32, 0u32, 0u32); // 14: arg(arr)
    let ps_flt: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        2u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 14u32, 2u32, 21u32, 0u32,
        OP_RUNTIME_CALL, SVC_ARRAY_LEN32, 3u32, 0u32, 0u32, 0u32, TY_U32,
        OP_CONST, 0x3F80_0000u32, 0u32, 0u32, 0u32, 0u32, TY_F32,
        OP_I32_GE_U, PSIDE_LOCAL_TAG, PSIDE_LOCAL_TAG | 7u32, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft_min: Array<U32> = [
        PFACT_REL_EQ, 2u32, 0u32, 0u32, 0u32, PFACT_SCOPE_PARAM,
        PFACT_ARR_MIN_LEN, 2u32, 0u32, 1u32, 0u32, 0u32
    ];
    let pt_min: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX,
        PF_ASSUME_PRE, 1u32, U32_MAX, U32_MAX
    ];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_certify(&pt_min, &ft_min, 1u32, &t_flt, &ps_flt, &e6) { return 176u32; }
    if e6[2] != 0u32 || e6.length != 6u32 { return 177u32; }

    // #32: host tag==0 SVC_ARRAY_LEN32 on an array mutated by SVC_ARRAY_PUSH32 -> NOT K_CORE!
    let t_mut = InstructionTape::new();
    let _ = tcb_push_row(&t_mut, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // 7: arr
    let _ = tcb_push_row(&t_mut, OP_ARG_LINK, 2u32, 0u32, 0u32, 0u32, 0u32, 0u32); // 14: arg(arr)
    let _ = tcb_push_row(&t_mut, OP_RUNTIME_CALL, SVC_ARRAY_PUSH32, 3u32, 0u32, 0u32, 0u32, TY_VOID); // 21: push
    let _ = tcb_push_row(&t_mut, OP_RUNTIME_CALL, SVC_ARRAY_LEN32, 3u32, 0u32, 0u32, 0u32, TY_U32); // 28: post-push len!
    let ps_mut: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        2u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 2u32, 14u32, 0u32,
        OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_GE_U, 5u32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let e6b: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_certify(&pt_min, &ft_min, 1u32, &t_mut, &ps_mut, &e6b) { return 178u32; }
    if e6b[2] != 0u32 || e6b.length != 6u32 { return 179u32; }
    0u32
}

// Wave E (#10): synthetic PF_LOOP_INDUCT lo==2 marker fed into relational PF_ARITH_TRANSFER OP_I32_SUB -> PCHK_ERR_BAD_ARITH!
fn run_case_forged_rel_arith_synthetic_lo2(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: a
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: b
    let _ = tcb_push_row(&t, OP_I32_SUB, 2u32, 3u32, 0u32, 0u32, 0u32, TY_U32); // 21: a - b
    let ft: Array<U32> = [
        PFACT_REL_LE, 3u32, 2u32, 2u32, 1u32, 0u32, // synthetic lo==2!
        PFACT_REL_LE, 4u32, 2u32, 0u32, 0u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 1u32, 0u32, U32_MAX
    ];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_ARITH { return 180u32; }
    0u32
}

// Wave E (#11): PF_IMPORT_CALL_FACT enum sret_obj that is OP_PARAM or escaped via OP_OBJECT_SLICE -> PCHK_ERR_BAD_CALL!
fn run_case_forged_import_call_enum_sret_alias(err: Words) -> U32 {
    // Case A: sret_obj (row 14) is OP_PARAM instead of OP_OBJECT_ALLOC
    let t_param = InstructionTape::new();
    let _ = tcb_push_row(&t_param, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // 7: arr
    let _ = tcb_push_row(&t_param, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, 16385u32); // 14: aliased param sret!
    let _ = tcb_push_row(&t_param, OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 21: 0
    let _ = tcb_push_row(&t_param, OP_ARG_LINK, 2u32, 6u32, 0u32, 0u32, 0u32, 0u32); // 28
    let _ = tcb_push_row(&t_param, OP_ARG_LINK, 3u32, 0u32, 0u32, 0u32, 0u32, 0u32); // 35
    let _ = tcb_push_row(&t_param, OP_CALL, 55u32, 5u32, 0u32, 0u32, 0u32, TY_VOID); // 42
    let _ = tcb_push_row(&t_param, OP_OBJECT_LOAD, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 49
    let _ = tcb_push_row(&t_param, OP_I32_EQ, 8u32, 4u32, 0u32, 0u32, 0u32, TY_BOOL); // 56
    let _ = tcb_push_row(&t_param, OP_BRANCH, 9u32, 11u32, 0u32, 0u32, 0u32, 13u32); // 63
    let _ = tcb_push_row(&t_param, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 70
    let _ = tcb_push_row(&t_param, OP_OBJECT_LOAD, 3u32, 1u32, 0u32, 0u32, 0u32, TY_U32); // 77
    let _ = tcb_push_row(&t_param, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 84
    let pside: Array<U32> = [
        2u32, 0u32, 0u32, 4u32,
        55u32, 1u32, PFACT_TAG_IDX_LT_LEN, 0u32, 1u32, 0u32, 0u32, PFACT_SCOPE_RETURN
    ];
    let ft: Array<U32> = [PFACT_IDX_LT_LEN, 12u32, 2u32, 11u32, 0u32, PFACT_SCOPE_ROW];
    let pt: Array<U32> = [PF_IMPORT_CALL_FACT, 0u32, 7u32, 0u32];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t_param, &pside, err) || err[0] != PCHK_ERR_BAD_CALL { return 181u32; }

    // Case B: sret_obj is OP_OBJECT_ALLOC but escaped via OP_OBJECT_SLICE before payload load!
    let t_esc = InstructionTape::new();
    let _ = tcb_push_row(&t_esc, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // 7: arr
    let _ = tcb_push_row(&t_esc, OP_OBJECT_ALLOC, 0u32, 2u32, 0u32, 0u32, 0u32, 16385u32); // 14: alloc
    let _ = tcb_push_row(&t_esc, OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 21: 0
    let _ = tcb_push_row(&t_esc, OP_ARG_LINK, 2u32, 6u32, 0u32, 0u32, 0u32, 0u32); // 28
    let _ = tcb_push_row(&t_esc, OP_ARG_LINK, 3u32, 0u32, 0u32, 0u32, 0u32, 0u32); // 35
    let _ = tcb_push_row(&t_esc, OP_CALL, 55u32, 5u32, 0u32, 0u32, 0u32, TY_VOID); // 42
    let _ = tcb_push_row(&t_esc, OP_OBJECT_SLICE, 3u32, 0u32, 0u32, 0u32, 0u32, 16385u32); // 49: escapes sret_obj!
    let _ = tcb_push_row(&t_esc, OP_OBJECT_LOAD, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 56
    let _ = tcb_push_row(&t_esc, OP_I32_EQ, 9u32, 4u32, 0u32, 0u32, 0u32, TY_BOOL); // 63
    let _ = tcb_push_row(&t_esc, OP_BRANCH, 10u32, 12u32, 0u32, 0u32, 0u32, 14u32); // 70
    let _ = tcb_push_row(&t_esc, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 77
    let _ = tcb_push_row(&t_esc, OP_OBJECT_LOAD, 3u32, 1u32, 0u32, 0u32, 0u32, TY_U32); // 84
    let _ = tcb_push_row(&t_esc, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 91
    let ft_esc: Array<U32> = [PFACT_IDX_LT_LEN, 13u32, 2u32, 12u32, 0u32, PFACT_SCOPE_ROW];
    if proof_check_tape_bound(&pt, &ft_esc, 0u32, &t_esc, &pside, err) || err[0] != PCHK_ERR_BAD_CALL { return 182u32; }
    0u32
}

// Wave E (#33): non-canonical OP_CONST(0x100, TY_U8) (canonical 0!) as divisor -> PCHK_ERR_BAD_ARITH!
fn run_case_forged_rel_arith_noncanon_u8_div(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U8); // 7: a
    let _ = tcb_push_row(&t, OP_CONST, 256u32, 0u32, 0u32, 0u32, 0u32, TY_U8); // 14: non-canonical 0x100!
    let _ = tcb_push_row(&t, OP_I32_DIV_U, 2u32, 3u32, 0u32, 0u32, 0u32, TY_U8); // 21: a / 0!
    let ft: Array<U32> = [PFACT_REL_LE, 4u32, 2u32, 0u32, 1u32, 0u32];
    let pt: Array<U32> = [PF_ARITH_TRANSFER, 0u32, U32_MAX, U32_MAX];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_ARITH { return 183u32; }
    0u32
}

// Wave E (#34): bogus PFACT_SCOPE_RETURN flag on PF_LOOP_INDUCT dst -> PCHK_ERR_BAD_INDUCT!
fn run_case_forged_induct_scope_return_flag(err: Words) -> U32 {
    let t = InstructionTape::new();
    mk_countup_loop_tape(&t, 0u32, 1u32, OP_I32_LT_U);
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        7u32, POB_INVARIANT, 0u32, 0u32, PSIDE_LOCAL_TAG, 7u32, 7u32, 0u32,
        OP_I32_LE_U, 8u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [
        PFACT_REL_EQ, 7u32, 0u32, 0u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 7u32, 0u32, 1u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 7u32, 0u32, 2u32, 1u32, PFACT_SCOPE_RETURN
    ];
    let pt: Array<U32> = [
        PF_ARITH_TRANSFER, 0u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 1u32, U32_MAX, U32_MAX,
        PF_LOOP_INDUCT, 2u32, 0u32, 1u32,
        PF_DISCHARGE, 0u32, 2u32, U32_MAX
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_INDUCT { return 184u32; }
    0u32
}

// Phase 1 (#1): valid 0-req PF_LEMMA_INST via OP_CALL in tape -> PASS, K_CORE.
fn run_case_valid_lemma_inst_0req_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_ARG_LINK, 2u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n3
    let _ = tcb_push_row(&t, OP_CALL, 77u32, 3u32, 0u32, 0u32, 0u32, TY_UNIT); // n4
    let pside: Array<U32> = [
        10u32, 0u32, 0u32, 4u32,
        77u32, 1u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 255u32, PFACT_SCOPE_LEMMA
    ];
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 0u32, 255u32, 0u32];
    let pt: Array<U32> = [PF_LEMMA_INST, 0u32, 4u32, 0u32 | (0xFFFFu32 << 16)];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &pside, &e6) { return 185u32; }
    if e6[0] != PCHK_OK || e6[2] != 1u32 || e6[3] != 0u32 || e6.length != 12u32 { return 186u32; }
    0u32
}

// Phase 1 (#2): valid 1-req PF_LEMMA_INST with K_CORE PF_CONST witness -> PASS, K_CORE.
fn run_case_valid_lemma_inst_1req_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_ARG_LINK, 2u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n3
    let _ = tcb_push_row(&t, OP_CALL, 77u32, 3u32, 0u32, 0u32, 0u32, TY_UNIT); // n4
    let pside: Array<U32> = [
        10u32, 0u32, 0u32, 4u32,
        77u32, 1u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 20u32, PFACT_SCOPE_LEMMA | (1u32 << 16),
        77u32, 0u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 10u32, PFACT_SCOPE_LEMMA_REQ
    ];
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 2u32, 0u32, 5u32, 5u32, 0u32,
        PFACT_UINTERVAL, 2u32, 0u32, 0u32, 20u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_LEMMA_INST, 1u32, 4u32, 0u32 | (0u32 << 16)
    ];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &pside, &e6) { return 187u32; }
    if e6[0] != PCHK_OK || e6[2] != 2u32 || e6[3] != 0u32 || e6.length != 18u32 { return 188u32; }
    0u32
}

// Phase 1 (#3): valid 2-req curried PF_LEMMA_INST (PFACT_LEMMA_PRE -> conclusion) -> PASS, K_CORE.
fn run_case_valid_lemma_inst_2req_curried_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_CONST, 8u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let _ = tcb_push_row(&t, OP_ARG_LINK, 2u32, 5u32, 0u32, 0u32, 0u32, 0u32); // n4
    let _ = tcb_push_row(&t, OP_ARG_LINK, 3u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n5
    let _ = tcb_push_row(&t, OP_CALL, 77u32, 4u32, 0u32, 0u32, 0u32, TY_UNIT); // n6
    let pside: Array<U32> = [
        10u32, 0u32, 0u32, 4u32,
        77u32, 2u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 20u32, PFACT_SCOPE_LEMMA | (2u32 << 16),
        77u32, 0u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 10u32, PFACT_SCOPE_LEMMA_REQ,
        77u32, 1u32, PFACT_UINTERVAL, 1u32, 0u32, 0u32, 10u32, PFACT_SCOPE_LEMMA_REQ
    ];
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 2u32, 0u32, 5u32, 5u32, 0u32,
        PFACT_UINTERVAL, 3u32, 0u32, 8u32, 8u32, 0u32,
        PFACT_LEMMA_PRE, 6u32, 0u32, 1u32, 0u32, 0u32,
        PFACT_UINTERVAL, 2u32, 0u32, 0u32, 20u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_CONST, 1u32, 3u32, U32_MAX,
        PF_LEMMA_INST, 2u32, 6u32, 0u32 | (0u32 << 16),
        PF_LEMMA_INST, 3u32, 2u32, 0x8000u32 | 1u32
    ];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &pside, &e6) { return 189u32; }
    if e6[0] != PCHK_OK || e6[2] != 4u32 || e6[3] != 0u32 { return 190u32; }
    0u32
}

// Phase 1 (#4): valid POB_LEMMA_CALL (U32_SIGN_BIT | ob_id in pside) -> PASS, K_CORE.
fn run_case_valid_lemma_inst_pob_call_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let pside: Array<U32> = [
        10u32, 0u32, 1u32, 26u32,
        2u32, POB_LEMMA_CALL, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 2u32, 14u32, 0u32,
        OP_ARG_LINK, 2u32, 0u32, 0u32, 0u32, 0u32, 0u32,
        OP_CALL, 77u32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_UNIT,
        77u32, 1u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 255u32, PFACT_SCOPE_LEMMA
    ];
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 0u32, 255u32, 0u32];
    let pt: Array<U32> = [
        PF_LEMMA_INST, 0u32, U32_SIGN_BIT | 0u32, 0u32 | (0xFFFFu32 << 16),
        PF_DISCHARGE, 0u32, 0u32, U32_MAX
    ];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 1u32, &t, &pside, &e6) { return 191u32; }
    if e6[0] != PCHK_OK || e6[2] != 1u32 || e6[3] != 0u32 || e6[4] != 1u32 { return 192u32; }
    0u32
}

// Phase 1 (#5): forged self-instantiation (callee_id == pside[0]) -> PCHK_ERR_BAD_LEMMA.
fn run_case_forged_lemma_self_inst(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_ARG_LINK, 2u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n3
    let _ = tcb_push_row(&t, OP_CALL, 77u32, 3u32, 0u32, 0u32, 0u32, TY_UNIT); // n4
    let pside: Array<U32> = [
        77u32, 0u32, 0u32, 4u32,
        77u32, 1u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 255u32, PFACT_SCOPE_LEMMA
    ];
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 0u32, 255u32, 0u32];
    let pt: Array<U32> = [PF_LEMMA_INST, 0u32, 4u32, 0u32 | (0xFFFFu32 << 16)];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_LEMMA { return 193u32; }
    0u32
}

// Phase 1 (#6): forged missing requires (req_count == 1 with req0_fid == 0xFFFF) -> PCHK_ERR_BAD_LEMMA.
fn run_case_forged_lemma_missing_req(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_ARG_LINK, 2u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n3
    let _ = tcb_push_row(&t, OP_CALL, 77u32, 3u32, 0u32, 0u32, 0u32, TY_UNIT); // n4
    let pside: Array<U32> = [
        10u32, 0u32, 0u32, 4u32,
        77u32, 1u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 20u32, PFACT_SCOPE_LEMMA | (1u32 << 16),
        77u32, 0u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 10u32, PFACT_SCOPE_LEMMA_REQ
    ];
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 0u32, 20u32, 0u32];
    let pt: Array<U32> = [PF_LEMMA_INST, 0u32, 4u32, 0u32 | (0xFFFFu32 << 16)];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_LEMMA { return 194u32; }
    0u32
}

// Phase 1 (#7): forged K_EXT-tainted requires witness (PF_ASSUME_USER) -> PCHK_ERR_BAD_LEMMA.
fn run_case_forged_lemma_kext_req(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_ARG_LINK, 2u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n3
    let _ = tcb_push_row(&t, OP_CALL, 77u32, 3u32, 0u32, 0u32, 0u32, TY_UNIT); // n4
    let pside: Array<U32> = [
        10u32, 0u32, 0u32, 4u32,
        77u32, 1u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 20u32, PFACT_SCOPE_LEMMA | (1u32 << 16),
        77u32, 0u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 10u32, PFACT_SCOPE_LEMMA_REQ
    ];
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 2u32, 0u32, 0u32, 10u32, 0u32,
        PFACT_UINTERVAL, 2u32, 0u32, 0u32, 20u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_ASSUME_USER, 0u32, U32_MAX, U32_MAX,
        PF_LEMMA_INST, 1u32, 4u32, 0u32 | (0u32 << 16)
    ];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_LEMMA { return 195u32; }
    0u32
}

// Phase 1 (#8): forged too-weak requires witness (caller K_CORE [0,20], lemma requires [0,10]) -> PCHK_ERR_BAD_LEMMA.
fn run_case_forged_lemma_weak_req(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_ARG_LINK, 2u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n3
    let _ = tcb_push_row(&t, OP_CALL, 77u32, 3u32, 0u32, 0u32, 0u32, TY_UNIT); // n4
    let pside: Array<U32> = [
        10u32, 0u32, 1u32, 26u32,
        2u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 2u32, 14u32, 0u32,
        OP_CONST, 20u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_LE_U, 2u32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL,
        77u32, 1u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 20u32, PFACT_SCOPE_LEMMA | (1u32 << 16),
        77u32, 0u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 10u32, PFACT_SCOPE_LEMMA_REQ
    ];
    let ft: Array<U32> = [
        PFACT_REL_EQ, 2u32, 0u32, 0u32, 0u32, PFACT_SCOPE_PARAM,
        PFACT_UINTERVAL, 2u32, 0u32, 0u32, 20u32, 0u32,
        PFACT_UINTERVAL, 2u32, 0u32, 0u32, 20u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX,
        PF_ASSUME_PRE, 1u32, U32_MAX, U32_MAX,
        PF_LEMMA_INST, 2u32, 4u32, 0u32 | (1u32 << 16)
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_LEMMA { return 196u32; }
    0u32
}

// Phase 1 (#9): forged wrong argument substitution (args[1] instead of args[0]) AND wrong callee_id -> PCHK_ERR_BAD_LEMMA.
fn run_case_forged_lemma_wrong_arg_and_callee(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let _ = tcb_push_row(&t, OP_ARG_LINK, 2u32, 5u32, 0u32, 0u32, 0u32, 0u32); // n4
    let _ = tcb_push_row(&t, OP_ARG_LINK, 3u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n5
    let _ = tcb_push_row(&t, OP_CALL, 77u32, 4u32, 0u32, 0u32, 0u32, TY_UNIT); // n6
    // Subcase A: conclusion claims r14 (args[1]) while contract tgt_ord == 0 (args[0] = r7).
    let pside_a: Array<U32> = [
        10u32, 0u32, 0u32, 4u32,
        77u32, 2u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 255u32, PFACT_SCOPE_LEMMA
    ];
    let ft_a: Array<U32> = [PFACT_UINTERVAL, 3u32, 0u32, 0u32, 255u32, 0u32];
    let pt: Array<U32> = [PF_LEMMA_INST, 0u32, 6u32, 0u32 | (0xFFFFu32 << 16)];
    if proof_check_tape_bound(&pt, &ft_a, 0u32, &t, &pside_a, err) || err[0] != PCHK_ERR_BAD_LEMMA { return 197u32; }
    // Subcase B: contract callee_id == 88 while OP_CALL targets 77.
    let pside_b: Array<U32> = [
        10u32, 0u32, 0u32, 4u32,
        88u32, 2u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 255u32, PFACT_SCOPE_LEMMA
    ];
    let ft_b: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 0u32, 255u32, 0u32];
    if proof_check_tape_bound(&pt, &ft_b, 0u32, &t, &pside_b, err) || err[0] != PCHK_ERR_BAD_LEMMA { return 198u32; }
    0u32
}

// Phase 1 (#10): forged scope leak (branch-scoped K_CORE req witness -> global fl == 0 conclusion) -> PCHK_ERR_BAD_LEMMA.
fn run_case_forged_lemma_scope_leak(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let _ = tcb_push_row(&t, OP_I32_LT_U, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // n4
    let _ = tcb_push_row(&t, OP_BRANCH, 4u32, 6u32, 0u32, 0u32, 0u32, 10u32); // n5
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n6
    let _ = tcb_push_row(&t, OP_ARG_LINK, 2u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n7
    let _ = tcb_push_row(&t, OP_CALL, 77u32, 7u32, 0u32, 0u32, 0u32, TY_UNIT); // n8
    let _ = tcb_push_row(&t, OP_RETURN, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n9
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n10
    let _ = tcb_push_row(&t, OP_RETURN, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n11
    let pside: Array<U32> = [
        10u32, 0u32, 0u32, 4u32,
        77u32, 1u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 20u32, PFACT_SCOPE_LEMMA | (1u32 << 16),
        77u32, 0u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 10u32, PFACT_SCOPE_LEMMA_REQ
    ];
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 2u32, 6u32, 0u32, 9u32, PFACT_SCOPE_ROW,
        PFACT_UINTERVAL, 2u32, 0u32, 0u32, 20u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_BRANCH_REFINE, 0u32, U32_MAX, 5u32 | U32_SIGN_BIT,
        PF_LEMMA_INST, 1u32, 8u32, 0u32 | (0u32 << 16)
    ];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_LEMMA { return 199u32; }
    0u32
}

// Phase 1 (#11): forged malformed contract table (stray REQ or truncated req entries) -> PCHK_ERR_BAD_SHAPE.
fn run_case_forged_lemma_malformed_contract_table(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_ARG_LINK, 2u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n3
    let _ = tcb_push_row(&t, OP_CALL, 77u32, 3u32, 0u32, 0u32, 0u32, TY_UNIT); // n4
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 0u32, 255u32, 0u32];
    let pt: Array<U32> = [PF_LEMMA_INST, 0u32, 4u32, 0u32 | (0xFFFFu32 << 16)];
    // Subcase A: stray PFACT_SCOPE_LEMMA_REQ without preceding PFACT_SCOPE_LEMMA header.
    let pside_stray: Array<U32> = [
        10u32, 0u32, 0u32, 4u32,
        77u32, 0u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 10u32, PFACT_SCOPE_LEMMA_REQ
    ];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &pside_stray, err) || err[0] != PCHK_ERR_BAD_SHAPE { return 200u32; }
    // Subcase B: header claims req_count == 2 but only 1 PFACT_SCOPE_LEMMA_REQ entry follows.
    let pside_trunc: Array<U32> = [
        10u32, 0u32, 0u32, 4u32,
        77u32, 1u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 20u32, PFACT_SCOPE_LEMMA | (2u32 << 16),
        77u32, 0u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 10u32, PFACT_SCOPE_LEMMA_REQ
    ];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &pside_trunc, err) || err[0] != PCHK_ERR_BAD_SHAPE { return 201u32; }
    0u32
}

// Reviewer 3 P0-1: PF_DISCHARGE(0, f_const, U32_MAX) on POB_LEMMA_CALL must fail with PCHK_ERR_BAD_OB.
fn run_case_forged_pob_lemma_call_const_witness(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let pside: Array<U32> = [
        10u32, 0u32, 1u32, 26u32,
        2u32, POB_LEMMA_CALL, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 2u32, 14u32, 0u32,
        OP_ARG_LINK, 2u32, 0u32, 0u32, 0u32, 0u32, 0u32,
        OP_CALL, 77u32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_UNIT,
        77u32, 1u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 255u32, PFACT_SCOPE_LEMMA
    ];
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 5u32, 5u32, 0u32];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_OB { return 202u32; }
    0u32
}

// Reviewer 3 P0-2: global (fl == 0) PF_LEMMA_INST concluding PFACT_ARR_MIN_LEN with SVC_ARRAY_TRUNCATE must fail.
fn run_case_forged_lemma_inst_global_arr_trunc(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // n2
    let _ = tcb_push_row(&t, OP_ARG_LINK, 2u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n3
    let _ = tcb_push_row(&t, OP_CALL, 77u32, 3u32, 0u32, 0u32, 0u32, TY_UNIT); // n4
    let _ = tcb_push_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_TRUNCATE, 3u32, 0u32, 0u32, 0u32, TY_VOID); // n5
    let pside: Array<U32> = [
        10u32, 0u32, 0u32, 4u32,
        77u32, 1u32, PFACT_ARR_MIN_LEN, 0u32, 0u32, 1u32, 0u32, PFACT_SCOPE_LEMMA
    ];
    let ft: Array<U32> = [PFACT_ARR_MIN_LEN, 2u32, 0u32, 1u32, 0u32, 0u32];
    let pt: Array<U32> = [PF_LEMMA_INST, 0u32, 4u32, 0u32 | (0xFFFFu32 << 16)];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_LEMMA { return 203u32; }
    0u32
}

// Reviewer 3 P0-3: PF_LEMMA_INST concluding PFACT_REL_LT on TY_I32 signed args must fail with PCHK_ERR_BAD_LEMMA.
fn run_case_forged_lemma_inst_rel_lt_signed(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_I32); // n2
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_I32); // n3
    let _ = tcb_push_row(&t, OP_ARG_LINK, 2u32, 5u32, 0u32, 0u32, 0u32, 0u32); // n4
    let _ = tcb_push_row(&t, OP_ARG_LINK, 3u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n5
    let _ = tcb_push_row(&t, OP_CALL, 77u32, 4u32, 0u32, 0u32, 0u32, TY_UNIT); // n6
    let pside: Array<U32> = [
        10u32, 0u32, 0u32, 4u32,
        77u32, 2u32, PFACT_REL_LT, 0u32, 1u32, 0u32, 0u32, PFACT_SCOPE_LEMMA
    ];
    let ft: Array<U32> = [PFACT_REL_LT, 2u32, 3u32, 0u32, 0u32, 0u32];
    let pt: Array<U32> = [PF_LEMMA_INST, 0u32, 6u32, 0u32 | (0xFFFFu32 << 16)];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_LEMMA { return 204u32; }
    0u32
}

// Phase 2 (#1): valid reflexivity PF_CONG(f_eq, U32_MAX, U32_MAX) for r == r -> PASS, K_CORE.
fn run_case_valid_cong_refl_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let ft: Array<U32> = [PFACT_REL_EQ, 2u32, 2u32, 0u32, 0u32, 0u32];
    let pt: Array<U32> = [PF_CONG, 0u32, U32_MAX, U32_MAX];
    let empty: Array<U32> = [];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &empty, &e6) { return 205u32; }
    if e6[0] != PCHK_OK || e6[2] < 1u32 || e6[3] != 0u32 { return 206u32; }
    0u32
}

// Phase 2 (#2): valid commutativity PF_CONG(f_eq, U32_MAX, U32_MAX) for OP_I32_ADD(p0, p1) == OP_I32_ADD(p1, p0) -> PASS, K_CORE.
fn run_case_valid_cong_comm_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let _ = tcb_push_row(&t, OP_I32_ADD, 2u32, 3u32, 0u32, 0u32, 0u32, TY_U32); // n4
    let _ = tcb_push_row(&t, OP_I32_ADD, 3u32, 2u32, 0u32, 0u32, 0u32, TY_U32); // n5
    let ft: Array<U32> = [PFACT_REL_EQ, 4u32, 5u32, 0u32, 0u32, 0u32];
    let pt: Array<U32> = [PF_CONG, 0u32, U32_MAX, U32_MAX];
    let empty: Array<U32> = [];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &empty, &e6) { return 207u32; }
    if e6[0] != PCHK_OK || e6[2] < 1u32 || e6[3] != 0u32 { return 208u32; }
    0u32
}

// Phase 2 (#3): valid symmetry PF_CONG(f_yx, f_xy, U32_MAX) -> PASS, K_CORE.
fn run_case_valid_cong_sym_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: x
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: y
    let _ = tcb_push_row(&t, OP_I32_EQ, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // 21: x == y
    let _ = tcb_push_row(&t, OP_BRANCH, 4u32, 6u32, 0u32, 0u32, 0u32, 8u32); // 28: br
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 35: b_yes
    let _ = tcb_push_row(&t, OP_RETURN, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 42
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 49: b_no
    let _ = tcb_push_row(&t, OP_RETURN, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 56
    let ft: Array<U32> = [
        PFACT_REL_EQ, 2u32, 3u32, 6u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 3u32, 2u32, 6u32, 0u32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_BRANCH_REFINE, 0u32, U32_MAX, 5u32 | U32_SIGN_BIT,
        PF_CONG, 1u32, 0u32, U32_MAX
    ];
    let empty: Array<U32> = [];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &empty, &e6) { return 209u32; }
    if e6[0] != PCHK_OK || e6[2] < 2u32 || e6[3] != 0u32 { return 210u32; }
    0u32
}

// Phase 2 (#4): valid binary congruence PF_CONG(f_add_eq, f_xy, U32_MAX) for OP_I32_ADD(x, c) == OP_I32_ADD(y, c) -> PASS, K_CORE.
fn run_case_valid_cong_bin_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: x
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: y
    let _ = tcb_push_row(&t, OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 21: c
    let _ = tcb_push_row(&t, OP_I32_ADD, 2u32, 4u32, 0u32, 0u32, 0u32, TY_U32); // 28: x + c
    let _ = tcb_push_row(&t, OP_I32_ADD, 3u32, 4u32, 0u32, 0u32, 0u32, TY_U32); // 35: y + c
    let _ = tcb_push_row(&t, OP_I32_EQ, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // 42: x == y
    let _ = tcb_push_row(&t, OP_BRANCH, 7u32, 9u32, 0u32, 0u32, 0u32, 11u32); // 49: br
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 56: b_yes
    let _ = tcb_push_row(&t, OP_RETURN, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 63
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 70: b_no
    let _ = tcb_push_row(&t, OP_RETURN, 6u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 77
    let ft: Array<U32> = [
        PFACT_REL_EQ, 2u32, 3u32, 9u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 5u32, 6u32, 9u32, 0u32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_BRANCH_REFINE, 0u32, U32_MAX, 8u32 | U32_SIGN_BIT,
        PF_CONG, 1u32, 0u32, U32_MAX
    ];
    let empty: Array<U32> = [];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &empty, &e6) { return 211u32; }
    if e6[0] != PCHK_OK || e6[2] < 2u32 || e6[3] != 0u32 { return 212u32; }
    0u32
}

// Phase 2 (#5): valid interval transport PF_CONG(f_y_iv, f_xy, f_x_iv) transferring x in [0, 10] to y in [0, 10] -> PASS, K_CORE.
fn run_case_valid_cong_interval_transport_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: x
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: y
    let _ = tcb_push_row(&t, OP_I32_EQ, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // 21: x == y
    let _ = tcb_push_row(&t, OP_BRANCH, 4u32, 6u32, 0u32, 0u32, 0u32, 8u32); // 28: br
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 35: b_yes
    let _ = tcb_push_row(&t, OP_RETURN, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 42
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 49: b_no
    let _ = tcb_push_row(&t, OP_RETURN, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 56
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        2u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 2u32, 14u32, 0u32,
        OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_LE_U, 2u32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [
        PFACT_REL_EQ, 2u32, 0u32, 0u32, 0u32, PFACT_SCOPE_PARAM,
        PFACT_UINTERVAL, 2u32, 0u32, 0u32, 10u32, 0u32,
        PFACT_REL_EQ, 2u32, 3u32, 6u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_UINTERVAL, 3u32, 6u32, 0u32, 10u32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX,
        PF_ASSUME_PRE, 1u32, U32_MAX, U32_MAX,
        PF_BRANCH_REFINE, 2u32, U32_MAX, 5u32 | U32_SIGN_BIT,
        PF_CONG, 3u32, 2u32, 1u32
    ];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 1u32, &t, &pside, &e6) { return 213u32; }
    if e6[0] != PCHK_OK || e6[2] != 3u32 || e6.length < 24u32 { return 214u32; }
    0u32
}

// Phase 2 (#6): forged non-commutative swap OP_I32_SUB(p0, p1) == OP_I32_SUB(p1, p0) -> PCHK_ERR_BAD_CONG.
fn run_case_forged_cong_sub_comm(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let _ = tcb_push_row(&t, OP_I32_SUB, 2u32, 3u32, 0u32, 0u32, 0u32, TY_U32); // n4
    let _ = tcb_push_row(&t, OP_I32_SUB, 3u32, 2u32, 0u32, 0u32, 0u32, TY_U32); // n5
    let ft: Array<U32> = [PFACT_REL_EQ, 4u32, 5u32, 0u32, 0u32, 0u32];
    let pt: Array<U32> = [PF_CONG, 0u32, U32_MAX, U32_MAX];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_CONG { return 215u32; }
    0u32
}

// Phase 2 (#7): forged division congruence on trapping OP_I32_DIV_U -> PCHK_ERR_BAD_CONG.
fn run_case_forged_cong_div_u(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: x
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: y
    let _ = tcb_push_row(&t, OP_CONST, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 21: c
    let _ = tcb_push_row(&t, OP_I32_DIV_U, 2u32, 4u32, 0u32, 0u32, 0u32, TY_U32); // 28: x / c
    let _ = tcb_push_row(&t, OP_I32_DIV_U, 3u32, 4u32, 0u32, 0u32, 0u32, TY_U32); // 35: y / c
    let _ = tcb_push_row(&t, OP_I32_EQ, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // 42: x == y
    let _ = tcb_push_row(&t, OP_BRANCH, 7u32, 9u32, 0u32, 0u32, 0u32, 11u32); // 49: br
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 56: b_yes
    let _ = tcb_push_row(&t, OP_RETURN, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 63
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 70: b_no
    let _ = tcb_push_row(&t, OP_RETURN, 6u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 77
    let ft: Array<U32> = [
        PFACT_REL_EQ, 2u32, 3u32, 9u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 5u32, 6u32, 9u32, 0u32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_BRANCH_REFINE, 0u32, U32_MAX, 8u32 | U32_SIGN_BIT,
        PF_CONG, 1u32, 0u32, U32_MAX
    ];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_CONG { return 216u32; }
    0u32
}

// Phase 2 (#8): forged float equality PF_CONG on TY_F32 (NaN breaks reflexivity) -> PCHK_ERR_BAD_CONG.
fn run_case_forged_cong_f32_eq(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_F32); // n2
    let ft: Array<U32> = [PFACT_REL_EQ, 2u32, 2u32, 0u32, 0u32, 0u32];
    let pt: Array<U32> = [PF_CONG, 0u32, U32_MAX, U32_MAX];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_CONG { return 217u32; }
    0u32
}

// Phase 2 (#9): forged scope leak using branch-scoped x == y to derive global (fl == 0) y in [0, 10] -> PCHK_ERR_BAD_CONG.
fn run_case_forged_cong_scope_leak(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: x
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: y
    let _ = tcb_push_row(&t, OP_I32_EQ, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // 21: x == y
    let _ = tcb_push_row(&t, OP_BRANCH, 4u32, 6u32, 0u32, 0u32, 0u32, 8u32); // 28: br
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 35: b_yes
    let _ = tcb_push_row(&t, OP_RETURN, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 42
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 49: b_no
    let _ = tcb_push_row(&t, OP_RETURN, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 56
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        2u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 2u32, 14u32, 0u32,
        OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_LE_U, 2u32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [
        PFACT_REL_EQ, 2u32, 0u32, 0u32, 0u32, PFACT_SCOPE_PARAM,
        PFACT_UINTERVAL, 2u32, 0u32, 0u32, 10u32, 0u32,
        PFACT_REL_EQ, 2u32, 3u32, 6u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_UINTERVAL, 3u32, 0u32, 0u32, 10u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX,
        PF_ASSUME_PRE, 1u32, U32_MAX, U32_MAX,
        PF_BRANCH_REFINE, 2u32, U32_MAX, 5u32 | U32_SIGN_BIT,
        PF_CONG, 3u32, 2u32, 1u32
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_CONG { return 218u32; }
    0u32
}

// Phase 2 (#10): forged tightening in interval transport (x in [0, 20] -> y in [0, 10]) -> PCHK_ERR_BAD_CONG.
fn run_case_forged_cong_interval_tighten(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: x
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: y
    let _ = tcb_push_row(&t, OP_I32_EQ, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // 21: x == y
    let _ = tcb_push_row(&t, OP_BRANCH, 4u32, 6u32, 0u32, 0u32, 0u32, 8u32); // 28: br
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 35: b_yes
    let _ = tcb_push_row(&t, OP_RETURN, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 42
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 49: b_no
    let _ = tcb_push_row(&t, OP_RETURN, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 56
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        2u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 2u32, 14u32, 0u32,
        OP_CONST, 20u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_LE_U, 2u32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [
        PFACT_REL_EQ, 2u32, 0u32, 0u32, 0u32, PFACT_SCOPE_PARAM,
        PFACT_UINTERVAL, 2u32, 0u32, 0u32, 20u32, 0u32,
        PFACT_REL_EQ, 2u32, 3u32, 6u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_UINTERVAL, 3u32, 6u32, 0u32, 10u32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX,
        PF_ASSUME_PRE, 1u32, U32_MAX, U32_MAX,
        PF_BRANCH_REFINE, 2u32, U32_MAX, 5u32 | U32_SIGN_BIT,
        PF_CONG, 3u32, 2u32, 1u32
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, err) || err[0] != PCHK_ERR_BAD_CONG { return 219u32; }
    0u32
}

// Phase 2 (#11): Case A3 valid pure unary congruence PF_CONG(OP_I32_EQZ(x) == OP_I32_EQZ(y), f_xy, U32_MAX) -> PASS, K_CORE.
fn run_case_valid_cong_unary_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: x
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: y
    let _ = tcb_push_row(&t, OP_I32_EQZ, 2u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL); // 21: eqz(x)
    let _ = tcb_push_row(&t, OP_I32_EQZ, 3u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL); // 28: eqz(y)
    let _ = tcb_push_row(&t, OP_I32_EQ, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // 35: x == y
    let _ = tcb_push_row(&t, OP_BRANCH, 6u32, 8u32, 0u32, 0u32, 0u32, 10u32); // 42: br
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 49: b_yes
    let _ = tcb_push_row(&t, OP_RETURN, 4u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL); // 56
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 63: b_no
    let _ = tcb_push_row(&t, OP_RETURN, 5u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL); // 70
    let ft: Array<U32> = [
        PFACT_REL_EQ, 2u32, 3u32, 8u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_EQ, 4u32, 5u32, 8u32, 0u32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_BRANCH_REFINE, 0u32, U32_MAX, 7u32 | U32_SIGN_BIT,
        PF_CONG, 1u32, 0u32, U32_MAX
    ];
    let empty: Array<U32> = [];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &empty, &e6) { return 220u32; }
    if e6[0] != PCHK_OK || e6[2] < 2u32 || e6[3] != 0u32 { return 221u32; }
    0u32
}

// Phase 2 (#12): Case B valid PFACT_SINTERVAL transport -> PASS, K_CORE.
fn run_case_valid_cong_sinterval_transport_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 0xFFFF_FFFBu32, 0u32, 0u32, 0u32, 0u32, TY_I32); // 7: -5i32
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_I32); // 14: y
    let _ = tcb_push_row(&t, OP_I32_EQ, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // 21: -5 == y
    let _ = tcb_push_row(&t, OP_BRANCH, 4u32, 6u32, 0u32, 0u32, 0u32, 8u32); // 28: br
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 35: b_yes
    let _ = tcb_push_row(&t, OP_RETURN, 3u32, 0u32, 0u32, 0u32, 0u32, TY_I32); // 42
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 49: b_no
    let _ = tcb_push_row(&t, OP_RETURN, 2u32, 0u32, 0u32, 0u32, 0u32, TY_I32); // 56
    let ft: Array<U32> = [
        PFACT_SINTERVAL, 2u32, 0u32, 0xFFFF_FFFBu32, 0xFFFF_FFFBu32, 0u32,
        PFACT_REL_EQ, 2u32, 3u32, 6u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_SINTERVAL, 3u32, 6u32, 0xFFFF_FFFBu32, 0xFFFF_FFFBu32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_BRANCH_REFINE, 1u32, U32_MAX, 5u32 | U32_SIGN_BIT,
        PF_CONG, 2u32, 1u32, 0u32
    ];
    let empty: Array<U32> = [];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &empty, &e6) { return 222u32; }
    if e6[0] != PCHK_OK || e6[2] != 3u32 || e6[3] != 0u32 { return 223u32; }
    0u32
}

// Phase 2 (#13): Case B forged PFACT_SINTERVAL -> PFACT_UINTERVAL mismatch -> PCHK_ERR_BAD_CONG.
fn run_case_forged_cong_sinterval_mismatch(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 0xFFFF_FFFBu32, 0u32, 0u32, 0u32, 0u32, TY_I32); // n2
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_I32); // n3
    let _ = tcb_push_row(&t, OP_I32_EQ, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // n4
    let _ = tcb_push_row(&t, OP_BRANCH, 4u32, 6u32, 0u32, 0u32, 0u32, 8u32); // n5
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n6
    let _ = tcb_push_row(&t, OP_RETURN, 3u32, 0u32, 0u32, 0u32, 0u32, TY_I32); // n7
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n8
    let _ = tcb_push_row(&t, OP_RETURN, 2u32, 0u32, 0u32, 0u32, 0u32, TY_I32); // n9
    let ft: Array<U32> = [
        PFACT_SINTERVAL, 2u32, 0u32, 0xFFFF_FFFBu32, 0xFFFF_FFFBu32, 0u32,
        PFACT_REL_EQ, 2u32, 3u32, 6u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_UINTERVAL, 3u32, 6u32, 0u32, 0xFFFF_FFFFu32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_BRANCH_REFINE, 1u32, U32_MAX, 5u32 | U32_SIGN_BIT,
        PF_CONG, 2u32, 1u32, 0u32
    ];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_CONG { return 224u32; }
    0u32
}

// Phase 2 (#14): Case C valid PFACT_REL_LT / PFACT_REL_LE / PFACT_REL_NE transport -> PASS, K_CORE.
fn run_case_valid_cong_rel_transport_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: a = 5
    let _ = tcb_push_row(&t, OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: b = 10
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 21: c
    let _ = tcb_push_row(&t, OP_I32_EQ, 3u32, 4u32, 0u32, 0u32, 0u32, TY_BOOL); // 28: b == c
    let _ = tcb_push_row(&t, OP_BRANCH, 5u32, 7u32, 0u32, 0u32, 0u32, 9u32); // 35: br
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 42: b_yes
    let _ = tcb_push_row(&t, OP_RETURN, 4u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 49
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 56: b_no
    let _ = tcb_push_row(&t, OP_RETURN, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 63
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 2u32, 0u32, 5u32, 5u32, 0u32,
        PFACT_UINTERVAL, 3u32, 0u32, 10u32, 10u32, 0u32,
        PFACT_REL_LT, 2u32, 3u32, 0u32, 0u32, 0u32,
        PFACT_REL_LE, 2u32, 3u32, 0u32, 0u32, 0u32,
        PFACT_REL_NE, 2u32, 3u32, 0u32, 0u32, 0u32,
        PFACT_REL_EQ, 3u32, 4u32, 7u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_LT, 2u32, 4u32, 7u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_LE, 2u32, 4u32, 7u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_NE, 2u32, 4u32, 7u32, 0u32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_CONST, 1u32, 3u32, U32_MAX,
        PF_REL_INTRO, 2u32, 0u32, 1u32,
        PF_REL_INTRO, 3u32, 0u32, 1u32,
        PF_REL_INTRO, 4u32, 0u32, 1u32,
        PF_BRANCH_REFINE, 5u32, U32_MAX, 6u32 | U32_SIGN_BIT,
        PF_CONG, 6u32, 5u32, 2u32,
        PF_CONG, 7u32, 5u32, 3u32,
        PF_CONG, 8u32, 5u32, 4u32
    ];
    let empty: Array<U32> = [];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &empty, &e6) { return 225u32; }
    if e6[0] != PCHK_OK || e6[2] != 9u32 || e6[3] != 0u32 { return 226u32; }
    0u32
}

// Phase 2 (#15): Case C forged reversed polarity (a < b, b == c => c < a) -> PCHK_ERR_BAD_CONG.
fn run_case_forged_cong_rel_polarity_mismatch(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n4
    let _ = tcb_push_row(&t, OP_I32_EQ, 3u32, 4u32, 0u32, 0u32, 0u32, TY_BOOL); // n5
    let _ = tcb_push_row(&t, OP_BRANCH, 5u32, 7u32, 0u32, 0u32, 0u32, 9u32); // n6
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n7
    let _ = tcb_push_row(&t, OP_RETURN, 4u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n8
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n9
    let _ = tcb_push_row(&t, OP_RETURN, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n10
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 2u32, 0u32, 5u32, 5u32, 0u32,
        PFACT_UINTERVAL, 3u32, 0u32, 10u32, 10u32, 0u32,
        PFACT_REL_LT, 2u32, 3u32, 0u32, 0u32, 0u32,
        PFACT_REL_EQ, 3u32, 4u32, 7u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_LT, 4u32, 2u32, 7u32, 0u32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_CONST, 1u32, 3u32, U32_MAX,
        PF_REL_INTRO, 2u32, 0u32, 1u32,
        PF_BRANCH_REFINE, 3u32, U32_MAX, 6u32 | U32_SIGN_BIT,
        PF_CONG, 4u32, 3u32, 2u32
    ];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_CONG { return 227u32; }
    0u32
}

// Phase 2 (#16): Case C forged mismatched type in relation transport (b: U32, d: I32) -> PCHK_ERR_BAD_CONG.
fn run_case_forged_cong_rel_type_mismatch(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_I32); // n4
    let _ = tcb_push_row(&t, OP_I32_EQ, 3u32, 4u32, 0u32, 0u32, 0u32, TY_BOOL); // n5
    let _ = tcb_push_row(&t, OP_BRANCH, 5u32, 7u32, 0u32, 0u32, 0u32, 9u32); // n6
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n7
    let _ = tcb_push_row(&t, OP_RETURN, 4u32, 0u32, 0u32, 0u32, 0u32, TY_I32); // n8
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n9
    let _ = tcb_push_row(&t, OP_RETURN, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n10
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 2u32, 0u32, 5u32, 5u32, 0u32,
        PFACT_UINTERVAL, 3u32, 0u32, 10u32, 10u32, 0u32,
        PFACT_REL_LT, 2u32, 3u32, 0u32, 0u32, 0u32,
        PFACT_REL_EQ, 3u32, 4u32, 0u32, 0u32, 0u32,
        PFACT_REL_LT, 2u32, 4u32, 0u32, 0u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_CONST, 1u32, 3u32, U32_MAX,
        PF_REL_INTRO, 2u32, 0u32, 1u32,
        PF_ASSUME_PRE, 3u32, U32_MAX, U32_MAX,
        PF_CONG, 4u32, 3u32, 2u32
    ];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_CONG { return 228u32; }
    0u32
}

// Phase 2 (#17): Forged PF_CONG on OP_BLOCK and OP_TRAP -> PCHK_ERR_BAD_CONG.
fn run_case_forged_cong_block_trap(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = t.push_item(u32_pair(OP_BLOCK, 0u32), 0u64, 0u64, u32_pair(0u32, TY_U32));
    let _ = tcb_push_row(&t, OP_TRAP, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let empty: Array<U32> = [];
    let ft1: Array<U32> = [PFACT_REL_EQ, 2u32, 2u32, 0u32, 0u32, 0u32];
    let pt1: Array<U32> = [PF_CONG, 0u32, U32_MAX, U32_MAX];
    if proof_check_tape_bound(&pt1, &ft1, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_CONG { return 229u32; }
    let ft2: Array<U32> = [PFACT_REL_EQ, 3u32, 3u32, 0u32, 0u32, 0u32];
    let pt2: Array<U32> = [PF_CONG, 0u32, U32_MAX, U32_MAX];
    if proof_check_tape_bound(&pt2, &ft2, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_CONG { return 230u32; }
    0u32
}

// Phase 2 (#18): Forged PF_CONG on OP_REBRAND from TY_F32 -> PCHK_ERR_BAD_CONG.
fn run_case_forged_cong_rebrand_f32(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_F32); // 7: f0: F32
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_F32); // 14: f1: F32
    let _ = tcb_push_row(&t, OP_REBRAND, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 21
    let _ = tcb_push_row(&t, OP_REBRAND, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 28
    let ft: Array<U32> = [
        PFACT_REL_EQ, 2u32, 3u32, 0u32, 0u32, 0u32,
        PFACT_REL_EQ, 4u32, 5u32, 0u32, 0u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_CONG, 1u32, 0u32, U32_MAX
    ];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_CONG { return 231u32; }
    0u32
}

// Phase 2 (#19): Forged PF_CONG on non-canonical OP_CONST (0x105 on TY_U8) -> PCHK_ERR_BAD_CONG.
fn run_case_forged_cong_noncanon_const(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 0x105u32, 0u32, 0u32, 0u32, 0u32, TY_U8); // n2
    let _ = tcb_push_row(&t, OP_CONST, 0x105u32, 0u32, 0u32, 0u32, 0u32, TY_U8); // n3
    let ft: Array<U32> = [PFACT_REL_EQ, 2u32, 3u32, 0u32, 0u32, 0u32];
    let pt: Array<U32> = [PF_CONG, 0u32, U32_MAX, U32_MAX];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_CONG { return 232u32; }
    0u32
}

// Phase 2 (#20): Forged PF_CONG on OP_CALL -> PCHK_ERR_BAD_CONG.
fn run_case_forged_cong_call(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CALL, 77u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_CALL, 77u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let ft: Array<U32> = [PFACT_REL_EQ, 2u32, 3u32, 0u32, 0u32, 0u32];
    let pt: Array<U32> = [PF_CONG, 0u32, U32_MAX, U32_MAX];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_CONG { return 233u32; }
    0u32
}

// Phase 2 (#21): Forged PF_CONG with mismatched operand types (U32 vs I32) -> PCHK_ERR_BAD_CONG.
fn run_case_forged_cong_operand_type_mismatch(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_I32); // n3
    let _ = tcb_push_row(&t, OP_I32_EQZ, 2u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL); // n4
    let _ = tcb_push_row(&t, OP_I32_EQZ, 3u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL); // n5
    let ft: Array<U32> = [
        PFACT_REL_EQ, 2u32, 3u32, 0u32, 0u32, 0u32,
        PFACT_REL_EQ, 4u32, 5u32, 0u32, 0u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_CONG, 1u32, 0u32, U32_MAX
    ];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_CONG { return 234u32; }
    0u32
}

// Phase 2 (#22): Forged PF_REL_INTRO with mismatched row types (TY_U32 vs TY_U8) -> PCHK_ERR_BAD_TRANS.
fn run_case_forged_rel_intro_type_mismatch(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U8); // n3
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 2u32, 0u32, 1u32, 1u32, 0u32,
        PFACT_UINTERVAL, 3u32, 0u32, 10u32, 10u32, 0u32,
        PFACT_REL_LT, 2u32, 3u32, 0u32, 0u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_CONST, 1u32, 3u32, U32_MAX,
        PF_REL_INTRO, 2u32, 0u32, 1u32
    ];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_TRANS { return 235u32; }
    0u32
}

// Phase 3 (#1): Valid Mode 1 structural enum subterm PF_WELL_FOUNDED_IND -> PASS, K_CORE.
fn run_case_valid_wf_ind_enum_subterm_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // 7: enum param
    let _ = tcb_push_row(&t, OP_OBJECT_LOAD, 2u32, 1u32, 0u32, 0u32, 0u32, 16384u32); // 14: subterm load
    let ft: Array<U32> = [PFACT_REL_LT, 3u32, 2u32, 0u32, 0u32, 0u32];
    let pt: Array<U32> = [PF_WELL_FOUNDED_IND, 0u32, U32_MAX, U32_MAX];
    let empty: Array<U32> = [];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &empty, &e6) { return 236u32; }
    if e6[0] != PCHK_OK || e6[2] < 1u32 || e6[3] != 0u32 { return 237u32; }
    0u32
}

// Phase 3 (#2): Valid Mode 2 unsigned scalar PF_WELL_FOUNDED_IND -> PASS, K_CORE.
fn run_case_valid_wf_ind_unsigned_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: m_new
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: m_old
    let _ = tcb_push_row(&t, OP_I32_LT_U, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // 21: m_new < m_old
    let _ = tcb_push_row(&t, OP_BRANCH, 4u32, 6u32, 0u32, 0u32, 0u32, 8u32); // 28: br
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 35: b_yes
    let _ = tcb_push_row(&t, OP_RETURN, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 42
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 49: b_no
    let _ = tcb_push_row(&t, OP_RETURN, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 56
    let ft: Array<U32> = [
        PFACT_REL_LT, 2u32, 3u32, 6u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_LT, 2u32, 3u32, 6u32, 0u32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_BRANCH_REFINE, 0u32, U32_MAX, 5u32 | U32_SIGN_BIT,
        PF_WELL_FOUNDED_IND, 1u32, U32_MAX, 0u32
    ];
    let empty: Array<U32> = [];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &empty, &e6) { return 238u32; }
    if e6[0] != PCHK_OK || e6[2] < 2u32 || e6[3] != 0u32 { return 239u32; }
    0u32
}

// Phase 3 (#3): Valid Mode 3 signed non-negative PFACT_SINTERVAL separation -> PASS, K_CORE.
fn run_case_valid_wf_ind_signed_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 4u32, 0u32, 0u32, 0u32, 0u32, TY_I32); // 7: m_new = 4
    let _ = tcb_push_row(&t, OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_I32); // 14: m_old = 5
    let ft: Array<U32> = [
        PFACT_SINTERVAL, 2u32, 0u32, 4u32, 4u32, 0u32,
        PFACT_SINTERVAL, 3u32, 0u32, 5u32, 5u32, 0u32,
        PFACT_REL_LT, 2u32, 3u32, 0u32, 0u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_CONST, 1u32, 3u32, U32_MAX,
        PF_WELL_FOUNDED_IND, 2u32, 0u32, 1u32
    ];
    let empty: Array<U32> = [];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &empty, &e6) { return 240u32; }
    if e6[0] != PCHK_OK || e6[2] < 3u32 || e6[3] != 0u32 { return 241u32; }
    0u32
}

// Phase 3 (#4): Valid Mode 4a unsigned PFACT_UINTERVAL separation -> PASS, K_CORE.
fn run_case_valid_wf_ind_uinterval_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: m_new = 3
    let _ = tcb_push_row(&t, OP_CONST, 7u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: m_old = 7
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 2u32, 0u32, 3u32, 3u32, 0u32,
        PFACT_UINTERVAL, 3u32, 0u32, 7u32, 7u32, 0u32,
        PFACT_REL_LT, 2u32, 3u32, 0u32, 0u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_CONST, 1u32, 3u32, U32_MAX,
        PF_WELL_FOUNDED_IND, 2u32, 0u32, 1u32
    ];
    let empty: Array<U32> = [];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &empty, &e6) { return 242u32; }
    if e6[0] != PCHK_OK || e6[2] < 3u32 || e6[3] != 0u32 { return 243u32; }
    0u32
}

// Phase 3 (#5): Valid Mode 4b lexicographic 2-component (EQ + LT) -> PASS, K_CORE.
fn run_case_valid_wf_ind_lex_kcore(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 7: c0_new
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 14: c0_old
    let _ = tcb_push_row(&t, OP_PARAM, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 21: m_new
    let _ = tcb_push_row(&t, OP_PARAM, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 28: m_old
    let _ = tcb_push_row(&t, OP_I32_EQ, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // 35: c0_new == c0_old
    let _ = tcb_push_row(&t, OP_BRANCH, 6u32, 8u32, 0u32, 0u32, 0u32, 15u32); // 42: br1 -> b1 / b_no1
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 49: b1
    let _ = tcb_push_row(&t, OP_I32_LT_U, 4u32, 5u32, 0u32, 0u32, 0u32, TY_BOOL); // 56: m_new < m_old
    let _ = tcb_push_row(&t, OP_BRANCH, 9u32, 11u32, 0u32, 0u32, 0u32, 13u32); // 63: br2 -> b2 / b_no2
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 70: b2
    let _ = tcb_push_row(&t, OP_RETURN, 4u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 77
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 84: b_no2
    let _ = tcb_push_row(&t, OP_RETURN, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 91
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // 98: b_no1
    let _ = tcb_push_row(&t, OP_RETURN, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // 105
    let ft: Array<U32> = [
        PFACT_REL_EQ, 2u32, 3u32, 8u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_LT, 4u32, 5u32, 11u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_LT, 4u32, 5u32, 11u32, 0u32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_BRANCH_REFINE, 0u32, U32_MAX, 7u32 | U32_SIGN_BIT,
        PF_BRANCH_REFINE, 1u32, U32_MAX, 10u32 | U32_SIGN_BIT,
        PF_WELL_FOUNDED_IND, 2u32, 0u32, 1u32
    ];
    let empty: Array<U32> = [];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &empty, &e6) { return 244u32; }
    if e6[0] != PCHK_OK || e6[2] < 3u32 || e6[3] != 0u32 { return 245u32; }
    0u32
}

// Phase 3 (#6): Forged structural subterm via OP_ALIAS only (no OP_OBJECT_LOAD) -> PCHK_ERR_BAD_WF_IND.
fn run_case_forged_wf_ind_alias_only(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // n2
    let _ = tcb_push_row(&t, OP_ALIAS, 2u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // n3
    let ft: Array<U32> = [PFACT_REL_LT, 3u32, 2u32, 0u32, 0u32, 0u32];
    let pt: Array<U32> = [PF_WELL_FOUNDED_IND, 0u32, U32_MAX, U32_MAX];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_WF_IND { return 246u32; }
    0u32
}

// Phase 3 (#7): Forged signed negative m_new (-1i32 < 5i32) -> PCHK_ERR_BAD_WF_IND.
fn run_case_forged_wf_ind_signed_neg(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 0xFFFF_FFFFu32, 0u32, 0u32, 0u32, 0u32, TY_I32); // n2
    let _ = tcb_push_row(&t, OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_I32); // n3
    let ft: Array<U32> = [
        PFACT_SINTERVAL, 2u32, 0u32, 0xFFFF_FFFFu32, 0xFFFF_FFFFu32, 0u32,
        PFACT_SINTERVAL, 3u32, 0u32, 5u32, 5u32, 0u32,
        PFACT_REL_LT, 2u32, 3u32, 0u32, 0u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_CONST, 1u32, 3u32, U32_MAX,
        PF_WELL_FOUNDED_IND, 2u32, 0u32, 1u32
    ];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_WF_IND { return 247u32; }
    0u32
}

// Phase 3 (#8): Forged signed non-decreasing (5i32 vs 4i32, hi1 >= lo2) -> PCHK_ERR_BAD_WF_IND.
fn run_case_forged_wf_ind_signed_nondec(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_I32); // n2
    let _ = tcb_push_row(&t, OP_CONST, 4u32, 0u32, 0u32, 0u32, 0u32, TY_I32); // n3
    let ft: Array<U32> = [
        PFACT_SINTERVAL, 2u32, 0u32, 5u32, 5u32, 0u32,
        PFACT_SINTERVAL, 3u32, 0u32, 4u32, 4u32, 0u32,
        PFACT_REL_LT, 2u32, 3u32, 0u32, 0u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_CONST, 1u32, 3u32, U32_MAX,
        PF_WELL_FOUNDED_IND, 2u32, 0u32, 1u32
    ];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_WF_IND { return 248u32; }
    0u32
}

// Phase 3 (#9): Forged unsigned PFACT_REL_LE instead of PFACT_REL_LT -> PCHK_ERR_BAD_WF_IND.
fn run_case_forged_wf_ind_rel_le(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let _ = tcb_push_row(&t, OP_I32_LE_U, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // n4
    let _ = tcb_push_row(&t, OP_BRANCH, 4u32, 6u32, 0u32, 0u32, 0u32, 8u32); // n5
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n6
    let _ = tcb_push_row(&t, OP_RETURN, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n7
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n8
    let _ = tcb_push_row(&t, OP_RETURN, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n9
    let ft: Array<U32> = [
        PFACT_REL_LE, 2u32, 3u32, 6u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_LT, 2u32, 3u32, 6u32, 0u32, PFACT_SCOPE_ROW
    ];
    let pt: Array<U32> = [
        PF_BRANCH_REFINE, 0u32, U32_MAX, 5u32 | U32_SIGN_BIT,
        PF_WELL_FOUNDED_IND, 1u32, U32_MAX, 0u32
    ];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_WF_IND { return 249u32; }
    0u32
}

// Phase 3 (#10): Forged mismatched types (TY_U8 vs TY_U32) -> PCHK_ERR_BAD_WF_IND.
fn run_case_forged_wf_ind_type_mismatch(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_CONST, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U8); // n2
    let _ = tcb_push_row(&t, OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let ft: Array<U32> = [
        PFACT_UINTERVAL, 2u32, 0u32, 2u32, 2u32, 0u32,
        PFACT_UINTERVAL, 3u32, 0u32, 5u32, 5u32, 0u32,
        PFACT_REL_LT, 2u32, 3u32, 0u32, 0u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_CONST, 1u32, 3u32, U32_MAX,
        PF_WELL_FOUNDED_IND, 2u32, 0u32, 1u32
    ];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_WF_IND { return 250u32; }
    0u32
}

// Phase 3 (#11): Forged float TY_F32 measure -> PCHK_ERR_BAD_WF_IND.
fn run_case_forged_wf_ind_float_measure(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_F32); // n2
    let _ = tcb_push_row(&t, OP_OBJECT_LOAD, 2u32, 1u32, 0u32, 0u32, 0u32, TY_F32); // n3
    let ft: Array<U32> = [PFACT_REL_LT, 3u32, 2u32, 0u32, 0u32, 0u32];
    let pt: Array<U32> = [PF_WELL_FOUNDED_IND, 0u32, U32_MAX, U32_MAX];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_WF_IND { return 251u32; }
    0u32
}

// Phase 3 (#12): Forged scope escape (block-scoped premise producing global dst) -> PCHK_ERR_BAD_WF_IND.
fn run_case_forged_wf_ind_scope_escape(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let _ = tcb_push_row(&t, OP_I32_LT_U, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // n4
    let _ = tcb_push_row(&t, OP_BRANCH, 4u32, 6u32, 0u32, 0u32, 0u32, 8u32); // n5
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n6
    let _ = tcb_push_row(&t, OP_RETURN, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n7
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n8
    let _ = tcb_push_row(&t, OP_RETURN, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n9
    let ft: Array<U32> = [
        PFACT_REL_LT, 2u32, 3u32, 6u32, 0u32, PFACT_SCOPE_ROW,
        PFACT_REL_LT, 2u32, 3u32, 0u32, 0u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_BRANCH_REFINE, 0u32, U32_MAX, 5u32 | U32_SIGN_BIT,
        PF_WELL_FOUNDED_IND, 1u32, U32_MAX, 0u32
    ];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_WF_IND { return 252u32; }
    0u32
}

// Phase 3 (#13 / P0-1a): Forged structural subterm loading offset 0 (enum tag) -> PCHK_ERR_BAD_WF_IND.
fn run_case_forged_wf_ind_tag_offset0(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // n2
    let _ = tcb_push_row(&t, OP_OBJECT_LOAD, 2u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // n3
    let ft: Array<U32> = [PFACT_REL_LT, 3u32, 2u32, 0u32, 0u32, 0u32];
    let pt: Array<U32> = [PF_WELL_FOUNDED_IND, 0u32, U32_MAX, U32_MAX];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_WF_IND { return 253u32; }
    0u32
}

// Phase 3 (#14 / P0-1b): Forged structural subterm at non-zero offset with mismatched type -> PCHK_ERR_BAD_WF_IND.
fn run_case_forged_wf_ind_subterm_type_mismatch(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // n2
    let _ = tcb_push_row(&t, OP_OBJECT_LOAD, 2u32, 1u32, 0u32, 0u32, 0u32, 16385u32); // n3
    let ft: Array<U32> = [PFACT_REL_LT, 3u32, 2u32, 0u32, 0u32, 0u32];
    let pt: Array<U32> = [PF_WELL_FOUNDED_IND, 0u32, U32_MAX, U32_MAX];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_WF_IND { return 254u32; }
    0u32
}

// Phase 3 (#15 / P0-2a): Forged structural subterm on TY_NOMINAL_REF_BASE (&Nominal) param -> PCHK_ERR_BAD_WF_IND.
fn run_case_forged_wf_ind_nominal_ref_param(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_NOMINAL_REF_BASE); // n2
    let _ = tcb_push_row(&t, OP_OBJECT_LOAD, 2u32, 1u32, 0u32, 0u32, 0u32, TY_NOMINAL_REF_BASE); // n3
    let ft: Array<U32> = [PFACT_REL_LT, 3u32, 2u32, 0u32, 0u32, 0u32];
    let pt: Array<U32> = [PF_WELL_FOUNDED_IND, 0u32, U32_MAX, U32_MAX];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_WF_IND { return 255u32; }
    0u32
}

// Phase 3 (#16 / P0-2b): Forged structural subterm on mutated nominal (OP_OBJECT_STORE on param_row) -> PCHK_ERR_BAD_WF_IND.
fn run_case_forged_wf_ind_mutated_nominal(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // n2
    let _ = tcb_push_row(&t, OP_OBJECT_STORE, 2u32, 1u32, 2u32, 0u32, 0u32, TY_VOID); // n3
    let _ = tcb_push_row(&t, OP_OBJECT_LOAD, 2u32, 1u32, 0u32, 0u32, 0u32, 16384u32); // n4
    let ft: Array<U32> = [PFACT_REL_LT, 4u32, 2u32, 0u32, 0u32, 0u32];
    let pt: Array<U32> = [PF_WELL_FOUNDED_IND, 0u32, U32_MAX, U32_MAX];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_WF_IND { return 7u32; }
    0u32
}

// Phase 3 (#17 / P1-4): Forged structural subterm via spoofed OP_PHI with orphan/unlinked OP_EDGE_MOVE -> PCHK_ERR_BAD_WF_IND.
fn run_case_forged_wf_ind_spoofed_phi(err: Words) -> U32 {
    let t = InstructionTape::new();
    let _ = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // n2
    let _ = tcb_push_row(&t, OP_OBJECT_LOAD, 2u32, 1u32, 0u32, 0u32, 0u32, 16384u32); // n3
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, 3u32, 0u32, 0u32, 0u32, 0u32, 5u32); // n4
    let _ = tcb_push_row(&t, OP_PHI, 0u32, 0u32, 0u32, 0u32, 0u32, 16384u32); // n5
    let ft: Array<U32> = [PFACT_REL_LT, 5u32, 2u32, 0u32, 0u32, 0u32];
    let pt: Array<U32> = [PF_WELL_FOUNDED_IND, 0u32, U32_MAX, U32_MAX];
    let empty: Array<U32> = [];
    if proof_check_tape_bound(&pt, &ft, 0u32, &t, &empty, err) || err[0] != PCHK_ERR_BAD_WF_IND { return 8u32; }
    0u32
}

// Wave 3 (Item 4): Mini-tape structural CFG/acyclicity/operand-bounds & forbidden-op validation in K_CORE.
fn run_case_forged_mini_tape_validation(err: Words) -> U32 {
    let tape = InstructionTape::new();
    let _ = tcb_push_row(&tape, OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&tape, OP_RETURN, 2u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 10u32, 10u32, 0u32];
    let pt: Array<U32> = [
        PF_CONST, 0u32, 2u32, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX
    ];
    // (a) Forged forward/cyclic local operand reference (local 0 references local 7 before definition)
    let ps_fwd: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        2u32, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG, 2u32, 14u32, 0u32,
        OP_I32_LT_U, 2u32, PSIDE_LOCAL_TAG | 7u32, 0u32, 0u32, 0u32, TY_BOOL,
        OP_CONST, 20u32, 0u32, 0u32, 0u32, 0u32, TY_U32
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &tape, &ps_fwd, err) || err[0] != PCHK_ERR_BAD_SHAPE { return 210u32; }
    // (b) Forged out-of-bounds host row reference (row 777 > tape.length)
    let ps_oob: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        2u32, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 2u32, 14u32, 0u32,
        OP_CONST, 20u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_LT_U, 777u32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &tape, &ps_oob, err) || err[0] != PCHK_ERR_BAD_SHAPE { return 211u32; }
    // (c) Forged backward OP_BRANCH in mini-tape (targets local 0 from local 14)
    let ps_bbr: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        2u32, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 2u32, 21u32, 0u32,
        OP_BLOCK, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32,
        OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL,
        OP_BRANCH, PSIDE_LOCAL_TAG | 7u32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, PSIDE_LOCAL_TAG
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &tape, &ps_bbr, err) || err[0] != PCHK_ERR_BAD_SHAPE { return 212u32; }
    // (d) Forged forbidden OP_CALL_INDIRECT inside mini-tape
    let ps_ind: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        2u32, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG, 2u32, 7u32, 0u32,
        OP_CALL_INDIRECT, 0u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL
    ];
    if proof_check_tape_bound(&pt, &ft, 1u32, &tape, &ps_ind, err) || err[0] != PCHK_ERR_BAD_SHAPE { return 213u32; }
    0u32
}

// Wave 3 (Item 4): K_CORE lemma-summary claim filter rejects inverted intervals, OOB param ordinals, and irreflexive `<`.
fn run_case_forged_lemma_claim_filter(err: Words) -> U32 {
    let tape = InstructionTape::new();
    let _ = tcb_push_row(&tape, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let ft: Array<U32> = [PFACT_UINTERVAL, 2u32, 0u32, 1u32, 1u32, 0u32];
    let pt: Array<U32> = [PF_CONST, 0u32, 2u32, U32_MAX];
    // (a) Forged inverted UINTERVAL (lo=10 > hi=5) in PFACT_SCOPE_LEMMA contract
    let ps_inv: Array<U32> = [
        100u32, 0u32, 0u32, 4u32,
        200u32, 1u32, PFACT_UINTERVAL, 0u32, 0u32, 10u32, 5u32, PFACT_SCOPE_LEMMA
    ];
    if proof_check_tape_bound(&pt, &ft, 0u32, &tape, &ps_inv, err) || err[0] != PCHK_ERR_BAD_SHAPE { return 214u32; }
    // (b) Forged OOB param ordinal (tgt=2 >= arity=1)
    let ps_oob: Array<U32> = [
        100u32, 0u32, 0u32, 4u32,
        200u32, 1u32, PFACT_UINTERVAL, 2u32, 0u32, 0u32, 5u32, PFACT_SCOPE_LEMMA
    ];
    if proof_check_tape_bound(&pt, &ft, 0u32, &tape, &ps_oob, err) || err[0] != PCHK_ERR_BAD_SHAPE { return 215u32; }
    // (c) Forged irreflexive PFACT_REL_LT(0, 0)
    let ps_irr: Array<U32> = [
        100u32, 0u32, 0u32, 4u32,
        200u32, 2u32, PFACT_REL_LT, 0u32, 0u32, 0u32, 0u32, PFACT_SCOPE_LEMMA
    ];
    if proof_check_tape_bound(&pt, &ft, 0u32, &tape, &ps_irr, err) || err[0] != PCHK_ERR_BAD_SHAPE { return 216u32; }
    0u32
}

// Wave 3 (Item 4): K_CORE self-recursive PF_MEASURE_DEC accepts guarded `f(n - 1)` and rejects `f(n)` & unguarded `f(n - 1)`.
fn run_case_valid_and_forged_kcore_recur_measure(err: Words) -> U32 {
    // Valid recursive function (fn_row=100):
    //   r7:  OP_PARAM 0 (n: U32)
    //   r14: OP_CONST 0 (TY_U32)
    //   r21: OP_CONST 1 (TY_U32)
    //   r28: OP_I32_GT_U(7, 14) (n > 0)
    //   r35: OP_BRANCH(28, yes=42, no=77)
    //   r42: OP_BLOCK (yes: n >= 1)
    //   r49: OP_I32_SUB(7, 21) (n - 1)
    //   r56: OP_ARG_LINK(49, 0)
    //   r63: OP_CALL(100, 56) -> TY_U32
    //   r70: OP_RETURN(63)
    //   r77: OP_BLOCK (no)
    //   r84: OP_RETURN(14)
    let t_ok = InstructionTape::new();
    let _ = tcb_push_row(&t_ok, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t_ok, OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let _ = tcb_push_row(&t_ok, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n4
    let _ = tcb_push_row(&t_ok, OP_I32_GT_U, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // n5
    let _ = tcb_push_row(&t_ok, OP_BRANCH, 5u32, 7u32, 0u32, 0u32, 0u32, 12u32); // n6
    let _ = tcb_push_row(&t_ok, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n7
    let _ = tcb_push_row(&t_ok, OP_I32_SUB, 2u32, 4u32, 0u32, 0u32, 0u32, TY_U32); // n8
    let _ = tcb_push_row(&t_ok, OP_ARG_LINK, 8u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n9
    let _ = tcb_push_row(&t_ok, OP_CALL, 100u32, 9u32, 0u32, 0u32, 0u32, TY_U32); // n10
    let _ = tcb_push_row(&t_ok, OP_RETURN, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n11
    let _ = tcb_push_row(&t_ok, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n12
    let _ = tcb_push_row(&t_ok, OP_RETURN, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n13
    let ps_ok: Array<U32> = [
        100u32, 0u32, 1u32, 0u32,
        0u32, POB_DECREASES, 0u32, 0u32, PSIDE_PARAM_TAG | 0u32, 2u32, 0u32, 0u32
    ];
    let ft_ok: Array<U32> = [
        PFACT_REL_LE, 0u32, U32_SIGN_BIT | 0u32, 0u32, 0u32, 0u32,
        PFACT_REL_LT, 0u32, U32_SIGN_BIT | 0u32, 1u32, 0u32, 0u32,
        PFACT_REL_LT, 0u32, U32_SIGN_BIT | 0u32, 2u32, 1u32, 0u32
    ];
    let pt_ok: Array<U32> = [
        PF_ARITH_TRANSFER, 0u32, U32_MAX, U32_MAX,
        PF_ARITH_TRANSFER, 1u32, U32_MAX, U32_MAX,
        PF_MEASURE_DEC, 2u32, 0u32, 1u32,
        PF_DISCHARGE, 0u32, 2u32, U32_MAX
    ];
    let e_ok: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_bound(&pt_ok, &ft_ok, 1u32, &t_ok, &ps_ok, &e_ok) { return 217u32; }
    if e_ok[2] != 1u32 || e_ok[4] != 1u32 { return 218u32; }

    // Forged (a): self-recursive call passes `n` unchanged (`r7` instead of `r49`) -> PCHK_ERR_BAD_MEASURE!
    let t_same = InstructionTape::new();
    let _ = tcb_push_row(&t_same, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t_same, OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let _ = tcb_push_row(&t_same, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n4
    let _ = tcb_push_row(&t_same, OP_I32_GT_U, 2u32, 3u32, 0u32, 0u32, 0u32, TY_BOOL); // n5
    let _ = tcb_push_row(&t_same, OP_BRANCH, 5u32, 7u32, 0u32, 0u32, 0u32, 12u32); // n6
    let _ = tcb_push_row(&t_same, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n7
    let _ = tcb_push_row(&t_same, OP_I32_SUB, 2u32, 4u32, 0u32, 0u32, 0u32, TY_U32); // n8
    let _ = tcb_push_row(&t_same, OP_ARG_LINK, 2u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n9
    let _ = tcb_push_row(&t_same, OP_CALL, 100u32, 9u32, 0u32, 0u32, 0u32, TY_U32); // n10
    let _ = tcb_push_row(&t_same, OP_RETURN, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n11
    let _ = tcb_push_row(&t_same, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32); // n12
    let _ = tcb_push_row(&t_same, OP_RETURN, 3u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n13
    if proof_check_tape_bound(&pt_ok, &ft_ok, 1u32, &t_same, &ps_ok, err) || err[0] != PCHK_ERR_BAD_MEASURE {
        return 219u32;
    }

    // Forged (b): unguarded `f(n - 1)` (no `n > 0` branch; underflows on `n == 0`) -> PCHK_ERR_BAD_MEASURE!
    let t_unguarded = InstructionTape::new();
    let _ = tcb_push_row(&t_unguarded, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n2
    let _ = tcb_push_row(&t_unguarded, OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n3
    let _ = tcb_push_row(&t_unguarded, OP_I32_SUB, 2u32, 3u32, 0u32, 0u32, 0u32, TY_U32); // n4
    let _ = tcb_push_row(&t_unguarded, OP_ARG_LINK, 4u32, 0u32, 0u32, 0u32, 0u32, 0u32); // n5
    let _ = tcb_push_row(&t_unguarded, OP_CALL, 100u32, 5u32, 0u32, 0u32, 0u32, TY_U32); // n6
    let _ = tcb_push_row(&t_unguarded, OP_RETURN, 6u32, 0u32, 0u32, 0u32, 0u32, TY_U32); // n7
    if proof_check_tape_bound(&pt_ok, &ft_ok, 1u32, &t_unguarded, &ps_ok, err) || err[0] != PCHK_ERR_BAD_MEASURE {
        return 220u32;
    }
    0u32
}

export fn main() -> U32 {
    let tape = InstructionTape::new();
    let c42 = mk_const_tape(&tape, 42u32);
    let atape = InstructionTape::new();
    let _ = mk_arith_tape(&atape);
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
    r = run_case_forged_const_nonconst(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_const_badkind(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_const_misaligned(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_discharge_nowitness(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_weaken_rel_swap(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_join_narrow(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_arith_noprem(&atape, &err); if r != 0 { return r; }
    r = run_case_unary_bitcount_kcore(&err); if r != 0 { return r; }
    r = run_case_forged_arith_tight(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_arith_overflow(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_induct_phase(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_measure_no_lt(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_empty_interval(&atape, &err); if r != 0 { return r; }
    r = run_case_valid_kcore_chain(&atape, &err); if r != 0 { return r; }
    r = run_case_bad_shape_pt(&atape, &err); if r != 0 { return r; }
    r = run_case_bad_shape_ft(&atape, &err); if r != 0 { return r; }
    r = run_case_bad_dst(&atape, &err); if r != 0 { return r; }
    r = run_case_bad_ob_oob(&atape, &err); if r != 0 { return r; }
    r = run_case_bad_ob_double_discharge(&atape, &err); if r != 0 { return r; }
    r = run_case_budget_obs(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_join_diff_tgt(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_induct_non_eq(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_const_bad_types(&err); if r != 0 { return r; }
    r = run_case_forged_const_row_wrap(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_rel_irrefl(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_sinterval_wrap(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_arith_swapped(&err); if r != 0 { return r; }
    r = run_case_forged_arith_div0(&err); if r != 0 { return r; }
    r = run_case_forged_const_scoped_flags(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_arith_premise_flags(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_arith_bool_rty(&err); if r != 0 { return r; }
    r = run_case_forged_arith_cyclic(&err); if r != 0 { return r; }
    r = run_case_forged_weaken_phase_tag(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_double_def_dst(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_bad_a2_unary(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_known_bits_contradict(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_measure_weaken_lb(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_const_noncanon_u8(&err); if r != 0 { return r; }
    r = run_case_forged_arith_bool_add(&err); if r != 0 { return r; }
    r = run_case_forged_interval_aux_and_flags(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_sarith_overflow(&err); if r != 0 { return r; }
    r = run_case_forged_rel_intro_overlap(&atape, &err); if r != 0 { return r; }
    r = run_case_forged_phi_join_backedge(&err); if r != 0 { return r; }
    r = run_case_forged_bound_discharge_mismatch(&err); if r != 0 { return r; }
    r = run_case_forged_select_wrong_slot(&err); if r != 0 { return r; }
    r = run_case_forged_bound_unverified_pre(&err); if r != 0 { return r; }
    r = run_case_forged_bound_early_and_tail_ret(&err); if r != 0 { return r; }
    r = run_case_forged_bound_pside_wrap(&err); if r != 0 { return r; }
    r = run_case_forged_phi_3pred(&err); if r != 0 { return r; }
    r = run_case_forged_bound_witness_trap(&err); if r != 0 { return r; }
    r = run_case_forged_bound_div0_mini(&err); if r != 0 { return r; }
    r = run_case_forged_bound_unreachable_cond(&err); if r != 0 { return r; }
    r = run_case_unbound_kcore_obs_zero(&err); if r != 0 { return r; }
    r = run_case_valid_branch_refine_kcore(&err); if r != 0 { return r; }
    r = run_case_forged_branch_wrong_polarity(&err); if r != 0 { return r; }
    r = run_case_forged_branch_global_leak(&err); if r != 0 { return r; }
    r = run_case_forged_branch_cross_blk_discharge(&err); if r != 0 { return r; }
    r = run_case_forged_branch_returns_leak(&err); if r != 0 { return r; }
    r = run_case_forged_branch_multipred_target(&err); if r != 0 { return r; }
    r = run_case_forged_branch_not_branch_row(&err); if r != 0 { return r; }
    r = run_case_forged_branch_idx_after_truncate(&err); if r != 0 { return r; }
    r = run_case_forged_branch_phi_wrong_arm_scope(&err); if r != 0 { return r; }
    r = run_case_forged_branch_arith_global_launder(&err); if r != 0 { return r; }
    r = run_case_valid_loop_induct_and_measure_kcore(&err); if r != 0 { return r; }
    r = run_case_valid_measure_countdown_kcore(&err); if r != 0 { return r; }
    r = run_case_forged_loop_induct_bad_init(&err); if r != 0 { return r; }
    r = run_case_forged_loop_induct_bad_backedge(&err); if r != 0 { return r; }
    r = run_case_forged_loop_induct_bad_guard(&err); if r != 0 { return r; }
    r = run_case_forged_loop_induct_arr_mutated(&err); if r != 0 { return r; }
    r = run_case_forged_measure_wrong_dir(&err); if r != 0 { return r; }
    r = run_case_forged_measure_unguarded_sub(&err); if r != 0 { return r; }
    r = run_case_valid_import_call_scalar_kcore(&err); if r != 0 { return r; }
    r = run_case_forged_import_call_wrong_callee(&err); if r != 0 { return r; }
    r = run_case_forged_import_call_tight_interval(&err); if r != 0 { return r; }
    r = run_case_forged_import_call_non_return_contract(&err); if r != 0 { return r; }
    r = run_case_valid_and_forged_import_call_enum_kcore(&err); if r != 0 { return r; }
    r = run_case_forged_idx_lt_len_after_truncate_discharge(&err); if r != 0 { return r; }
    r = run_case_valid_and_forged_rel_arith_kcore(&err); if r != 0 { return r; }
    r = run_case_valid_and_forged_loop64_kcore(&err); if r != 0 { return r; }
    r = run_case_valid_and_forged_case_split_kcore(&err); if r != 0 { return r; }
    r = run_case_valid_and_forged_post_join_kcore(&err); if r != 0 { return r; }
    r = run_case_forged_loop_external_reentry(&err); if r != 0 { return r; }
    r = run_case_forged_post_join_wrong_arm_scope(&err); if r != 0 { return r; }
    r = run_case_forged_loop_pre_header_arr_mut(&err); if r != 0 { return r; }
    r = run_case_certify_excludes_kext_facts(); if r != 0 { return r; }
    r = run_case_forged_arr_pre_float_and_mutated_host(); if r != 0 { return r; }
    r = run_case_forged_rel_arith_synthetic_lo2(&err); if r != 0 { return r; }
    r = run_case_forged_import_call_enum_sret_alias(&err); if r != 0 { return r; }
    r = run_case_forged_rel_arith_noncanon_u8_div(&err); if r != 0 { return r; }
    r = run_case_forged_induct_scope_return_flag(&err); if r != 0 { return r; }
    r = run_case_valid_lemma_inst_0req_kcore(&err); if r != 0 { return r; }
    r = run_case_valid_lemma_inst_1req_kcore(&err); if r != 0 { return r; }
    r = run_case_valid_lemma_inst_2req_curried_kcore(&err); if r != 0 { return r; }
    r = run_case_valid_lemma_inst_pob_call_kcore(&err); if r != 0 { return r; }
    r = run_case_forged_lemma_self_inst(&err); if r != 0 { return r; }
    r = run_case_forged_lemma_missing_req(&err); if r != 0 { return r; }
    r = run_case_forged_lemma_kext_req(&err); if r != 0 { return r; }
    r = run_case_forged_lemma_weak_req(&err); if r != 0 { return r; }
    r = run_case_forged_lemma_wrong_arg_and_callee(&err); if r != 0 { return r; }
    r = run_case_forged_lemma_scope_leak(&err); if r != 0 { return r; }
    r = run_case_forged_lemma_malformed_contract_table(&err); if r != 0 { return r; }
    r = run_case_forged_pob_lemma_call_const_witness(&err); if r != 0 { return r; }
    r = run_case_forged_lemma_inst_global_arr_trunc(&err); if r != 0 { return r; }
    r = run_case_forged_lemma_inst_rel_lt_signed(&err); if r != 0 { return r; }
    r = run_case_valid_cong_refl_kcore(&err); if r != 0 { return r; }
    r = run_case_valid_cong_comm_kcore(&err); if r != 0 { return r; }
    r = run_case_valid_cong_sym_kcore(&err); if r != 0 { return r; }
    r = run_case_valid_cong_bin_kcore(&err); if r != 0 { return r; }
    r = run_case_valid_cong_interval_transport_kcore(&err); if r != 0 { return r; }
    r = run_case_forged_cong_sub_comm(&err); if r != 0 { return r; }
    r = run_case_forged_cong_div_u(&err); if r != 0 { return r; }
    r = run_case_forged_cong_f32_eq(&err); if r != 0 { return r; }
    r = run_case_forged_cong_scope_leak(&err); if r != 0 { return r; }
    r = run_case_forged_cong_interval_tighten(&err); if r != 0 { return r; }
    r = run_case_valid_cong_unary_kcore(&err); if r != 0 { return r; }
    r = run_case_valid_cong_sinterval_transport_kcore(&err); if r != 0 { return r; }
    r = run_case_forged_cong_sinterval_mismatch(&err); if r != 0 { return r; }
    r = run_case_valid_cong_rel_transport_kcore(&err); if r != 0 { return r; }
    r = run_case_forged_cong_rel_polarity_mismatch(&err); if r != 0 { return r; }
    r = run_case_forged_cong_rel_type_mismatch(&err); if r != 0 { return r; }
    r = run_case_forged_cong_block_trap(&err); if r != 0 { return r; }
    r = run_case_forged_cong_rebrand_f32(&err); if r != 0 { return r; }
    r = run_case_forged_cong_noncanon_const(&err); if r != 0 { return r; }
    r = run_case_forged_cong_call(&err); if r != 0 { return r; }
    r = run_case_forged_cong_operand_type_mismatch(&err); if r != 0 { return r; }
    r = run_case_forged_rel_intro_type_mismatch(&err); if r != 0 { return r; }
    r = run_case_valid_wf_ind_enum_subterm_kcore(&err); if r != 0 { return r; }
    r = run_case_valid_wf_ind_unsigned_kcore(&err); if r != 0 { return r; }
    r = run_case_valid_wf_ind_signed_kcore(&err); if r != 0 { return r; }
    r = run_case_valid_wf_ind_uinterval_kcore(&err); if r != 0 { return r; }
    r = run_case_valid_wf_ind_lex_kcore(&err); if r != 0 { return r; }
    r = run_case_forged_wf_ind_alias_only(&err); if r != 0 { return r; }
    r = run_case_forged_wf_ind_signed_neg(&err); if r != 0 { return r; }
    r = run_case_forged_wf_ind_signed_nondec(&err); if r != 0 { return r; }
    r = run_case_forged_wf_ind_rel_le(&err); if r != 0 { return r; }
    r = run_case_forged_wf_ind_type_mismatch(&err); if r != 0 { return r; }
    r = run_case_forged_wf_ind_float_measure(&err); if r != 0 { return r; }
    r = run_case_forged_wf_ind_scope_escape(&err); if r != 0 { return r; }
    r = run_case_forged_wf_ind_tag_offset0(&err); if r != 0 { return r; }
    r = run_case_forged_wf_ind_subterm_type_mismatch(&err); if r != 0 { return r; }
    r = run_case_forged_wf_ind_nominal_ref_param(&err); if r != 0 { return r; }
    r = run_case_forged_wf_ind_mutated_nominal(&err); if r != 0 { return r; }
    r = run_case_forged_wf_ind_spoofed_phi(&err); if r != 0 { return r; }
    r = run_case_forged_mini_tape_validation(&err); if r != 0 { return r; }
    r = run_case_forged_lemma_claim_filter(&err); if r != 0 { return r; }
    r = run_case_valid_and_forged_kcore_recur_measure(&err); if r != 0 { return r; }
    0u32
}
"""
    )
    out_bin = tmp / "tcb_forged_proof_check"
    # Compile minimal 00_schema + proof_check + harness directly into a native binary
    sources = _TCB_PROOF_CHECK_SOURCES + [str(harness)]
    res = run([str(dew_cli), "build", "-o", str(out_bin)] + sources, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"TCB harness build failed:\n{res.stderr}")
    ex = run([str(out_bin)], check=False)
    if ex.returncode != 0:
        raise RuntimeError(f"Adversarial TCB proof_check test failed with exit {ex.returncode}:\n{ex.stderr}")

    harness_p4 = tmp / "tcb_forged_phase4.dew"
    harness_p4.write_text(
        _TCB_HARNESS_PREAMBLE
        + """
fn push_row(t: &InstructionTape, op: U32, a: U32, b: U32, ty: U32) -> U32 {
    tcb_push_row(t, op, a, b, 0u32, 0u32, 0u32, ty)
}

fn mk_quant_tape(t: &InstructionTape) -> Unit {
    // n2=const 0, n3=const 10, n4=param 60 (quant), n5=param 0 (host), n6=const 5, n7=param 56 (skolem)
    let _ = push_row(t, OP_CONST, 0u32, 0u32, TY_U32);
    let _ = push_row(t, OP_CONST, 10u32, 0u32, TY_U32);
    let _ = push_row(t, OP_PARAM, 60u32, 0u32, TY_U32);
    let _ = push_row(t, OP_PARAM, 0u32, 0u32, TY_U32);
    let _ = push_row(t, OP_CONST, 5u32, 0u32, TY_U32);
    let _ = push_row(t, OP_PARAM, 56u32, 0u32, TY_U32);
}

fn mk_arr_push_tape(t: &InstructionTape) -> Unit {
    // n2=param 0 (arr), n3=arg(n2), n4=LEN(n3), n5=const 9, n6=arg(n2), n7=PUSH32(n6), n8=arg(n2), n9=LEN(n8)
    let p0 = push_row(t, OP_PARAM, 0u32, 0u32, TY_ARRAY_BASE + 1u32);
    let a0 = push_row(t, OP_ARG_LINK, p0, 0u32, 0u32);
    let _ = push_row(t, OP_RUNTIME_CALL, SVC_ARRAY_LEN32, a0, TY_U32);
    let _ = push_row(t, OP_CONST, 9u32, 0u32, TY_U32);
    let a1 = push_row(t, OP_ARG_LINK, p0, 0u32, 0u32);
    let _ = push_row(t, OP_RUNTIME_CALL, SVC_ARRAY_PUSH32, a1, TY_UNIT);
    let a2 = push_row(t, OP_ARG_LINK, p0, 0u32, 0u32);
    let _ = push_row(t, OP_RUNTIME_CALL, SVC_ARRAY_LEN32, a2, TY_U32);
}

fn mk_arr_call_tape(t: &InstructionTape) -> Unit {
    // n2=param 0 (arr), n3=arg(n2), n4=LEN(n3), n5=OP_CALL(0), n6=arg(n2), n7=LEN(n6)
    let p0 = push_row(t, OP_PARAM, 0u32, 0u32, TY_ARRAY_BASE + 1u32);
    let a0 = push_row(t, OP_ARG_LINK, p0, 0u32, 0u32);
    let _ = push_row(t, OP_RUNTIME_CALL, SVC_ARRAY_LEN32, a0, TY_U32);
    let _ = push_row(t, OP_CALL, 0u32, 0u32, TY_UNIT);
    let a1 = push_row(t, OP_ARG_LINK, p0, 0u32, 0u32);
    let _ = push_row(t, OP_RUNTIME_CALL, SVC_ARRAY_LEN32, a1, TY_U32);
}

fn mk_arr_trunc_tape(t: &InstructionTape) -> Unit {
    // n2=param 0 (arr), n3=arg(n2), n4=LEN(n3), n5=arg(n2), n6=TRUNCATE(n5), n7=arg(n2), n8=LEN(n7)
    let p0 = push_row(t, OP_PARAM, 0u32, 0u32, TY_ARRAY_BASE + 1u32);
    let a0 = push_row(t, OP_ARG_LINK, p0, 0u32, 0u32);
    let _ = push_row(t, OP_RUNTIME_CALL, SVC_ARRAY_LEN32, a0, TY_U32);
    let a1 = push_row(t, OP_ARG_LINK, p0, 0u32, 0u32);
    let _ = push_row(t, OP_RUNTIME_CALL, SVC_ARRAY_TRUNCATE, a1, TY_UNIT);
    let a2 = push_row(t, OP_ARG_LINK, p0, 0u32, 0u32);
    let _ = push_row(t, OP_RUNTIME_CALL, SVC_ARRAY_LEN32, a2, TY_U32);
}

// 1. Valid PF_FORALL_INTRO + PF_FORALL_INST (bounded AND unbounded)
fn run_p4_valid_forall_intro_inst(qt: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_body = mk_fact(&ft, PFACT_UINTERVAL, 4u32, 0u32, 0u32, U32_MAX);
    let f_fa_b = mk_fact(&ft, PFACT_QUANT_FORALL, 2u32, 3u32, f_body, TY_U32);
    let f_c5 = mk_fact(&ft, PFACT_UINTERVAL, 6u32, 0u32, 5u32, 5u32);
    let f_rng = mk_fact(&ft, PFACT_UINTERVAL, 6u32, 0u32, 0u32, 9u32);
    let f_inst_b = mk_fact(&ft, PFACT_UINTERVAL, 6u32, 0u32, 0u32, U32_MAX);
    let f_fa_u = mk_fact(&ft, PFACT_QUANT_FORALL, 0u32, 0u32, f_body, TY_U32);
    let f_inst_u = mk_fact(&ft, PFACT_UINTERVAL, 5u32, 0u32, 0u32, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, f_body, U32_MAX, U32_MAX);
    push_step(&pt, PF_FORALL_INTRO, f_fa_b, U32_MAX, f_body);
    push_step(&pt, PF_CONST, f_c5, 6u32, U32_MAX);
    push_step(&pt, PF_WEAKEN, f_rng, f_c5, U32_MAX);
    push_step(&pt, PF_FORALL_INST, f_inst_b, f_fa_b, f_rng);
    push_step(&pt, PF_FORALL_INTRO, f_fa_u, U32_MAX, f_body);
    push_step(&pt, PF_FORALL_INST, f_inst_u, f_fa_u, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f_inst_b, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 1u32, f_inst_u, U32_MAX);
    if !proof_check_tape(&pt, &ft, 2u32, qt, err) { return 11u32; }
    if err[0] != PCHK_OK { return 12u32; }
    0u32
}

// 2. Forged PF_FORALL_INTRO with K_EXT body fact -> PCHK_ERR_BAD_QUANT
fn run_p4_forged_forall_intro_kext_body(qt: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_body = mk_fact(&ft, PFACT_UINTERVAL, 4u32, 0u32, 0u32, 100u32);
    let f_fa = mk_fact(&ft, PFACT_QUANT_FORALL, 2u32, 3u32, f_body, TY_U32);
    // Tightened PF_ASSUME_PRE without POB_REQUIRES produces a valid K_EXT fact (not K_CORE).
    push_step(&pt, PF_ASSUME_PRE, f_body, U32_MAX, U32_MAX);
    push_step(&pt, PF_FORALL_INTRO, f_fa, U32_MAX, f_body);
    if proof_check_tape(&pt, &ft, 0u32, qt, err) { return 13u32; }
    if err[0] != PCHK_ERR_BAD_QUANT { return 14u32; }
    0u32
}

// 3. Forged PF_FORALL_INTRO over non-quantifier OP_PARAM(0) -> PCHK_ERR_BAD_QUANT
fn run_p4_forged_forall_intro_non_quant_param(qt: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_body = mk_fact(&ft, PFACT_UINTERVAL, 5u32, 0u32, 0u32, U32_MAX);
    let f_fa = mk_fact(&ft, PFACT_QUANT_FORALL, 2u32, 3u32, f_body, TY_U32);
    push_step(&pt, PF_ASSUME_PRE, f_body, U32_MAX, U32_MAX);
    push_step(&pt, PF_FORALL_INTRO, f_fa, U32_MAX, f_body);
    if proof_check_tape(&pt, &ft, 0u32, qt, err) { return 15u32; }
    if err[0] != PCHK_ERR_BAD_QUANT { return 16u32; }
    0u32
}

// 4. Forged PF_FORALL_INST out-of-range witness -> PCHK_ERR_BAD_QUANT
fn run_p4_forged_forall_inst_oob(qt: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_body = mk_fact(&ft, PFACT_UINTERVAL, 4u32, 0u32, 0u32, U32_MAX);
    let f_fa = mk_fact(&ft, PFACT_QUANT_FORALL, 2u32, 3u32, f_body, TY_U32);
    let f_c10 = mk_fact(&ft, PFACT_UINTERVAL, 3u32, 0u32, 10u32, 10u32);
    let f_inst = mk_fact(&ft, PFACT_UINTERVAL, 3u32, 0u32, 0u32, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, f_body, U32_MAX, U32_MAX);
    push_step(&pt, PF_FORALL_INTRO, f_fa, U32_MAX, f_body);
    push_step(&pt, PF_CONST, f_c10, 3u32, U32_MAX);
    push_step(&pt, PF_FORALL_INST, f_inst, f_fa, f_c10);
    if proof_check_tape(&pt, &ft, 0u32, qt, err) { return 17u32; }
    if err[0] != PCHK_ERR_BAD_QUANT { return 18u32; }
    0u32
}

// 5. Forged PF_FORALL_INST strengthening body bounds -> PCHK_ERR_BAD_QUANT
fn run_p4_forged_forall_inst_strengthen(qt: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_body = mk_fact(&ft, PFACT_UINTERVAL, 4u32, 0u32, 0u32, U32_MAX);
    let f_fa = mk_fact(&ft, PFACT_QUANT_FORALL, 2u32, 3u32, f_body, TY_U32);
    let f_c5 = mk_fact(&ft, PFACT_UINTERVAL, 6u32, 0u32, 5u32, 5u32);
    let f_rng = mk_fact(&ft, PFACT_UINTERVAL, 6u32, 0u32, 0u32, 9u32);
    let f_inst = mk_fact(&ft, PFACT_UINTERVAL, 6u32, 0u32, 0u32, 50u32);
    push_step(&pt, PF_ASSUME_PRE, f_body, U32_MAX, U32_MAX);
    push_step(&pt, PF_FORALL_INTRO, f_fa, U32_MAX, f_body);
    push_step(&pt, PF_CONST, f_c5, 6u32, U32_MAX);
    push_step(&pt, PF_WEAKEN, f_rng, f_c5, U32_MAX);
    push_step(&pt, PF_FORALL_INST, f_inst, f_fa, f_rng);
    if proof_check_tape(&pt, &ft, 0u32, qt, err) { return 19u32; }
    if err[0] != PCHK_ERR_BAD_QUANT { return 20u32; }
    0u32
}

// 6. Valid PF_EXISTS_INTRO + PF_EXISTS_ELIM into Skolem OP_PARAM(56)
fn run_p4_valid_exists_intro_elim(qt: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_w = mk_fact(&ft, PFACT_UINTERVAL, 6u32, 0u32, 5u32, 5u32);
    let f_body = mk_fact(&ft, PFACT_UINTERVAL, 6u32, 0u32, 0u32, 9u32);
    let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, 2u32, 3u32, f_body, TY_U32);
    let f_sk = mk_fact(&ft, PFACT_UINTERVAL, 7u32, 0u32, 0u32, 9u32);
    push_step(&pt, PF_CONST, f_w, 6u32, U32_MAX);
    push_step(&pt, PF_WEAKEN, f_body, f_w, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex, f_w, f_body);
    push_step(&pt, PF_EXISTS_ELIM, f_sk, f_ex, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f_sk, U32_MAX);
    if !proof_check_tape(&pt, &ft, 1u32, qt, err) { return 21u32; }
    if err[0] != PCHK_OK { return 22u32; }
    0u32
}

// 7. Forged PF_EXISTS_INTRO mismatched witness rows between a1 and a2 -> PCHK_ERR_BAD_QUANT
fn run_p4_forged_exists_intro_mismatch(qt: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_w = mk_fact(&ft, PFACT_UINTERVAL, 6u32, 0u32, 5u32, 5u32);
    let f_other = mk_fact(&ft, PFACT_UINTERVAL, 5u32, 0u32, 0u32, U32_MAX);
    let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, 2u32, 3u32, f_other, TY_U32);
    push_step(&pt, PF_CONST, f_w, 6u32, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, f_other, U32_MAX, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex, f_w, f_other);
    if proof_check_tape(&pt, &ft, 0u32, qt, err) { return 23u32; }
    if err[0] != PCHK_ERR_BAD_QUANT { return 24u32; }
    0u32
}

// 8. Forged PF_EXISTS_ELIM targeting non-Skolem OP_PARAM(0) -> PCHK_ERR_BAD_QUANT
fn run_p4_forged_exists_elim_non_skolem(qt: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_w = mk_fact(&ft, PFACT_UINTERVAL, 6u32, 0u32, 5u32, 5u32);
    let f_body = mk_fact(&ft, PFACT_UINTERVAL, 6u32, 0u32, 0u32, 9u32);
    let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, 2u32, 3u32, f_body, TY_U32);
    let f_bad_sk = mk_fact(&ft, PFACT_UINTERVAL, 5u32, 0u32, 0u32, 9u32);
    push_step(&pt, PF_CONST, f_w, 6u32, U32_MAX);
    push_step(&pt, PF_WEAKEN, f_body, f_w, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex, f_w, f_body);
    push_step(&pt, PF_EXISTS_ELIM, f_bad_sk, f_ex, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, qt, err) { return 25u32; }
    if err[0] != PCHK_ERR_BAD_QUANT { return 26u32; }
    0u32
}

// 9. Valid PF_OLD_SNAP (scalar OP_PARAM identity AND entry SVC_ARRAY_LEN32 with exact 1 push)
fn run_p4_valid_old_snap(qt: &InstructionTape, ap: &InstructionTape, err: Words) -> U32 {
    let ft0: Array<U32> = [];
    let pt0: Array<U32> = [];
    let f_s = mk_fact(&ft0, PFACT_OLD_SNAP, 5u32, 5u32, 0u32, 0u32);
    push_step(&pt0, PF_OLD_SNAP, f_s, U32_MAX, U32_MAX);
    push_step(&pt0, PF_DISCHARGE, 0u32, f_s, U32_MAX);
    if !proof_check_tape(&pt0, &ft0, 1u32, qt, err) || err[0] != PCHK_OK { return 27u32; }

    let ft1: Array<U32> = [];
    let pt1: Array<U32> = [];
    let f_a = mk_fact(&ft1, PFACT_OLD_SNAP, 9u32, 4u32, 1u32, 1u32);
    push_step(&pt1, PF_OLD_SNAP, f_a, U32_MAX, U32_MAX);
    push_step(&pt1, PF_DISCHARGE, 0u32, f_a, U32_MAX);
    if !proof_check_tape(&pt1, &ft1, 1u32, ap, err) || err[0] != PCHK_OK { return 28u32; }
    0u32
}

// 10. Forged PF_OLD_SNAP claiming 0 delta after SVC_ARRAY_PUSH32 -> PCHK_ERR_BAD_OLD_SNAP
fn run_p4_forged_old_snap_zero_after_push(ap: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_a = mk_fact(&ft, PFACT_OLD_SNAP, 9u32, 4u32, 0u32, 0u32);
    push_step(&pt, PF_OLD_SNAP, f_a, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, ap, err) { return 29u32; }
    if err[0] != PCHK_ERR_BAD_OLD_SNAP { return 30u32; }
    0u32
}

// 11. Forged PF_OLD_SNAP with intervening OP_CALL / SVC_ARRAY_TRUNCATE -> PCHK_ERR_BAD_OLD_SNAP
fn run_p4_forged_old_snap_call_and_trunc(ac: &InstructionTape, at: &InstructionTape, err: Words) -> U32 {
    let ft0: Array<U32> = [];
    let pt0: Array<U32> = [];
    let f0 = mk_fact(&ft0, PFACT_OLD_SNAP, 7u32, 4u32, 0u32, 0u32);
    push_step(&pt0, PF_OLD_SNAP, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt0, &ft0, 0u32, ac, err) || err[0] != PCHK_ERR_BAD_OLD_SNAP { return 31u32; }

    let ft1: Array<U32> = [];
    let pt1: Array<U32> = [];
    let f1 = mk_fact(&ft1, PFACT_OLD_SNAP, 8u32, 4u32, 0u32, 0u32);
    push_step(&pt1, PF_OLD_SNAP, f1, U32_MAX, U32_MAX);
    if proof_check_tape(&pt1, &ft1, 0u32, at, err) || err[0] != PCHK_ERR_BAD_OLD_SNAP { return 32u32; }
    0u32
}

// 12. Forged PF_OLD_SNAP with min_delta > max_delta (PCHK_ERR_MALFORMED_FACT) OR non-entry entry_row (PCHK_ERR_BAD_OLD_SNAP)
fn run_p4_forged_old_snap_bad_bounds_and_nonentry(ap: &InstructionTape, err: Words) -> U32 {
    let ft0: Array<U32> = [];
    let pt0: Array<U32> = [];
    let f0 = mk_fact(&ft0, PFACT_OLD_SNAP, 9u32, 4u32, 2u32, 1u32);
    push_step(&pt0, PF_OLD_SNAP, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt0, &ft0, 0u32, ap, err) || err[0] != PCHK_ERR_MALFORMED_FACT { return 33u32; }

    let ft1: Array<U32> = [];
    let pt1: Array<U32> = [];
    let f1 = mk_fact(&ft1, PFACT_OLD_SNAP, 9u32, 9u32, 0u32, 0u32);
    push_step(&pt1, PF_OLD_SNAP, f1, U32_MAX, U32_MAX);
    if proof_check_tape(&pt1, &ft1, 0u32, ap, err) || err[0] != PCHK_ERR_BAD_OLD_SNAP { return 34u32; }
    0u32
}

fn mk_fact_fl(ft: &Array<U32>, k: U32, tgt: U32, aux: U32, lo: U32, hi: U32, fl: U32) -> U32 {
    let id = ft.length / PFACT_REC_STRIDE;
    ft.push(k); ft.push(tgt); ft.push(aux); ft.push(lo); ft.push(hi); ft.push(fl);
    id
}

fn push_branch(t: &InstructionTape, cond: U32, yes_blk: U32, no_blk: U32) -> U32 {
    tcb_push_row(t, OP_BRANCH, cond, yes_blk, 0u32, 0u32, 0u32, no_blk)
}

// 13. Forged PF_BRANCH_REFINE on quantifier OP_PARAM(60) -> PF_FORALL_INTRO
fn run_p4_forged_branch_refine_q_forall(err: Words) -> U32 {
    let bt = InstructionTape::new();
    let c0 = push_row(&bt, OP_CONST, 0u32, 0u32, TY_U32);
    let c10 = push_row(&bt, OP_CONST, 10u32, 0u32, TY_U32);
    let q = push_row(&bt, OP_PARAM, 60u32, 0u32, TY_U32);
    let cmp = push_row(&bt, OP_I32_LT_U, q, c10, TY_BOOL);
    let br = push_branch(&bt, cmp, 7u32, 8u32);
    let _ = push_row(&bt, OP_BLOCK, 0u32, 0u32, 0u32);
    let _ = push_row(&bt, OP_BLOCK, 0u32, 0u32, 0u32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_br = mk_fact_fl(&ft, PFACT_UINTERVAL, q, 0u32, 0u32, 9u32, PFACT_SCOPE_ROW);
    let f_fa = mk_fact(&ft, PFACT_QUANT_FORALL, c0, c10, f_br, TY_U32);
    push_step(&pt, PF_BRANCH_REFINE, f_br, U32_MAX, br | U32_SIGN_BIT);
    push_step(&pt, PF_FORALL_INTRO, f_fa, U32_MAX, f_br);
    if proof_check_tape(&pt, &ft, 0u32, &bt, err) { return 35u32; }
    if err[0] != PCHK_ERR_BAD_BRANCH && err[0] != PCHK_ERR_BAD_QUANT { return 36u32; }
    0u32
}

// 14. Forged PFACT_SCOPE_ROW PF_FORALL_INTRO
fn run_p4_forged_scoped_forall_intro(qt: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_body = mk_fact(&ft, PFACT_UINTERVAL, 4u32, 0u32, 0u32, U32_MAX);
    let f_fa = mk_fact_fl(&ft, PFACT_QUANT_FORALL, 2u32, 3u32, f_body, TY_U32, PFACT_SCOPE_ROW);
    push_step(&pt, PF_ASSUME_PRE, f_body, U32_MAX, U32_MAX);
    push_step(&pt, PF_FORALL_INTRO, f_fa, U32_MAX, f_body);
    if proof_check_tape(&pt, &ft, 0u32, qt, err) { return 37u32; }
    if err[0] != PCHK_ERR_BAD_QUANT && err[0] != PCHK_ERR_MALFORMED_FACT { return 38u32; }
    0u32
}

// 15. Forged duplicate PF_EXISTS_ELIM reusing OP_PARAM(56) for two distinct PFACT_QUANT_EXISTS
fn run_p4_forged_dup_skolem_elim(qt: &InstructionTape, err: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_w = mk_fact(&ft, PFACT_UINTERVAL, 6u32, 0u32, 5u32, 5u32);
    let f_b1 = mk_fact(&ft, PFACT_UINTERVAL, 6u32, 0u32, 0u32, 9u32);
    let f_ex1 = mk_fact(&ft, PFACT_QUANT_EXISTS, 2u32, 3u32, f_b1, TY_U32);
    let f_b2 = mk_fact(&ft, PFACT_UINTERVAL, 6u32, 0u32, 0u32, U32_MAX);
    let f_ex2 = mk_fact(&ft, PFACT_QUANT_EXISTS, 2u32, 3u32, f_b2, TY_U32);
    let f_sk1 = mk_fact(&ft, PFACT_UINTERVAL, 7u32, 0u32, 0u32, 9u32);
    let f_sk2 = mk_fact(&ft, PFACT_UINTERVAL, 7u32, 0u32, 0u32, U32_MAX);
    push_step(&pt, PF_CONST, f_w, 6u32, U32_MAX);
    push_step(&pt, PF_WEAKEN, f_b1, f_w, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex1, f_w, f_b1);
    push_step(&pt, PF_WEAKEN, f_b2, f_w, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex2, f_w, f_b2);
    push_step(&pt, PF_EXISTS_ELIM, f_sk1, f_ex1, U32_MAX);
    push_step(&pt, PF_EXISTS_ELIM, f_sk2, f_ex2, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, qt, err) { return 39u32; }
    if err[0] != PCHK_ERR_BAD_QUANT { return 40u32; }
    0u32
}

// 16. Forged PF_OLD_SNAP across aliasing param push (xs, ys with PUSH32(ys))
fn run_p4_forged_old_cross_param_alias(err: Words) -> U32 {
    let xt = InstructionTape::new();
    let xs = push_row(&xt, OP_PARAM, 0u32, 0u32, TY_ARRAY_BASE + 1u32);
    let ys = push_row(&xt, OP_PARAM, 1u32, 0u32, TY_ARRAY_BASE + 1u32);
    let a0 = push_row(&xt, OP_ARG_LINK, xs, 0u32, 0u32);
    let l0 = push_row(&xt, OP_RUNTIME_CALL, SVC_ARRAY_LEN32, a0, TY_U32);
    let a1 = push_row(&xt, OP_ARG_LINK, ys, 0u32, 0u32);
    let _ = push_row(&xt, OP_RUNTIME_CALL, SVC_ARRAY_PUSH32, a1, TY_UNIT);
    let a2 = push_row(&xt, OP_ARG_LINK, xs, 0u32, 0u32);
    let l1 = push_row(&xt, OP_RUNTIME_CALL, SVC_ARRAY_LEN32, a2, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_a = mk_fact(&ft, PFACT_OLD_SNAP, l1, l0, 0u32, 0u32);
    push_step(&pt, PF_OLD_SNAP, f_a, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &xt, err) { return 41u32; }
    if err[0] != PCHK_ERR_BAD_OLD_SNAP { return 42u32; }
    0u32
}

// 17. Forged PF_OLD_SNAP across OP_PHI(xs, xs) push alias
fn run_p4_forged_old_phi_alias(err: Words) -> U32 {
    let pt_t = InstructionTape::new();
    let xs = push_row(&pt_t, OP_PARAM, 0u32, 0u32, TY_ARRAY_BASE + 1u32);
    let a0 = push_row(&pt_t, OP_ARG_LINK, xs, 0u32, 0u32);
    let l0 = push_row(&pt_t, OP_RUNTIME_CALL, SVC_ARRAY_LEN32, a0, TY_U32);
    let phi = push_row(&pt_t, OP_PHI, xs, xs, TY_ARRAY_BASE + 1u32);
    let a1 = push_row(&pt_t, OP_ARG_LINK, phi, 0u32, 0u32);
    let _ = push_row(&pt_t, OP_RUNTIME_CALL, SVC_ARRAY_PUSH32, a1, TY_UNIT);
    let a2 = push_row(&pt_t, OP_ARG_LINK, xs, 0u32, 0u32);
    let l1 = push_row(&pt_t, OP_RUNTIME_CALL, SVC_ARRAY_LEN32, a2, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_a = mk_fact(&ft, PFACT_OLD_SNAP, l1, l0, 0u32, 0u32);
    push_step(&pt, PF_OLD_SNAP, f_a, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &pt_t, err) { return 43u32; }
    if err[0] != PCHK_ERR_BAD_OLD_SNAP { return 44u32; }
    0u32
}

// 18. Forged PF_FORALL_INST passing K_CORE PFACT_SINTERVAL witness for unsigned TY_U32
fn run_p4_forged_forall_inst_signed_on_u32(err: Words) -> U32 {
    let st = InstructionTape::new();
    let c0 = push_row(&st, OP_CONST, 0u32, 0u32, TY_U32);
    let c10 = push_row(&st, OP_CONST, 10u32, 0u32, TY_U32);
    let q = push_row(&st, OP_PARAM, 60u32, 0u32, TY_U32);
    let p0 = push_row(&st, OP_PARAM, 0u32, 0u32, TY_I32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_body = mk_fact(&ft, PFACT_UINTERVAL, q, 0u32, 0u32, U32_MAX);
    let f_fa = mk_fact(&ft, PFACT_QUANT_FORALL, c0, c10, f_body, TY_U32);
    let f_srng = mk_fact(&ft, PFACT_SINTERVAL, p0, 0u32, U32_SIGN_BIT, 0x7FFF_FFFFu32);
    let f_inst = mk_fact(&ft, PFACT_UINTERVAL, p0, 0u32, 0u32, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, f_body, U32_MAX, U32_MAX);
    push_step(&pt, PF_FORALL_INTRO, f_fa, U32_MAX, f_body);
    push_step(&pt, PF_ASSUME_PRE, f_srng, U32_MAX, U32_MAX);
    push_step(&pt, PF_FORALL_INST, f_inst, f_fa, f_srng);
    if proof_check_tape(&pt, &ft, 0u32, &st, err) { return 45u32; }
    if err[0] != PCHK_ERR_BAD_QUANT { return 46u32; }
    0u32
}

// 19. Forged Mode 2 PF_EXISTS_ELIM with empty range (lo >= hi)
fn run_p4_forged_exists_elim_empty_range(err: Words) -> U32 {
    let et = InstructionTape::new();
    let c10 = push_row(&et, OP_CONST, 10u32, 0u32, TY_U32);
    let c5 = push_row(&et, OP_CONST, 5u32, 0u32, TY_U32);
    let q = push_row(&et, OP_PARAM, 60u32, 0u32, TY_U32);
    let _ = push_row(&et, OP_PARAM, 0u32, 0u32, TY_U32);
    let _ = push_row(&et, OP_CONST, 5u32, 0u32, TY_U32);
    let sk = push_row(&et, OP_PARAM, 56u32, 0u32, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_body = mk_fact(&ft, PFACT_UINTERVAL, q, 0u32, 0u32, U32_MAX);
    let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, c10, c5, f_body, TY_U32);
    let f_sk = mk_fact(&ft, PFACT_UINTERVAL, sk, 0u32, 5u32, 10u32);
    push_step(&pt, PF_ASSUME_PRE, f_body, U32_MAX, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, f_ex, U32_MAX, U32_MAX);
    push_step(&pt, PF_EXISTS_ELIM, f_sk, f_ex, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &et, err) { return 47u32; }
    if err[0] != PCHK_ERR_BAD_QUANT { return 48u32; }
    0u32
}

// 20. Forged PF_OLD_SNAP Case 1b OP_I32_ADD with overflowing ehi (no-wrap violation)
fn run_p4_forged_old_add_wrap(err: Words) -> U32 {
    let wt = InstructionTape::new();
    let p0 = push_row(&wt, OP_PARAM, 0u32, 0u32, TY_U32);
    let c10 = push_row(&wt, OP_CONST, 10u32, 0u32, TY_U32);
    let add = push_row(&wt, OP_I32_ADD, p0, c10, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_e = mk_fact(&ft, PFACT_UINTERVAL, p0, 0u32, 0u32, U32_MAX);
    let f_old = mk_fact(&ft, PFACT_OLD_SNAP, add, p0, 10u32, 10u32);
    push_step(&pt, PF_ASSUME_PRE, f_e, U32_MAX, U32_MAX);
    push_step(&pt, PF_OLD_SNAP, f_old, f_e, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &wt, err) { return 49u32; }
    if err[0] != PCHK_ERR_BAD_OLD_SNAP { return 50u32; }
    0u32
}

export fn main() -> U32 {
    let qt = InstructionTape::new(); mk_quant_tape(&qt);
    let ap = InstructionTape::new(); mk_arr_push_tape(&ap);
    let ac = InstructionTape::new(); mk_arr_call_tape(&ac);
    let at = InstructionTape::new(); mk_arr_trunc_tape(&at);
    let err: Array<U32> = [0u32, 0u32];
    var r = run_p4_valid_forall_intro_inst(&qt, &err); if r != 0u32 { return r; }
    r = run_p4_forged_forall_intro_kext_body(&qt, &err); if r != 0u32 { return r; }
    r = run_p4_forged_forall_intro_non_quant_param(&qt, &err); if r != 0u32 { return r; }
    r = run_p4_forged_forall_inst_oob(&qt, &err); if r != 0u32 { return r; }
    r = run_p4_forged_forall_inst_strengthen(&qt, &err); if r != 0u32 { return r; }
    r = run_p4_valid_exists_intro_elim(&qt, &err); if r != 0u32 { return r; }
    r = run_p4_forged_exists_intro_mismatch(&qt, &err); if r != 0u32 { return r; }
    r = run_p4_forged_exists_elim_non_skolem(&qt, &err); if r != 0u32 { return r; }
    r = run_p4_valid_old_snap(&qt, &ap, &err); if r != 0u32 { return r; }
    r = run_p4_forged_old_snap_zero_after_push(&ap, &err); if r != 0u32 { return r; }
    r = run_p4_forged_old_snap_call_and_trunc(&ac, &at, &err); if r != 0u32 { return r; }
    r = run_p4_forged_old_snap_bad_bounds_and_nonentry(&ap, &err); if r != 0u32 { return r; }
    r = run_p4_forged_branch_refine_q_forall(&err); if r != 0u32 { return r; }
    r = run_p4_forged_scoped_forall_intro(&qt, &err); if r != 0u32 { return r; }
    r = run_p4_forged_dup_skolem_elim(&qt, &err); if r != 0u32 { return r; }
    r = run_p4_forged_old_cross_param_alias(&err); if r != 0u32 { return r; }
    r = run_p4_forged_old_phi_alias(&err); if r != 0u32 { return r; }
    r = run_p4_forged_forall_inst_signed_on_u32(&err); if r != 0u32 { return r; }
    r = run_p4_forged_exists_elim_empty_range(&err); if r != 0u32 { return r; }
    r = run_p4_forged_old_add_wrap(&err); if r != 0u32 { return r; }
    0u32
}
"""
    )
    out_p4 = tmp / "tcb_forged_phase4"
    sources_p4 = _TCB_PROOF_CHECK_SOURCES + [str(harness_p4)]
    res_p4 = run([str(dew_cli), "build", "-o", str(out_p4)] + sources_p4, check=False)
    if res_p4.returncode != 0:
        raise RuntimeError(f"Phase 4 TCB harness build failed:\n{res_p4.stderr}")
    ex_p4 = run([str(out_p4)], check=False)
    if ex_p4.returncode != 0:
        raise RuntimeError(f"Adversarial Phase 4 TCB proof_check test failed with exit {ex_p4.returncode}:\n{ex_p4.stderr}")
    print("  [ok] adversarial TCB forged-proof-tape tests passed (180/180 valid & forged tapes across all 22 PCHK_ERR_* codes verified)")

    harness_p5 = tmp / "tcb_forged_phase5.dew"
    harness_p5.write_text(
        _TCB_HARNESS_PREAMBLE
        + """
fn push_row(t: &InstructionTape, op: U32, a: U32, b: U32, ty: U32) -> U32 {
    tcb_push_row(t, op, a, b, 0u32, 0u32, 0u32, ty)
}

fn push_row4(t: &InstructionTape, op: U32, a: U32, b: U32, c: U32, ty: U32) -> U32 {
    tcb_push_row(t, op, a, b, c, 0u32, 0u32, ty)
}

// 1. Valid PF_LINEAR_CERT Mode A: x + c == c + x => x == x (MathInt)
//    Derives the premise via genuine K_CORE PF_RING_CERT (add commutativity).
fn run_p5_valid_linear_cancel(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_INT);
    let c = push_row4(&t, OP_MATH_CONST, 5u32, 0u32, 0u32, TY_MATH_INT);
    let xc = push_row(&t, OP_MATH_ADD, x, c, TY_MATH_INT);
    let cx = push_row(&t, OP_MATH_ADD, c, x, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, xc, cx, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_REL_EQ, x, x, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_LINEAR_CERT, f1, f0, U32_MAX);
    if !proof_check_tape(&pt, &ft, 0u32, &t, err) { return 1u32; }
    if err[0] != PCHK_OK { return 2u32; }
    0u32
}

// 2. Valid PF_LINEAR_CERT Mode B: x < y => x + c < y + c (MathInt + U32 with K_CORE PFACT_NO_WRAP)
fn run_p5_valid_linear_monotone_math(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x = push_row4(&t, OP_MATH_CONST, 2u32, 0u32, 0u32, TY_MATH_INT);
    let y = push_row4(&t, OP_MATH_CONST, 5u32, 0u32, 0u32, TY_MATH_INT);
    let c = push_row4(&t, OP_MATH_CONST, 3u32, 0u32, 0u32, TY_MATH_INT);
    let xc = push_row(&t, OP_MATH_ADD, x, c, TY_MATH_INT);
    let yc = push_row(&t, OP_MATH_ADD, y, c, TY_MATH_INT);
    let u2 = push_row(&t, OP_CONST, 2u32, 0u32, TY_U32);
    let u5 = push_row(&t, OP_CONST, 5u32, 0u32, TY_U32);
    let u1 = push_row(&t, OP_CONST, 1u32, 0u32, TY_U32);
    let u2p1 = push_row(&t, OP_I32_ADD, u2, u1, TY_U32);
    let u5p1 = push_row(&t, OP_I32_ADD, u5, u1, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LT, x, y, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_REL_LT, xc, yc, 0u32, 0u32);
    let fu2 = mk_fact(&ft, PFACT_UINTERVAL, u2, 0u32, 2u32, 2u32);
    let fu5 = mk_fact(&ft, PFACT_UINTERVAL, u5, 0u32, 5u32, 5u32);
    let fu1 = mk_fact(&ft, PFACT_UINTERVAL, u1, 0u32, 1u32, 1u32);
    let fult = mk_fact(&ft, PFACT_REL_LT, u2, u5, 0u32, 0u32);
    let fnw = mk_fact(&ft, PFACT_NO_WRAP, u5p1, 0u32, 0u32, 0u32);
    let fum = mk_fact(&ft, PFACT_REL_LT, u2p1, u5p1, 0u32, 0u32);
    push_step(&pt, PF_MATH_AXIOM, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_LINEAR_CERT, f1, f0, U32_MAX);
    push_step(&pt, PF_CONST, fu2, u2, U32_MAX);
    push_step(&pt, PF_CONST, fu5, u5, U32_MAX);
    push_step(&pt, PF_CONST, fu1, u1, U32_MAX);
    push_step(&pt, PF_REL_INTRO, fult, fu2, fu5);
    push_step(&pt, PF_LINEAR_CERT, fnw, fu5, fu1);
    push_step(&pt, PF_LINEAR_CERT, fum, fult, fnw);
    if !proof_check_tape(&pt, &ft, 0u32, &t, err) { return 3u32; }
    0u32
}

// 3. Valid PF_LINEAR_CERT Modes C & D: sum + positive scaling (MathInt)
fn run_p5_valid_linear_sum_and_scale(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x1 = push_row4(&t, OP_MATH_CONST, 1u32, 0u32, 0u32, TY_MATH_INT);
    let y1 = push_row4(&t, OP_MATH_CONST, 4u32, 0u32, 0u32, TY_MATH_INT);
    let x2 = push_row4(&t, OP_MATH_CONST, 3u32, 0u32, 0u32, TY_MATH_INT);
    let y2 = push_row4(&t, OP_MATH_CONST, 3u32, 0u32, 0u32, TY_MATH_INT);
    let sx = push_row(&t, OP_MATH_ADD, x1, x2, TY_MATH_INT);
    let sy = push_row(&t, OP_MATH_ADD, y1, y2, TY_MATH_INT);
    let c2 = push_row4(&t, OP_MATH_CONST, 2u32, 0u32, 0u32, TY_MATH_INT);
    let mx = push_row(&t, OP_MATH_MUL, x1, c2, TY_MATH_INT);
    let my = push_row(&t, OP_MATH_MUL, y1, c2, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LT, x1, y1, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_REL_LE, x2, y2, 0u32, 0u32);
    let fsum = mk_fact(&ft, PFACT_REL_LT, sx, sy, 0u32, 0u32);
    let fmul = mk_fact(&ft, PFACT_REL_LT, mx, my, 0u32, 0u32);
    push_step(&pt, PF_MATH_AXIOM, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_MATH_AXIOM, f1, U32_MAX, U32_MAX);
    push_step(&pt, PF_LINEAR_CERT, fsum, f0, f1);
    push_step(&pt, PF_LINEAR_CERT, fmul, f0, U32_MAX);
    if !proof_check_tape(&pt, &ft, 0u32, &t, err) { return 4u32; }
    0u32
}

// 4. Forged PF_LINEAR_CERT with K_EXT premise -> PCHK_ERR_BAD_LINEAR
fn run_p5_forged_linear_kext_premise(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_INT);
    let y = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_INT);
    let c = push_row4(&t, OP_MATH_CONST, 1u32, 0u32, 0u32, TY_MATH_INT);
    let xc = push_row(&t, OP_MATH_ADD, x, c, TY_MATH_INT);
    let yc = push_row(&t, OP_MATH_ADD, y, c, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_ext = mk_fact(&ft, PFACT_REL_LT, x, y, 0u32, 0u32);
    let f_out = mk_fact(&ft, PFACT_REL_LT, xc, yc, 0u32, 0u32);
    push_step(&pt, PF_ARITH_TRANSFER, f_ext, U32_MAX, U32_MAX);
    push_step(&pt, PF_LINEAR_CERT, f_out, f_ext, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_LINEAR { return 5u32; }
    0u32
}

// 5. Forged PF_LINEAR_CERT monotone OP_I32_ADD without PFACT_NO_WRAP -> PCHK_ERR_BAD_LINEAR
//    Derives K_CORE PFACT_REL_LT(2, 5) via PF_CONST + PF_REL_INTRO so the reject is specifically
//    for the missing PFACT_NO_WRAP premise (not an early K_EXT rejection).
fn run_p5_forged_linear_u32_add_no_nowrap(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x = push_row(&t, OP_CONST, 2u32, 0u32, TY_U32);
    let y = push_row(&t, OP_CONST, 5u32, 0u32, TY_U32);
    let c = push_row(&t, OP_CONST, 1u32, 0u32, TY_U32);
    let xc = push_row(&t, OP_I32_ADD, x, c, TY_U32);
    let yc = push_row(&t, OP_I32_ADD, y, c, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let fx = mk_fact(&ft, PFACT_UINTERVAL, x, 0u32, 2u32, 2u32);
    let fy = mk_fact(&ft, PFACT_UINTERVAL, y, 0u32, 5u32, 5u32);
    let f0 = mk_fact(&ft, PFACT_REL_LT, x, y, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_REL_LT, xc, yc, 0u32, 0u32);
    push_step(&pt, PF_CONST, fx, x, U32_MAX);
    push_step(&pt, PF_CONST, fy, y, U32_MAX);
    push_step(&pt, PF_REL_INTRO, f0, fx, fy);
    push_step(&pt, PF_LINEAR_CERT, f1, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_LINEAR { return 6u32; }
    0u32
}

// 6. Forged PF_LINEAR_CERT scaling by 0 for strict LT -> PCHK_ERR_BAD_LINEAR
fn run_p5_forged_linear_scale_zero_lt(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x = push_row4(&t, OP_MATH_CONST, 1u32, 0u32, 0u32, TY_MATH_INT);
    let y = push_row4(&t, OP_MATH_CONST, 2u32, 0u32, 0u32, TY_MATH_INT);
    let c0 = push_row4(&t, OP_MATH_CONST, 0u32, 0u32, 0u32, TY_MATH_INT);
    let mx = push_row(&t, OP_MATH_MUL, x, c0, TY_MATH_INT);
    let my = push_row(&t, OP_MATH_MUL, y, c0, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LT, x, y, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_REL_LT, mx, my, 0u32, 0u32);
    push_step(&pt, PF_MATH_AXIOM, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_LINEAR_CERT, f1, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_LINEAR { return 7u32; }
    0u32
}

// 7. Forged PF_LINEAR_CERT scaling by -1 for LE -> PCHK_ERR_BAD_LINEAR
fn run_p5_forged_linear_scale_neg_le(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x = push_row4(&t, OP_MATH_CONST, 1u32, 0u32, 0u32, TY_MATH_INT);
    let y = push_row4(&t, OP_MATH_CONST, 2u32, 0u32, 0u32, TY_MATH_INT);
    let cn1 = push_row4(&t, OP_MATH_CONST, 1u32, 0u32, 1u32, TY_MATH_INT);
    let mx = push_row(&t, OP_MATH_MUL, x, cn1, TY_MATH_INT);
    let my = push_row(&t, OP_MATH_MUL, y, cn1, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LE, x, y, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_REL_LE, mx, my, 0u32, 0u32);
    push_step(&pt, PF_MATH_AXIOM, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_LINEAR_CERT, f1, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_LINEAR { return 8u32; }
    0u32
}

// 8. Valid PF_RING_CERT on MathInt, U32, and U64
fn run_p5_valid_ring_math_and_u32(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_INT);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_INT);
    let ab = push_row(&t, OP_MATH_ADD, a, b, TY_MATH_INT);
    let ba = push_row(&t, OP_MATH_ADD, b, a, TY_MATH_INT);
    let x = push_row(&t, OP_PARAM, 2u32, 0u32, TY_U32);
    let y = push_row(&t, OP_PARAM, 3u32, 0u32, TY_U32);
    let xy = push_row(&t, OP_I32_ADD, x, y, TY_U32);
    let xyy = push_row(&t, OP_I32_SUB, xy, y, TY_U32);
    let p = push_row(&t, OP_PARAM, 4u32, 0u32, TY_U64);
    let q = push_row(&t, OP_PARAM, 5u32, 0u32, TY_U64);
    let r = push_row(&t, OP_PARAM, 6u32, 0u32, TY_U64);
    let pq = push_row(&t, OP_I64_ADD, p, q, TY_U64);
    let lhs = push_row(&t, OP_I64_MUL, pq, r, TY_U64);
    let pr = push_row(&t, OP_I64_MUL, p, r, TY_U64);
    let qr = push_row(&t, OP_I64_MUL, q, r, TY_U64);
    let rhs = push_row(&t, OP_I64_ADD, pr, qr, TY_U64);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, ab, ba, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_REL_EQ, xyy, x, 0u32, 0u32);
    let f2 = mk_fact(&ft, PFACT_REL_EQ, lhs, rhs, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_RING_CERT, f1, U32_MAX, U32_MAX);
    push_step(&pt, PF_RING_CERT, f2, U32_MAX, U32_MAX);
    if !proof_check_tape(&pt, &ft, 0u32, &t, err) { return 9u32; }
    0u32
}

// 9. Forged PF_RING_CERT non-identity (a + b == a * b) -> PCHK_ERR_BAD_RING
fn run_p5_forged_ring_non_identity(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_INT);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_INT);
    let add_ab = push_row(&t, OP_MATH_ADD, a, b, TY_MATH_INT);
    let mul_ab = push_row(&t, OP_MATH_MUL, a, b, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, add_ab, mul_ab, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_RING { return 10u32; }
    0u32
}

// 10. Forged PF_RING_CERT wrong-width op (OP_I32_ADD on TY_U64) -> PCHK_ERR_BAD_RING
fn run_p5_forged_ring_wrong_width_op(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_U64);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_U64);
    let ab = push_row(&t, OP_I32_ADD, a, b, TY_U64);
    let ba = push_row(&t, OP_I32_ADD, b, a, TY_U64);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, ab, ba, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_RING { return 11u32; }
    0u32
}

// 11. Forged PF_RING_CERT subtraction on TY_MATH_NAT -> PCHK_ERR_BAD_RING
fn run_p5_forged_ring_mathnat_sub(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_NAT);
    let y = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_NAT);
    let sub_xy = push_row(&t, OP_MATH_SUB, x, y, TY_MATH_NAT);
    let lhs = push_row(&t, OP_MATH_ADD, sub_xy, y, TY_MATH_NAT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, lhs, x, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_RING { return 12u32; }
    0u32
}

// 12. Valid PF_BITVEC_CERT identities + ordering + known-bits transfer
fn run_p5_valid_bitvec_eq_and_le(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x = push_row(&t, OP_PARAM, 0u32, 0u32, TY_U32);
    let y = push_row(&t, OP_PARAM, 1u32, 0u32, TY_U32);
    let xy = push_row(&t, OP_I32_XOR, x, y, TY_U32);
    let xyy = push_row(&t, OP_I32_XOR, xy, y, TY_U32);
    let c15 = push_row(&t, OP_CONST, 15u32, 0u32, TY_U32);
    let c16 = push_row(&t, OP_CONST, 16u32, 0u32, TY_U32);
    let x_and_15 = push_row(&t, OP_I32_AND, x, c15, TY_U32);
    let x_mod_16 = push_row(&t, OP_I32_REM_U, x, c16, TY_U32);
    let c3 = push_row(&t, OP_CONST, 3u32, 0u32, TY_U32);
    let c8 = push_row(&t, OP_CONST, 8u32, 0u32, TY_U32);
    let x_shr_3 = push_row(&t, OP_I32_SHR_U, x, c3, TY_U32);
    let x_div_8 = push_row(&t, OP_I32_DIV_U, x, c8, TY_U32);
    let cmask = push_row(&t, OP_CONST, 0x00FF_FFFFu32, 0u32, TY_U32);
    let x_shl_8 = push_row(&t, OP_I32_SHL, x, c8, TY_U32);
    let x_shlr_8 = push_row(&t, OP_I32_SHR_U, x_shl_8, c8, TY_U32);
    let x_lo24 = push_row(&t, OP_I32_AND, x, cmask, TY_U32);
    let x_and_y = push_row(&t, OP_I32_AND, x, y, TY_U32);
    let x_or_y = push_row(&t, OP_I32_OR, x, y, TY_U32);
    let c_a = push_row(&t, OP_CONST, 0x0Fu32, 0u32, TY_U32);
    let c_b = push_row(&t, OP_CONST, 0x33u32, 0u32, TY_U32);
    let c_ab = push_row(&t, OP_I32_AND, c_a, c_b, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, xyy, x, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_REL_EQ, x_and_15, x_mod_16, 0u32, 0u32);
    let f2 = mk_fact(&ft, PFACT_REL_EQ, x_shr_3, x_div_8, 0u32, 0u32);
    let f3 = mk_fact(&ft, PFACT_REL_EQ, x_shlr_8, x_lo24, 0u32, 0u32);
    let f4 = mk_fact(&ft, PFACT_REL_LE, x_and_y, x, 0u32, 0u32);
    let f5 = mk_fact(&ft, PFACT_REL_LE, x, x_or_y, 0u32, 0u32);
    let fka = mk_fact(&ft, PFACT_KNOWN_BITS, c_a, 0u32, 0xFFFF_FFF0u32, 0x0Fu32);
    let fkb = mk_fact(&ft, PFACT_KNOWN_BITS, c_b, 0u32, 0xFFFF_FFCCu32, 0x33u32);
    let fkab = mk_fact(&ft, PFACT_KNOWN_BITS, c_ab, 0u32, 0xFFFF_FFFCu32, 0x03u32);
    let fiv = mk_fact(&ft, PFACT_UINTERVAL, c_ab, 0u32, 0x03u32, 0x03u32);
    push_step(&pt, PF_BITVEC_CERT, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_BITVEC_CERT, f1, U32_MAX, U32_MAX);
    push_step(&pt, PF_BITVEC_CERT, f2, U32_MAX, U32_MAX);
    push_step(&pt, PF_BITVEC_CERT, f3, U32_MAX, U32_MAX);
    push_step(&pt, PF_BITVEC_CERT, f4, U32_MAX, U32_MAX);
    push_step(&pt, PF_BITVEC_CERT, f5, U32_MAX, U32_MAX);
    push_step(&pt, PF_BITVEC_CERT, fka, U32_MAX, U32_MAX);
    push_step(&pt, PF_BITVEC_CERT, fkb, U32_MAX, U32_MAX);
    push_step(&pt, PF_BITVEC_CERT, fkab, fka, fkb);
    push_step(&pt, PF_BITVEC_CERT, fiv, fkab, U32_MAX);
    if !proof_check_tape(&pt, &ft, 0u32, &t, err) { return 13u32; }
    0u32
}

// 13. Forged PF_BITVEC_CERT non-identity (x & y == x | y) -> PCHK_ERR_BAD_BITVEC
fn run_p5_forged_bitvec_non_identity(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x = push_row(&t, OP_PARAM, 0u32, 0u32, TY_U32);
    let y = push_row(&t, OP_PARAM, 1u32, 0u32, TY_U32);
    let a = push_row(&t, OP_I32_AND, x, y, TY_U32);
    let o = push_row(&t, OP_I32_OR, x, y, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, a, o, 0u32, 0u32);
    push_step(&pt, PF_BITVEC_CERT, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_BITVEC { return 14u32; }
    0u32
}

// 14. Forged PF_BITVEC_CERT signed I32 (x & y) <= x -> PCHK_ERR_BAD_BITVEC
fn run_p5_forged_bitvec_signed_and_le(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x = push_row(&t, OP_PARAM, 0u32, 0u32, TY_I32);
    let y = push_row(&t, OP_PARAM, 1u32, 0u32, TY_I32);
    let a = push_row(&t, OP_I32_AND, x, y, TY_I32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LE, a, x, 0u32, 0u32);
    push_step(&pt, PF_BITVEC_CERT, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_BITVEC { return 15u32; }
    0u32
}

// 15. Forged PF_BITVEC_CERT OOB shift (k = 32 on U32) -> PCHK_ERR_BAD_BITVEC
fn run_p5_forged_bitvec_oob_shift(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x = push_row(&t, OP_PARAM, 0u32, 0u32, TY_U32);
    let c32 = push_row(&t, OP_CONST, 32u32, 0u32, TY_U32);
    let c0 = push_row(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let sh = push_row(&t, OP_I32_SHL, x, c32, TY_U32);
    let sr = push_row(&t, OP_I32_SHR_U, sh, c32, TY_U32);
    let xm = push_row(&t, OP_I32_AND, x, c0, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, sr, xm, 0u32, 0u32);
    push_step(&pt, PF_BITVEC_CERT, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_BITVEC { return 16u32; }
    0u32
}

// 16. Forged PF_BITVEC_CERT contradicting PFACT_KNOWN_BITS -> PCHK_ERR_BAD_BITVEC or PCHK_ERR_MALFORMED_FACT
fn run_p5_forged_bitvec_known_bits_contradict(err: Words) -> U32 {
    let t = InstructionTape::new();
    let c = push_row(&t, OP_CONST, 0x10u32, 0u32, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_KNOWN_BITS, c, 0u32, 0x10u32, 0x10u32);
    push_step(&pt, PF_BITVEC_CERT, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) { return 17u32; }
    if err[0] != PCHK_ERR_BAD_BITVEC && err[0] != PCHK_ERR_MALFORMED_FACT { return 18u32; }
    0u32
}

// 17. Forged PF_BITVEC_CERT wrong known-bit (k0=0x10 on const 0x10) -> PCHK_ERR_BAD_BITVEC
fn run_p5_forged_bitvec_known_bits_wrong_bit(err: Words) -> U32 {
    let t = InstructionTape::new();
    let c = push_row(&t, OP_CONST, 0x10u32, 0u32, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_KNOWN_BITS, c, 0u32, 0x10u32, 0u32);
    push_step(&pt, PF_BITVEC_CERT, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_BITVEC { return 19u32; }
    0u32
}

// 18. Valid PF_MATH_AXIOM covering MathNat/const/Seq/Set/Map axioms
fn run_p5_valid_math_axioms(err: Words) -> U32 {
    let seq_ty = TY_MATH_SEQ_BASE + 1u32;
    let set_ty = TY_MATH_SET_BASE + 1u32;
    let map_ty = TY_MATH_MAP_BASE + 1u32;
    let t = InstructionTape::new();
    let n = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_NAT);
    let mc0 = push_row4(&t, OP_MATH_CONST, 0u32, 0u32, 0u32, TY_MATH_NAT);
    let mc1 = push_row4(&t, OP_MATH_CONST, 1u32, 0u32, 0u32, TY_MATH_NAT);
    let se = push_row(&t, OP_SEQ_EMPTY, 0u32, 0u32, seq_ty);
    let se_len = push_row(&t, OP_SEQ_LEN, se, 0u32, TY_MATH_NAT);
    let s = push_row(&t, OP_PARAM, 1u32, 0u32, seq_ty);
    let v = push_row(&t, OP_PARAM, 2u32, 0u32, TY_U32);
    let i = push_row(&t, OP_PARAM, 3u32, 0u32, TY_MATH_NAT);
    let s_len = push_row(&t, OP_SEQ_LEN, s, 0u32, TY_MATH_NAT);
    let sp = push_row(&t, OP_SEQ_PUSH, s, v, seq_ty);
    let sp_len = push_row(&t, OP_SEQ_LEN, sp, 0u32, TY_MATH_NAT);
    let s_len_p1 = push_row(&t, OP_MATH_ADD, s_len, mc1, TY_MATH_NAT);
    let sp_last = push_row(&t, OP_SEQ_GET, sp, s_len, TY_U32);
    let sp2 = push_row(&t, OP_SEQ_PUSH, sp, v, seq_ty);
    let sp2_i = push_row(&t, OP_SEQ_GET, sp2, s_len, TY_U32);
    let set_e = push_row(&t, OP_SET_EMPTY, 0u32, 0u32, set_ty);
    let set_ec = push_row(&t, OP_SET_CONTAINS, set_e, v, TY_BOOL);
    let st = push_row(&t, OP_PARAM, 4u32, 0u32, set_ty);
    let set_i = push_row(&t, OP_SET_INSERT, st, v, set_ty);
    let set_ic = push_row(&t, OP_SET_CONTAINS, set_i, v, TY_BOOL);
    let set_r = push_row(&t, OP_SET_REMOVE, st, v, set_ty);
    let set_rc = push_row(&t, OP_SET_CONTAINS, set_r, v, TY_BOOL);
    let mp = push_row(&t, OP_PARAM, 5u32, 0u32, map_ty);
    let k1 = push_row(&t, OP_CONST, 1u32, 0u32, TY_U32);
    let k2 = push_row(&t, OP_CONST, 2u32, 0u32, TY_U32);
    let mp_e = push_row(&t, OP_MAP_EMPTY, 0u32, 0u32, map_ty);
    let mp_ec = push_row(&t, OP_MAP_CONTAINS, mp_e, k1, TY_BOOL);
    let mp_s = push_row4(&t, OP_MAP_SET, mp, k1, v, map_ty);
    let mp_sc = push_row(&t, OP_MAP_CONTAINS, mp_s, k1, TY_BOOL);
    let mp_g1 = push_row(&t, OP_MAP_GET, mp_s, k1, TY_U32);
    let mp_g2 = push_row(&t, OP_MAP_GET, mp_s, k2, TY_U32);
    let mp_o2 = push_row(&t, OP_MAP_GET, mp, k2, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let fn1 = mk_fact(&ft, PFACT_MATH_NONNEG, n, 0u32, 0u32, 0u32);
    let fn2 = mk_fact(&ft, PFACT_MATH_NONNEG, mc0, 0u32, 0u32, 0u32);
    let fn3 = mk_fact(&ft, PFACT_MATH_NONNEG, s_len, 0u32, 0u32, 0u32);
    let fse = mk_fact(&ft, PFACT_REL_EQ, se_len, mc0, 0u32, 0u32);
    let fsl = mk_fact(&ft, PFACT_REL_EQ, sp_len, s_len_p1, 0u32, 0u32);
    let fsg1 = mk_fact(&ft, PFACT_REL_EQ, sp_last, v, 0u32, 0u32);
    let flt = mk_fact(&ft, PFACT_REL_LT, s_len, sp_len, 0u32, 0u32);
    let fsg2 = mk_fact(&ft, PFACT_REL_EQ, sp2_i, sp_last, 0u32, 0u32);
    let fs1 = mk_fact(&ft, PFACT_UINTERVAL, set_ec, 0u32, 0u32, 0u32);
    let fs2 = mk_fact(&ft, PFACT_UINTERVAL, set_ic, 0u32, 1u32, 1u32);
    let fs3 = mk_fact(&ft, PFACT_UINTERVAL, set_rc, 0u32, 0u32, 0u32);
    let fm1 = mk_fact(&ft, PFACT_UINTERVAL, mp_ec, 0u32, 0u32, 0u32);
    let fm2 = mk_fact(&ft, PFACT_UINTERVAL, mp_sc, 0u32, 1u32, 1u32);
    let fm3 = mk_fact(&ft, PFACT_REL_EQ, mp_g1, v, 0u32, 0u32);
    let fk1 = mk_fact(&ft, PFACT_UINTERVAL, k1, 0u32, 1u32, 1u32);
    let fk2 = mk_fact(&ft, PFACT_UINTERVAL, k2, 0u32, 2u32, 2u32);
    let fne = mk_fact(&ft, PFACT_REL_NE, k1, k2, 0u32, 0u32);
    let fm4 = mk_fact(&ft, PFACT_REL_EQ, mp_g2, mp_o2, 0u32, 0u32);
    push_step(&pt, PF_MATH_AXIOM, fn1, U32_MAX, U32_MAX);
    push_step(&pt, PF_MATH_AXIOM, fn2, U32_MAX, U32_MAX);
    push_step(&pt, PF_MATH_AXIOM, fn3, U32_MAX, U32_MAX);
    push_step(&pt, PF_MATH_AXIOM, fse, U32_MAX, U32_MAX);
    push_step(&pt, PF_MATH_AXIOM, fsl, U32_MAX, U32_MAX);
    push_step(&pt, PF_MATH_AXIOM, fsg1, U32_MAX, U32_MAX);
    push_step(&pt, PF_MATH_AXIOM, flt, U32_MAX, U32_MAX);
    push_step(&pt, PF_MATH_AXIOM, fsg2, flt, U32_MAX);
    push_step(&pt, PF_MATH_AXIOM, fs1, U32_MAX, U32_MAX);
    push_step(&pt, PF_MATH_AXIOM, fs2, U32_MAX, U32_MAX);
    push_step(&pt, PF_MATH_AXIOM, fs3, U32_MAX, U32_MAX);
    push_step(&pt, PF_MATH_AXIOM, fm1, U32_MAX, U32_MAX);
    push_step(&pt, PF_MATH_AXIOM, fm2, U32_MAX, U32_MAX);
    push_step(&pt, PF_MATH_AXIOM, fm3, U32_MAX, U32_MAX);
    push_step(&pt, PF_CONST, fk1, k1, U32_MAX);
    push_step(&pt, PF_CONST, fk2, k2, U32_MAX);
    push_step(&pt, PF_REL_INTRO, fne, fk1, fk2);
    push_step(&pt, PF_MATH_AXIOM, fm4, fne, U32_MAX);
    if !proof_check_tape(&pt, &ft, 0u32, &t, err) { return 20u32; }
    0u32
}

// 19. Forged PF_MATH_AXIOM PFACT_MATH_NONNEG on negative const (sign=1) -> PCHK_ERR_BAD_MATH
fn run_p5_forged_math_nonneg_neg_const(err: Words) -> U32 {
    let t = InstructionTape::new();
    let neg1 = push_row4(&t, OP_MATH_CONST, 1u32, 0u32, 1u32, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_MATH_NONNEG, neg1, 0u32, 0u32, 0u32);
    push_step(&pt, PF_MATH_AXIOM, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_MATH { return 21u32; }
    0u32
}

// 20. Forged PF_MATH_AXIOM PFACT_MATH_NONNEG on TY_MATH_INT param -> PCHK_ERR_BAD_MATH
fn run_p5_forged_math_nonneg_math_int_param(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_MATH_NONNEG, x, 0u32, 0u32, 0u32);
    push_step(&pt, PF_MATH_AXIOM, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_MATH { return 22u32; }
    0u32
}

// 21. Forged PF_MATH_AXIOM Map::get(Map::set(m, k1, v), k2) == Map::get(m, k2) without k1 != k2 -> PCHK_ERR_BAD_MATH
fn run_p5_forged_math_map_get_no_ne(err: Words) -> U32 {
    let map_ty = TY_MATH_MAP_BASE + 1u32;
    let t = InstructionTape::new();
    let m = push_row(&t, OP_PARAM, 0u32, 0u32, map_ty);
    let k1 = push_row(&t, OP_PARAM, 1u32, 0u32, TY_U32);
    let k2 = push_row(&t, OP_PARAM, 2u32, 0u32, TY_U32);
    let v = push_row(&t, OP_PARAM, 3u32, 0u32, TY_U32);
    let ms = push_row4(&t, OP_MAP_SET, m, k1, v, map_ty);
    let g1 = push_row(&t, OP_MAP_GET, ms, k2, TY_U32);
    let g2 = push_row(&t, OP_MAP_GET, m, k2, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, g1, g2, 0u32, 0u32);
    push_step(&pt, PF_MATH_AXIOM, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_MATH { return 23u32; }
    0u32
}

// 22. Forged PF_MATH_AXIOM Seq::get(Seq::push(s, v), i) == Seq::get(s, i) without i < s.len() -> PCHK_ERR_BAD_MATH
fn run_p5_forged_math_seq_get_no_lt(err: Words) -> U32 {
    let seq_ty = TY_MATH_SEQ_BASE + 1u32;
    let t = InstructionTape::new();
    let s = push_row(&t, OP_PARAM, 0u32, 0u32, seq_ty);
    let v = push_row(&t, OP_PARAM, 1u32, 0u32, TY_U32);
    let i = push_row(&t, OP_PARAM, 2u32, 0u32, TY_MATH_NAT);
    let sp = push_row(&t, OP_SEQ_PUSH, s, v, seq_ty);
    let g1 = push_row(&t, OP_SEQ_GET, sp, i, TY_U32);
    let g2 = push_row(&t, OP_SEQ_GET, s, i, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, g1, g2, 0u32, 0u32);
    push_step(&pt, PF_MATH_AXIOM, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_MATH { return 24u32; }
    0u32
}

// 23. Forged PF_MATH_AXIOM Set::remove(s, x).contains(x) == true -> PCHK_ERR_BAD_MATH
fn run_p5_forged_math_set_remove_true(err: Words) -> U32 {
    let set_ty = TY_MATH_SET_BASE + 1u32;
    let t = InstructionTape::new();
    let s = push_row(&t, OP_PARAM, 0u32, 0u32, set_ty);
    let x = push_row(&t, OP_PARAM, 1u32, 0u32, TY_U32);
    let sr = push_row(&t, OP_SET_REMOVE, s, x, set_ty);
    let sc = push_row(&t, OP_SET_CONTAINS, sr, x, TY_BOOL);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_UINTERVAL, sc, 0u32, 1u32, 1u32);
    push_step(&pt, PF_MATH_AXIOM, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_MATH { return 25u32; }
    0u32
}

// 24. Proof-only math facts MUST NOT leak into proof_check_tape_certify output
fn run_p5_math_export_excluded(err: Words) -> U32 {
    let t = InstructionTape::new();
    let n = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_NAT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_MATH_NONNEG, n, 0u32, 0u32, 0u32);
    push_step(&pt, PF_MATH_AXIOM, f0, U32_MAX, U32_MAX);
    let empty_ps: Array<U32> = [];
    let cert: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &empty_ps, &cert) { return 26u32; }
    if cert.length != 6u32 { return 27u32; }
    let _ = err;
    0u32
}

// 25. Forged PF_MATH_AXIOM PFACT_MATH_NONNEG on negative OP_MATH_CONST typed TY_MATH_NAT -> PCHK_ERR_BAD_MATH
fn run_p5_forged_math_nonneg_neg_nat_const(err: Words) -> U32 {
    let t = InstructionTape::new();
    let neg_nat = push_row4(&t, OP_MATH_CONST, 1u32, 0u32, 1u32, TY_MATH_NAT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_MATH_NONNEG, neg_nat, 0u32, 0u32, 0u32);
    push_step(&pt, PF_MATH_AXIOM, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_MATH { return 28u32; }
    0u32
}

// 26. Forged PF_MATH_AXIOM Case C (0 <= OP_MATH_NEG(c1, TY_MATH_NAT)) -> PCHK_ERR_BAD_MATH
fn run_p5_forged_math_le_neg_nat(err: Words) -> U32 {
    let t = InstructionTape::new();
    let z = push_row4(&t, OP_MATH_CONST, 0u32, 0u32, 0u32, TY_MATH_NAT);
    let c1 = push_row4(&t, OP_MATH_CONST, 1u32, 0u32, 0u32, TY_MATH_NAT);
    let neg1 = push_row(&t, OP_MATH_NEG, c1, 0u32, TY_MATH_NAT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LE, z, neg1, 0u32, 0u32);
    push_step(&pt, PF_MATH_AXIOM, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_MATH { return 29u32; }
    0u32
}

// 27. Forged PF_MATH_AXIOM PFACT_MATH_NONNEG on OP_MATH_FROM_INT(signed I32, TY_MATH_NAT) -> PCHK_ERR_BAD_MATH
fn run_p5_forged_math_nonneg_from_signed_nat(err: Words) -> U32 {
    let t = InstructionTape::new();
    let s32 = push_row(&t, OP_PARAM, 0u32, 0u32, TY_I32);
    let fnat = push_row(&t, OP_MATH_FROM_INT, s32, 0u32, TY_MATH_NAT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_MATH_NONNEG, fnat, 0u32, 0u32, 0u32);
    push_step(&pt, PF_MATH_AXIOM, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_MATH { return 30u32; }
    0u32
}

// 28. Forged PF_MATH_AXIOM Case B (OP_SEQ_PUSH(s, invalid_v_row)) -> PCHK_ERR_BAD_MATH
fn run_p5_forged_math_seq_push_invalid_v(err: Words) -> U32 {
    let seq_ty = TY_MATH_SEQ_BASE + 1u32;
    let t = InstructionTape::new();
    let s = push_row(&t, OP_PARAM, 0u32, 0u32, seq_ty);
    let ps = push_row(&t, OP_SEQ_PUSH, s, 9999u32, seq_ty);
    let ls = push_row(&t, OP_SEQ_LEN, s, 0u32, TY_MATH_NAT);
    let lps = push_row(&t, OP_SEQ_LEN, ps, 0u32, TY_MATH_NAT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LT, ls, lps, 0u32, 0u32);
    push_step(&pt, PF_MATH_AXIOM, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_MATH { return 31u32; }
    0u32
}

export fn main() -> U32 {
    let err: Array<U32> = [0u32, 0u32];
    var r = run_p5_valid_linear_cancel(&err); if r != 0u32 { return r; }
    r = run_p5_valid_linear_monotone_math(&err); if r != 0u32 { return r; }
    r = run_p5_valid_linear_sum_and_scale(&err); if r != 0u32 { return r; }
    r = run_p5_forged_linear_kext_premise(&err); if r != 0u32 { return r; }
    r = run_p5_forged_linear_u32_add_no_nowrap(&err); if r != 0u32 { return r; }
    r = run_p5_forged_linear_scale_zero_lt(&err); if r != 0u32 { return r; }
    r = run_p5_forged_linear_scale_neg_le(&err); if r != 0u32 { return r; }
    r = run_p5_valid_ring_math_and_u32(&err); if r != 0u32 { return r; }
    r = run_p5_forged_ring_non_identity(&err); if r != 0u32 { return r; }
    r = run_p5_forged_ring_wrong_width_op(&err); if r != 0u32 { return r; }
    r = run_p5_forged_ring_mathnat_sub(&err); if r != 0u32 { return r; }
    r = run_p5_valid_bitvec_eq_and_le(&err); if r != 0u32 { return r; }
    r = run_p5_forged_bitvec_non_identity(&err); if r != 0u32 { return r; }
    r = run_p5_forged_bitvec_signed_and_le(&err); if r != 0u32 { return r; }
    r = run_p5_forged_bitvec_oob_shift(&err); if r != 0u32 { return r; }
    r = run_p5_forged_bitvec_known_bits_contradict(&err); if r != 0u32 { return r; }
    r = run_p5_forged_bitvec_known_bits_wrong_bit(&err); if r != 0u32 { return r; }
    r = run_p5_valid_math_axioms(&err); if r != 0u32 { return r; }
    r = run_p5_forged_math_nonneg_neg_const(&err); if r != 0u32 { return r; }
    r = run_p5_forged_math_nonneg_math_int_param(&err); if r != 0u32 { return r; }
    r = run_p5_forged_math_map_get_no_ne(&err); if r != 0u32 { return r; }
    r = run_p5_forged_math_seq_get_no_lt(&err); if r != 0u32 { return r; }
    r = run_p5_forged_math_set_remove_true(&err); if r != 0u32 { return r; }
    r = run_p5_math_export_excluded(&err); if r != 0u32 { return r; }
    r = run_p5_forged_math_nonneg_neg_nat_const(&err); if r != 0u32 { return r; }
    r = run_p5_forged_math_le_neg_nat(&err); if r != 0u32 { return r; }
    r = run_p5_forged_math_nonneg_from_signed_nat(&err); if r != 0u32 { return r; }
    r = run_p5_forged_math_seq_push_invalid_v(&err); if r != 0u32 { return r; }
    0u32
}
"""
    )
    out_p5 = tmp / "tcb_forged_phase5"
    sources_p5 = _TCB_PROOF_CHECK_SOURCES + [str(harness_p5)]
    res_p5 = run([str(dew_cli), "build", "-o", str(out_p5)] + sources_p5, check=False)
    if res_p5.returncode != 0:
        raise RuntimeError(f"Phase 5 TCB harness build failed:\n{res_p5.stderr}")
    ex_p5 = run([str(out_p5)], check=False)
    if ex_p5.returncode != 0:
        raise RuntimeError(f"Adversarial Phase 5 TCB proof_check test failed with exit {ex_p5.returncode}:\n{ex_p5.stderr}")

    harness_i64 = tmp / "tcb_forged_interval64.dew"
    harness_i64.write_text(
        _TCB_HARNESS_PREAMBLE
        + """
fn push_row(t: &InstructionTape, op: U32, a: U32, b: U32, ty: U32) -> U32 {
    tcb_push_row(t, op, a, b, 0u32, 0u32, 0u32, ty)
}

fn push_row_br(t: &InstructionTape, cond: U32, yes_b: U32, no_b: U32) -> U32 {
    tcb_push_row(t, OP_BRANCH, cond, yes_b, 0u32, 0u32, 0u32, no_b)
}

fn push_row_blk(t: &InstructionTape, n_preds: U32) -> U32 {
    tcb_push_row(t, OP_BLOCK, 0u32, 0u32, n_preds, 0u32, 0u32, 0u32)
}

fn push_row_sel(t: &InstructionTape, tv: U32, fv: U32, cond: U32, ty: U32) -> U32 {
    tcb_push_row(t, OP_SELECT, tv, fv, cond, 0u32, 0u32, ty)
}

fn mk_iv64(ft: &Array<U32>, k_fl: U32, tgt: U32, aux: U32, lo64: U64, hi64: U64) -> U32 {
    let id = ft.length / PFACT_REC_STRIDE;
    let k = k_fl & 0xFFFFu32;
    let fl = k_fl >> 16u32;
    ft.push(k);
    ft.push(tgt);
    ft.push(aux);
    ft.push(u32_low(lo64));
    ft.push(u32_low(hi64));
    ft.push(fl);
    ft.push(PFACT_INTERVAL64_HI);
    ft.push(tgt);
    ft.push(aux);
    ft.push(u32_high(lo64));
    ft.push(u32_high(hi64));
    ft.push(fl);
    id
}

// 1. Valid 64-bit K_CORE end-to-end derivation + contiguous 2-slot export
fn run_i64_01_valid_e2e_certify() -> U32 {
    let t = InstructionTape::new();
    let p0 = push_row(&t, OP_PARAM, 0u32, 0u32, TY_U64);           // 7
    let c2 = push_row(&t, OP_CONST, 0u32, 2u32, TY_U64);           // 14: 0x2_0000_0000
    let add = push_row(&t, OP_I64_ADD, p0, c2, TY_U64);            // 21
    let c10 = push_row(&t, OP_CONST, 10u32, 0u32, TY_U32);         // 28
    let ext = push_row(&t, OP_I64_EXTEND_I32_U, c10, 0u32, TY_U64);// 35
    let sum = push_row(&t, OP_I64_ADD, add, ext, TY_U64);          // 42
    let ret = push_row(&t, OP_RETURN, sum, 0u32, TY_U64);          // 8
    let pside: Array<U32> = [
        2u32, 0u32, 2u32, 0u32,
        p0, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, p0, 14u32, 0u32,
        OP_CONST, 0u32, 1u32, 0u32, 0u32, 0u32, TY_U64,
        OP_I64_LE_U, p0, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL,
        ret, POB_RETURNS, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, ret, 14u32, 0u32,
        OP_CONST, 100u32, 3u32, 0u32, 0u32, 0u32, TY_U64,
        OP_I64_LE_U, PSIDE_PARAM_TAG | PSIDE_RET_BINDER_ORD, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let req0 = mk_fact(&ft, PFACT_REL_EQ, 2u32, 0u32, 0u32, 0u32);
    ft[req0 * PFACT_REC_STRIDE + 5u32] = PFACT_SCOPE_PARAM;
    let fp0 = mk_iv64(&ft, PFACT_UINTERVAL64, p0, 0u32, 0u64, 0x0000_0001_0000_0000u64);
    let fc2 = mk_iv64(&ft, PFACT_UINTERVAL64, c2, 0u32, 0x0000_0002_0000_0000u64, 0x0000_0002_0000_0000u64);
    let fadd = mk_iv64(&ft, PFACT_UINTERVAL64, add, 0u32, 0x0000_0002_0000_0000u64, 0x0000_0003_0000_0000u64);
    let fc10 = mk_fact(&ft, PFACT_UINTERVAL, c10, 0u32, 10u32, 10u32);
    let fext = mk_iv64(&ft, PFACT_UINTERVAL64, ext, 0u32, 10u64, 10u64);
    let fsum = mk_iv64(&ft, PFACT_UINTERVAL64, sum, 0u32, 0x0000_0002_0000_000Au64, 0x0000_0003_0000_000Au64);
    let fwk = mk_iv64(&ft, PFACT_UINTERVAL64, sum, 0u32, 0u64, 0x0000_0003_0000_0064u64);
    push_step(&pt, PF_ASSUME_PRE, req0, U32_MAX, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, req0, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, fp0, U32_MAX, U32_MAX);
    push_step(&pt, PF_CONST, fc2, c2, U32_MAX);
    push_step(&pt, PF_ARITH_TRANSFER, fadd, fp0, fc2);
    push_step(&pt, PF_CONST, fc10, c10, U32_MAX);
    push_step(&pt, PF_ARITH_TRANSFER, fext, fc10, U32_MAX);
    push_step(&pt, PF_ARITH_TRANSFER, fsum, fadd, fext);
    push_step(&pt, PF_WEAKEN, fwk, fsum, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 1u32, fwk, U32_MAX);
    let cert: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_certify(&pt, &ft, 2u32, &t, &pside, &cert) { return 1u32; }
    // 7 K_CORE facts: 6x 2-slot 64-bit intervals (12 slots) + 1x 32-bit interval (1 slot) = 13 slots = 78 words + 6 hdr = 84
    if cert[2] != 7u32 || cert[4] != 1u32 || cert.length != 84u32 { return 2u32; }
    if cert[6] != PFACT_UINTERVAL64 || cert[12] != PFACT_INTERVAL64_HI { return 3u32; }
    0u32
}

// 2. Forged PF_CONST bad hi word (unsigned & signed) -> PCHK_ERR_BAD_CONST
fn run_i64_02_forged_const_bad_hi(err: Words) -> U32 {
    let t = InstructionTape::new();
    let cu = push_row(&t, OP_CONST, 5u32, 2u32, TY_U64);
    let cs = push_row(&t, OP_CONST, 5u32, 0xFFFF_FFFFu32, TY_I64);
    let ft1: Array<U32> = [];
    let pt1: Array<U32> = [];
    let f0 = mk_iv64(&ft1, PFACT_UINTERVAL64, cu, 0u32, u32_pair(5u32, 3u32), u32_pair(5u32, 3u32));
    push_step(&pt1, PF_CONST, f0, cu, U32_MAX);
    if proof_check_tape(&pt1, &ft1, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_CONST { return 4u32; }
    let ft2: Array<U32> = [];
    let pt2: Array<U32> = [];
    let f1 = mk_iv64(&ft2, PFACT_SINTERVAL64, cs, 0u32, u32_pair(5u32, 0u32), u32_pair(5u32, 0u32));
    push_step(&pt2, PF_CONST, f1, cs, U32_MAX);
    if proof_check_tape(&pt2, &ft2, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_CONST { return 5u32; }
    0u32
}

// 3. Forged orphan PFACT_INTERVAL64_HI as dst -> PCHK_ERR_MALFORMED_FACT
fn run_i64_03_forged_orphan_hi_dst(err: Words) -> U32 {
    let t = InstructionTape::new();
    let c = push_row(&t, OP_CONST, 5u32, 1u32, TY_U64);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_INTERVAL64_HI, c, 0u32, 1u32, 1u32);
    push_step(&pt, PF_CONST, f0, c, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_MALFORMED_FACT { return 6u32; }
    0u32
}

// 4. Forged reference to companion slot id+1 (state==4) as premise -> PCHK_ERR_UNDEF_REF
fn run_i64_04_forged_companion_ref_premise(err: Words) -> U32 {
    let t = InstructionTape::new();
    let c = push_row(&t, OP_CONST, 5u32, 1u32, TY_U64);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_iv64(&ft, PFACT_UINTERVAL64, c, 0u32, u32_pair(5u32, 1u32), u32_pair(5u32, 1u32));
    let f2 = mk_iv64(&ft, PFACT_UINTERVAL64, c, 0u32, 0u64, U64_MAX);
    push_step(&pt, PF_CONST, f0, c, U32_MAX);
    push_step(&pt, PF_WEAKEN, f2, f0 + 1u32, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_UNDEF_REF { return 7u32; }
    0u32
}

// 5. Forged overwrite of companion slot id+1 as dst -> PCHK_ERR_BAD_DST
fn run_i64_05_forged_companion_overwrite(err: Words) -> U32 {
    let t = InstructionTape::new();
    let c = push_row(&t, OP_CONST, 5u32, 1u32, TY_U64);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_iv64(&ft, PFACT_UINTERVAL64, c, 0u32, u32_pair(5u32, 1u32), u32_pair(5u32, 1u32));
    push_step(&pt, PF_CONST, f0, c, U32_MAX);
    push_step(&pt, PF_CONST, f0 + 1u32, c, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_DST { return 8u32; }
    0u32
}

// 6. Forged companion slot mismatch (wrong target/kind) -> PCHK_ERR_MALFORMED_FACT
fn run_i64_06_forged_companion_mismatch(err: Words) -> U32 {
    let t = InstructionTape::new();
    let c = push_row(&t, OP_CONST, 5u32, 1u32, TY_U64);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_iv64(&ft, PFACT_UINTERVAL64, c, 0u32, u32_pair(5u32, 1u32), u32_pair(5u32, 1u32));
    ft[PFACT_REC_STRIDE + 1u32] = 99u32; // corrupt target_row of companion slot!
    push_step(&pt, PF_CONST, f0, c, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_MALFORMED_FACT { return 9u32; }
    0u32
}

// 7. Forged lo64 > hi64 unsigned -> PCHK_ERR_MALFORMED_FACT
fn run_i64_07_forged_lo_gt_hi_unsigned(err: Words) -> U32 {
    let t = InstructionTape::new();
    let p = push_row(&t, OP_PARAM, 0u32, 0u32, TY_U64);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_iv64(&ft, PFACT_UINTERVAL64, p, 0u32, 0x0000_0002_0000_0000u64, 0x0000_0001_FFFF_FFFFu64);
    push_step(&pt, PF_ASSUME_PRE, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_MALFORMED_FACT { return 10u32; }
    0u32
}

// 8. Forged lo64 > hi64 signed (I64_MAX .. I64_MIN) -> PCHK_ERR_MALFORMED_FACT
fn run_i64_08_forged_lo_gt_hi_signed(err: Words) -> U32 {
    let t = InstructionTape::new();
    let p = push_row(&t, OP_PARAM, 0u32, 0u32, TY_I64);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_iv64(&ft, PFACT_SINTERVAL64, p, 0u32, 0x7FFF_FFFF_FFFF_FFFFu64, U64_SIGN_BIT);
    push_step(&pt, PF_ASSUME_PRE, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_MALFORMED_FACT { return 11u32; }
    0u32
}

// 9. Forged 64-bit OP_I64_ADD overflow -> PCHK_ERR_BAD_ARITH
fn run_i64_09_forged_u64_add_ovf(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_CONST, U32_MAX, U32_MAX, TY_U64);
    let b = push_row(&t, OP_CONST, 1u32, 0u32, TY_U64);
    let s = push_row(&t, OP_I64_ADD, a, b, TY_U64);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let fa = mk_iv64(&ft, PFACT_UINTERVAL64, a, 0u32, U64_MAX, U64_MAX);
    let fb = mk_iv64(&ft, PFACT_UINTERVAL64, b, 0u32, 1u64, 1u64);
    let fs = mk_iv64(&ft, PFACT_UINTERVAL64, s, 0u32, 0u64, U64_MAX);
    push_step(&pt, PF_CONST, fa, a, U32_MAX);
    push_step(&pt, PF_CONST, fb, b, U32_MAX);
    push_step(&pt, PF_ARITH_TRANSFER, fs, fa, fb);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 12u32; }
    0u32
}

// 10. Forged 64-bit OP_I64_SUB underflow -> PCHK_ERR_BAD_ARITH
fn run_i64_10_forged_u64_sub_underflow(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_CONST, 5u32, 0u32, TY_U64);
    let b = push_row(&t, OP_CONST, 10u32, 0u32, TY_U64);
    let d = push_row(&t, OP_I64_SUB, a, b, TY_U64);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let fa = mk_iv64(&ft, PFACT_UINTERVAL64, a, 0u32, 5u64, 5u64);
    let fb = mk_iv64(&ft, PFACT_UINTERVAL64, b, 0u32, 10u64, 10u64);
    let fd = mk_iv64(&ft, PFACT_UINTERVAL64, d, 0u32, 0u64, U64_MAX);
    push_step(&pt, PF_CONST, fa, a, U32_MAX);
    push_step(&pt, PF_CONST, fb, b, U32_MAX);
    push_step(&pt, PF_ARITH_TRANSFER, fd, fa, fb);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 13u32; }
    0u32
}

// 11. Forged 64-bit OP_I64_MUL overflow -> PCHK_ERR_BAD_ARITH
fn run_i64_11_forged_u64_mul_ovf(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_CONST, 0u32, 1u32, TY_U64);
    let b = push_row(&t, OP_CONST, 0u32, 1u32, TY_U64);
    let m = push_row(&t, OP_I64_MUL, a, b, TY_U64);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let fa = mk_iv64(&ft, PFACT_UINTERVAL64, a, 0u32, 0x0000_0001_0000_0000u64, 0x0000_0001_0000_0000u64);
    let fb = mk_iv64(&ft, PFACT_UINTERVAL64, b, 0u32, 0x0000_0001_0000_0000u64, 0x0000_0001_0000_0000u64);
    let fm = mk_iv64(&ft, PFACT_UINTERVAL64, m, 0u32, 0u64, U64_MAX);
    push_step(&pt, PF_CONST, fa, a, U32_MAX);
    push_step(&pt, PF_CONST, fb, b, U32_MAX);
    push_step(&pt, PF_ARITH_TRANSFER, fm, fa, fb);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 14u32; }
    0u32
}

// 12. Forged 64-bit OP_I64_SHL overflow -> PCHK_ERR_BAD_ARITH
fn run_i64_12_forged_u64_shl_ovf(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_CONST, 0u32, U32_SIGN_BIT, TY_U64);
    let b = push_row(&t, OP_CONST, 1u32, 0u32, TY_U64);
    let sh = push_row(&t, OP_I64_SHL, a, b, TY_U64);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let fa = mk_iv64(&ft, PFACT_UINTERVAL64, a, 0u32, U64_SIGN_BIT, U64_SIGN_BIT);
    let fb = mk_iv64(&ft, PFACT_UINTERVAL64, b, 0u32, 1u64, 1u64);
    let fs = mk_iv64(&ft, PFACT_UINTERVAL64, sh, 0u32, 0u64, U64_MAX);
    push_step(&pt, PF_CONST, fa, a, U32_MAX);
    push_step(&pt, PF_CONST, fb, b, U32_MAX);
    push_step(&pt, PF_ARITH_TRANSFER, fs, fa, fb);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 15u32; }
    0u32
}

// 13. Forged 64-bit OP_I64_DIV_U / OP_I64_REM_U with zero divisor -> PCHK_ERR_BAD_ARITH
fn run_i64_13_forged_u64_div_zero(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_CONST, 10u32, 0u32, TY_U64);
    let b = push_row(&t, OP_CONST, 0u32, 0u32, TY_U64);
    let q = push_row(&t, OP_I64_DIV_U, a, b, TY_U64);
    let r = push_row(&t, OP_I64_REM_U, a, b, TY_U64);
    let ft1: Array<U32> = [];
    let pt1: Array<U32> = [];
    let fa1 = mk_iv64(&ft1, PFACT_UINTERVAL64, a, 0u32, 10u64, 10u64);
    let fb1 = mk_iv64(&ft1, PFACT_UINTERVAL64, b, 0u32, 0u64, 0u64);
    let fq = mk_iv64(&ft1, PFACT_UINTERVAL64, q, 0u32, 0u64, 10u64);
    push_step(&pt1, PF_CONST, fa1, a, U32_MAX);
    push_step(&pt1, PF_CONST, fb1, b, U32_MAX);
    push_step(&pt1, PF_ARITH_TRANSFER, fq, fa1, fb1);
    if proof_check_tape(&pt1, &ft1, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 16u32; }
    let ft2: Array<U32> = [];
    let pt2: Array<U32> = [];
    let fa2 = mk_iv64(&ft2, PFACT_UINTERVAL64, a, 0u32, 10u64, 10u64);
    let fb2 = mk_iv64(&ft2, PFACT_UINTERVAL64, b, 0u32, 0u64, 0u64);
    let fr = mk_iv64(&ft2, PFACT_UINTERVAL64, r, 0u32, 0u64, 10u64);
    push_step(&pt2, PF_CONST, fa2, a, U32_MAX);
    push_step(&pt2, PF_CONST, fb2, b, U32_MAX);
    push_step(&pt2, PF_ARITH_TRANSFER, fr, fa2, fb2);
    if proof_check_tape(&pt2, &ft2, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 17u32; }
    0u32
}

// 14. Forged 64-bit signed ADD/SUB overflow (I64_MAX+1 and I64_MIN-1) -> PCHK_ERR_BAD_ARITH
fn run_i64_14_forged_s64_add_sub_ovf(err: Words) -> U32 {
    let t = InstructionTape::new();
    let cmax = push_row(&t, OP_CONST, U32_MAX, 0x7FFF_FFFFu32, TY_I64);
    let cmin = push_row(&t, OP_CONST, 0u32, U32_SIGN_BIT, TY_I64);
    let c1 = push_row(&t, OP_CONST, 1u32, 0u32, TY_I64);
    let s1 = push_row(&t, OP_I64_ADD, cmax, c1, TY_I64);
    let s2 = push_row(&t, OP_I64_SUB, cmin, c1, TY_I64);
    let ft1: Array<U32> = [];
    let pt1: Array<U32> = [];
    let fm = mk_iv64(&ft1, PFACT_SINTERVAL64, cmax, 0u32, 0x7FFF_FFFF_FFFF_FFFFu64, 0x7FFF_FFFF_FFFF_FFFFu64);
    let f1 = mk_iv64(&ft1, PFACT_SINTERVAL64, c1, 0u32, 1u64, 1u64);
    let fd1 = mk_iv64(&ft1, PFACT_SINTERVAL64, s1, 0u32, U64_SIGN_BIT, 0x7FFF_FFFF_FFFF_FFFFu64);
    push_step(&pt1, PF_CONST, fm, cmax, U32_MAX);
    push_step(&pt1, PF_CONST, f1, c1, U32_MAX);
    push_step(&pt1, PF_ARITH_TRANSFER, fd1, fm, f1);
    if proof_check_tape(&pt1, &ft1, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 18u32; }
    let ft2: Array<U32> = [];
    let pt2: Array<U32> = [];
    let fn_ = mk_iv64(&ft2, PFACT_SINTERVAL64, cmin, 0u32, U64_SIGN_BIT, U64_SIGN_BIT);
    let f1b = mk_iv64(&ft2, PFACT_SINTERVAL64, c1, 0u32, 1u64, 1u64);
    let fd2 = mk_iv64(&ft2, PFACT_SINTERVAL64, s2, 0u32, U64_SIGN_BIT, 0x7FFF_FFFF_FFFF_FFFFu64);
    push_step(&pt2, PF_CONST, fn_, cmin, U32_MAX);
    push_step(&pt2, PF_CONST, f1b, c1, U32_MAX);
    push_step(&pt2, PF_ARITH_TRANSFER, fd2, fn_, f1b);
    if proof_check_tape(&pt2, &ft2, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 19u32; }
    0u32
}

// 15. Forged 64-bit signed DIV_S with divisor -1 (I64_MIN / -1) -> PCHK_ERR_BAD_ARITH
fn run_i64_15_forged_s64_div_neg(err: Words) -> U32 {
    let t = InstructionTape::new();
    let cmin = push_row(&t, OP_CONST, 0u32, U32_SIGN_BIT, TY_I64);
    let cm1 = push_row(&t, OP_CONST, U32_MAX, U32_MAX, TY_I64);
    let q = push_row(&t, OP_I64_DIV_S, cmin, cm1, TY_I64);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let fa = mk_iv64(&ft, PFACT_SINTERVAL64, cmin, 0u32, U64_SIGN_BIT, U64_SIGN_BIT);
    let fb = mk_iv64(&ft, PFACT_SINTERVAL64, cm1, 0u32, U64_MAX, U64_MAX);
    let fq = mk_iv64(&ft, PFACT_SINTERVAL64, q, 0u32, U64_SIGN_BIT, 0x7FFF_FFFF_FFFF_FFFFu64);
    push_step(&pt, PF_CONST, fa, cmin, U32_MAX);
    push_step(&pt, PF_CONST, fb, cm1, U32_MAX);
    push_step(&pt, PF_ARITH_TRANSFER, fq, fa, fb);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 20u32; }
    0u32
}

// 16. Forged 64-bit PF_WEAKEN tightening -> PCHK_ERR_BAD_WEAKEN
fn run_i64_16_forged_weaken_64(err: Words) -> U32 {
    let t = InstructionTape::new();
    let c = push_row(&t, OP_CONST, 0u32, 5u32, TY_U64);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_iv64(&ft, PFACT_UINTERVAL64, c, 0u32, 0x0000_0005_0000_0000u64, 0x0000_0005_0000_0000u64);
    let f1 = mk_iv64(&ft, PFACT_UINTERVAL64, c, 0u32, 0u64, 0x0000_0004_FFFF_FFFFu64);
    push_step(&pt, PF_CONST, f0, c, U32_MAX);
    push_step(&pt, PF_WEAKEN, f1, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_WEAKEN { return 21u32; }
    0u32
}

// 17. Forged 64-bit PF_JOIN on OP_SELECT missing hull -> PCHK_ERR_BAD_JOIN
fn run_i64_17_forged_join_64(err: Words) -> U32 {
    let t = InstructionTape::new();
    let cond = push_row(&t, OP_PARAM, 0u32, 0u32, TY_BOOL);
    let c1 = push_row(&t, OP_CONST, 0u32, 1u32, TY_U64);
    let c9 = push_row(&t, OP_CONST, 0u32, 9u32, TY_U64);
    let sel = push_row_sel(&t, c1, c9, cond, TY_U64);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f1 = mk_iv64(&ft, PFACT_UINTERVAL64, c1, 0u32, 0x0000_0001_0000_0000u64, 0x0000_0001_0000_0000u64);
    let f9 = mk_iv64(&ft, PFACT_UINTERVAL64, c9, 0u32, 0x0000_0009_0000_0000u64, 0x0000_0009_0000_0000u64);
    let fs = mk_iv64(&ft, PFACT_UINTERVAL64, sel, 0u32, 0x0000_0001_0000_0000u64, 0x0000_0008_FFFF_FFFFu64);
    push_step(&pt, PF_CONST, f1, c1, U32_MAX);
    push_step(&pt, PF_CONST, f9, c9, U32_MAX);
    push_step(&pt, PF_JOIN, fs, f1, f9);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_JOIN { return 22u32; }
    0u32
}

// 18. Forged 64-bit PF_BRANCH_REFINE tighter than branch cond -> PCHK_ERR_BAD_BRANCH
fn run_i64_18_forged_branch_refine_64(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x = push_row(&t, OP_PARAM, 0u32, 0u32, TY_U64);              // 7
    let c10 = push_row(&t, OP_CONST, 0u32, 10u32, TY_U64);           // 14: 0xA_0000_0000
    let cmp = push_row(&t, OP_I64_LT_U, x, c10, TY_BOOL);            // 21
    let br = push_row_br(&t, cmp, 6u32, 8u32);                       // 5
    let byes = push_row_blk(&t, 1u32);                               // 35
    let _ = push_row(&t, OP_RETURN, x, 0u32, TY_U64);                // 42
    let _ = push_row_blk(&t, 1u32);                                  // 49
    let _ = push_row(&t, OP_RETURN, c10, 0u32, TY_U64);              // 56
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    // Branch proves x <= 0x9_FFFF_FFFF, forging 0x8_FFFF_FFFF must fail!
    let f0 = mk_iv64(&ft, PFACT_UINTERVAL64 | (PFACT_SCOPE_ROW << 16u32), x, byes, 0u64, 0x0000_0008_FFFF_FFFFu64);
    push_step(&pt, PF_BRANCH_REFINE, f0, U32_MAX, br | U32_SIGN_BIT);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_BRANCH { return 23u32; }
    0u32
}

// 19. Forged 64-bit PF_ASSUME_PRE tighter than POB_REQUIRES MUST NOT earn K_CORE
fn run_i64_19_forged_assume_pre_64() -> U32 {
    let t = InstructionTape::new();
    let x = push_row(&t, OP_PARAM, 0u32, 0u32, TY_U64);
    let _ = push_row(&t, OP_RETURN, x, 0u32, TY_U64);
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        x, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, x, 14u32, 0u32,
        OP_CONST, 0u32, 10u32, 0u32, 0u32, 0u32, TY_U64,
        OP_I64_LE_U, x, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let req0 = mk_fact(&ft, PFACT_REL_EQ, 2u32, 0u32, 0u32, 0u32);
    ft[req0 * PFACT_REC_STRIDE + 5u32] = PFACT_SCOPE_PARAM;
    // Forging <= 0x5_0000_0000 when requires only says <= 0xA_0000_0000!
    let fbad = mk_iv64(&ft, PFACT_UINTERVAL64, x, 0u32, 0u64, 0x0000_0005_0000_0000u64);
    push_step(&pt, PF_ASSUME_PRE, req0, U32_MAX, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, req0, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, fbad, U32_MAX, U32_MAX);
    let cert: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_certify(&pt, &ft, 1u32, &t, &pside, &cert) { return 24u32; }
    // Must stay K_EXT (kcore_steps == 0, exported == 0 -> cert.length == 6)!
    if cert[2] != 0u32 || cert[3] != 2u32 || cert.length != 6u32 { return 25u32; }
    0u32
}

// 20. Forged 64-bit PF_CASE_SPLIT with non-covering arms -> PCHK_ERR_BAD_JOIN
fn run_i64_20_forged_case_split_64(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x = push_row(&t, OP_PARAM, 0u32, 0u32, TY_U64);              // 7
    let c10 = push_row(&t, OP_CONST, 0u32, 10u32, TY_U64);           // 14
    let cmp = push_row(&t, OP_I64_LT_U, x, c10, TY_BOOL);            // 21
    let br = push_row_br(&t, cmp, 6u32, 8u32);                       // 5
    let byes = push_row_blk(&t, 1u32);                               // 35
    let _ = push_row(&t, OP_RETURN, x, 0u32, TY_U64);                // 42
    let bno = push_row_blk(&t, 1u32);                                // 49
    let _ = push_row(&t, OP_RETURN, c10, 0u32, TY_U64);              // 56
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let fy = mk_iv64(&ft, PFACT_UINTERVAL64 | (PFACT_SCOPE_ROW << 16u32), x, byes, 0u64, 0x0000_0009_FFFF_FFFFu64);
    let fn_ = mk_iv64(&ft, PFACT_UINTERVAL64 | (PFACT_SCOPE_ROW << 16u32), x, bno, 0x0000_000A_0000_0000u64, U64_MAX);
    // Forging tighter hull [0, 0x0000_000B_0000_0000] when bno reaches U64_MAX!
    let fd = mk_iv64(&ft, PFACT_UINTERVAL64, x, 0u32, 0u64, 0x0000_000B_0000_0000u64);
    push_step(&pt, PF_BRANCH_REFINE, fy, U32_MAX, br | U32_SIGN_BIT);
    push_step(&pt, PF_BRANCH_REFINE, fn_, U32_MAX, br);
    push_step(&pt, PF_CASE_SPLIT, fd, fy, fn_);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_JOIN { return 26u32; }
    0u32
}

// 21. Forged 64-bit PF_POST_JOIN tighter than return hull -> PCHK_ERR_BAD_JOIN
fn run_i64_21_forged_post_join_64(err: Words) -> U32 {
    let t = InstructionTape::new();
    let c = push_row(&t, OP_PARAM, 0u32, 0u32, TY_BOOL);             // 7
    let c1 = push_row(&t, OP_CONST, 0u32, 1u32, TY_U64);             // 14
    let c5 = push_row(&t, OP_CONST, 0u32, 5u32, TY_U64);             // 21
    let _ = push_row_br(&t, c, 6u32, 8u32);                          // 5
    let _ = push_row_blk(&t, 1u32);                                  // 35
    let _ = push_row(&t, OP_RETURN, c1, 0u32, TY_U64);               // 42
    let _ = push_row_blk(&t, 1u32);                                  // 49
    let _ = push_row(&t, OP_RETURN, c5, 0u32, TY_U64);               // 56
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f1 = mk_iv64(&ft, PFACT_UINTERVAL64, c1, 0u32, 0x0000_0001_0000_0000u64, 0x0000_0001_0000_0000u64);
    let f5 = mk_iv64(&ft, PFACT_UINTERVAL64, c5, 0u32, 0x0000_0005_0000_0000u64, 0x0000_0005_0000_0000u64);
    let fbad = mk_iv64(&ft, PFACT_UINTERVAL64 | (PFACT_SCOPE_RETURN << 16u32), c1, 0u32, 0x0000_0001_0000_0000u64, 0x0000_0004_0000_0000u64);
    push_step(&pt, PF_CONST, f1, c1, U32_MAX);
    push_step(&pt, PF_CONST, f5, c5, U32_MAX);
    push_step(&pt, PF_POST_JOIN, fbad, f1, f5);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_JOIN { return 27u32; }
    0u32
}

// 22. Forged 64-bit PF_IMPORT_CALL_FACT tighter than contract -> PCHK_ERR_BAD_CALL
fn run_i64_22_forged_import_call_64(err: Words) -> U32 {
    let t = InstructionTape::new();
    let call_r = push_row(&t, OP_CALL, 77u32, 0u32, TY_U64);
    let _ = push_row(&t, OP_RETURN, call_r, 0u32, TY_U64);
    // pside with 1 contract at offset 4: [callee=77, arity=0, PFACT_UINTERVAL64, lo_lo=0, lo_hi=1, hi_lo=0, hi_hi=5, PFACT_SCOPE_RETURN]
    let pside: Array<U32> = [
        2u32, 0u32, 0u32, 4u32,
        77u32, 0u32, PFACT_UINTERVAL64, 0u32, 1u32, 0u32, 5u32, PFACT_SCOPE_RETURN
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    // Valid import [0x1_0000_0000, 0x5_0000_0000] must succeed:
    let fok = mk_iv64(&ft, PFACT_UINTERVAL64, call_r, 0u32, 0x0000_0001_0000_0000u64, 0x0000_0005_0000_0000u64);
    push_step(&pt, PF_IMPORT_CALL_FACT, fok, call_r, 0u32);
    let ok_err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_bound(&pt, &ft, 0u32, &t, &pside, &ok_err) { return 28u32; }
    // Forged tighter import [0x1_0000_0000, 0x4_0000_0000] must fail with PCHK_ERR_BAD_CALL!
    let ft2: Array<U32> = [];
    let pt2: Array<U32> = [];
    let fbad = mk_iv64(&ft2, PFACT_UINTERVAL64, call_r, 0u32, 0x0000_0001_0000_0000u64, 0x0000_0004_0000_0000u64);
    push_step(&pt2, PF_IMPORT_CALL_FACT, fbad, call_r, 0u32);
    let bad_err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt2, &ft2, 0u32, &t, &pside, &bad_err) || bad_err[0] != PCHK_ERR_BAD_CALL { return 29u32; }
    let _ = err;
    0u32
}

// 23. Forged 64-bit PF_DISCHARGE non-entailing interval -> PCHK_ERR_BAD_OB
fn run_i64_23_forged_discharge_64() -> U32 {
    let t = InstructionTape::new();
    let c = push_row(&t, OP_CONST, 0u32, 2u32, TY_U64);
    let _ = push_row(&t, OP_RETURN, c, 0u32, TY_U64);
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        c, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, c, 14u32, 0u32,
        OP_CONST, 0u32, 1u32, 0u32, 0u32, 0u32, TY_U64,
        OP_I64_LT_U, c, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_iv64(&ft, PFACT_UINTERVAL64, c, 0u32, 0x0000_0002_0000_0000u64, 0x0000_0002_0000_0000u64);
    push_step(&pt, PF_CONST, f0, c, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f0, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, &err) || err[0] != PCHK_ERR_BAD_OB { return 30u32; }
    0u32
}

// 24. Forged type mismatches: UINTERVAL64 on TY_I64, SINTERVAL64 on TY_U64, UINTERVAL on TY_U64 -> PCHK_ERR_BAD_CONST
fn run_i64_24_forged_type_mismatch_64(err: Words) -> U32 {
    let t = InstructionTape::new();
    let cu = push_row(&t, OP_CONST, 5u32, 0u32, TY_U64);
    let cs = push_row(&t, OP_CONST, 5u32, 0u32, TY_I64);
    let ft1: Array<U32> = [];
    let pt1: Array<U32> = [];
    let f1 = mk_iv64(&ft1, PFACT_UINTERVAL64, cs, 0u32, 5u64, 5u64);
    push_step(&pt1, PF_CONST, f1, cs, U32_MAX);
    if proof_check_tape(&pt1, &ft1, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_CONST { return 31u32; }
    let ft2: Array<U32> = [];
    let pt2: Array<U32> = [];
    let f2 = mk_iv64(&ft2, PFACT_SINTERVAL64, cu, 0u32, 5u64, 5u64);
    push_step(&pt2, PF_CONST, f2, cu, U32_MAX);
    if proof_check_tape(&pt2, &ft2, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_CONST { return 32u32; }
    let ft3: Array<U32> = [];
    let pt3: Array<U32> = [];
    let f3 = mk_fact(&ft3, PFACT_UINTERVAL, cu, 0u32, 5u32, 5u32);
    push_step(&pt3, PF_CONST, f3, cu, U32_MAX);
    if proof_check_tape(&pt3, &ft3, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_CONST { return 33u32; }
    0u32
}

// 25. Forged PFACT_UINTERVAL64 at final slot n_facts - 1 -> PCHK_ERR_BAD_DST
fn run_i64_25_forged_final_slot_dst(err: Words) -> U32 {
    let t = InstructionTape::new();
    let c = push_row(&t, OP_CONST, 5u32, 0u32, TY_U64);
    let ft: Array<U32> = [PFACT_UINTERVAL64, c, 0u32, 5u32, 5u32, 0u32];
    let pt: Array<U32> = [];
    push_step(&pt, PF_CONST, 0u32, c, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_DST { return 34u32; }
    0u32
}

// 26. Forged 2-slot dst=0 overlapping already-defined 1-slot dst=1 -> PCHK_ERR_BAD_DST
fn run_i64_26_forged_overlap_slot1(err: Words) -> U32 {
    let t = InstructionTape::new();
    let c32 = push_row(&t, OP_CONST, 5u32, 0u32, TY_U32);
    let c64 = push_row(&t, OP_CONST, 5u32, 0u32, TY_U64);
    let ft: Array<U32> = [
        PFACT_UINTERVAL64, c64, 0u32, 5u32, 5u32, 0u32,
        PFACT_UINTERVAL, c32, 0u32, 5u32, 5u32, 0u32
    ];
    let pt: Array<U32> = [];
    push_step(&pt, PF_CONST, 1u32, c32, U32_MAX);
    push_step(&pt, PF_CONST, 0u32, c64, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_DST { return 35u32; }
    0u32
}

// 27. Forged companion slot aux/flags mismatch -> PCHK_ERR_MALFORMED_FACT
fn run_i64_27_forged_companion_aux_flags(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x = push_row(&t, OP_PARAM, 0u32, 0u32, TY_U64);              // 7
    let c10 = push_row(&t, OP_CONST, 0u32, 10u32, TY_U64);           // 14
    let cmp = push_row(&t, OP_I64_LT_U, x, c10, TY_BOOL);            // 21
    let br = push_row_br(&t, cmp, 6u32, 8u32);                       // 5
    let byes = push_row_blk(&t, 1u32);                               // 35
    let _ = push_row(&t, OP_RETURN, x, 0u32, TY_U64);                // 42
    let bno = push_row_blk(&t, 1u32);                                // 49
    let _ = push_row(&t, OP_RETURN, c10, 0u32, TY_U64);              // 56
    // Subcase A: aux mismatch on companion slot
    let ft1: Array<U32> = [];
    let pt1: Array<U32> = [];
    let f0 = mk_iv64(&ft1, PFACT_UINTERVAL64 | (PFACT_SCOPE_ROW << 16u32), x, byes, 0u64, 0x0000_0009_FFFF_FFFFu64);
    ft1[PFACT_REC_STRIDE + 2u32] = bno;
    push_step(&pt1, PF_BRANCH_REFINE, f0, U32_MAX, br | U32_SIGN_BIT);
    if proof_check_tape(&pt1, &ft1, 0u32, &t, err) || err[0] != PCHK_ERR_MALFORMED_FACT { return 36u32; }
    // Subcase B: flags mismatch on companion slot
    let ft2: Array<U32> = [];
    let pt2: Array<U32> = [];
    let f1 = mk_iv64(&ft2, PFACT_UINTERVAL64, c10, 0u32, 0x0000_000A_0000_0000u64, 0x0000_000A_0000_0000u64);
    ft2[PFACT_REC_STRIDE + 5u32] = PFACT_SCOPE_RETURN;
    push_step(&pt2, PF_CONST, f1, c10, U32_MAX);
    if proof_check_tape(&pt2, &ft2, 0u32, &t, err) || err[0] != PCHK_ERR_MALFORMED_FACT { return 37u32; }
    0u32
}

// 28. Forged 64-bit unary transfers (EXTEND_I32_U/S, CLZ/CTZ/POPCNT) with tighter bounds -> PCHK_ERR_BAD_ARITH
fn run_i64_28_forged_unary_64(err: Words) -> U32 {
    let t = InstructionTape::new();
    let pu32 = push_row(&t, OP_PARAM, 0u32, 0u32, TY_U32);
    let ps32 = push_row(&t, OP_PARAM, 1u32, 0u32, TY_I32);
    let pu64 = push_row(&t, OP_PARAM, 2u32, 0u32, TY_U64);
    let exu = push_row(&t, OP_I64_EXTEND_I32_U, pu32, 0u32, TY_U64);
    let exs = push_row(&t, OP_I64_EXTEND_I32_S, ps32, 0u32, TY_I64);
    let clz = push_row(&t, OP_I64_CLZ, pu64, 0u32, TY_U64);
    let ctz = push_row(&t, OP_I64_CTZ, pu64, 0u32, TY_U64);
    let pop = push_row(&t, OP_I64_POPCNT, pu64, 0u32, TY_U64);
    // EXTEND_I32_U [10, 20] -> forged [10, 19]
    let ft1: Array<U32> = [];
    let pt1: Array<U32> = [];
    let fu32 = mk_fact(&ft1, PFACT_UINTERVAL, pu32, 0u32, 10u32, 20u32);
    let fexu = mk_iv64(&ft1, PFACT_UINTERVAL64, exu, 0u32, 10u64, 19u64);
    push_step(&pt1, PF_ASSUME_PRE, fu32, U32_MAX, U32_MAX);
    push_step(&pt1, PF_ARITH_TRANSFER, fexu, fu32, U32_MAX);
    if proof_check_tape(&pt1, &ft1, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 38u32; }
    // EXTEND_I32_S [-10, 20] -> forged [-9, 20]
    let ft2: Array<U32> = [];
    let pt2: Array<U32> = [];
    let fs32 = mk_fact(&ft2, PFACT_SINTERVAL, ps32, 0u32, 0xFFFF_FFF6u32, 20u32);
    let fexs = mk_iv64(&ft2, PFACT_SINTERVAL64, exs, 0u32, 0xFFFF_FFFF_FFFF_FFF7u64, 20u64);
    push_step(&pt2, PF_ASSUME_PRE, fs32, U32_MAX, U32_MAX);
    push_step(&pt2, PF_ARITH_TRANSFER, fexs, fs32, U32_MAX);
    if proof_check_tape(&pt2, &ft2, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 39u32; }
    // OP_I64_CLZ [8, 16] (clz in [59, 60]) -> forged [59, 59]
    let ft3: Array<U32> = [];
    let pt3: Array<U32> = [];
    let fa3 = mk_iv64(&ft3, PFACT_UINTERVAL64, pu64, 0u32, 8u64, 16u64);
    let fd3 = mk_iv64(&ft3, PFACT_UINTERVAL64, clz, 0u32, 59u64, 59u64);
    push_step(&pt3, PF_ASSUME_PRE, fa3, U32_MAX, U32_MAX);
    push_step(&pt3, PF_ARITH_TRANSFER, fd3, fa3, U32_MAX);
    if proof_check_tape(&pt3, &ft3, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 40u32; }
    // OP_I64_CTZ [1, 16] (ctz in [0, 4]) -> forged [0, 3]
    let ft4: Array<U32> = [];
    let pt4: Array<U32> = [];
    let fa4 = mk_iv64(&ft4, PFACT_UINTERVAL64, pu64, 0u32, 1u64, 16u64);
    let fd4 = mk_iv64(&ft4, PFACT_UINTERVAL64, ctz, 0u32, 0u64, 3u64);
    push_step(&pt4, PF_ASSUME_PRE, fa4, U32_MAX, U32_MAX);
    push_step(&pt4, PF_ARITH_TRANSFER, fd4, fa4, U32_MAX);
    if proof_check_tape(&pt4, &ft4, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 41u32; }
    // OP_I64_POPCNT [1, 15] (popcnt in [1, 4]) -> forged [1, 3]
    let ft5: Array<U32> = [];
    let pt5: Array<U32> = [];
    let fa5 = mk_iv64(&ft5, PFACT_UINTERVAL64, pu64, 0u32, 1u64, 15u64);
    let fd5 = mk_iv64(&ft5, PFACT_UINTERVAL64, pop, 0u32, 1u64, 3u64);
    push_step(&pt5, PF_ASSUME_PRE, fa5, U32_MAX, U32_MAX);
    push_step(&pt5, PF_ARITH_TRANSFER, fd5, fa5, U32_MAX);
    if proof_check_tape(&pt5, &ft5, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 42u32; }
    0u32
}

// 29. Forged 64-bit PF_REL_INTRO overlapping intervals -> PCHK_ERR_BAD_TRANS
fn run_i64_29_forged_rel_intro_64(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_U64);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_U64);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let fa = mk_iv64(&ft, PFACT_UINTERVAL64, a, 0u32, 0u64, 0x0000_0001_0000_0000u64);
    let fb = mk_iv64(&ft, PFACT_UINTERVAL64, b, 0u32, 0x0000_0001_0000_0000u64, 0x0000_0002_0000_0000u64);
    let frel = mk_fact(&ft, PFACT_REL_LT, a, b, 0u32, 0u32);
    push_step(&pt, PF_ASSUME_PRE, fa, U32_MAX, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, fb, U32_MAX, U32_MAX);
    push_step(&pt, PF_REL_INTRO, frel, fa, fb);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_TRANS { return 43u32; }
    0u32
}

// 30. Forged 64-bit SHR_U/SHR_S with shift >= 64 or -1, and REM_S with divisor <= 0 -> PCHK_ERR_BAD_ARITH
fn run_i64_30_forged_shr_and_rem_s_64(err: Words) -> U32 {
    let t = InstructionTape::new();
    let u10 = push_row(&t, OP_CONST, 10u32, 0u32, TY_U64);
    let u64c = push_row(&t, OP_CONST, 64u32, 0u32, TY_U64);
    let shru = push_row(&t, OP_I64_SHR_U, u10, u64c, TY_U64);
    let s10 = push_row(&t, OP_CONST, 10u32, 0u32, TY_I64);
    let s64c = push_row(&t, OP_CONST, 64u32, 0u32, TY_I64);
    let sm1 = push_row(&t, OP_CONST, U32_MAX, U32_MAX, TY_I64);
    let s0 = push_row(&t, OP_CONST, 0u32, 0u32, TY_I64);
    let shrs_hi = push_row(&t, OP_I64_SHR_S, s10, s64c, TY_I64);
    let shrs_neg = push_row(&t, OP_I64_SHR_S, s10, sm1, TY_I64);
    let rems_z = push_row(&t, OP_I64_REM_S, s10, s0, TY_I64);
    let rems_neg = push_row(&t, OP_I64_REM_S, s10, sm1, TY_I64);
    // OP_I64_SHR_U shift 64
    let ft1: Array<U32> = [];
    let pt1: Array<U32> = [];
    let fa1 = mk_iv64(&ft1, PFACT_UINTERVAL64, u10, 0u32, 10u64, 10u64);
    let fb1 = mk_iv64(&ft1, PFACT_UINTERVAL64, u64c, 0u32, 64u64, 64u64);
    let fd1 = mk_iv64(&ft1, PFACT_UINTERVAL64, shru, 0u32, 0u64, U64_MAX);
    push_step(&pt1, PF_CONST, fa1, u10, U32_MAX);
    push_step(&pt1, PF_CONST, fb1, u64c, U32_MAX);
    push_step(&pt1, PF_ARITH_TRANSFER, fd1, fa1, fb1);
    if proof_check_tape(&pt1, &ft1, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 44u32; }
    // OP_I64_SHR_S shift 64
    let ft2: Array<U32> = [];
    let pt2: Array<U32> = [];
    let fa2 = mk_iv64(&ft2, PFACT_SINTERVAL64, s10, 0u32, 10u64, 10u64);
    let fb2 = mk_iv64(&ft2, PFACT_SINTERVAL64, s64c, 0u32, 64u64, 64u64);
    let fd2 = mk_iv64(&ft2, PFACT_SINTERVAL64, shrs_hi, 0u32, U64_SIGN_BIT, 0x7FFF_FFFF_FFFF_FFFFu64);
    push_step(&pt2, PF_CONST, fa2, s10, U32_MAX);
    push_step(&pt2, PF_CONST, fb2, s64c, U32_MAX);
    push_step(&pt2, PF_ARITH_TRANSFER, fd2, fa2, fb2);
    if proof_check_tape(&pt2, &ft2, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 45u32; }
    // OP_I64_SHR_S shift -1
    let ft3: Array<U32> = [];
    let pt3: Array<U32> = [];
    let fa3 = mk_iv64(&ft3, PFACT_SINTERVAL64, s10, 0u32, 10u64, 10u64);
    let fb3 = mk_iv64(&ft3, PFACT_SINTERVAL64, sm1, 0u32, U64_MAX, U64_MAX);
    let fd3 = mk_iv64(&ft3, PFACT_SINTERVAL64, shrs_neg, 0u32, U64_SIGN_BIT, 0x7FFF_FFFF_FFFF_FFFFu64);
    push_step(&pt3, PF_CONST, fa3, s10, U32_MAX);
    push_step(&pt3, PF_CONST, fb3, sm1, U32_MAX);
    push_step(&pt3, PF_ARITH_TRANSFER, fd3, fa3, fb3);
    if proof_check_tape(&pt3, &ft3, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 46u32; }
    // OP_I64_REM_S divisor 0
    let ft4: Array<U32> = [];
    let pt4: Array<U32> = [];
    let fa4 = mk_iv64(&ft4, PFACT_SINTERVAL64, s10, 0u32, 10u64, 10u64);
    let fb4 = mk_iv64(&ft4, PFACT_SINTERVAL64, s0, 0u32, 0u64, 0u64);
    let fd4 = mk_iv64(&ft4, PFACT_SINTERVAL64, rems_z, 0u32, U64_SIGN_BIT, 0x7FFF_FFFF_FFFF_FFFFu64);
    push_step(&pt4, PF_CONST, fa4, s10, U32_MAX);
    push_step(&pt4, PF_CONST, fb4, s0, U32_MAX);
    push_step(&pt4, PF_ARITH_TRANSFER, fd4, fa4, fb4);
    if proof_check_tape(&pt4, &ft4, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 47u32; }
    // OP_I64_REM_S divisor -1
    let ft5: Array<U32> = [];
    let pt5: Array<U32> = [];
    let fa5 = mk_iv64(&ft5, PFACT_SINTERVAL64, s10, 0u32, 10u64, 10u64);
    let fb5 = mk_iv64(&ft5, PFACT_SINTERVAL64, sm1, 0u32, U64_MAX, U64_MAX);
    let fd5 = mk_iv64(&ft5, PFACT_SINTERVAL64, rems_neg, 0u32, U64_SIGN_BIT, 0x7FFF_FFFF_FFFF_FFFFu64);
    push_step(&pt5, PF_CONST, fa5, s10, U32_MAX);
    push_step(&pt5, PF_CONST, fb5, sm1, U32_MAX);
    push_step(&pt5, PF_ARITH_TRANSFER, fd5, fa5, fb5);
    if proof_check_tape(&pt5, &ft5, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_ARITH { return 48u32; }
    0u32
}

// 31. Forged 64-bit OP_PHI PF_JOIN tighter bounds -> PCHK_ERR_BAD_JOIN
fn run_i64_31_forged_phi_join_64(err: Words) -> U32 {
    let t = InstructionTape::new();
    let cond = tcb_push_row(&t, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL);        // 2: cond
    let c1 = tcb_push_row(&t, OP_CONST, 0u32, 1u32, 0u32, 0u32, 0u32, TY_U64);           // 3: c1
    let c9 = tcb_push_row(&t, OP_CONST, 0u32, 9u32, 0u32, 0u32, 0u32, TY_U64);           // 4: c9
    let _ = tcb_push_row(&t, OP_BRANCH, cond, 6u32, 0u32, 0u32, 0u32, 9u32);             // 5: br
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32);              // 6: b_yes
    let mv0 = tcb_push_row(&t, OP_EDGE_MOVE, c1, 0u32, 0u32, 8u32, 10u32, 13u32);        // 7: mv0
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 12u32, mv0, 0u32, mv0, 0u32);                // 8: e0
    let _ = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 1u32, 0u32, 0u32, 0u32);              // 9: b_no
    let mv1 = tcb_push_row(&t, OP_EDGE_MOVE, c9, 0u32, 0u32, 11u32, 0u32, 13u32);        // 10: mv1
    let _ = tcb_push_row(&t, OP_EDGE, 0u32, 12u32, mv1, 0u32, mv1, 0u32);                // 11: e1
    let bjoin = tcb_push_row(&t, OP_BLOCK, 0u32, 0u32, 2u32, 0u32, 0u32, 0u32);          // 12: b_join
    let phi = tcb_push_row(&t, OP_PHI, mv0, bjoin, 0u32, 0u32, 0u32, TY_U64);            // 13: phi
    let _ = tcb_push_row(&t, OP_RETURN, phi, 0u32, 0u32, 0u32, 0u32, TY_U64);            // 14: ret
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f1 = mk_iv64(&ft, PFACT_UINTERVAL64, c1, 0u32, 0x0000_0001_0000_0000u64, 0x0000_0001_0000_0000u64);
    let f9 = mk_iv64(&ft, PFACT_UINTERVAL64, c9, 0u32, 0x0000_0009_0000_0000u64, 0x0000_0009_0000_0000u64);
    let fbad = mk_iv64(&ft, PFACT_UINTERVAL64, phi, 0u32, 0x0000_0001_0000_0000u64, 0x0000_0008_FFFF_FFFFu64);
    push_step(&pt, PF_CONST, f1, c1, U32_MAX);
    push_step(&pt, PF_CONST, f9, c9, U32_MAX);
    push_step(&pt, PF_JOIN, fbad, f1, f9);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_JOIN { return 49u32; }
    0u32
}

// 32. Forged non-conjunctive OP_SELECT (no_val != 0) & non-monotonic OP_SELECT operands -> rejected / K_EXT
fn run_i64_32_forged_nonconj_select() -> U32 {
    let t = InstructionTape::new();
    let x = push_row(&t, OP_PARAM, 0u32, 0u32, TY_U64); // 7
    let _ = push_row(&t, OP_RETURN, x, 0u32, TY_U64);   // 14
    // Subcase A: POB_REQUIRES with OP_SELECT(yes=x<=10, no=const_1, cond=x>=5) — NOT a conjunction!
    let pside_a: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        x, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 35u32, x, 42u32, 0u32,
        OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U64,                           // 0: 5
        OP_I64_GE_U, x, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL,               // 7: x >= 5
        OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U64,                          // 14: 10
        OP_I64_LE_U, x, PSIDE_LOCAL_TAG | 14u32, 0u32, 0u32, 0u32, TY_BOOL,       // 21: x <= 10
        OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL,                          // 28: const true (forged no_val!)
        OP_SELECT, PSIDE_LOCAL_TAG | 21u32, PSIDE_LOCAL_TAG | 28u32, PSIDE_LOCAL_TAG | 7u32, 0u32, 0u32, TY_BOOL // 35
    ];
    let ft_a: Array<U32> = [];
    let pt_a: Array<U32> = [];
    let req0 = mk_fact(&ft_a, PFACT_REL_EQ, 2u32, 0u32, 0u32, 0u32);
    ft_a[req0 * PFACT_REC_STRIDE + 5u32] = PFACT_SCOPE_PARAM;
    let fbad = mk_iv64(&ft_a, PFACT_UINTERVAL64, x, 0u32, 5u64, 10u64);
    push_step(&pt_a, PF_ASSUME_PRE, req0, U32_MAX, U32_MAX);
    push_step(&pt_a, PF_DISCHARGE, 0u32, req0, U32_MAX);
    push_step(&pt_a, PF_ASSUME_PRE, fbad, U32_MAX, U32_MAX);
    let cert_a: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_certify(&pt_a, &ft_a, 1u32, &t, &pside_a, &cert_a) { return 50u32; }
    if cert_a[2] != 0u32 || cert_a.length != 6u32 { return 51u32; }
    // Subcase B: POB_PROVE discharge with OP_SELECT(no_val = const_1) MUST fail PCHK_ERR_BAD_OB!
    let t_b = InstructionTape::new();
    let c7 = push_row(&t_b, OP_CONST, 7u32, 0u32, TY_U64);
    let pside_b: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        c7, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 35u32, c7, 42u32, 0u32,
        OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U64,
        OP_I64_GE_U, c7, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL,
        OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U64,
        OP_I64_LE_U, c7, PSIDE_LOCAL_TAG | 14u32, 0u32, 0u32, 0u32, TY_BOOL,
        OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL,
        OP_SELECT, PSIDE_LOCAL_TAG | 21u32, PSIDE_LOCAL_TAG | 28u32, PSIDE_LOCAL_TAG | 7u32, 0u32, 0u32, TY_BOOL
    ];
    let ft_b: Array<U32> = [];
    let pt_b: Array<U32> = [];
    let fc7 = mk_iv64(&ft_b, PFACT_UINTERVAL64, c7, 0u32, 7u64, 7u64);
    push_step(&pt_b, PF_CONST, fc7, c7, U32_MAX);
    push_step(&pt_b, PF_DISCHARGE, 0u32, fc7, U32_MAX);
    let err_b: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt_b, &ft_b, 1u32, &t_b, &pside_b, &err_b) || err_b[0] != PCHK_ERR_BAD_OB { return 52u32; }
    // Subcase C (P2-2): OP_SELECT referencing a local operand at offset > cval MUST fail!
    let pside_c: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        c7, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 14u32, c7, 42u32, 0u32,
        OP_CONST, 5u32, 0u32, 0u32, 0u32, 0u32, TY_U64,                            // 0
        OP_I64_GE_U, c7, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL,               // 7
        OP_SELECT, PSIDE_LOCAL_TAG | 35u32, PSIDE_LOCAL_TAG | 21u32, PSIDE_LOCAL_TAG | 7u32, 0u32, 0u32, TY_BOOL, // 14 (uses 21 & 35 > 14!)
        OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL,                           // 21
        OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U64,                           // 28
        OP_I64_LE_U, c7, PSIDE_LOCAL_TAG | 28u32, 0u32, 0u32, 0u32, TY_BOOL        // 35
    ];
    let err_c: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt_b, &ft_b, 1u32, &t_b, &pside_c, &err_c) || (err_c[0] != PCHK_ERR_BAD_SHAPE && err_c[0] != PCHK_ERR_BAD_OB) { return 53u32; }
    0u32
}

// 33. Forged signed 64-bit PF_WEAKEN tightening -> PCHK_ERR_BAD_WEAKEN
fn run_i64_33_forged_s64_weaken(err: Words) -> U32 {
    let t = InstructionTape::new();
    let c = push_row(&t, OP_CONST, 0xFFFF_FFFBu32, U32_MAX, TY_I64); // -5i64
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_iv64(&ft, PFACT_SINTERVAL64, c, 0u32, 0xFFFF_FFFF_FFFF_FFFBu64, 0xFFFF_FFFF_FFFF_FFFBu64);
    let f1 = mk_iv64(&ft, PFACT_SINTERVAL64, c, 0u32, 0xFFFF_FFFF_FFFF_FFFCu64, 0u64); // [-4, 0] excludes -5!
    push_step(&pt, PF_CONST, f0, c, U32_MAX);
    push_step(&pt, PF_WEAKEN, f1, f0, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_WEAKEN { return 54u32; }
    0u32
}

// 34. Forged signed 64-bit PF_BRANCH_REFINE tighter than branch cond -> PCHK_ERR_BAD_BRANCH
fn run_i64_34_forged_s64_branch_refine(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x = push_row(&t, OP_PARAM, 0u32, 0u32, TY_I64);              // 7
    let cm10 = push_row(&t, OP_CONST, 0xFFFF_FFF6u32, U32_MAX, TY_I64); // 14: -10i64
    let cmp = push_row(&t, OP_I64_LT_S, x, cm10, TY_BOOL);           // 21
    let br = push_row_br(&t, cmp, 6u32, 8u32);                       // 5
    let byes = push_row_blk(&t, 1u32);                               // 35
    let _ = push_row(&t, OP_RETURN, x, 0u32, TY_I64);                // 42
    let _ = push_row_blk(&t, 1u32);                                  // 49
    let _ = push_row(&t, OP_RETURN, cm10, 0u32, TY_I64);             // 56
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    // x < -10 proves [I64_MIN, -11], forging [I64_MIN, -12] MUST fail!
    let f0 = mk_iv64(&ft, PFACT_SINTERVAL64 | (PFACT_SCOPE_ROW << 16u32), x, byes, U64_SIGN_BIT, 0xFFFF_FFFF_FFFF_FFF4u64);
    push_step(&pt, PF_BRANCH_REFINE, f0, U32_MAX, br | U32_SIGN_BIT);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_BRANCH { return 55u32; }
    0u32
}

// 35. Forged signed 64-bit PF_CASE_SPLIT tighter than hull -> PCHK_ERR_BAD_JOIN
fn run_i64_35_forged_s64_case_split(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x = push_row(&t, OP_PARAM, 0u32, 0u32, TY_I64);              // 7
    let c0 = push_row(&t, OP_CONST, 0u32, 0u32, TY_I64);             // 14
    let cmp = push_row(&t, OP_I64_LT_S, x, c0, TY_BOOL);             // 21
    let br = push_row_br(&t, cmp, 6u32, 8u32);                       // 5
    let byes = push_row_blk(&t, 1u32);                               // 35
    let _ = push_row(&t, OP_RETURN, x, 0u32, TY_I64);                // 42
    let bno = push_row_blk(&t, 1u32);                                // 49
    let _ = push_row(&t, OP_RETURN, c0, 0u32, TY_I64);               // 56
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let fy = mk_iv64(&ft, PFACT_SINTERVAL64 | (PFACT_SCOPE_ROW << 16u32), x, byes, U64_SIGN_BIT, U64_MAX);
    let fn_ = mk_iv64(&ft, PFACT_SINTERVAL64 | (PFACT_SCOPE_ROW << 16u32), x, bno, 0u64, 0x7FFF_FFFF_FFFF_FFFFu64);
    let fbad = mk_iv64(&ft, PFACT_SINTERVAL64, x, 0u32, 0xFFFF_FFFF_FFFF_FF9Cu64, 0x7FFF_FFFF_FFFF_FFFFu64); // [-100, I64_MAX]
    push_step(&pt, PF_BRANCH_REFINE, fy, U32_MAX, br | U32_SIGN_BIT);
    push_step(&pt, PF_BRANCH_REFINE, fn_, U32_MAX, br);
    push_step(&pt, PF_CASE_SPLIT, fbad, fy, fn_);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_JOIN { return 56u32; }
    0u32
}

// 36. Forged signed 64-bit PF_POST_JOIN tighter hull & forged wrong target_row (P2-3) -> PCHK_ERR_BAD_JOIN
fn run_i64_36_forged_s64_post_join(err: Words) -> U32 {
    let t = InstructionTape::new();
    let c = push_row(&t, OP_PARAM, 0u32, 0u32, TY_BOOL);               // 7
    let cm5 = push_row(&t, OP_CONST, 0xFFFF_FFFBu32, U32_MAX, TY_I64); // 14: -5i64
    let c10 = push_row(&t, OP_CONST, 10u32, 0u32, TY_I64);             // 21: 10i64
    let _ = push_row_br(&t, c, 6u32, 8u32);                            // 5
    let _ = push_row_blk(&t, 1u32);                                    // 35
    let _ = push_row(&t, OP_RETURN, cm5, 0u32, TY_I64);                // 42
    let _ = push_row_blk(&t, 1u32);                                    // 49
    let _ = push_row(&t, OP_RETURN, c10, 0u32, TY_I64);                // 56
    // Subcase A: tighter hull [-4, 10]
    let ft1: Array<U32> = [];
    let pt1: Array<U32> = [];
    let f1 = mk_iv64(&ft1, PFACT_SINTERVAL64, cm5, 0u32, 0xFFFF_FFFF_FFFF_FFFBu64, 0xFFFF_FFFF_FFFF_FFFBu64);
    let f2 = mk_iv64(&ft1, PFACT_SINTERVAL64, c10, 0u32, 10u64, 10u64);
    let fbad = mk_iv64(&ft1, PFACT_SINTERVAL64 | (PFACT_SCOPE_RETURN << 16u32), cm5, 0u32, 0xFFFF_FFFF_FFFF_FFFCu64, 10u64);
    push_step(&pt1, PF_CONST, f1, cm5, U32_MAX);
    push_step(&pt1, PF_CONST, f2, c10, U32_MAX);
    push_step(&pt1, PF_POST_JOIN, fbad, f1, f2);
    if proof_check_tape(&pt1, &ft1, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_JOIN { return 57u32; }
    // Subcase B (P2-3): valid hull [-5, 10] but wrong target_row `c` (not ret_a or ret_b) -> PCHK_ERR_BAD_JOIN
    let ft2: Array<U32> = [];
    let pt2: Array<U32> = [];
    let g1 = mk_iv64(&ft2, PFACT_SINTERVAL64, cm5, 0u32, 0xFFFF_FFFF_FFFF_FFFBu64, 0xFFFF_FFFF_FFFF_FFFBu64);
    let g2 = mk_iv64(&ft2, PFACT_SINTERVAL64, c10, 0u32, 10u64, 10u64);
    let gbad = mk_iv64(&ft2, PFACT_SINTERVAL64 | (PFACT_SCOPE_RETURN << 16u32), c, 0u32, 0xFFFF_FFFF_FFFF_FFFBu64, 10u64);
    push_step(&pt2, PF_CONST, g1, cm5, U32_MAX);
    push_step(&pt2, PF_CONST, g2, c10, U32_MAX);
    push_step(&pt2, PF_POST_JOIN, gbad, g1, g2);
    if proof_check_tape(&pt2, &ft2, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_JOIN { return 58u32; }
    0u32
}

// 37. Forged signed 64-bit PF_IMPORT_CALL_FACT tighter than contract -> PCHK_ERR_BAD_CALL
fn run_i64_37_forged_s64_import_call() -> U32 {
    let t = InstructionTape::new();
    let call_r = push_row(&t, OP_CALL, 77u32, 0u32, TY_I64);
    let _ = push_row(&t, OP_RETURN, call_r, 0u32, TY_I64);
    // Contract: [-100i64, 100i64]
    let pside: Array<U32> = [
        2u32, 0u32, 0u32, 4u32,
        77u32, 0u32, PFACT_SINTERVAL64, 0xFFFF_FF9Cu32, U32_MAX, 100u32, 0u32, PFACT_SCOPE_RETURN
    ];
    let ft_ok: Array<U32> = [];
    let pt_ok: Array<U32> = [];
    let fok = mk_iv64(&ft_ok, PFACT_SINTERVAL64, call_r, 0u32, 0xFFFF_FFFF_FFFF_FF9Cu64, 100u64);
    push_step(&pt_ok, PF_IMPORT_CALL_FACT, fok, call_r, 0u32);
    let e_ok: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_bound(&pt_ok, &ft_ok, 0u32, &t, &pside, &e_ok) { return 59u32; }
    // Forged tighter [-99i64, 100i64]
    let ft_bad: Array<U32> = [];
    let pt_bad: Array<U32> = [];
    let fbad = mk_iv64(&ft_bad, PFACT_SINTERVAL64, call_r, 0u32, 0xFFFF_FFFF_FFFF_FF9Du64, 100u64);
    push_step(&pt_bad, PF_IMPORT_CALL_FACT, fbad, call_r, 0u32);
    let e_bad: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt_bad, &ft_bad, 0u32, &t, &pside, &e_bad) || e_bad[0] != PCHK_ERR_BAD_CALL { return 60u32; }
    0u32
}

// 38. Forged signed 64-bit PF_DISCHARGE non-entailing interval -> PCHK_ERR_BAD_OB
fn run_i64_38_forged_s64_discharge() -> U32 {
    let t = InstructionTape::new();
    let cm1 = push_row(&t, OP_CONST, U32_MAX, U32_MAX, TY_I64); // -1i64
    let _ = push_row(&t, OP_RETURN, cm1, 0u32, TY_I64);
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        cm1, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, cm1, 14u32, 0u32,
        OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_I64,
        OP_I64_GE_S, cm1, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_iv64(&ft, PFACT_SINTERVAL64, cm1, 0u32, U64_MAX, U64_MAX);
    push_step(&pt, PF_CONST, f0, cm1, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f0, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft, 1u32, &t, &pside, &err) || err[0] != PCHK_ERR_BAD_OB { return 61u32; }
    0u32
}

export fn main() -> U32 {
    let err: Array<U32> = [0u32, 0u32];
    var r = run_i64_01_valid_e2e_certify(); if r != 0u32 { return r; }
    r = run_i64_02_forged_const_bad_hi(&err); if r != 0u32 { return r; }
    r = run_i64_03_forged_orphan_hi_dst(&err); if r != 0u32 { return r; }
    r = run_i64_04_forged_companion_ref_premise(&err); if r != 0u32 { return r; }
    r = run_i64_05_forged_companion_overwrite(&err); if r != 0u32 { return r; }
    r = run_i64_06_forged_companion_mismatch(&err); if r != 0u32 { return r; }
    r = run_i64_07_forged_lo_gt_hi_unsigned(&err); if r != 0u32 { return r; }
    r = run_i64_08_forged_lo_gt_hi_signed(&err); if r != 0u32 { return r; }
    r = run_i64_09_forged_u64_add_ovf(&err); if r != 0u32 { return r; }
    r = run_i64_10_forged_u64_sub_underflow(&err); if r != 0u32 { return r; }
    r = run_i64_11_forged_u64_mul_ovf(&err); if r != 0u32 { return r; }
    r = run_i64_12_forged_u64_shl_ovf(&err); if r != 0u32 { return r; }
    r = run_i64_13_forged_u64_div_zero(&err); if r != 0u32 { return r; }
    r = run_i64_14_forged_s64_add_sub_ovf(&err); if r != 0u32 { return r; }
    r = run_i64_15_forged_s64_div_neg(&err); if r != 0u32 { return r; }
    r = run_i64_16_forged_weaken_64(&err); if r != 0u32 { return r; }
    r = run_i64_17_forged_join_64(&err); if r != 0u32 { return r; }
    r = run_i64_18_forged_branch_refine_64(&err); if r != 0u32 { return r; }
    r = run_i64_19_forged_assume_pre_64(); if r != 0u32 { return r; }
    r = run_i64_20_forged_case_split_64(&err); if r != 0u32 { return r; }
    r = run_i64_21_forged_post_join_64(&err); if r != 0u32 { return r; }
    r = run_i64_22_forged_import_call_64(&err); if r != 0u32 { return r; }
    r = run_i64_23_forged_discharge_64(); if r != 0u32 { return r; }
    r = run_i64_24_forged_type_mismatch_64(&err); if r != 0u32 { return r; }
    r = run_i64_25_forged_final_slot_dst(&err); if r != 0u32 { return r; }
    r = run_i64_26_forged_overlap_slot1(&err); if r != 0u32 { return r; }
    r = run_i64_27_forged_companion_aux_flags(&err); if r != 0u32 { return r; }
    r = run_i64_28_forged_unary_64(&err); if r != 0u32 { return r; }
    r = run_i64_29_forged_rel_intro_64(&err); if r != 0u32 { return r; }
    r = run_i64_30_forged_shr_and_rem_s_64(&err); if r != 0u32 { return r; }
    r = run_i64_31_forged_phi_join_64(&err); if r != 0u32 { return r; }
    r = run_i64_32_forged_nonconj_select(); if r != 0u32 { return r; }
    r = run_i64_33_forged_s64_weaken(&err); if r != 0u32 { return r; }
    r = run_i64_34_forged_s64_branch_refine(&err); if r != 0u32 { return r; }
    r = run_i64_35_forged_s64_case_split(&err); if r != 0u32 { return r; }
    r = run_i64_36_forged_s64_post_join(&err); if r != 0u32 { return r; }
    r = run_i64_37_forged_s64_import_call(); if r != 0u32 { return r; }
    r = run_i64_38_forged_s64_discharge(); if r != 0u32 { return r; }
    0u32
}
"""
    )
    out_i64 = tmp / "tcb_forged_interval64"
    sources_i64 = _TCB_PROOF_CHECK_SOURCES + [str(harness_i64)]
    res_i64 = run([str(dew_cli), "build", "-o", str(out_i64)] + sources_i64, check=False)
    if res_i64.returncode != 0:
        raise RuntimeError(f"64-bit K_CORE interval TCB harness build failed:\n{res_i64.stderr}")
    ex_i64 = run([str(out_i64)], check=False)
    if ex_i64.returncode != 0:
        raise RuntimeError(f"Adversarial 64-bit K_CORE interval TCB test failed with exit {ex_i64.returncode}:\n{ex_i64.stderr}")
    print("  [ok] adversarial TCB forged-proof-tape tests passed (246/246 valid & forged tapes including 38 64-bit K_CORE cases verified)")


def check_adversarial_lean_kcore_tcb(compiler: Path, dew_cli: Path, tmp: Path) -> None:
    _ = compiler
    harness_w4 = tmp / "tcb_forged_wave4_kcore.dew"
    harness_w4.write_text(
        _TCB_HARNESS_PREAMBLE
        + """
fn push_row(t: &InstructionTape, op: U32, a: U32, b: U32, ty: U32) -> U32 {
    tcb_push_row(t, op, a, b, 0u32, 0u32, 0u32, ty)
}

fn push_row4(t: &InstructionTape, op: U32, a: U32, b: U32, c: U32, ty: U32) -> U32 {
    tcb_push_row(t, op, a, b, c, 0u32, 0u32, ty)
}

fn push_b(buf: &Array<U32>, val: U64) -> Unit {
    buf.push(u32_low(val));
    buf.push(u32_high(val));
}

fn b_pos(v: U64) -> U64 { U64_SIGN_BIT + v }
fn b_neg(v: U64) -> U64 { U64_SIGN_BIT - v }

// ============================================================================
// Category 1: Direct `pchk_verify_farkas_cert` tests (17 cases)
// ============================================================================

// F1: valid 2-var Farkas refutation (x+y<=5, x-y<=3, -2x<=-9; mults=[1,1,1] => 0<=-1)
fn run_f01_valid_2var() -> U32 {
    let ineqs: Array<U32> = [];
    push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_pos(5u64));
    push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_neg(1u64)); push_b(&ineqs, b_pos(3u64));
    push_b(&ineqs, b_neg(2u64)); push_b(&ineqs, U64_SIGN_BIT); push_b(&ineqs, b_neg(9u64));
    let mults: Array<U32> = [1u32, 1u32, 1u32];
    if !pchk_verify_farkas_cert(&ineqs, 3u32, 2u32, 6u32, &mults) { return 1u32; }
    0u32
}

// F2: valid 4-var Farkas chain (a-b<=0, b-c<=0, c-d<=0, d-a<=-1; mults=[1,1,1,1])
fn run_f02_valid_4var() -> U32 {
    let ineqs: Array<U32> = [];
    let z = U64_SIGN_BIT;
    push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_neg(1u64)); push_b(&ineqs, z); push_b(&ineqs, z); push_b(&ineqs, z);
    push_b(&ineqs, z); push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_neg(1u64)); push_b(&ineqs, z); push_b(&ineqs, z);
    push_b(&ineqs, z); push_b(&ineqs, z); push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_neg(1u64)); push_b(&ineqs, z);
    push_b(&ineqs, b_neg(1u64)); push_b(&ineqs, z); push_b(&ineqs, z); push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_neg(1u64));
    let mults: Array<U32> = [1u32, 1u32, 1u32, 1u32];
    if !pchk_verify_farkas_cert(&ineqs, 4u32, 4u32, 10u32, &mults) { return 2u32; }
    0u32
}

// F3: valid 6-var weighted cycle (x_i+x_{i+1}<=10, -(sum x_i)<=-31; mults=[1,1,1,1,1,1,2] => 0<=-2)
fn run_f03_valid_6var() -> U32 {
    let ineqs: Array<U32> = [];
    let z = U64_SIGN_BIT;
    let p1 = b_pos(1u64);
    let m1 = b_neg(1u64);
    push_b(&ineqs, p1); push_b(&ineqs, p1); push_b(&ineqs, z); push_b(&ineqs, z); push_b(&ineqs, z); push_b(&ineqs, z); push_b(&ineqs, b_pos(10u64));
    push_b(&ineqs, z); push_b(&ineqs, p1); push_b(&ineqs, p1); push_b(&ineqs, z); push_b(&ineqs, z); push_b(&ineqs, z); push_b(&ineqs, b_pos(10u64));
    push_b(&ineqs, z); push_b(&ineqs, z); push_b(&ineqs, p1); push_b(&ineqs, p1); push_b(&ineqs, z); push_b(&ineqs, z); push_b(&ineqs, b_pos(10u64));
    push_b(&ineqs, z); push_b(&ineqs, z); push_b(&ineqs, z); push_b(&ineqs, p1); push_b(&ineqs, p1); push_b(&ineqs, z); push_b(&ineqs, b_pos(10u64));
    push_b(&ineqs, z); push_b(&ineqs, z); push_b(&ineqs, z); push_b(&ineqs, z); push_b(&ineqs, p1); push_b(&ineqs, p1); push_b(&ineqs, b_pos(10u64));
    push_b(&ineqs, p1); push_b(&ineqs, z); push_b(&ineqs, z); push_b(&ineqs, z); push_b(&ineqs, z); push_b(&ineqs, p1); push_b(&ineqs, b_pos(10u64));
    push_b(&ineqs, m1); push_b(&ineqs, m1); push_b(&ineqs, m1); push_b(&ineqs, m1); push_b(&ineqs, m1); push_b(&ineqs, m1); push_b(&ineqs, b_neg(31u64));
    let mults: Array<U32> = [1u32, 1u32, 1u32, 1u32, 1u32, 1u32, 2u32];
    if !pchk_verify_farkas_cert(&ineqs, 7u32, 6u32, 14u32, &mults) { return 3u32; }
    0u32
}

// F4: valid Farkas with zero-weighted unused row
fn run_f04_valid_unused_row() -> U32 {
    let ineqs: Array<U32> = [];
    push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_pos(4u64));
    push_b(&ineqs, b_pos(99u64)); push_b(&ineqs, b_pos(999u64));
    push_b(&ineqs, b_neg(1u64)); push_b(&ineqs, b_neg(5u64));
    let mults: Array<U32> = [1u32, 0u32, 1u32];
    if !pchk_verify_farkas_cert(&ineqs, 3u32, 1u32, 4u32, &mults) { return 4u32; }
    0u32
}

// F5: valid Farkas in padded PTAC_LIN_ROW_STRIDE=66 layout
fn run_f05_valid_stride66() -> U32 {
    let ineqs: Array<U32> = [];
    var r = 0u32;
    while r < 2u32 {
        var c = 0u32;
        while c < 33u32 {
            push_b(&ineqs, U64_SIGN_BIT);
            c = c + 1u32;
        }
        r = r + 1u32;
    }
    // row 0: 2*x <= 4 ; row 1: -x <= -3 ; mults = [1, 2] => 0 <= -2
    let p2 = b_pos(2u64); ineqs[0] = u32_low(p2); ineqs[1] = u32_high(p2);
    let r0 = b_pos(4u64); ineqs[64] = u32_low(r0); ineqs[65] = u32_high(r0);
    let m1 = b_neg(1u64); ineqs[66] = u32_low(m1); ineqs[67] = u32_high(m1);
    let r1 = b_neg(3u64); ineqs[130] = u32_low(r1); ineqs[131] = u32_high(r1);
    let mults: Array<U32> = [1u32, 2u32];
    if !pchk_verify_farkas_cert(&ineqs, 2u32, 2u32, 66u32, &mults) { return 5u32; }
    0u32
}

// F6: forged negative (0xFFFFFFFF) multiplier -> REJECT
fn run_f06_forged_neg_mult() -> U32 {
    let ineqs: Array<U32> = [];
    push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_pos(2u64));
    push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_pos(5u64));
    let mults: Array<U32> = [1u32, U32_MAX];
    if pchk_verify_farkas_cert(&ineqs, 2u32, 1u32, 4u32, &mults) { return 6u32; }
    0u32
}

// F7: forged overflow (> 1_000_000) multiplier -> REJECT
fn run_f07_forged_overflow_mult() -> U32 {
    let ineqs: Array<U32> = [];
    push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_pos(1u64));
    push_b(&ineqs, b_neg(1u64)); push_b(&ineqs, b_neg(2u64));
    let mults: Array<U32> = [1000001u32, 1000001u32];
    if pchk_verify_farkas_cert(&ineqs, 2u32, 1u32, 4u32, &mults) { return 7u32; }
    0u32
}

// F8: forged all-zero multipliers -> REJECT
fn run_f08_forged_all_zero() -> U32 {
    let ineqs: Array<U32> = [];
    push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_neg(1u64));
    push_b(&ineqs, b_neg(1u64)); push_b(&ineqs, b_neg(1u64));
    let mults: Array<U32> = [0u32, 0u32];
    if pchk_verify_farkas_cert(&ineqs, 2u32, 1u32, 4u32, &mults) { return 8u32; }
    0u32
}

// F9: forged non-cancelling variable column -> REJECT
fn run_f09_forged_non_cancel_col() -> U32 {
    let ineqs: Array<U32> = [];
    push_b(&ineqs, b_pos(2u64)); push_b(&ineqs, b_pos(1u64));
    push_b(&ineqs, b_neg(1u64)); push_b(&ineqs, b_neg(5u64));
    let mults: Array<U32> = [1u32, 1u32];
    if pchk_verify_farkas_cert(&ineqs, 2u32, 1u32, 4u32, &mults) { return 9u32; }
    0u32
}

// F10: forged RHS == 0 (0 <= 0 is NOT a contradiction) -> REJECT
fn run_f10_forged_rhs_zero() -> U32 {
    let ineqs: Array<U32> = [];
    push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_pos(5u64));
    push_b(&ineqs, b_neg(1u64)); push_b(&ineqs, b_neg(5u64));
    let mults: Array<U32> = [1u32, 1u32];
    if pchk_verify_farkas_cert(&ineqs, 2u32, 1u32, 4u32, &mults) { return 10u32; }
    0u32
}

// F11: forged RHS > 0 (0 <= 1 is NOT a contradiction) -> REJECT
fn run_f11_forged_rhs_pos() -> U32 {
    let ineqs: Array<U32> = [];
    push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_pos(6u64));
    push_b(&ineqs, b_neg(1u64)); push_b(&ineqs, b_neg(5u64));
    let mults: Array<U32> = [1u32, 1u32];
    if pchk_verify_farkas_cert(&ineqs, 2u32, 1u32, 4u32, &mults) { return 11u32; }
    0u32
}

// F12: forged truncated mults -> REJECT
fn run_f12_forged_trunc_mults() -> U32 {
    let ineqs: Array<U32> = [];
    push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_pos(1u64));
    push_b(&ineqs, b_neg(1u64)); push_b(&ineqs, b_neg(2u64));
    let mults: Array<U32> = [1u32];
    if pchk_verify_farkas_cert(&ineqs, 2u32, 1u32, 4u32, &mults) { return 12u32; }
    0u32
}

// F13: forged truncated ineqs -> REJECT
fn run_f13_forged_trunc_ineqs() -> U32 {
    let ineqs: Array<U32> = [];
    push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_pos(1u64));
    push_b(&ineqs, b_neg(1u64));
    let mults: Array<U32> = [1u32, 1u32];
    if pchk_verify_farkas_cert(&ineqs, 2u32, 1u32, 4u32, &mults) { return 13u32; }
    0u32
}

// F14: forged n_ineqs == 0 -> REJECT
fn run_f14_forged_zero_ineqs() -> U32 {
    let ineqs: Array<U32> = [];
    let mults: Array<U32> = [1u32];
    if pchk_verify_farkas_cert(&ineqs, 0u32, 1u32, 4u32, &mults) { return 14u32; }
    0u32
}

// F15: forged n_vars > 32 -> REJECT
fn run_f15_forged_nvars_gt32() -> U32 {
    let ineqs: Array<U32> = [];
    var k = 0u32;
    while k < 140u32 { ineqs.push(0u32); k = k + 1u32; }
    let mults: Array<U32> = [1u32];
    if pchk_verify_farkas_cert(&ineqs, 1u32, 33u32, 68u32, &mults) { return 15u32; }
    0u32
}

// F16: forged single-bit corruption in coeff -> REJECT
fn run_f16_forged_single_bit_corrupt() -> U32 {
    let ineqs: Array<U32> = [];
    push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_pos(5u64));
    push_b(&ineqs, b_pos(1u64)); push_b(&ineqs, b_neg(1u64)); push_b(&ineqs, b_pos(3u64));
    push_b(&ineqs, b_neg(2u64)); push_b(&ineqs, U64_SIGN_BIT); push_b(&ineqs, b_neg(9u64));
    ineqs[2] = ineqs[2] ^ 1u32;
    let mults: Array<U32> = [1u32, 1u32, 1u32];
    if pchk_verify_farkas_cert(&ineqs, 3u32, 2u32, 6u32, &mults) { return 16u32; }
    0u32
}

// F17: forged biased-I64 arithmetic overflow (2^62 * 3) -> REJECT
fn run_f17_forged_i64_overflow() -> U32 {
    let big = 0x4000_0000_0000_0000u64;
    let ineqs: Array<U32> = [];
    push_b(&ineqs, b_pos(big)); push_b(&ineqs, b_neg(1u64));
    push_b(&ineqs, b_neg(big)); push_b(&ineqs, b_neg(1u64));
    let mults: Array<U32> = [3u32, 3u32];
    if pchk_verify_farkas_cert(&ineqs, 2u32, 1u32, 4u32, &mults) { return 17u32; }
    0u32
}

// ============================================================================
// Category 2: Direct `pchk_verify_ring_poly_eq` tests (12 cases)
// ============================================================================

fn push_term2(buf: &Array<U32>, c: U64, e0: U32, e1: U32) -> Unit {
    push_b(buf, c);
    buf.push(e0);
    buf.push(e1);
}

// R1: valid empty zero polynomial (0 == 0)
fn run_r01_valid_empty() -> U32 {
    let a: Array<U32> = [];
    let b: Array<U32> = [];
    if !pchk_verify_ring_poly_eq(&a, 0u32, &b, 0u32, 4u32) { return 21u32; }
    0u32
}

// R2: valid canonical 2-var sparse poly with biased-I64 coeffs
fn run_r02_valid_canonical_2var() -> U32 {
    let a: Array<U32> = [];
    let b: Array<U32> = [];
    push_term2(&a, b_pos(3u64), 2u32, 0u32);
    push_term2(&a, b_pos(2u64), 1u32, 1u32);
    push_term2(&a, b_neg(5u64), 0u32, 2u32);
    push_term2(&b, b_pos(3u64), 2u32, 0u32);
    push_term2(&b, b_pos(2u64), 1u32, 1u32);
    push_term2(&b, b_neg(5u64), 0u32, 2u32);
    if !pchk_verify_ring_poly_eq(&a, 3u32, &b, 3u32, 4u32) { return 22u32; }
    0u32
}

// R3: valid canonical 4-var sparse poly with raw nonzero coeffs
fn run_r03_valid_canonical_4var() -> U32 {
    let a: Array<U32> = [];
    let b: Array<U32> = [];
    push_b(&a, 7u64); a.push(2u32); a.push(0u32); a.push(1u32); a.push(0u32);
    push_b(&a, 4u64); a.push(1u32); a.push(3u32); a.push(0u32); a.push(0u32);
    push_b(&a, 9u64); a.push(0u32); a.push(0u32); a.push(0u32); a.push(1u32);
    push_b(&b, 7u64); b.push(2u32); b.push(0u32); b.push(1u32); b.push(0u32);
    push_b(&b, 4u64); b.push(1u32); b.push(3u32); b.push(0u32); b.push(0u32);
    push_b(&b, 9u64); b.push(0u32); b.push(0u32); b.push(0u32); b.push(1u32);
    if !pchk_verify_ring_poly_eq(&a, 3u32, &b, 3u32, 6u32) { return 23u32; }
    0u32
}

// R4: forged mismatched coeff -> REJECT
fn run_r04_forged_coeff_mismatch() -> U32 {
    let a: Array<U32> = [];
    let b: Array<U32> = [];
    push_term2(&a, b_pos(3u64), 2u32, 0u32);
    push_term2(&b, b_pos(4u64), 2u32, 0u32);
    if pchk_verify_ring_poly_eq(&a, 1u32, &b, 1u32, 4u32) { return 24u32; }
    0u32
}

// R5: forged swapped exponents -> REJECT
fn run_r05_forged_swapped_exps() -> U32 {
    let a: Array<U32> = [];
    let b: Array<U32> = [];
    push_term2(&a, b_pos(5u64), 2u32, 1u32);
    push_term2(&b, b_pos(5u64), 1u32, 2u32);
    if pchk_verify_ring_poly_eq(&a, 1u32, &b, 1u32, 4u32) { return 25u32; }
    0u32
}

// R6: forged unsorted terms (ascending instead of descending lex) -> REJECT
fn run_r06_forged_unsorted() -> U32 {
    let a: Array<U32> = [];
    let b: Array<U32> = [];
    push_term2(&a, b_pos(1u64), 0u32, 2u32);
    push_term2(&a, b_pos(1u64), 2u32, 0u32);
    push_term2(&b, b_pos(1u64), 0u32, 2u32);
    push_term2(&b, b_pos(1u64), 2u32, 0u32);
    if pchk_verify_ring_poly_eq(&a, 2u32, &b, 2u32, 4u32) { return 26u32; }
    0u32
}

// R7: forged duplicate monomial -> REJECT
fn run_r07_forged_dup_monomial() -> U32 {
    let a: Array<U32> = [];
    let b: Array<U32> = [];
    push_term2(&a, b_pos(2u64), 1u32, 1u32);
    push_term2(&a, b_pos(2u64), 1u32, 1u32);
    push_term2(&b, b_pos(2u64), 1u32, 1u32);
    push_term2(&b, b_pos(2u64), 1u32, 1u32);
    if pchk_verify_ring_poly_eq(&a, 2u32, &b, 2u32, 4u32) { return 27u32; }
    0u32
}

// R8: forged zero-coeff term (raw 0u64) -> REJECT
fn run_r08_forged_zero_raw() -> U32 {
    let a: Array<U32> = [];
    let b: Array<U32> = [];
    push_term2(&a, 0u64, 1u32, 0u32);
    push_term2(&b, 0u64, 1u32, 0u32);
    if pchk_verify_ring_poly_eq(&a, 1u32, &b, 1u32, 4u32) { return 28u32; }
    0u32
}

// R9: forged zero-coeff term (biased U64_SIGN_BIT) -> REJECT
fn run_r09_forged_zero_biased() -> U32 {
    let a: Array<U32> = [];
    let b: Array<U32> = [];
    push_term2(&a, U64_SIGN_BIT, 1u32, 0u32);
    push_term2(&b, U64_SIGN_BIT, 1u32, 0u32);
    if pchk_verify_ring_poly_eq(&a, 1u32, &b, 1u32, 4u32) { return 29u32; }
    0u32
}

// R10: forged extra trailing term -> REJECT
fn run_r10_forged_extra_trailing() -> U32 {
    let a: Array<U32> = [];
    let b: Array<U32> = [];
    push_term2(&a, b_pos(1u64), 2u32, 0u32);
    push_term2(&a, b_pos(1u64), 0u32, 0u32);
    push_term2(&b, b_pos(1u64), 2u32, 0u32);
    if pchk_verify_ring_poly_eq(&a, 1u32, &b, 1u32, 4u32) { return 30u32; }
    0u32
}

// R11: forged mismatched count -> REJECT
fn run_r11_forged_wrong_count() -> U32 {
    let a: Array<U32> = [];
    let b: Array<U32> = [];
    push_term2(&a, b_pos(1u64), 2u32, 0u32);
    push_term2(&a, b_pos(1u64), 0u32, 0u32);
    push_term2(&b, b_pos(1u64), 2u32, 0u32);
    if pchk_verify_ring_poly_eq(&a, 2u32, &b, 1u32, 4u32) { return 31u32; }
    0u32
}

// R12: forged bad stride (< 3) -> REJECT
fn run_r12_forged_bad_stride() -> U32 {
    let a: Array<U32> = [1u32, 0u32];
    let b: Array<U32> = [1u32, 0u32];
    if pchk_verify_ring_poly_eq(&a, 1u32, &b, 1u32, 2u32) { return 32u32; }
    0u32
}

// ============================================================================
// Category 3: Proof-tape tests for PF_LINEAR_CERT, PF_RING_CERT, PF_CONG, PF_MATH_AXIOM (18 cases)
// ============================================================================

// T1: valid PF_LINEAR_CERT OP_MATH_NAT_SUB monotonicity (a ∸ b <= a on TY_MATH_NAT)
fn run_t01_valid_nat_sub_le(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_NAT);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_NAT);
    let sub_ab = push_row(&t, OP_MATH_NAT_SUB, a, b, TY_MATH_NAT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LE, sub_ab, a, 0u32, 0u32);
    push_step(&pt, PF_LINEAR_CERT, f0, U32_MAX, U32_MAX);
    if !proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_OK { return 41u32; }
    0u32
}

// T2: valid PF_LINEAR_CERT PFACT_MATH_NONNEG for NAT_SUB/DIV/MOD/POW on TY_MATH_NAT and proven TY_MATH_INT
fn run_t02_valid_math_nonneg_ops(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_NAT);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_NAT);
    let ns = push_row(&t, OP_MATH_NAT_SUB, a, b, TY_MATH_NAT);
    let nd = push_row(&t, OP_MATH_DIV, a, b, TY_MATH_NAT);
    let nm = push_row(&t, OP_MATH_MOD, a, b, TY_MATH_NAT);
    let np = push_row(&t, OP_MATH_POW, a, b, TY_MATH_NAT);
    let c3 = push_row4(&t, OP_MATH_CONST, 3u32, 0u32, 0u32, TY_MATH_INT);
    let c2 = push_row4(&t, OP_MATH_CONST, 2u32, 0u32, 0u32, TY_MATH_INT);
    let idiv = push_row(&t, OP_MATH_DIV, c3, c2, TY_MATH_INT);
    let ipow = push_row(&t, OP_MATH_POW, c3, c2, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_MATH_NONNEG, ns, 0u32, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_MATH_NONNEG, nd, 0u32, 0u32, 0u32);
    let f2 = mk_fact(&ft, PFACT_MATH_NONNEG, nm, 0u32, 0u32, 0u32);
    let f3 = mk_fact(&ft, PFACT_MATH_NONNEG, np, 0u32, 0u32, 0u32);
    let fc3 = mk_fact(&ft, PFACT_MATH_NONNEG, c3, 0u32, 0u32, 0u32);
    let fc2 = mk_fact(&ft, PFACT_MATH_NONNEG, c2, 0u32, 0u32, 0u32);
    let f4 = mk_fact(&ft, PFACT_MATH_NONNEG, idiv, 0u32, 0u32, 0u32);
    let f5 = mk_fact(&ft, PFACT_MATH_NONNEG, ipow, 0u32, 0u32, 0u32);
    push_step(&pt, PF_LINEAR_CERT, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_LINEAR_CERT, f1, U32_MAX, U32_MAX);
    push_step(&pt, PF_LINEAR_CERT, f2, U32_MAX, U32_MAX);
    push_step(&pt, PF_LINEAR_CERT, f3, U32_MAX, U32_MAX);
    push_step(&pt, PF_MATH_AXIOM, fc3, U32_MAX, U32_MAX);
    push_step(&pt, PF_MATH_AXIOM, fc2, U32_MAX, U32_MAX);
    push_step(&pt, PF_LINEAR_CERT, f4, fc3, fc2);
    push_step(&pt, PF_LINEAR_CERT, f5, fc3, fc2);
    if !proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_OK { return 42u32; }
    0u32
}

// T3: valid PF_RING_CERT algebraic cancellation on I32 and MathInt
fn run_t03_valid_ring_cancel(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_I32);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_I32);
    let ab = push_row(&t, OP_I32_ADD, a, b, TY_I32);
    let abb = push_row(&t, OP_I32_SUB, ab, b, TY_I32);
    let asb = push_row(&t, OP_I32_SUB, a, b, TY_I32);
    let asbb = push_row(&t, OP_I32_ADD, asb, b, TY_I32);
    let x = push_row(&t, OP_PARAM, 2u32, 0u32, TY_MATH_INT);
    let y = push_row(&t, OP_PARAM, 3u32, 0u32, TY_MATH_INT);
    let z0 = push_row4(&t, OP_MATH_CONST, 0u32, 0u32, 0u32, TY_MATH_INT);
    let o1 = push_row4(&t, OP_MATH_CONST, 1u32, 0u32, 0u32, TY_MATH_INT);
    let xy = push_row(&t, OP_MATH_ADD, x, y, TY_MATH_INT);
    let xyy = push_row(&t, OP_MATH_SUB, xy, y, TY_MATH_INT);
    let xsy = push_row(&t, OP_MATH_SUB, x, y, TY_MATH_INT);
    let xsyy = push_row(&t, OP_MATH_ADD, xsy, y, TY_MATH_INT);
    let xz = push_row(&t, OP_MATH_ADD, x, z0, TY_MATH_INT);
    let x1 = push_row(&t, OP_MATH_MUL, x, o1, TY_MATH_INT);
    let xm0 = push_row(&t, OP_MATH_MUL, x, z0, TY_MATH_INT);
    let xsz = push_row(&t, OP_MATH_SUB, x, z0, TY_MATH_INT);
    let xsx = push_row(&t, OP_MATH_SUB, x, x, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, abb, a, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_REL_EQ, asbb, a, 0u32, 0u32);
    let f2 = mk_fact(&ft, PFACT_REL_EQ, xyy, x, 0u32, 0u32);
    let f3 = mk_fact(&ft, PFACT_REL_EQ, xsyy, x, 0u32, 0u32);
    let f4 = mk_fact(&ft, PFACT_REL_EQ, xz, x, 0u32, 0u32);
    let f5 = mk_fact(&ft, PFACT_REL_EQ, x1, x, 0u32, 0u32);
    let f6 = mk_fact(&ft, PFACT_REL_EQ, xm0, z0, 0u32, 0u32);
    let f7 = mk_fact(&ft, PFACT_REL_EQ, xsz, x, 0u32, 0u32);
    let f8 = mk_fact(&ft, PFACT_REL_EQ, xsx, z0, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_RING_CERT, f1, U32_MAX, U32_MAX);
    push_step(&pt, PF_RING_CERT, f2, U32_MAX, U32_MAX);
    push_step(&pt, PF_RING_CERT, f3, U32_MAX, U32_MAX);
    push_step(&pt, PF_RING_CERT, f4, U32_MAX, U32_MAX);
    push_step(&pt, PF_RING_CERT, f5, U32_MAX, U32_MAX);
    push_step(&pt, PF_RING_CERT, f6, U32_MAX, U32_MAX);
    push_step(&pt, PF_RING_CERT, f7, U32_MAX, U32_MAX);
    push_step(&pt, PF_RING_CERT, f8, U32_MAX, U32_MAX);
    if !proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_OK { return 43u32; }
    0u32
}

// T4: valid PF_RING_CERT sound Nat.sub identities (a ∸ 0 == a, a ∸ a == 0, (a + b) ∸ b == a)
fn run_t04_valid_ring_nat_sub(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_NAT);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_NAT);
    let z0 = push_row4(&t, OP_MATH_CONST, 0u32, 0u32, 0u32, TY_MATH_NAT);
    let az = push_row(&t, OP_MATH_NAT_SUB, a, z0, TY_MATH_NAT);
    let aa = push_row(&t, OP_MATH_NAT_SUB, a, a, TY_MATH_NAT);
    let ab = push_row(&t, OP_MATH_ADD, a, b, TY_MATH_NAT);
    let abb = push_row(&t, OP_MATH_NAT_SUB, ab, b, TY_MATH_NAT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, az, a, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_REL_EQ, aa, z0, 0u32, 0u32);
    let f2 = mk_fact(&ft, PFACT_REL_EQ, abb, a, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_RING_CERT, f1, U32_MAX, U32_MAX);
    push_step(&pt, PF_RING_CERT, f2, U32_MAX, U32_MAX);
    if !proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_OK { return 44u32; }
    0u32
}

// T5: valid PF_CONG on OP_MATH_ADD/SUB/MUL/DIV/MOD/POW/NAT_SUB from K_CORE PFACT_REL_EQ
fn run_t05_valid_cong_math_ops(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_INT);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_INT);
    let c = push_row(&t, OP_PARAM, 2u32, 0u32, TY_MATH_INT);
    let ab = push_row(&t, OP_MATH_ADD, a, b, TY_MATH_INT);
    let ba = push_row(&t, OP_MATH_ADD, b, a, TY_MATH_INT);
    let add1 = push_row(&t, OP_MATH_ADD, ab, c, TY_MATH_INT);
    let add2 = push_row(&t, OP_MATH_ADD, ba, c, TY_MATH_INT);
    let sub1 = push_row(&t, OP_MATH_SUB, ab, c, TY_MATH_INT);
    let sub2 = push_row(&t, OP_MATH_SUB, ba, c, TY_MATH_INT);
    let mul1 = push_row(&t, OP_MATH_MUL, ab, c, TY_MATH_INT);
    let mul2 = push_row(&t, OP_MATH_MUL, ba, c, TY_MATH_INT);
    let div1 = push_row(&t, OP_MATH_DIV, ab, c, TY_MATH_INT);
    let div2 = push_row(&t, OP_MATH_DIV, ba, c, TY_MATH_INT);
    let mod1 = push_row(&t, OP_MATH_MOD, ab, c, TY_MATH_INT);
    let mod2 = push_row(&t, OP_MATH_MOD, ba, c, TY_MATH_INT);
    let pow1 = push_row(&t, OP_MATH_POW, ab, c, TY_MATH_INT);
    let pow2 = push_row(&t, OP_MATH_POW, ba, c, TY_MATH_INT);
    let n0 = push_row(&t, OP_PARAM, 3u32, 0u32, TY_MATH_NAT);
    let n1 = push_row(&t, OP_PARAM, 4u32, 0u32, TY_MATH_NAT);
    let n01 = push_row(&t, OP_MATH_ADD, n0, n1, TY_MATH_NAT);
    let n10 = push_row(&t, OP_MATH_ADD, n1, n0, TY_MATH_NAT);
    let ns1 = push_row(&t, OP_MATH_NAT_SUB, n01, n1, TY_MATH_NAT);
    let ns2 = push_row(&t, OP_MATH_NAT_SUB, n10, n1, TY_MATH_NAT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let feq = mk_fact(&ft, PFACT_REL_EQ, ab, ba, 0u32, 0u32);
    let fadd = mk_fact(&ft, PFACT_REL_EQ, add1, add2, 0u32, 0u32);
    let fsub = mk_fact(&ft, PFACT_REL_EQ, sub1, sub2, 0u32, 0u32);
    let fmul = mk_fact(&ft, PFACT_REL_EQ, mul1, mul2, 0u32, 0u32);
    let fdiv = mk_fact(&ft, PFACT_REL_EQ, div1, div2, 0u32, 0u32);
    let fmod = mk_fact(&ft, PFACT_REL_EQ, mod1, mod2, 0u32, 0u32);
    let fpow = mk_fact(&ft, PFACT_REL_EQ, pow1, pow2, 0u32, 0u32);
    let fneq = mk_fact(&ft, PFACT_REL_EQ, n01, n10, 0u32, 0u32);
    let fns = mk_fact(&ft, PFACT_REL_EQ, ns1, ns2, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, feq, U32_MAX, U32_MAX);
    push_step(&pt, PF_CONG, fadd, feq, U32_MAX);
    push_step(&pt, PF_CONG, fsub, feq, U32_MAX);
    push_step(&pt, PF_CONG, fmul, feq, U32_MAX);
    push_step(&pt, PF_CONG, fdiv, feq, U32_MAX);
    push_step(&pt, PF_CONG, fmod, feq, U32_MAX);
    push_step(&pt, PF_CONG, fpow, feq, U32_MAX);
    push_step(&pt, PF_RING_CERT, fneq, U32_MAX, U32_MAX);
    push_step(&pt, PF_CONG, fns, fneq, U32_MAX);
    let empty: Array<U32> = [];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &empty, &e6) || e6[0] != PCHK_OK || e6[3] != 0u32 {
        return 45u32;
    }
    0u32
}

// T6: valid PF_CONG on OP_I64_* and OP_SELECT from K_CORE PFACT_REL_EQ
fn run_t06_valid_cong_i64_and_select(err: Words) -> U32 {
    let t = InstructionTape::new();
    let x = push_row(&t, OP_PARAM, 0u32, 0u32, TY_U64);
    let y = push_row(&t, OP_PARAM, 1u32, 0u32, TY_U64);
    let z = push_row(&t, OP_PARAM, 2u32, 0u32, TY_U64);
    let p = push_row(&t, OP_PARAM, 3u32, 0u32, TY_BOOL);
    let xy = push_row(&t, OP_I64_ADD, x, y, TY_U64);
    let yx = push_row(&t, OP_I64_ADD, y, x, TY_U64);
    let m1 = push_row(&t, OP_I64_MUL, xy, z, TY_U64);
    let m2 = push_row(&t, OP_I64_MUL, yx, z, TY_U64);
    let xr1 = push_row(&t, OP_I64_XOR, xy, z, TY_U64);
    let xr2 = push_row(&t, OP_I64_XOR, yx, z, TY_U64);
    let s1 = push_row4(&t, OP_SELECT, xy, z, p, TY_U64);
    let s2 = push_row4(&t, OP_SELECT, yx, z, p, TY_U64);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let feq = mk_fact(&ft, PFACT_REL_EQ, xy, yx, 0u32, 0u32);
    let fmul = mk_fact(&ft, PFACT_REL_EQ, m1, m2, 0u32, 0u32);
    let fxor = mk_fact(&ft, PFACT_REL_EQ, xr1, xr2, 0u32, 0u32);
    let fsel = mk_fact(&ft, PFACT_REL_EQ, s1, s2, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, feq, U32_MAX, U32_MAX);
    push_step(&pt, PF_CONG, fmul, feq, U32_MAX);
    push_step(&pt, PF_CONG, fxor, feq, U32_MAX);
    push_step(&pt, PF_CONG, fsel, feq, U32_MAX);
    let empty: Array<U32> = [];
    let e6: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let _ = err;
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &empty, &e6) || e6[0] != PCHK_OK || e6[3] != 0u32 {
        return 46u32;
    }
    0u32
}

// T7: forged PF_RING_CERT (a ∸ b) + b == a on TY_MATH_NAT -> PCHK_ERR_BAD_RING
fn run_t07_forged_ring_nat_sub_add(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_NAT);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_NAT);
    let sub_ab = push_row(&t, OP_MATH_NAT_SUB, a, b, TY_MATH_NAT);
    let lhs = push_row(&t, OP_MATH_ADD, sub_ab, b, TY_MATH_NAT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, lhs, a, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_RING { return 47u32; }
    0u32
}

// T8: forged PF_LINEAR_CERT OP_MATH_NAT_SUB without TY_MATH_NAT (on TY_MATH_INT) -> PCHK_ERR_BAD_LINEAR
fn run_t08_forged_linear_nat_sub_non_nat(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_INT);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_INT);
    let sub_ab = push_row(&t, OP_MATH_NAT_SUB, a, b, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LE, sub_ab, a, 0u32, 0u32);
    push_step(&pt, PF_LINEAR_CERT, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_LINEAR { return 48u32; }
    0u32
}

// T9: forged PF_LINEAR_CERT reversed a <= a ∸ b -> PCHK_ERR_BAD_LINEAR
fn run_t09_forged_linear_nat_sub_rev(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_NAT);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_NAT);
    let sub_ab = push_row(&t, OP_MATH_NAT_SUB, a, b, TY_MATH_NAT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LE, a, sub_ab, 0u32, 0u32);
    push_step(&pt, PF_LINEAR_CERT, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_LINEAR { return 49u32; }
    0u32
}

// T10: forged PF_LINEAR_CERT PFACT_MATH_NONNEG on TY_MATH_INT OP_MATH_DIV without premises -> PCHK_ERR_BAD_LINEAR
fn run_t10_forged_linear_nonneg_int_div(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_INT);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_INT);
    let dv = push_row(&t, OP_MATH_DIV, a, b, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_MATH_NONNEG, dv, 0u32, 0u32, 0u32);
    push_step(&pt, PF_LINEAR_CERT, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_LINEAR { return 50u32; }
    0u32
}

// T11: forged PF_LINEAR_CERT PFACT_MATH_NONNEG on TY_MATH_INT OP_MATH_POW with K_EXT premises -> PCHK_ERR_BAD_LINEAR
fn run_t11_forged_linear_nonneg_kext(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_INT);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_INT);
    let pw = push_row(&t, OP_MATH_POW, a, b, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let fa = mk_fact(&ft, PFACT_MATH_NONNEG, a, 0u32, 0u32, 0u32);
    let fb = mk_fact(&ft, PFACT_MATH_NONNEG, b, 0u32, 0u32, 0u32);
    let fp = mk_fact(&ft, PFACT_MATH_NONNEG, pw, 0u32, 0u32, 0u32);
    push_step(&pt, PF_ASSUME_PRE, fa, U32_MAX, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, fb, U32_MAX, U32_MAX);
    push_step(&pt, PF_LINEAR_CERT, fp, fa, fb);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_LINEAR { return 51u32; }
    0u32
}

// T12: forged PF_CONG on OP_MATH_ADD with uncertified K_EXT premise -> PCHK_ERR_BAD_CONG
fn run_t12_forged_cong_math_kext(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_INT);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_INT);
    let c = push_row(&t, OP_PARAM, 2u32, 0u32, TY_MATH_INT);
    let ac = push_row(&t, OP_MATH_ADD, a, c, TY_MATH_INT);
    let bc = push_row(&t, OP_MATH_ADD, b, c, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_ext = mk_fact(&ft, PFACT_REL_EQ, a, b, 0u32, 0u32);
    let f_out = mk_fact(&ft, PFACT_REL_EQ, ac, bc, 0u32, 0u32);
    push_step(&pt, PF_ASSUME_PRE, f_ext, U32_MAX, U32_MAX);
    push_step(&pt, PF_CONG, f_out, f_ext, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_CONG { return 52u32; }
    0u32
}

// T13: forged PF_CONG on OP_SELECT with uncertified K_EXT premise -> PCHK_ERR_BAD_CONG
fn run_t13_forged_cong_select_kext(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_U64);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_U64);
    let c = push_row(&t, OP_PARAM, 2u32, 0u32, TY_U64);
    let p = push_row(&t, OP_PARAM, 3u32, 0u32, TY_BOOL);
    let s1 = push_row4(&t, OP_SELECT, a, c, p, TY_U64);
    let s2 = push_row4(&t, OP_SELECT, b, c, p, TY_U64);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_ext = mk_fact(&ft, PFACT_REL_EQ, a, b, 0u32, 0u32);
    let f_out = mk_fact(&ft, PFACT_REL_EQ, s1, s2, 0u32, 0u32);
    push_step(&pt, PF_ASSUME_PRE, f_ext, U32_MAX, U32_MAX);
    push_step(&pt, PF_CONG, f_out, f_ext, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_CONG { return 53u32; }
    0u32
}

// T14: forged PF_CONG mismatched opcodes (OP_MATH_ADD vs OP_MATH_MUL) -> PCHK_ERR_BAD_CONG
fn run_t14_forged_cong_mismatched_op(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_INT);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_INT);
    let ab = push_row(&t, OP_MATH_ADD, a, b, TY_MATH_INT);
    let ba = push_row(&t, OP_MATH_ADD, b, a, TY_MATH_INT);
    let r1 = push_row(&t, OP_MATH_ADD, ab, a, TY_MATH_INT);
    let r2 = push_row(&t, OP_MATH_MUL, ba, a, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let feq = mk_fact(&ft, PFACT_REL_EQ, ab, ba, 0u32, 0u32);
    let fout = mk_fact(&ft, PFACT_REL_EQ, r1, r2, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, feq, U32_MAX, U32_MAX);
    push_step(&pt, PF_CONG, fout, feq, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_CONG { return 54u32; }
    0u32
}

// T15: forged PF_CONG non-commutative OP_MATH_SUB swap -> PCHK_ERR_BAD_CONG
fn run_t15_forged_cong_math_sub_comm(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_INT);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_INT);
    let s1 = push_row(&t, OP_MATH_SUB, a, b, TY_MATH_INT);
    let s2 = push_row(&t, OP_MATH_SUB, b, a, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, s1, s2, 0u32, 0u32);
    push_step(&pt, PF_CONG, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_CONG { return 55u32; }
    0u32
}

// T16: forged PF_CONG OP_MATH_NAT_SUB typed TY_MATH_INT -> PCHK_ERR_BAD_CONG
fn run_t16_forged_cong_nat_sub_on_int(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_INT);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_INT);
    let s1 = push_row(&t, OP_MATH_NAT_SUB, a, b, TY_MATH_INT);
    let s2 = push_row(&t, OP_MATH_NAT_SUB, a, b, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, s1, s2, 0u32, 0u32);
    push_step(&pt, PF_CONG, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_CONG { return 56u32; }
    0u32
}

// T17: forged PF_RING_CERT dropped term / wrong operand ((a + b) - c == a) -> PCHK_ERR_BAD_RING
fn run_t17_forged_ring_dropped_term(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_INT);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_INT);
    let c = push_row(&t, OP_PARAM, 2u32, 0u32, TY_MATH_INT);
    let ab = push_row(&t, OP_MATH_ADD, a, b, TY_MATH_INT);
    let abc = push_row(&t, OP_MATH_SUB, ab, c, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, abc, a, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, f0, U32_MAX, U32_MAX);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_RING { return 57u32; }
    0u32
}

// T18: forged PF_MATH_AXIOM PFACT_MATH_NONNEG on TY_MATH_INT OP_MATH_DIV with K_EXT premise -> PCHK_ERR_BAD_MATH
fn run_t18_forged_math_axiom_div_kext(err: Words) -> U32 {
    let t = InstructionTape::new();
    let a = push_row(&t, OP_PARAM, 0u32, 0u32, TY_MATH_INT);
    let b = push_row(&t, OP_PARAM, 1u32, 0u32, TY_MATH_INT);
    let dv = push_row(&t, OP_MATH_DIV, a, b, TY_MATH_INT);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let fa = mk_fact(&ft, PFACT_MATH_NONNEG, a, 0u32, 0u32, 0u32);
    let fb = mk_fact(&ft, PFACT_MATH_NONNEG, b, 0u32, 0u32, 0u32);
    let fd = mk_fact(&ft, PFACT_MATH_NONNEG, dv, 0u32, 0u32, 0u32);
    push_step(&pt, PF_ASSUME_PRE, fa, U32_MAX, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, fb, U32_MAX, U32_MAX);
    push_step(&pt, PF_MATH_AXIOM, fd, fa, fb);
    if proof_check_tape(&pt, &ft, 0u32, &t, err) || err[0] != PCHK_ERR_BAD_MATH { return 58u32; }
    0u32
}

export fn main() -> U32 {
    let err: Array<U32> = [0u32, 0u32];
    var r = run_f01_valid_2var(); if r != 0u32 { return r; }
    r = run_f02_valid_4var(); if r != 0u32 { return r; }
    r = run_f03_valid_6var(); if r != 0u32 { return r; }
    r = run_f04_valid_unused_row(); if r != 0u32 { return r; }
    r = run_f05_valid_stride66(); if r != 0u32 { return r; }
    r = run_f06_forged_neg_mult(); if r != 0u32 { return r; }
    r = run_f07_forged_overflow_mult(); if r != 0u32 { return r; }
    r = run_f08_forged_all_zero(); if r != 0u32 { return r; }
    r = run_f09_forged_non_cancel_col(); if r != 0u32 { return r; }
    r = run_f10_forged_rhs_zero(); if r != 0u32 { return r; }
    r = run_f11_forged_rhs_pos(); if r != 0u32 { return r; }
    r = run_f12_forged_trunc_mults(); if r != 0u32 { return r; }
    r = run_f13_forged_trunc_ineqs(); if r != 0u32 { return r; }
    r = run_f14_forged_zero_ineqs(); if r != 0u32 { return r; }
    r = run_f15_forged_nvars_gt32(); if r != 0u32 { return r; }
    r = run_f16_forged_single_bit_corrupt(); if r != 0u32 { return r; }
    r = run_f17_forged_i64_overflow(); if r != 0u32 { return r; }
    r = run_r01_valid_empty(); if r != 0u32 { return r; }
    r = run_r02_valid_canonical_2var(); if r != 0u32 { return r; }
    r = run_r03_valid_canonical_4var(); if r != 0u32 { return r; }
    r = run_r04_forged_coeff_mismatch(); if r != 0u32 { return r; }
    r = run_r05_forged_swapped_exps(); if r != 0u32 { return r; }
    r = run_r06_forged_unsorted(); if r != 0u32 { return r; }
    r = run_r07_forged_dup_monomial(); if r != 0u32 { return r; }
    r = run_r08_forged_zero_raw(); if r != 0u32 { return r; }
    r = run_r09_forged_zero_biased(); if r != 0u32 { return r; }
    r = run_r10_forged_extra_trailing(); if r != 0u32 { return r; }
    r = run_r11_forged_wrong_count(); if r != 0u32 { return r; }
    r = run_r12_forged_bad_stride(); if r != 0u32 { return r; }
    r = run_t01_valid_nat_sub_le(&err); if r != 0u32 { return r; }
    r = run_t02_valid_math_nonneg_ops(&err); if r != 0u32 { return r; }
    r = run_t03_valid_ring_cancel(&err); if r != 0u32 { return r; }
    r = run_t04_valid_ring_nat_sub(&err); if r != 0u32 { return r; }
    r = run_t05_valid_cong_math_ops(&err); if r != 0u32 { return r; }
    r = run_t06_valid_cong_i64_and_select(&err); if r != 0u32 { return r; }
    r = run_t07_forged_ring_nat_sub_add(&err); if r != 0u32 { return r; }
    r = run_t08_forged_linear_nat_sub_non_nat(&err); if r != 0u32 { return r; }
    r = run_t09_forged_linear_nat_sub_rev(&err); if r != 0u32 { return r; }
    r = run_t10_forged_linear_nonneg_int_div(&err); if r != 0u32 { return r; }
    r = run_t11_forged_linear_nonneg_kext(&err); if r != 0u32 { return r; }
    r = run_t12_forged_cong_math_kext(&err); if r != 0u32 { return r; }
    r = run_t13_forged_cong_select_kext(&err); if r != 0u32 { return r; }
    r = run_t14_forged_cong_mismatched_op(&err); if r != 0u32 { return r; }
    r = run_t15_forged_cong_math_sub_comm(&err); if r != 0u32 { return r; }
    r = run_t16_forged_cong_nat_sub_on_int(&err); if r != 0u32 { return r; }
    r = run_t17_forged_ring_dropped_term(&err); if r != 0u32 { return r; }
    r = run_t18_forged_math_axiom_div_kext(&err); if r != 0u32 { return r; }
    0u32
}
"""
    )
    out_w4 = tmp / "tcb_forged_wave4_kcore"
    sources_w4 = _TCB_PROOF_CHECK_SOURCES + [str(harness_w4)]
    res_w4 = run([str(dew_cli), "build", "-o", str(out_w4)] + sources_w4, check=False)
    if res_w4.returncode != 0:
        raise RuntimeError(f"Wave 4 K_CORE TCB harness build failed:\n{res_w4.stderr}")
    ex_w4 = run([str(out_w4)], check=False)
    if ex_w4.returncode != 0:
        raise RuntimeError(
            f"Wave 4 K_CORE TCB proof_check test failed with exit {ex_w4.returncode}:\n{ex_w4.stderr}"
        )

    # Category 4: End-to-end adversarial Lean files (9 forged MUST exit 4 + 1 positive fixture MUST exit 0)
    lean_adv_cases = [
        ("adv_unsound_nat_sub", "theorem bad_nat_sub (a b : Nat) : (a - b) + b = a := by\n  omega\n"),
        (
            "adv_forged_ind_int",
            "theorem bad_ind_int (x : Int) : x ≥ 0 := by\n"
            "  induction x with\n"
            "  | zero => omega\n"
            "  | succ k ih => omega\n",
        ),
        ("adv_sorry_strict", "theorem bad_sorry (n : Nat) : n + 1 = 0 := by\n  sorry\n"),
        ("adv_false_omega", "theorem bad_omega (a b : Int) (h : a ≤ b) : a < b := by\n  omega\n"),
        ("adv_false_ring", "theorem bad_ring (a b : Int) : (a + b) ^ 2 = a ^ 2 + b ^ 2 := by\n  ring\n"),
        ("adv_false_bv", "theorem bad_bv (x y : UInt32) : (x &&& y) = (x ||| y) := by\n  bv_decide\n"),
        ("adv_false_tauto", "theorem bad_tauto (P Q : Bool) : (P ∨ Q) → (P ∧ Q) := by\n  tauto\n"),
        ("adv_false_norm_num", "theorem bad_norm_num : (2 : Nat) ^ 8 = 255 := by\n  norm_num\n"),
        (
            "adv_unclosed_goal",
            "theorem bad_unclosed (a b : Nat) : a ≤ b ∧ b ≤ a := by\n"
            "  constructor\n"
            "  · omega\n",
        ),
    ]
    for name, src in lean_adv_cases:
        lp = tmp / f"{name}.lean"
        lp.write_text(src)
        r_adv = run([str(dew_cli), "lean", "--prove-strict", str(lp)], check=False)
        if r_adv.returncode != 4:
            raise RuntimeError(
                f"Adversarial Lean case `{name}` expected exit 4 under --prove-strict, "
                f"got {r_adv.returncode}:\nstdout={r_adv.stdout}\nstderr={r_adv.stderr}"
            )

    cp10_fixture = ROOT / "fixtures/lean/cp10_kcore_certs.lean"
    r_pos = run([str(dew_cli), "lean", "--prove-strict", str(cp10_fixture)], check=False)
    if r_pos.returncode != 0:
        raise RuntimeError(
            f"Positive fixture `{cp10_fixture}` failed under --prove-strict (rc={r_pos.returncode}):\n"
            f"{r_pos.stderr}"
        )

    total_cases = 17 + 12 + 18 + len(lean_adv_cases) + 1
    print(
        f"  [ok] Wave 4 K_CORE certificate & Lean adversarial TCB tests passed "
        f"({total_cases}/{total_cases} valid & forged cases verified)"
    )


def check_adversarial_cbmc_tcb(dew_cli: Path, tmp: Path) -> None:
    """Adversarial forged-proof-tape TCB tests for `PF_PTR_PRE`, `PF_PTR_BOUNDS`, and `PF_FRAME_CHECK`."""
    harness_cbmc = tmp / "tcb_forged_cbmc_ptr_frame.dew"
    harness_cbmc.write_text(
        _TCB_HARNESS_PREAMBLE
        + """
// 1. Valid PF_PTR_PRE (PFACT_PTR_NONNULL & PFACT_PTR_VALID with PTR_OK_READ|PTR_OK_FRESH) -> true, err == 0
fn run_c01_valid_ptr_pre_fresh() -> U32 {
    let tape = InstructionTape::new();
    let p0 = tcb_push_row(&tape, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64);
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        0u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 0u32, 14u32, 0u32,
        OP_CONST, 16u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64,
        OP_PROOF_PTR_OK, p0, PSIDE_LOCAL_TAG, PTR_OK_READ | PTR_OK_FRESH, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [
        PFACT_REL_EQ, 2u32, 0u32, 0u32, 0u32, PFACT_SCOPE_PARAM,
        PFACT_PTR_NONNULL, p0, 0u32, 0u32, 0u32, PFACT_SCOPE_PARAM,
        PFACT_PTR_VALID, p0, 0u32, 16u32, PTR_OK_READ | PTR_OK_FRESH, PFACT_SCOPE_PARAM
    ];
    let pt: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX,
        PF_PTR_PRE, 1u32, 0u32, U32_MAX,
        PF_PTR_PRE, 2u32, 0u32, U32_MAX
    ];
    let cert: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_certify(&pt, &ft, 1u32, &tape, &pside, &cert) || cert[0] != PCHK_OK {
        return 1u32;
    }
    var saw_nn = false;
    var saw_val = false;
    var ei = 6u32;
    while ei + PFACT_REC_STRIDE <= cert.length {
        if cert[ei] == PFACT_PTR_NONNULL && cert[ei + 1u32] == p0 { saw_nn = true; }
        if cert[ei] == PFACT_PTR_VALID && cert[ei + 1u32] == p0 &&
            cert[ei + 3u32] == 16u32 && cert[ei + 4u32] == (PTR_OK_READ | PTR_OK_FRESH) {
            saw_val = true;
        }
        ei = ei + PFACT_REC_STRIDE;
    }
    if !saw_nn || !saw_val { return 2u32; }
    0u32
}

// 2. Forged PF_PTR_PRE with no matching POB_REQUIRES -> PCHK_ERR_BAD_PTR (27)
fn run_c02_forged_ptr_pre_no_requires() -> U32 {
    let tape = InstructionTape::new();
    let p0 = tcb_push_row(&tape, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64);
    // (a) Empty pside (0 obligations)
    let pside_empty: Array<U32> = [2u32, 0u32, 0u32, 0u32];
    let ft: Array<U32> = [
        PFACT_PTR_NONNULL, p0, 0u32, 0u32, 0u32, PFACT_SCOPE_PARAM
    ];
    let pt: Array<U32> = [
        PF_PTR_PRE, 0u32, 0u32, U32_MAX
    ];
    let e1: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft, 0u32, &tape, &pside_empty, &e1) || e1[0] != PCHK_ERR_BAD_PTR {
        return 3u32;
    }
    // (b) Obligation 0 is POB_ASSIGNS (not POB_REQUIRES)
    let pside_wrong_kind: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        0u32, POB_ASSIGNS, 0u32, 0u32, 0u32, 0u32, 0u32, PASSIGNS_FLAG_EMPTY
    ];
    let e2: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft, 1u32, &tape, &pside_wrong_kind, &e2) || e2[0] != PCHK_ERR_BAD_PTR {
        return 4u32;
    }
    0u32
}

// 3. Forged PF_PTR_PRE claiming PTR_OK_FRESH when OP_PROOF_PTR_OK only asserts PTR_OK_READ -> PCHK_ERR_BAD_PTR (27)
fn run_c03_forged_ptr_pre_fresh_escalation() -> U32 {
    let tape = InstructionTape::new();
    let p0 = tcb_push_row(&tape, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64);
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        0u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 0u32, 14u32, 0u32,
        OP_CONST, 16u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64,
        OP_PROOF_PTR_OK, p0, PSIDE_LOCAL_TAG, PTR_OK_READ, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [
        PFACT_PTR_VALID, p0, 0u32, 16u32, PTR_OK_READ | PTR_OK_FRESH, PFACT_SCOPE_PARAM
    ];
    let pt: Array<U32> = [
        PF_PTR_PRE, 0u32, 0u32, U32_MAX
    ];
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft, 1u32, &tape, &pside, &err) || err[0] != PCHK_ERR_BAD_PTR {
        return 5u32;
    }
    0u32
}

// 4. Forged PF_PTR_PRE targeting pchk_ptr_split_and_phi:
//    (a) Valid short-circuit && OP_PHI baseline passes (proving the mini-tape layout is valid)
//    (b) Crafted 3rd OP_EDGE into phi_owner -> PCHK_ERR_BAD_PTR (27)
//    (c) Crafted fallthrough bypass into phi_owner (non-terminator before phi_owner) -> PCHK_ERR_BAD_PTR (27)
fn run_c04_forged_ptr_split_and_phi() -> U32 {
    let tape = InstructionTape::new();
    let p0 = tcb_push_row(&tape, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64);
    // (a) Valid short-circuit && OP_PHI baseline: mlen = 98 (14 mini-rows, phi at 91, phi_owner at 84)
    let pside_ok: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        0u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 91u32, 0u32, 98u32, 0u32,
        OP_BLOCK, 0u32, 0u32, 0u32, 0u32, 0u32, TY_VOID,                                     // 0: entry
        OP_CONST, 16u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64,                                 // 7: 16
        OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL,                                     // 14: false
        OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL,                                     // 21: c1
        OP_BRANCH, PSIDE_LOCAL_TAG | 21u32, PSIDE_LOCAL_TAG | 35u32, 0u32, 0u32, 0u32, PSIDE_LOCAL_TAG | 63u32, // 28
        OP_BLOCK, 0u32, 0u32, 0u32, 0u32, 0u32, TY_VOID,                                     // 35: b_yes
        OP_PROOF_PTR_OK, p0, PSIDE_LOCAL_TAG | 7u32, PTR_OK_READ, 0u32, 0u32, TY_BOOL,       // 42: c2
        OP_EDGE_MOVE, PSIDE_LOCAL_TAG | 42u32, 0u32, 0u32, 0u32, 0u32, PSIDE_LOCAL_TAG | 91u32, // 49
        OP_EDGE, 0u32, PSIDE_LOCAL_TAG | 84u32, PSIDE_LOCAL_TAG | 49u32, 0u32, 0u32, TY_VOID,   // 56: c2_edge
        OP_BLOCK, 0u32, 0u32, 0u32, 0u32, 0u32, TY_VOID,                                     // 63: b_no
        OP_EDGE_MOVE, PSIDE_LOCAL_TAG | 14u32, 0u32, 0u32, 0u32, 0u32, PSIDE_LOCAL_TAG | 91u32, // 70
        OP_EDGE, 0u32, PSIDE_LOCAL_TAG | 84u32, PSIDE_LOCAL_TAG | 70u32, 0u32, 0u32, TY_VOID,   // 77: z_edge
        OP_BLOCK, 0u32, 0u32, 0u32, 0u32, 0u32, TY_VOID,                                     // 84: phi_owner
        OP_PHI, 0u32, PSIDE_LOCAL_TAG | 84u32, 0u32, 0u32, 0u32, TY_BOOL                     // 91: phi
    ];
    let ft_ok: Array<U32> = [
        PFACT_REL_EQ, 2u32, 0u32, 0u32, 0u32, PFACT_SCOPE_PARAM,
        PFACT_PTR_VALID, p0, 0u32, 16u32, PTR_OK_READ, PFACT_SCOPE_PARAM
    ];
    let pt_ok: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX,
        PF_PTR_PRE, 1u32, 0u32, U32_MAX
    ];
    let e_ok: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_bound(&pt_ok, &ft_ok, 1u32, &tape, &pside_ok, &e_ok) || e_ok[0] != PCHK_OK {
        return 6u32;
    }

    // (b) Forged 3rd OP_EDGE targeting phi_owner (at 98, phi at 105) -> PCHK_ERR_BAD_PTR (27)
    let pside_3rd: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        0u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 105u32, 0u32, 112u32, 0u32,
        OP_BLOCK, 0u32, 0u32, 0u32, 0u32, 0u32, TY_VOID,                                     // 0
        OP_CONST, 16u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64,                                 // 7
        OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL,                                     // 14
        OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL,                                     // 21
        OP_BRANCH, PSIDE_LOCAL_TAG | 21u32, PSIDE_LOCAL_TAG | 35u32, 0u32, 0u32, 0u32, PSIDE_LOCAL_TAG | 63u32, // 28
        OP_BLOCK, 0u32, 0u32, 0u32, 0u32, 0u32, TY_VOID,                                     // 35
        OP_PROOF_PTR_OK, p0, PSIDE_LOCAL_TAG | 7u32, PTR_OK_READ, 0u32, 0u32, TY_BOOL,       // 42
        OP_EDGE_MOVE, PSIDE_LOCAL_TAG | 42u32, 0u32, 0u32, 0u32, 0u32, PSIDE_LOCAL_TAG | 105u32, // 49
        OP_EDGE, 0u32, PSIDE_LOCAL_TAG | 98u32, PSIDE_LOCAL_TAG | 49u32, 0u32, 0u32, TY_VOID,    // 56
        OP_BLOCK, 0u32, 0u32, 0u32, 0u32, 0u32, TY_VOID,                                     // 63
        OP_EDGE_MOVE, PSIDE_LOCAL_TAG | 14u32, 0u32, 0u32, 0u32, 0u32, PSIDE_LOCAL_TAG | 105u32, // 70
        OP_EDGE, 0u32, PSIDE_LOCAL_TAG | 98u32, PSIDE_LOCAL_TAG | 70u32, 0u32, 0u32, TY_VOID,    // 77
        OP_BLOCK, 0u32, 0u32, 0u32, 0u32, 0u32, TY_VOID,                                     // 84: rogue block
        OP_EDGE, 0u32, PSIDE_LOCAL_TAG | 98u32, 0u32, 0u32, 0u32, TY_VOID,                   // 91: 3rd edge!
        OP_BLOCK, 0u32, 0u32, 0u32, 0u32, 0u32, TY_VOID,                                     // 98: phi_owner
        OP_PHI, 0u32, PSIDE_LOCAL_TAG | 98u32, 0u32, 0u32, 0u32, TY_BOOL                     // 105: phi
    ];
    let e_3rd: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt_ok, &ft_ok, 1u32, &tape, &pside_3rd, &e_3rd) || e_3rd[0] != PCHK_ERR_BAD_PTR {
        return 7u32;
    }

    // (c) Forged fallthrough into phi_owner (CFG-realistic OP_BLOCK + non-terminator OP_CONST immediately before phi_owner at 98) -> PCHK_ERR_BAD_PTR (27)
    let pside_ft: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        0u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 105u32, 0u32, 112u32, 0u32,
        OP_BLOCK, 0u32, 0u32, 0u32, 0u32, 0u32, TY_VOID,                                     // 0
        OP_CONST, 16u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64,                                 // 7
        OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL,                                     // 14
        OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL,                                     // 21
        OP_BRANCH, PSIDE_LOCAL_TAG | 21u32, PSIDE_LOCAL_TAG | 35u32, 0u32, 0u32, 0u32, PSIDE_LOCAL_TAG | 63u32, // 28
        OP_BLOCK, 0u32, 0u32, 0u32, 0u32, 0u32, TY_VOID,                                     // 35
        OP_PROOF_PTR_OK, p0, PSIDE_LOCAL_TAG | 7u32, PTR_OK_READ, 0u32, 0u32, TY_BOOL,       // 42
        OP_EDGE_MOVE, PSIDE_LOCAL_TAG | 42u32, 0u32, 0u32, 0u32, 0u32, PSIDE_LOCAL_TAG | 105u32, // 49
        OP_EDGE, 0u32, PSIDE_LOCAL_TAG | 98u32, PSIDE_LOCAL_TAG | 49u32, 0u32, 0u32, TY_VOID,    // 56
        OP_BLOCK, 0u32, 0u32, 0u32, 0u32, 0u32, TY_VOID,                                     // 63
        OP_EDGE_MOVE, PSIDE_LOCAL_TAG | 14u32, 0u32, 0u32, 0u32, 0u32, PSIDE_LOCAL_TAG | 105u32, // 70
        OP_EDGE, 0u32, PSIDE_LOCAL_TAG | 98u32, PSIDE_LOCAL_TAG | 70u32, 0u32, 0u32, TY_VOID,    // 77
        OP_BLOCK, 0u32, 0u32, 0u32, 0u32, 0u32, TY_VOID,                                     // 84: fallthrough predecessor block
        OP_CONST, 99u32, 0u32, 0u32, 0u32, 0u32, TY_U32,                                     // 91: non-terminator fallthrough!
        OP_BLOCK, 0u32, 0u32, 0u32, 0u32, 0u32, TY_VOID,                                     // 98: phi_owner
        OP_PHI, 0u32, PSIDE_LOCAL_TAG | 98u32, 0u32, 0u32, 0u32, TY_BOOL                     // 105: phi
    ];
    let e_ft: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt_ok, &ft_ok, 1u32, &tape, &pside_ft, &e_ft) || e_ft[0] != PCHK_ERR_BAD_PTR {
        return 8u32;
    }
    0u32
}

// 5. Valid PF_PTR_BOUNDS (PFACT_PTR_OFFSET_OK within PFACT_PTR_VALID bounds) -> true, err == 0
fn run_c05_valid_ptr_bounds() -> U32 {
    let tape = InstructionTape::new();
    let p0 = tcb_push_row(&tape, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64);
    let c4 = tcb_push_row(&tape, OP_CONST, 4u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64);
    let add = tcb_push_row(&tape, OP_I64_ADD, p0, c4, 0u32, 0u32, 0u32, TY_USIZE64);
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        0u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 0u32, 14u32, 0u32,
        OP_CONST, 16u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64,
        OP_PROOF_PTR_OK, p0, PSIDE_LOCAL_TAG, PTR_OK_READ, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [
        PFACT_REL_EQ, 2u32, 0u32, 0u32, 0u32, PFACT_SCOPE_PARAM,
        PFACT_PTR_VALID, p0, 0u32, 16u32, PTR_OK_READ, PFACT_SCOPE_PARAM,
        PFACT_UINTERVAL64, c4, 0u32, 4u32, 4u32, 0u32,
        PFACT_INTERVAL64_HI, c4, 0u32, 0u32, 0u32, 0u32,
        PFACT_PTR_OFFSET_OK, add, p0, 8u32, PTR_OK_READ, 0u32
    ];
    let pt: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX,
        PF_PTR_PRE, 1u32, 0u32, U32_MAX,
        PF_CONST, 2u32, c4, U32_MAX,
        PF_PTR_BOUNDS, 4u32, 1u32, 2u32
    ];
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_bound(&pt, &ft, 1u32, &tape, &pside, &err) || err[0] != PCHK_OK {
        return 9u32;
    }
    0u32
}

// 6. Forged PF_PTR_BOUNDS: (a) off + width > len, (b) requesting PTR_OK_WRITE from PTR_OK_READ -> PCHK_ERR_BAD_PTR (27)
fn run_c06_forged_ptr_bounds_oob_and_mode() -> U32 {
    let tape = InstructionTape::new();
    let p0 = tcb_push_row(&tape, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64);
    let c4 = tcb_push_row(&tape, OP_CONST, 4u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64);
    let add = tcb_push_row(&tape, OP_I64_ADD, p0, c4, 0u32, 0u32, 0u32, TY_USIZE64);
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        0u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 0u32, 14u32, 0u32,
        OP_CONST, 16u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64,
        OP_PROOF_PTR_OK, p0, PSIDE_LOCAL_TAG, PTR_OK_READ, 0u32, 0u32, TY_BOOL
    ];
    // (a) off(4) + width(16) = 20 > len(16) -> PCHK_ERR_BAD_PTR
    let ft_oob: Array<U32> = [
        PFACT_PTR_VALID, p0, 0u32, 16u32, PTR_OK_READ, PFACT_SCOPE_PARAM,
        PFACT_UINTERVAL64, c4, 0u32, 4u32, 4u32, 0u32,
        PFACT_INTERVAL64_HI, c4, 0u32, 0u32, 0u32, 0u32,
        PFACT_PTR_OFFSET_OK, add, p0, 16u32, PTR_OK_READ, 0u32
    ];
    let pt: Array<U32> = [
        PF_PTR_PRE, 0u32, 0u32, U32_MAX,
        PF_CONST, 1u32, c4, U32_MAX,
        PF_PTR_BOUNDS, 3u32, 0u32, 1u32
    ];
    let e1: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft_oob, 1u32, &tape, &pside, &e1) || e1[0] != PCHK_ERR_BAD_PTR {
        return 10u32;
    }
    // (b) PTR_OK_WRITE requested from PTR_OK_READ-only PFACT_PTR_VALID -> PCHK_ERR_BAD_PTR
    let ft_mode: Array<U32> = [
        PFACT_PTR_VALID, p0, 0u32, 16u32, PTR_OK_READ, PFACT_SCOPE_PARAM,
        PFACT_UINTERVAL64, c4, 0u32, 4u32, 4u32, 0u32,
        PFACT_INTERVAL64_HI, c4, 0u32, 0u32, 0u32, 0u32,
        PFACT_PTR_OFFSET_OK, add, p0, 4u32, PTR_OK_WRITE, 0u32
    ];
    let e2: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft_mode, 1u32, &tape, &pside, &e2) || e2[0] != PCHK_ERR_BAD_PTR {
        return 11u32;
    }
    0u32
}

// 7. Forged PF_PTR_BOUNDS citing an uncertified K_EXT premise:
//    (a) PF_ASSUME_PRE (K_EXT) PFACT_PTR_VALID -> PF_PTR_BOUNDS stays K_EXT (kext_steps > 0) and
//        CANNOT discharge POB_PTR_BOUNDS (rejected with PCHK_ERR_BAD_OB = 8).
//    (b) PF_PTR_BOUNDS citing non-PFACT_PTR_VALID premise -> PCHK_ERR_BAD_PTR (27).
fn run_c07_forged_ptr_bounds_kext_premise() -> U32 {
    let tape = InstructionTape::new();
    let p0 = tcb_push_row(&tape, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64);
    let ml = tcb_push_row(&tape, OP_MEM_LOAD, p0, 4u32, 0u32, 0u32, 0u32, TY_U32);
    let pside_ob: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        ml, POB_PTR_BOUNDS, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32
    ];
    let ft_ext: Array<U32> = [
        PFACT_PTR_VALID, p0, 0u32, 16u32, PTR_OK_READ, PFACT_SCOPE_PARAM,
        PFACT_PTR_OFFSET_OK, p0, p0, 4u32, PTR_OK_READ, 0u32
    ];
    let pt_disch: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_PTR_BOUNDS, 1u32, 0u32, U32_MAX,
        PF_DISCHARGE, 0u32, 1u32, U32_MAX
    ];
    let e1: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt_disch, &ft_ext, 1u32, &tape, &pside_ob, &e1) || e1[0] != PCHK_ERR_BAD_OB {
        return 12u32;
    }
    // Without POB_PTR_BOUNDS, certify must count kext_steps == 2 (never promoted to K_CORE) and export 0 facts
    let pside_none: Array<U32> = [2u32, 0u32, 0u32, 0u32];
    let pt_nodisch: Array<U32> = [
        PF_ASSUME_PRE, 0u32, U32_MAX, U32_MAX,
        PF_PTR_BOUNDS, 1u32, 0u32, U32_MAX
    ];
    let cert: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_certify(&pt_nodisch, &ft_ext, 0u32, &tape, &pside_none, &cert) ||
        cert[2] != 0u32 || cert[3] != 2u32 || cert.length != 6u32 {
        return 13u32;
    }
    // (b) Non-PFACT_PTR_VALID premise -> PCHK_ERR_BAD_PTR (27)
    let ft_wrong: Array<U32> = [
        PFACT_REL_EQ, p0, p0, 0u32, 0u32, 0u32,
        PFACT_PTR_OFFSET_OK, p0, p0, 4u32, PTR_OK_READ, 0u32
    ];
    let e2: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt_nodisch, &ft_wrong, 0u32, &tape, &pside_none, &e2) || e2[0] != PCHK_ERR_BAD_PTR {
        return 14u32;
    }
    0u32
}

// 8. Valid PF_FRAME_CHECK (PFACT_MEM_ASSIGNS with PFACT_ASSIGNS_NO_BARRIER_BIT on pure read-only fn) -> true, err == 0
fn run_c08_valid_frame_no_barrier() -> U32 {
    let tape = InstructionTape::new();
    let p0 = tcb_push_row(&tape, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64);
    let ml = tcb_push_row(&tape, OP_MEM_LOAD, p0, 4u32, 0u32, 0u32, 0u32, TY_U32);
    let _ = tcb_push_row(&tape, OP_RETURN, ml, 0u32, 0u32, 0u32, 0u32, TY_UNIT);
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        0u32, POB_ASSIGNS, 0u32, 0u32, 0u32, 0u32, 0u32, PASSIGNS_FLAG_EMPTY
    ];
    let ft: Array<U32> = [
        PFACT_MEM_ASSIGNS, 2u32, 0u32, PFACT_ASSIGNS_NO_BARRIER_BIT, 0u32, PFACT_SCOPE_RETURN
    ];
    let pt: Array<U32> = [
        PF_FRAME_CHECK, 0u32, U32_MAX, U32_MAX,
        PF_DISCHARGE, 0u32, 0u32, U32_MAX
    ];
    let cert: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_certify(&pt, &ft, 1u32, &tape, &pside, &cert) || cert[0] != PCHK_OK {
        return 15u32;
    }
    var saw_nb = false;
    var ei = 6u32;
    while ei + PFACT_REC_STRIDE <= cert.length {
        if cert[ei] == PFACT_MEM_ASSIGNS && cert[ei + 2u32] == 0u32 &&
            cert[ei + 3u32] == PFACT_ASSIGNS_NO_BARRIER_BIT && cert[ei + 5u32] == PFACT_SCOPE_RETURN {
            saw_nb = true;
        }
        ei = ei + PFACT_REC_STRIDE;
    }
    if !saw_nb { return 16u32; }
    0u32
}

// 9. Forged PF_FRAME_CHECK with OP_MEM_STORE writing an unassigned pointer parameter -> PCHK_ERR_BAD_FRAME (28)
//    (a) written_mask = 1u32 omits param 1 (rejected on written_mask)
//    (b) written_mask = 3u32 matches param 1 while POB_ASSIGNS only permits param 0 (explicitly exercises assigns_mask)
fn run_c09_forged_frame_unassigned_param() -> U32 {
    let tape = InstructionTape::new();
    let _ = tcb_push_row(&tape, OP_PARAM, 0u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64);
    let p1 = tcb_push_row(&tape, OP_PARAM, 1u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE64);
    let c42 = tcb_push_row(&tape, OP_CONST, 42u32, 0u32, 0u32, 0u32, 0u32, TY_U32);
    let _ = tcb_push_row(&tape, OP_MEM_STORE, p1, c42, 0u32, 4u32, 0u32, TY_UNIT);
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        0u32, POB_ASSIGNS, 0u32, 0u32, PSIDE_PARAM_TAG, 4u32, 0u32, 0u32
    ];
    let pt: Array<U32> = [
        PF_FRAME_CHECK, 0u32, U32_MAX, U32_MAX
    ];
    // (a) written_mask = 1u32 omits param 1
    let ft: Array<U32> = [
        PFACT_MEM_ASSIGNS, 2u32, 1u32, 16u32, 0u32, PFACT_SCOPE_RETURN
    ];
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft, 1u32, &tape, &pside, &err) || err[0] != PCHK_ERR_BAD_FRAME {
        return 17u32;
    }
    // (b) written_mask = 3u32 matches param 1 while POB_ASSIGNS only permits param 0 -> assigns_mask rejection
    let ft_amask: Array<U32> = [
        PFACT_MEM_ASSIGNS, 2u32, 3u32, 16u32, 0u32, PFACT_SCOPE_RETURN
    ];
    let err2: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft_amask, 1u32, &tape, &pside, &err2) || err2[0] != PCHK_ERR_BAD_FRAME {
        return 18u32;
    }
    0u32
}

// 10. Forged PF_FRAME_CHECK claiming PFACT_ASSIGNS_NO_BARRIER_BIT on a function containing OP_MEM_FENCE -> PCHK_ERR_BAD_FRAME (28)
fn run_c10_forged_frame_no_barrier_fence() -> U32 {
    let tape = InstructionTape::new();
    let _ = tcb_push_row(&tape, OP_MEM_FENCE, 0u32, 0u32, 0u32, 0u32, 0u32, TY_UNIT);
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        0u32, POB_ASSIGNS, 0u32, 0u32, 0u32, 0u32, 0u32, PASSIGNS_FLAG_EMPTY
    ];
    let ft: Array<U32> = [
        PFACT_MEM_ASSIGNS, 2u32, 0u32, PFACT_ASSIGNS_NO_BARRIER_BIT, 0u32, PFACT_SCOPE_RETURN
    ];
    let pt: Array<U32> = [
        PF_FRAME_CHECK, 0u32, U32_MAX, U32_MAX
    ];
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft, 1u32, &tape, &pside, &err) || err[0] != PCHK_ERR_BAD_FRAME {
        return 19u32;
    }
    0u32
}

// 11. Forged PF_FRAME_CHECK claiming PFACT_ASSIGNS_NO_BARRIER_BIT with OP_RUNTIME_CALL or OP_SCRATCH_MARK -> PCHK_ERR_BAD_FRAME (28)
fn run_c11_forged_frame_no_barrier_rt_and_scratch() -> U32 {
    let pside: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        0u32, POB_ASSIGNS, 0u32, 0u32, 0u32, 0u32, 0u32, PASSIGNS_FLAG_EMPTY
    ];
    let ft: Array<U32> = [
        PFACT_MEM_ASSIGNS, 2u32, 0u32, PFACT_ASSIGNS_NO_BARRIER_BIT, 0u32, PFACT_SCOPE_RETURN
    ];
    let pt: Array<U32> = [
        PF_FRAME_CHECK, 0u32, U32_MAX, U32_MAX
    ];
    // (a) OP_RUNTIME_CALL (even read-only SVC_MARK)
    let tape_rt = InstructionTape::new();
    let _ = tcb_push_row(&tape_rt, OP_RUNTIME_CALL, SVC_MARK, 0u32, 0u32, 0u32, 0u32, TY_U32);
    let e1: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft, 1u32, &tape_rt, &pside, &e1) || e1[0] != PCHK_ERR_BAD_FRAME {
        return 20u32;
    }
    // (b) OP_SCRATCH_MARK
    let tape_sm = InstructionTape::new();
    let _ = tcb_push_row(&tape_sm, OP_SCRATCH_MARK, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32);
    let e2: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft, 1u32, &tape_sm, &pside, &e2) || e2[0] != PCHK_ERR_BAD_FRAME {
        return 21u32;
    }
    0u32
}

// 12. Forged PF_FRAME_CHECK with out-of-range flags (flags > PFACT_ASSIGNS_FLAGS_MAX):
//     (a) Out-of-range flags in fact_table -> PCHK_ERR_MALFORMED_FACT (15)
//     (b) Out-of-range flags in callee contract in pside -> PCHK_ERR_BAD_FRAME (28)
fn run_c12_forged_frame_oob_flags() -> U32 {
    let tape_ro = InstructionTape::new();
    let _ = tcb_push_row(&tape_ro, OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32);
    let pside_ro: Array<U32> = [
        2u32, 0u32, 1u32, 0u32,
        0u32, POB_ASSIGNS, 0u32, 0u32, 0u32, 0u32, 0u32, PASSIGNS_FLAG_EMPTY
    ];
    let ft_oob: Array<U32> = [
        PFACT_MEM_ASSIGNS, 2u32, 0u32, PFACT_ASSIGNS_FLAGS_MAX + 1u32, 0u32, PFACT_SCOPE_RETURN
    ];
    let pt: Array<U32> = [
        PF_FRAME_CHECK, 0u32, U32_MAX, U32_MAX
    ];
    let e1: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft_oob, 1u32, &tape_ro, &pside_ro, &e1) || e1[0] != PCHK_ERR_MALFORMED_FACT {
        return 22u32;
    }
    // (b) Out-of-range flags in callee 99 contract in pside -> PCHK_ERR_BAD_FRAME (28)
    let tape_call = InstructionTape::new();
    let _ = tcb_push_row(&tape_call, OP_CALL, 99u32, 0u32, 0u32, 0u32, 0u32, TY_UNIT);
    let pside_call_oob: Array<U32> = [
        2u32, 0u32, 1u32, 12u32,
        0u32, POB_ASSIGNS, 0u32, 0u32, 0u32, 0u32, 0u32, PASSIGNS_FLAG_EMPTY,
        99u32, 0u32, PFACT_MEM_ASSIGNS, 99u32, 0u32, PFACT_ASSIGNS_FLAGS_MAX + 1u32, 0u32, PFACT_SCOPE_RETURN
    ];
    let ft_ok: Array<U32> = [
        PFACT_MEM_ASSIGNS, 2u32, 0u32, 0u32, 0u32, PFACT_SCOPE_RETURN
    ];
    let e2: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if proof_check_tape_bound(&pt, &ft_ok, 1u32, &tape_call, &pside_call_oob, &e2) || e2[0] != PCHK_ERR_BAD_FRAME {
        return 23u32;
    }
    0u32
}

export fn main() -> U32 {
    var r = run_c01_valid_ptr_pre_fresh(); if r != 0u32 { return r; }
    r = run_c02_forged_ptr_pre_no_requires(); if r != 0u32 { return r; }
    r = run_c03_forged_ptr_pre_fresh_escalation(); if r != 0u32 { return r; }
    r = run_c04_forged_ptr_split_and_phi(); if r != 0u32 { return r; }
    r = run_c05_valid_ptr_bounds(); if r != 0u32 { return r; }
    r = run_c06_forged_ptr_bounds_oob_and_mode(); if r != 0u32 { return r; }
    r = run_c07_forged_ptr_bounds_kext_premise(); if r != 0u32 { return r; }
    r = run_c08_valid_frame_no_barrier(); if r != 0u32 { return r; }
    r = run_c09_forged_frame_unassigned_param(); if r != 0u32 { return r; }
    r = run_c10_forged_frame_no_barrier_fence(); if r != 0u32 { return r; }
    r = run_c11_forged_frame_no_barrier_rt_and_scratch(); if r != 0u32 { return r; }
    r = run_c12_forged_frame_oob_flags(); if r != 0u32 { return r; }
    0u32
}
"""
    )
    out_cbmc = tmp / "tcb_forged_cbmc_ptr_frame"
    sources_cbmc = _TCB_PROOF_CHECK_SOURCES + [str(harness_cbmc)]
    res_cbmc = run([str(dew_cli), "build", "-o", str(out_cbmc)] + sources_cbmc, check=False)
    if res_cbmc.returncode != 0:
        raise RuntimeError(f"CBMC ptr/frame TCB harness build failed:\n{res_cbmc.stderr}")
    ex_cbmc = run([str(out_cbmc)], check=False)
    if ex_cbmc.returncode != 0:
        raise RuntimeError(
            f"CBMC ptr/frame TCB proof_check test failed with exit {ex_cbmc.returncode}:\n{ex_cbmc.stderr}"
        )
    print(
        "  [ok] CBMC pointer & frame adversarial TCB tests passed "
        "(12/12 cases, 21 subchecks covering PCHK_ERR_BAD_PTR=27 & PCHK_ERR_BAD_FRAME=28 verified)"
    )


def check_cbmc_c_proofs(compiler: Path, dew_cli: Path, tmp: Path) -> None:
    """End-to-end CBMC C99 proof verification, optimizer bridge, negative fail-closed, and Wave 5 regression suite."""
    _ = compiler
    cbmc_dir = tmp / "cbmc_c_proofs"
    cbmc_dir.mkdir(parents=True, exist_ok=True)
    objdump = _objdump_bin()

    # ------------------------------------------------------------------
    # (a) Positive Wave 2-5 fixtures
    # ------------------------------------------------------------------
    f_scalar = ROOT / "fixtures/formal/c_cbmc_scalar.c"
    f_memory = ROOT / "fixtures/formal/c_cbmc_memory.c"
    f_ub = ROOT / "fixtures/formal/c_cbmc_ub.c"
    f_opt = ROOT / "fixtures/formal/c_cbmc_opt.c"
    f_interop_dew = ROOT / "fixtures/formal/c_cbmc_interop_dew.dew"
    f_interop_c = ROOT / "fixtures/formal/c_cbmc_interop_c.c"

    for label, cmd in [
        ("c_cbmc_scalar --prove-only", [str(dew_cli), "cc", "--prove-only", str(f_scalar)]),
        ("c_cbmc_memory --prove-only", [str(dew_cli), "cc", "--prove-only", str(f_memory)]),
        ("c_cbmc_ub --prove-only --prove-c-ub", [str(dew_cli), "cc", "--prove-only", "--prove-c-ub", str(f_ub)]),
        ("c_cbmc_opt --prove-only", [str(dew_cli), "cc", "--prove-only", str(f_opt)]),
        ("c_cbmc_opt --prove-only --prove-c-ub", [str(dew_cli), "cc", "--prove-only", "--prove-c-ub", str(f_opt)]),
    ]:
        r = run(cmd, check=False)
        if r.returncode != 0:
            raise RuntimeError(f"CBMC positive fixture `{label}` failed (rc={r.returncode}):\n{r.stderr}")

    # c_cbmc_opt.c: plain -O2 and --prove -O2 executables both exit 0
    opt_plain = cbmc_dir / "c_cbmc_opt_plain"
    opt_prove = cbmc_dir / "c_cbmc_opt_prove"
    run([str(dew_cli), "cc", "-O2", "-o", str(opt_plain), str(f_opt)])
    run([str(dew_cli), "cc", "-O2", "--prove", "-o", str(opt_prove), str(f_opt)])
    for label, exe in [("c_cbmc_opt -O2", opt_plain), ("c_cbmc_opt -O2 --prove", opt_prove)]:
        ex = run([str(exe)], check=False)
        if ex.returncode != 0:
            raise RuntimeError(f"{label} exited {ex.returncode}:\n{ex.stderr}")

    # c_cbmc_opt.c: --target=x86_64 --os=linux -O2 --prove -c vs -g -c .text byte-identity & disassembly
    opt_rel_o = cbmc_dir / "c_cbmc_opt_rel.o"
    opt_dbg_o = cbmc_dir / "c_cbmc_opt_dbg.o"
    run([str(dew_cli), "cc", "--target=x86_64", "--os=linux", "-O2", "--prove", "-c", "-o", str(opt_rel_o), str(f_opt)])
    run([str(dew_cli), "cc", "--target=x86_64", "--os=linux", "-O2", "--prove", "-g", "-c", "-o", str(opt_dbg_o), str(f_opt)])
    run([_objcopy_bin(), "-O", "binary", "--only-section=.text", str(opt_rel_o), str(cbmc_dir / "opt_rel.text")])
    run([_objcopy_bin(), "-O", "binary", "--only-section=.text", str(opt_dbg_o), str(cbmc_dir / "opt_dbg.text")])
    if (cbmc_dir / "opt_rel.text").read_bytes() != (cbmc_dir / "opt_dbg.text").read_bytes():
        raise RuntimeError("c_cbmc_opt.c: `dew cc -O2 --prove -g -c` .text differs from `dew cc -O2 --prove -c`")

    dis_head = run([objdump, "-d", "-r", "--disassemble-symbols=dw_checked_head_u32", str(opt_rel_o)]).stdout
    if "<dw_checked_head_u32>:" not in dis_head:
        raise RuntimeError(f"missing dw_checked_head_u32 in {opt_rel_o}")
    if "assert_fail" in dis_head:
        raise RuntimeError(f"expected 0 assert_fail calls in dw_checked_head_u32:\n{dis_head}")
    dis_pub = run([objdump, "-d", "-r", "--disassemble-symbols=dw_pub_guarded_read", str(opt_rel_o)]).stdout
    if "<dw_pub_guarded_read>:" not in dis_pub:
        raise RuntimeError(f"missing dw_pub_guarded_read in {opt_rel_o}")
    if not (re.search(r"\btest[ql]?\b", dis_pub) and re.search(r"\bj(e|ne|z|nz)\b", dis_pub)):
        raise RuntimeError(f"expected dw_pub_guarded_read to keep null check (test + branch):\n{dis_pub}")

    # c_cbmc_interop_dew.dew + c_cbmc_interop_c.c: host plain & --prove execution parity + portable x86-64 ELF trap drop check
    interop_plain = cbmc_dir / "c_cbmc_interop_plain"
    interop_prove = cbmc_dir / "c_cbmc_interop_prove"
    run([str(dew_cli), "build", "-o", str(interop_plain), str(f_interop_dew), str(f_interop_c)])
    run([str(dew_cli), "build", "--prove", "-o", str(interop_prove), str(f_interop_dew), str(f_interop_c)])
    for label, exe in [("c_cbmc_interop plain", interop_plain), ("c_cbmc_interop --prove", interop_prove)]:
        ex = run([str(exe)], check=False)
        if ex.returncode != 0:
            raise RuntimeError(f"{label} exited {ex.returncode}:\n{ex.stderr}")

    interop_x86_plain = cbmc_dir / "c_cbmc_interop_x86_plain"
    interop_x86_prove = cbmc_dir / "c_cbmc_interop_x86_prove"
    run([str(dew_cli), "build", "--target=x86_64", "--os=linux", "-o", str(interop_x86_plain), str(f_interop_dew), str(f_interop_c)])
    run([str(dew_cli), "build", "--target=x86_64", "--os=linux", "--prove", "-o", str(interop_x86_prove), str(f_interop_dew), str(f_interop_c)])
    dis_ip = run([objdump, "-d", str(interop_x86_plain)]).stdout
    dis_iv = run([objdump, "-d", str(interop_x86_prove)]).stdout
    plain_traps = len(re.findall(r"callq?\s+\S+\s+<dd_numeric_trap>", dis_ip))
    prove_traps = len(re.findall(r"callq?\s+\S+\s+<dd_numeric_trap>", dis_iv))
    if plain_traps == 0 or prove_traps != 0:
        raise RuntimeError(
            f"expected dd_numeric_trap calls to drop (>0 -> 0) in c_cbmc_interop "
            f"(plain={plain_traps}, prove={prove_traps})"
        )
    trap_summary = f"dd_numeric_trap={plain_traps}->{prove_traps}"

    # ------------------------------------------------------------------
    # (b) Negative fail-closed / CEX tests (expect exit 4 + diagnostic)
    # ------------------------------------------------------------------
    neg_cases = [
        (
            "neg_scalar_assert",
            ["--prove-only"],
            "#include <cprover.h>\n"
            "#include <stdint.h>\n"
            "uint32_t bad_scalar(uint32_t x)\n"
            "__CPROVER_requires(x <= 10u)\n"
            "{\n"
            '    __CPROVER_assert(x < 5u, "x must be < 5");\n'
            "    return x;\n"
            "}\n"
            "int main(void) { return (int)bad_scalar(2u); }\n",
            ["[REFUTED]", "prove"],
        ),
        (
            "neg_mem_bounds",
            ["--prove-only", "--prove-c-ub"],
            "#include <cprover.h>\n"
            "#include <stdint.h>\n"
            "uint8_t bad_oob(const uint8_t *buf)\n"
            "__CPROVER_requires(buf != (const uint8_t *)0 && __CPROVER_r_ok(buf, 4UL))\n"
            "{\n"
            "    return buf[4];\n"
            "}\n"
            "int main(void) { uint8_t a[8] = {0}; return bad_oob(a); }\n",
            ["ptr-bounds"],
        ),
        (
            "neg_overlap_memcpy",
            ["--prove-only", "--prove-c-ub"],
            "#include <cprover.h>\n"
            "#include <stdint.h>\n"
            "#include <string.h>\n"
            "void bad_overlap(uint8_t *buf)\n"
            "__CPROVER_requires(buf != (uint8_t *)0 && __CPROVER_w_ok(buf, 256UL))\n"
            "{\n"
            "    memcpy(buf + 16, buf, 128UL);\n"
            "}\n"
            "int main(void) { uint8_t a[256] = {0}; bad_overlap(a); return 0; }\n",
            ["[REFUTED]", "ptr-bounds"],
        ),
        (
            "neg_ub_null_deref",
            ["--prove-only", "--prove-c-ub"],
            "#include <cprover.h>\n"
            "#include <stdint.h>\n"
            "uint32_t bad_null(const uint32_t *p) { return *p; }\n"
            "int main(void) { uint32_t x = 1u; return (int)bad_null(&x); }\n",
            ["[REFUTED]", "ptr-bounds"],
        ),
        (
            "neg_ub_sadd_overflow",
            ["--prove-only", "--prove-c-ub"],
            "#include <cprover.h>\n"
            "#include <stdint.h>\n"
            "int32_t bad_sadd(int32_t a, int32_t b) { return a + b; }\n"
            "int main(void) { return bad_sadd(1, 2); }\n",
            ["[REFUTED]", "no-overflow"],
        ),
        (
            "neg_ub_int_min_div_neg1",
            ["--prove-only", "--prove-c-ub"],
            "#include <cprover.h>\n"
            "#include <stdint.h>\n"
            "int32_t bad_sdiv(int32_t a, int32_t b)\n"
            "__CPROVER_requires(b != 0)\n"
            "{\n"
            "    return a / b;\n"
            "}\n"
            "int main(void) { return bad_sdiv(10, 2); }\n",
            ["[REFUTED]", "div-zero"],
        ),
        (
            "neg_ub_shift_ge32",
            ["--prove-only", "--prove-c-ub"],
            "#include <cprover.h>\n"
            "#include <stdint.h>\n"
            "uint32_t bad_shl(uint32_t x, uint32_t s) { return x << s; }\n"
            "int main(void) { return (int)bad_shl(1u, 2u); }\n",
            ["[REFUTED]", "no-overflow"],
        ),
        (
            "neg_strict_assume_non_harness",
            ["--prove-only", "--prove-strict"],
            "#include <cprover.h>\n"
            "#include <stdint.h>\n"
            "uint32_t bad_assume(uint32_t x) {\n"
            "    __CPROVER_assume(x < 10u);\n"
            '    __CPROVER_assert(x < 10u, "assumed");\n'
            "    return x;\n"
            "}\n"
            "int main(void) {\n"
            "    uint32_t r = bad_assume(1u);\n"
            '    __CPROVER_assert(r < 10u, "ok");\n'
            "    return 0;\n"
            "}\n",
            ["assume (forbidden under --prove-strict)"],
        ),
    ]
    for name, flags, src, expected_toks in neg_cases:
        c_path = cbmc_dir / f"{name}.c"
        c_path.write_text(src, encoding="utf-8")
        r = run([str(dew_cli), "cc"] + flags + [str(c_path)], check=False)
        if r.returncode != 4:
            raise RuntimeError(
                f"CBMC negative case `{name}` expected exit 4, got {r.returncode}:\n"
                f"stdout={r.stdout}\nstderr={r.stderr}"
            )
        for tok in expected_toks:
            if tok not in r.stderr:
                raise RuntimeError(f"CBMC negative case `{name}` missing {tok!r} in stderr:\n{r.stderr}")

    # ------------------------------------------------------------------
    # (c) Wave 5 Soundness Regressions
    # ------------------------------------------------------------------
    # 1. alias_miscompile: static fn so PBRIDGE_OPT_ALLOW_PARAM_PRE engages Pass D MEM_FLAG_RESTRICT;
    #    p + ((q - p) << 0) with two __CPROVER_is_fresh params MUST NOT elide reload of *q (returns 42u),
    #    while companion static store_load_fresh & store_load_fresh_idx prove Pass D + mem2reg CSE both
    #    unindexed (*src/*dst) and scaled indexed (src[i]/dst[i]) fresh accesses to 1 load.
    reg_alias_c = cbmc_dir / "reg_alias_miscompile.c"
    reg_alias_c.write_text(
        "#include <cprover.h>\n"
        "#include <stdint.h>\n"
        "#include <stddef.h>\n"
        "static uint32_t store_load_fresh(uint32_t *dst, const uint32_t *src)\n"
        "__CPROVER_requires(dst != NULL && __CPROVER_is_fresh(dst, 4UL))\n"
        "__CPROVER_requires(src != NULL && __CPROVER_r_ok(src, 4UL))\n"
        "__CPROVER_assigns(__CPROVER_object_whole(dst))\n"
        "{\n"
        "    uint32_t x = *src;\n"
        "    *dst = x + 1u;\n"
        "    return x + *src;\n"
        "}\n"
        "static uint32_t store_load_fresh_idx(uint32_t *dst, const uint32_t *src, uint32_t i)\n"
        "__CPROVER_requires(dst != NULL && __CPROVER_is_fresh(dst, 64UL))\n"
        "__CPROVER_requires(src != NULL && __CPROVER_r_ok(src, 64UL))\n"
        "__CPROVER_requires(i < 16u)\n"
        "{\n"
        "    uint32_t x = src[i];\n"
        "    dst[i] = x + 1u;\n"
        "    return x + src[i];\n"
        "}\n"
        "static uint32_t alias_miscompile(uint32_t *p, uint32_t *q, uint32_t n)\n"
        "__CPROVER_requires(p != NULL && __CPROVER_is_fresh(p, 4UL))\n"
        "__CPROVER_requires(q != NULL && __CPROVER_is_fresh(q, 4UL))\n"
        "__CPROVER_requires(n <= 10u)\n"
        "{\n"
        "    uint32_t v = *q;\n"
        "    uint32_t *r = p + ((q - p) << 0);\n"
        "    *r = v + 1u;\n"
        "    uint32_t out = *q;\n"
        "    if (n > 0u) {\n"
        "        return out + alias_miscompile(p, q, n - 1u);\n"
        "    }\n"
        "    return out;\n"
        "}\n"
        "static uint32_t int2ptr_off(uint32_t *p, uint32_t *q, uint64_t delta, uint32_t n)\n"
        "__CPROVER_requires(p != NULL && __CPROVER_is_fresh(p, 4UL))\n"
        "__CPROVER_requires(q != NULL && __CPROVER_is_fresh(q, 4UL))\n"
        "__CPROVER_requires(n <= 10u)\n"
        "{\n"
        "    uint32_t v = *q;\n"
        "    uint32_t *r = (uint32_t *)((uintptr_t)p + delta);\n"
        "    *r = v + 1u;\n"
        "    uint32_t out = *q;\n"
        "    if (n > 0u) {\n"
        "        return out + int2ptr_off(p, q, delta, n - 1u);\n"
        "    }\n"
        "    return out;\n"
        "}\n"
        "static uint32_t int2ptr_const(uint32_t *p, uint32_t *q, uint32_t n)\n"
        "__CPROVER_requires(p != NULL && __CPROVER_is_fresh(p, 4UL))\n"
        "__CPROVER_requires(q != NULL && __CPROVER_is_fresh(q, 4UL))\n"
        "__CPROVER_requires(n <= 10u)\n"
        "{\n"
        "    uint32_t v = *q;\n"
        "    uint32_t *r = (uint32_t *)((uintptr_t)p + 4UL);\n"
        "    *r = v + 1u;\n"
        "    uint32_t out = *q;\n"
        "    if (n > 0u) {\n"
        "        return out + int2ptr_const(p, q, n - 1u);\n"
        "    }\n"
        "    return out;\n"
        "}\n"
        "int main(void) {\n"
        "    uint32_t a = 10u, b = 41u;\n"
        "    uint32_t dst_arr[16], src_arr[16];\n"
        "    for (uint32_t k = 0u; k < 16u; k++) { dst_arr[k] = 0u; src_arr[k] = k + 20u; }\n"
        "    uint32_t s = store_load_fresh(&a, &b);\n"
        "    uint32_t si = store_load_fresh_idx(dst_arr, src_arr, 3u);\n"
        "    uint32_t res = alias_miscompile(&a, &b, 0u);\n"
        "    uint64_t delta = (uint64_t)((uintptr_t)&b - (uintptr_t)&a);\n"
        "    uint32_t i2p = int2ptr_off(&a, &b, delta, 0u);\n"
        "    uint32_t keep = (a == 99999u) ? int2ptr_const(&a, &b, 0u) : 0u;\n"
        "    return (s == 82u && a == 42u && si == 46u && dst_arr[3] == 24u && res == 42u && i2p == 43u && b == 43u && keep == 0u) ? 0 : 1;\n"
        "}\n",
        encoding="utf-8",
    )
    reg_alias_o = cbmc_dir / "reg_alias_miscompile.o"
    run([str(dew_cli), "cc", "--target=x86_64", "--os=linux", "-O2", "--prove", "-c", "-o", str(reg_alias_o), str(reg_alias_c)])
    dis_slf = run([objdump, "-d", "--disassemble-symbols=dw_store_load_fresh", str(reg_alias_o)]).stdout
    if "<dw_store_load_fresh>:" not in dis_slf:
        raise RuntimeError(f"missing dw_store_load_fresh in {reg_alias_o}")
    slf_loads = re.findall(r"\bmovl\s+\(%[^)]+\),\s*%", dis_slf)
    if len(slf_loads) != 1:
        raise RuntimeError(
            f"expected Pass D MEM_FLAG_RESTRICT to CSE dw_store_load_fresh to 1 load, got {len(slf_loads)}:\n{dis_slf}"
        )
    dis_slfi = run([objdump, "-d", "--disassemble-symbols=dw_store_load_fresh_idx", str(reg_alias_o)]).stdout
    if "<dw_store_load_fresh_idx>:" not in dis_slfi:
        raise RuntimeError(f"missing dw_store_load_fresh_idx in {reg_alias_o}")
    slfi_loads = re.findall(r"\bmovl\s+\(%[^)]+\),\s*%", dis_slfi)
    if len(slfi_loads) != 1:
        raise RuntimeError(
            f"expected Pass D + mem2reg to CSE scaled dw_store_load_fresh_idx to 1 load, got {len(slfi_loads)}:\n{dis_slfi}"
        )
    for sym in ("dw_alias_miscompile", "dw_int2ptr_off", "dw_int2ptr_const"):
        dis_a = run([objdump, "-d", f"--disassemble-symbols={sym}", str(reg_alias_o)]).stdout
        if f"<{sym}>:" not in dis_a:
            raise RuntimeError(f"expected out-of-line {sym} symbol in {reg_alias_o}")
        a_loads = re.findall(r"\bmovl\s+\(%[^)]+\),\s*%", dis_a)
        if len(a_loads) < 2:
            raise RuntimeError(
                f"expected {sym} to keep *q reload (>=2 loads), got {len(a_loads)}:\n{dis_a}"
            )
    reg_alias_bin = cbmc_dir / "reg_alias_miscompile"
    run([str(dew_cli), "cc", "-O2", "--prove", "-o", str(reg_alias_bin), str(reg_alias_c)])
    ex_alias = run([str(reg_alias_bin)], check=False)
    if ex_alias.returncode != 0:
        raise RuntimeError(f"Wave 5 alias_miscompile regression failed (rc={ex_alias.returncode}):\n{ex_alias.stderr}")

    # 2. sum_after_check: loop calling diverging __CPROVER_assigns() check_ptr(p) before *p
    #    must NOT hoist *p above check_ptr(p). Verified both via portable x86-64 ELF disassembly
    #    (callq <dw_check_ptr> precedes first movl (%...)) and host runtime timeout (no SIGSEGV).
    reg_sum_c = cbmc_dir / "reg_sum_after_check.c"
    reg_sum_c.write_text(
        "#include <cprover.h>\n"
        "#include <stdint.h>\n"
        "#include <stddef.h>\n"
        "static uint32_t check_ptr(const uint32_t *p, uint32_t k)\n"
        "__CPROVER_assigns()\n"
        "{\n"
        "    uint32_t spin = 0u;\n"
        "    while (p == NULL) {\n"
        "        for (uint32_t j = 0u; j < (k & 3u) + 1u; j++) { spin = spin + 1u; }\n"
        "        for (uint32_t j = 0u; j < (k & 3u) + 1u; j++) { spin = spin + 1u; }\n"
        "        if (spin >= 0x7ffffff0u) { spin = 0u; }\n"
        "    }\n"
        "    return spin;\n"
        "}\n"
        "static uint32_t sum_after_check(const uint32_t *p, uint32_t n)\n"
        "__CPROVER_requires(n >= 1u && n <= 16u)\n"
        "__CPROVER_assigns()\n"
        "{\n"
        "    uint32_t acc = 0u;\n"
        "    for (uint32_t i = 0u; i < n; i++)\n"
        "    __CPROVER_loop_invariant(i <= n)\n"
        "    __CPROVER_decreases(n - i)\n"
        "    {\n"
        "        acc += check_ptr(p, i);\n"
        "        acc += *p;\n"
        "    }\n"
        "    return acc;\n"
        "}\n"
        "int main(void) {\n"
        "    uint32_t x = 7u;\n"
        "    if (sum_after_check(&x, 3u) != 21u) return 2;\n"
        "    return (int)sum_after_check(NULL, 3u);\n"
        "}\n",
        encoding="utf-8",
    )
    reg_sum_o = cbmc_dir / "reg_sum_after_check.o"
    run([str(dew_cli), "cc", "--target=x86_64", "--os=linux", "-O2", "--prove", "-c", "-o", str(reg_sum_o), str(reg_sum_c)])
    dis_sum = run([objdump, "-d", "-r", "--disassemble-symbols=dw_sum_after_check", str(reg_sum_o)]).stdout
    if "<dw_sum_after_check>:" not in dis_sum:
        raise RuntimeError(f"missing dw_sum_after_check in {reg_sum_o}")
    call_addr = None
    load_addr = None
    for line in dis_sum.splitlines():
        m_call = re.match(r"^\s*([0-9a-fA-F]+):.*\bcallq?\b.*<dw_check_ptr>", line)
        if m_call and call_addr is None:
            call_addr = int(m_call.group(1), 16)
        m_load = re.match(r"^\s*([0-9a-fA-F]+):.*\bmovl?\s+\(%", line)
        if m_load and load_addr is None:
            load_addr = int(m_load.group(1), 16)
    if call_addr is None or load_addr is None or call_addr >= load_addr:
        raise RuntimeError(
            f"expected callq <dw_check_ptr> before first movl (%...) in dw_sum_after_check "
            f"(call_addr={call_addr}, load_addr={load_addr}):\n{dis_sum}"
        )
    reg_sum_bin = cbmc_dir / "reg_sum_after_check"
    run([str(dew_cli), "cc", "-O2", "--prove", "-o", str(reg_sum_bin), str(reg_sum_c)])
    try:
        ex_sum = subprocess.run(
            [str(reg_sum_bin)],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=0.5,
            check=False,
        )
        raise RuntimeError(
            f"Wave 5 sum_after_check regression expected timeout in check_ptr(NULL), "
            f"but exited with rc={ex_sum.returncode} (SIGSEGV indicates hoisted *NULL load)"
        )
    except subprocess.TimeoutExpired:
        pass

    # 3. wasm32-wasi Public C ABI guardrail: pub_read keeps usize.cmp.eq, static_read folds to bool.const false
    reg_wasm_c = cbmc_dir / "reg_wasm_public_abi.c"
    reg_wasm_c.write_text(
        "int pub_read(const int *p)\n"
        "__CPROVER_requires(p != 0 && __CPROVER_r_ok(p, 4))\n"
        "__CPROVER_assigns()\n"
        "{\n"
        "    if (p == 0) return -1;\n"
        "    return *p;\n"
        "}\n"
        "static int static_read(const int *p)\n"
        "__CPROVER_requires(p != 0 && __CPROVER_r_ok(p, 4))\n"
        "__CPROVER_assigns()\n"
        "{\n"
        "    if (p == 0) return -1;\n"
        "    return *p;\n"
        "}\n"
        "int main(void) {\n"
        "    int x = 7;\n"
        "    return (pub_read(&x) == 7 && static_read(&x) == 7) ? 0 : 1;\n"
        "}\n",
        encoding="utf-8",
    )
    ir_wasm = run([str(dew_cli), "dump", "ir", "--target=wasm32-wasi", "--prove", str(reg_wasm_c)]).stdout
    m_pub = re.search(r"func pub_read:\n(.*?)(?=\nfunc |\Z)", ir_wasm, re.S)
    m_static = re.search(r"func static_read:\n(.*?)(?=\nfunc |\Z)", ir_wasm, re.S)
    if not m_pub or not m_static:
        raise RuntimeError(f"missing pub_read/static_read in wasm32-wasi IR:\n{ir_wasm}")
    if "usize.cmp.eq" not in m_pub.group(1):
        raise RuntimeError(f"expected pub_read to preserve usize.cmp.eq on wasm32-wasi:\n{m_pub.group(1)}")
    if "bool.const false" not in m_static.group(1) or "usize.cmp.eq" in m_static.group(1):
        raise RuntimeError(
            f"expected static_read to fold null check to bool.const false on wasm32-wasi:\n{m_static.group(1)}"
        )

    print(
        f"  [ok] CBMC C99 proof suite passed "
        f"(5 positive fixtures + -g .text byte-identical + {trap_summary}, "
        f"{len(neg_cases)}/{len(neg_cases)} negative fail-closed, 3/3 Wave 5 soundness regressions)"
    )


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
    sec_rel = run([_objcopy_bin(), "-O", "binary", "--only-section=.text", str(obj_rel), str(tmp / "rel.text")])
    sec_dbg = run([_objcopy_bin(), "-O", "binary", "--only-section=.text", str(obj_dbg), str(tmp / "dbg.text")])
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
        "fn clamp_add(a: U32, b: U32) -> U32 {\n"
        "    var i = 0u32;\n"
        "    while i < 4u32 { i = i + 1u32; }\n"
        "    a + b + i\n"
        "}\n"
        "export fn main() -> U32 { clamp_add(10u32, 20u32) }\n"
    )
    annotated.write_text(
        "spec fn helper_spec(x: U32) -> U32 { x + 1u32 }\n"
        "lemma helper_lemma(x: U32) { requires x <= 3u32; prove helper_spec(x) <= 4u32; by bmc(4) }\n"
        "fn clamp_add(a: U32, b: U32) -> U32 {\n"
        "    requires a <= 100u32\n"
        "    requires b <= 100u32\n"
        "    returns(t => t <= 204u32)\n"
        "    var i = 0u32;\n"
        "    while i < 4u32 {\n"
        "        invariant i <= 4u32\n"
        "        decreases 4u32 - i\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    prove i == 4u32\n"
        "    proof { prove a <= 100u32 }\n"
        "    a + b + i\n"
        "}\n"
        "proof \"flag-off skipped\" { prove clamp_add(1u32, 2u32) == 7u32 }\n"
        "export fn main() -> U32 { clamp_add(10u32, 20u32) }\n"
    )
    for target_args in ([], ["--target=x86_64"]):
        o1 = subprocess.run([str(compiler)] + target_args + [str(plain)], stdout=subprocess.PIPE, check=True).stdout
        o2 = subprocess.run([str(compiler)] + target_args + [str(annotated)], stdout=subprocess.PIPE, check=True).stdout
        if o1 != o2:
            raise RuntimeError(f"flag-off byte-identity failed for target_args={target_args}")

    # Also verify self_host/ compiles byte-identically with vs without language_soundness.dew when --prove is off
    sh_manifest = ROOT / "self_host/sources.txt"
    sh_rel = [l.strip() for l in sh_manifest.read_text().splitlines() if l.strip() and not l.strip().startswith("#")]
    sh_all = [str(ROOT / "self_host" / r) for r in sh_rel]
    sh_without = [str(ROOT / "self_host" / r) for r in sh_rel if r != "20_midend/language_soundness.dew"]
    for target_args in ([], ["--target=x86_64"]):
        s1 = subprocess.run([str(compiler), "--opt=release"] + target_args + sh_all, stdout=subprocess.PIPE, check=True).stdout
        s2 = subprocess.run([str(compiler), "--opt=release"] + target_args + sh_without, stdout=subprocess.PIPE, check=True).stdout
        if s1 != s2:
            raise RuntimeError(f"self_host flag-off byte-identity (with vs without language_soundness.dew) failed for {target_args}")
    print("  [ok] flag-off byte-identity verified (wasm32 + x86_64, unit + self_host/language_soundness.dew)")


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
            ["[REFUTED]", "prove", "  trace:"],
        ),
        (
            "bad_refuted_interval_trace",
            "fn bad_iv(x: U32) -> U32 {\n"
            "    requires x <= 5u32\n"
            "    prove x >= 10u32\n"
            "    x\n"
            "}\n"
            "export fn main() -> U32 { bad_iv(0u32) }\n",
            ["[REFUTED]", "prove", "  trace:"],
        ),
        (
            "undecided_goal_trace",
            "fn undec_g(x: U32, y: U32, z: U32) -> U32 {\n"
            "    prove x + y == z\n"
            "    x\n"
            "}\n"
            "export fn main() -> U32 { undec_g(1u32, 2u32, 3u32) }\n",
            ["[UNDECIDED]", "prove", "  trace:"],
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


def check_prover_regressions(compiler: Path, dew_cli: Path, tmp: Path) -> None:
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
    if res_m.returncode != 4 or "[REFUTED]" not in res_m.stderr:
        raise RuntimeError(f"multi-return soundness case expected exit 4 + [REFUTED], got {res_m.returncode}:\n{res_m.stderr}")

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

    # Regressions for prover fixes discovered during 10-agent CLI verification:
    #   1. Signed I32 negative-bound returns(r => r >= -1 && r <= 1)
    #   2. by bmc(N) filtering against relational & predicate requires + no-hang on unbounded 2-arg
    #   3. let-bound spec fn calls inside lemma ... by bmc(N)
    #   4. Inlined U64/U32 % (OP_GUARD_ZERO) inside mini-tape proof evaluation
    #   5. 2-arm short-circuit diamond loop invariant refinement
    pos_cli_fixes = tmp / "prover_pos_cli_fixes.dew"
    pos_cli_fixes.write_text(
        """
fn cmp_i32(a: U32, b: U32) -> I32 {
    returns(r => r >= -1 && r <= 1)
    if a < b { return -1; }
    if a > b { return 1; }
    0
}

fn is_hex_u32(b: U32) -> Bool {
    (b >= 48u32 && b <= 57u32) || (b >= 97u32 && b <= 102u32)
}

fn hex_val_u32(b: U32) -> U32 {
    if b >= 48u32 && b <= 57u32 { return b - 48u32; }
    b - 87u32
}

lemma bmc_predicate_requires(b: U32) {
    requires b <= 127u32 && is_hex_u32(b)
    prove hex_val_u32(b) < 16u32
    by bmc(128)
}

fn xor_nonzero(cur: U32, total: U32) -> U32 { total ^ cur }

lemma bmc_relational_requires(cur: U32, total: U32) {
    requires cur < total && total <= 15u32
    prove xor_nonzero(cur, total) != 0u32
    by bmc(256)
}

spec fn tag_ws(spaces: U32) -> U32 { 2147483648u32 | spaces }

lemma let_spec_in_lemma(spaces: U32) {
    requires spaces < 128u32
    let t = tag_ws(spaces);
    prove (t & 127u32) == spaces
    by bmc(128)
}

fn rem64_inline(a: U64, b: U64) -> U64 { a % b }
fn rem32_inline(a: U32, b: U32) -> U32 { a % b }
fn div_i64_checked(a: I64, b: I64) -> I64 { a / b }
fn rem_i64_checked(a: I64, b: I64) -> I64 { a % b }

proof "inlined u64/u32 rem with guard.zero and i64 div-overflow width precision" {
    prove rem64_inline(100u64, 100u64) == 0u64
    prove rem64_inline(101u64, 100u64) == 1u64
    prove rem32_inline(100u32, 100u32) == 0u32
    // 0x8000_0000i64 / 0xFFFF_FFFFi64 is +2^31 / +(2^32 - 1) == 0i64 (NOT I32_MIN / -1!)
    prove div_i64_checked(2147483648i64, 4294967295i64) == 0i64
    // I64_MIN % -1i64 == 0i64 (never traps)
    prove rem_i64_checked(-9223372036854775807i64 - 1i64, -1i64) == 0i64
}

fn diamond_loop_inv(pos: U32, end: U32, a: U32, b: U32) -> U32 {
    if end < pos { return 0u32; }
    var sum = 0u32;
    if end - pos >= 2u32 && a == 1u32 && b == 2u32 {
        var k = pos;
        while k < end {
            invariant k <= end
            decreases end - k
            sum = sum + 1u32;
            k = k + 1u32;
        }
    }
    sum
}

fn w3_bit_mask_exact(x: U32) -> Bool {
    let bit = x & 8u32;
    if bit == 0u32 { return false; }
    prove bit == 8u32;
    true
}

fn w3_bit_mask_multibit(x: U32) -> U32 {
    let m = x & 12u32;
    if m == 0u32 { return 0u32; }
    prove m >= 4u32 && m <= 12u32;
    m
}

fn w3_total_leaf_inc(x: U32) -> U32 {
    returns(r => r >= 1u32 && r <= 16u32)
    (x & 15u32) + 1u32
}

fn w3_pside_survives_rooted_liveness(a: U32) -> U32 {
    let p = u32_pair(a, 0u32);
    prove u32_low(p) == a && u32_high(p) == 0u32;
    w3_total_leaf_inc(a)
}

fn w4_pinned_prove_after_early_return(expected: U32, ty: U32) -> U32 {
    if expected != 0u32 {
        if ty != expected {
            return 1u32;
        }
        prove ty == expected;
    }
    0u32
}

export fn main() -> U32 {
    let _ = cmp_i32(1u32, 2u32);
    let _ = w3_bit_mask_exact(8u32);
    let _ = w3_bit_mask_multibit(12u32);
    let _ = w3_pside_survives_rooted_liveness(5u32);
    let _ = w4_pinned_prove_after_early_return(5u32, 5u32);
    diamond_loop_inv(0u32, 4u32, 1u32, 2u32)
}
"""
    )
    r_fixes = subprocess.run(
        [str(compiler), "--prove-only", str(pos_cli_fixes)],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=15,
        check=False,
    )
    if r_fixes.returncode != 0 or r_fixes.stdout:
        raise RuntimeError(f"CLI prover-fix positive suite failed (rc={r_fixes.returncode}):\n{r_fixes.stderr}")

    neg_cases = [
        ("w4_pinned_prove_inverted_bad", "[REFUTED]", """
fn bad_inverted_anchor(expected: U32, ty: U32) -> U32 {
    if expected != 0u32 {
        if ty != expected {
            return 1u32;
        }
        prove ty != expected;
    }
    0u32
}
export fn main() -> U32 { bad_inverted_anchor(5u32, 5u32) }
"""),
        ("signed_i32_bad", "[REFUTED]", """
fn cmp_bad(a: U32, b: U32) -> I32 {
    returns(r => r >= 0 && r <= 1)
    if a < b { return -1; }
    1
}
export fn main() -> U32 { 0u32 }
"""),
        ("bmc_rel_bad", "[REFUTED]", """
fn xor_nonzero(cur: U32, total: U32) -> U32 { total ^ cur }
lemma bad_rel(cur: U32, total: U32) {
    requires cur <= total && total <= 15u32
    prove xor_nonzero(cur, total) != 0u32
    by bmc(256)
}
export fn main() -> U32 { 0u32 }
"""),
        ("bmc_unbounded_no_hang", "[UNDECIDED]", """
fn xor_nonzero(cur: U32, total: U32) -> U32 { total ^ cur }
lemma unbounded(cur: U32, total: U32) {
    requires cur < total
    prove xor_nonzero(cur, total) != 0u32
    by bmc(256)
}
export fn main() -> U32 { 0u32 }
"""),
        ("bmc_vacuous_unsat_requires", "[UNDECIDED]", """
lemma vacuous_bmc(x: U32) {
    requires x <= 10u32 && (x & 1u32) == 2u32
    prove x == 5u32
    by bmc(16)
}
export fn main() -> U32 { 0u32 }
"""),
        ("requires_negated_cmp", "[UNDECIDED]", """
fn neg_req(x: U32) -> U32 {
    requires (x < 10u32) == false
    prove x < 10u32
    x
}
export fn main() -> U32 { 0u32 }
"""),
        ("requires_or_disjunction", "[UNDECIDED]", """
fn or_req(x: U32) -> U32 {
    requires x < 10u32 || x > 20u32
    prove x < 10u32
    x
}
export fn main() -> U32 { 0u32 }
"""),
        ("branch_local_prove_no_leak", "[UNDECIDED]", """
fn branch_leak(x: U32) -> U32 {
    if x > 0u32 {
        prove x >= 1u32
    }
    prove x >= 1u32
    x
}
export fn main() -> U32 { 0u32 }
"""),
        ("signed_lt_no_unsigned_rel_leak", "[UNDECIDED]", """
fn signed_rel_leak(a: I32, b: I32) -> I32 {
    if a < b {
        prove u32_from_i32_bits(a) < u32_from_i32_bits(b)
    }
    a
}
export fn main() -> U32 { 0u32 }
"""),
        ("let_spec_bad", "[REFUTED]", """
spec fn tag_ws(spaces: U32) -> U32 { 2147483648u32 | spaces }
lemma bad_let(spaces: U32) {
    requires spaces < 128u32
    let t = tag_ws(spaces);
    prove (t & 63u32) == spaces
    by bmc(128)
}
export fn main() -> U32 { 0u32 }
"""),
        ("rem64_div_zero", "[REFUTED]", """
fn rem64_inline(a: U64, b: U64) -> U64 { a % b }
proof "rem_zero" { prove rem64_inline(100u64, 0u64) == 0u64 }
export fn main() -> U32 { 0u32 }
"""),
        ("div_i64_min_neg1_trap", "[REFUTED]", """
fn div_i64_checked(a: I64, b: I64) -> I64 { a / b }
proof "i64_min_div_neg1" { prove div_i64_checked(-9223372036854775807i64 - 1i64, -1i64) == 0i64 }
export fn main() -> U32 { 0u32 }
"""),
        ("div_i8_min_neg1_trap", "[REFUTED]", """
fn div_i8_checked(a: I8, b: I8) -> I8 { a / b }
proof "i8_min_div_neg1" { prove div_i8_checked(-128i8, -1i8) == 0i8 }
export fn main() -> U32 { 0u32 }
"""),
        ("div_i16_min_neg1_trap", "[REFUTED]", """
fn div_i16_checked(a: I16, b: I16) -> I16 { a / b }
proof "i16_min_div_neg1" { prove div_i16_checked(-32768i16, -1i16) == 0i16 }
export fn main() -> U32 { 0u32 }
"""),
        ("pabs_tighten_u_phi_signed", "[REFUTED]", """
fn phi_boom(c: Bool) -> I32 {
    let y: I32 = if c { 1 } else { -1 };
    prove y == 1
    y
}
export fn main() -> U32 { 0u32 }
"""),
        ("pabs_tighten_u_ne0_signed", "[UNDECIDED]", """
fn ne0_boom(b: I32) -> I32 {
    requires b != 0
    prove b > 0
    b
}
export fn main() -> U32 { 0u32 }
"""),
        ("pabs_isize_not_nonneg", "[UNDECIDED]", """
fn isize_boom(b: ISize) -> ISize {
    prove b >= 0isize
    b
}
export fn main() -> U32 { 0u32 }
"""),
        ("pabs_u32_from_u8_cast_width", "[UNDECIDED]", """
fn cast_boom(b: U32) -> I32 {
    let d = i32_from_u32_bits(b);
    prove d <= 255
    d
}
export fn main() -> U32 { 0u32 }
"""),
        ("pabs_u8_shr_imm_row_bug", "[REFUTED]", """
fn shr_u8_boom(x: U8) -> U8 {
    requires x == 200u8
    let y = x / 2u8;
    prove y < 10u8
    y
}
export fn main() -> U32 { 0u32 }
"""),
        ("pabs_mini_shr32_overflow", "[REFUTED]", """
fn shr32_boom(x: U32) -> U32 {
    requires x == 100u32
    prove (x >> 32u32) == 0u32
    x
}
export fn main() -> U32 { 0u32 }
"""),
        ("pabs_dead_let_assume", "[UNDECIDED]", """
fn dead_let_assume(x: U32) -> U32 {
    proof {
        let _unused = x == 5u32;
        assume true;
    }
    prove x == 5u32
    x
}
export fn main() -> U32 { 0u32 }
"""),
        ("pdrv_retro_assume", "[UNDECIDED]", """
fn retro_assume(b: U32) -> U32 {
    prove b > 0u32
    assume b > 0u32
    b
}
export fn main() -> U32 { 0u32 }
"""),
        ("pdrv_u64_bmc_no_truncate", "[UNDECIDED]", """
lemma u64_bmc_hi(x: U64) {
    requires x <= 4294967311u64
    prove x <= 15u64
    by bmc(32)
}
export fn main() -> U32 { 0u32 }
"""),
        # Wave G1 regressions (abstract domain & mini-predicate seeding)
        ("g1_u64_highbit_phi", "[REFUTED]", """
fn u64_hi(c: Bool) -> U64 {
    let x: U64 = if c { 9223372036854775808u64 } else { 1u64 };
    prove x < 10u64
    x
}
export fn main() -> U32 { 0u32 }
"""),
        ("g1_i32_from_i8_neg", "[UNDECIDED]", """
fn i8_widen(x: I8) -> I32 {
    let d = i32_from_i8(x);
    prove d >= 0
    d
}
export fn main() -> U32 { 0u32 }
"""),
        ("g1_u8_shl_wrap", "[REFUTED]", """
fn shl_u8_wrap(x: U8) -> U8 {
    requires x == 128u8
    let y = x << 1u8;
    prove y > 0u8
    y
}
export fn main() -> U32 { 0u32 }
"""),
        ("g1_mini_not_and", "[UNDECIDED]", """
fn not_and_req(a: U32, b: U32) -> U32 {
    requires !(a < 10u32 && b < 10u32)
    prove a < 10u32
    a
}
export fn main() -> U32 { 0u32 }
"""),
        ("g1_mini_if_false", "[UNDECIDED]", """
fn if_false_req(a: U32, b: U32) -> U32 {
    requires if a < 10u32 { false } else { b < 10u32 }
    prove a < 10u32
    a
}
export fn main() -> U32 { 0u32 }
"""),
        ("g1_mini_call_neg", "[UNDECIDED]", """
fn my_not(b: Bool) -> Bool { !b }
fn call_neg_req(x: U32) -> U32 {
    requires my_not(x != 0u32)
    prove x != 0u32
    x
}
export fn main() -> U32 { 0u32 }
"""),
        # Wave G2 regressions (loop & recursion induction)
        ("g2_while_or_inf", "[UNDECIDED]", """
fn while_or(cond: Bool) -> U32 {
    var i = 0u32;
    while i < 5u32 || cond {
        decreases 5u32 - i
        i = i + 1u32;
    }
    i
}
export fn main() -> U32 { 0u32 }
"""),
        ("g2_while_push_len_dec", "[UNDECIDED]", """
fn while_push(xs: &Array<U32>) -> U32 {
    var i = 0u32;
    while i < xs.length {
        decreases xs.length - i
        xs.push(1u32);
        i = i + 1u32;
    }
    i
}
export fn main() -> U32 { 0u32 }
"""),
        ("g2_dec_sub_underflow", "[UNDECIDED]", """
fn dec_underflow() -> U32 {
    var i = 0u32;
    while i < 100u32 {
        decreases 10u32 - i
        i = i + 1u32;
    }
    i
}
export fn main() -> U32 { 0u32 }
"""),
        ("g2_dec_signed_neg", "[UNDECIDED]", """
fn dec_signed_neg(n: I32) -> I32 {
    var x = n;
    while x > -10 {
        decreases x
        x = x - 1;
    }
    x
}
export fn main() -> U32 { 0u32 }
"""),
        ("g2_mutual_recur", "[UNDECIDED]", """
recursive fn ping(n: U32) -> U32 {
    decreases n
    if n == 0u32 { 0u32 } else { pong(n) }
}
recursive fn pong(n: U32) -> U32 {
    ping(n)
}
export fn main() -> U32 { 0u32 }
"""),
        ("g2_branch_truncate_stale_rel", "[UNDECIDED]", """
fn trunc_rel(xs: &Array<U32>, i: U32) -> U32 {
    if i < xs.length {
        let _ = xs.truncate(0u32);
        prove i < xs.length
    }
    i
}
export fn main() -> U32 { 0u32 }
"""),
        # Wave G3 regressions (optimizer bridge & enum returns)
        ("g3_fake_enum_none_false", "[REFUTED]", """
enum MaybeIdx {
    None
    Some { v: U32 }
}
fn bad_enum_ret(xs: &Array<U32>) -> MaybeIdx {
    returns(r => match r {
        MaybeIdx::Some { v } => v < xs.length && false
        MaybeIdx::None => false
    })
    MaybeIdx::None
}
export fn main() -> U32 { 0u32 }
"""),
        ("g3_push_breaks_len_eq", "[UNDECIDED]", """
fn push_len_eq(xs: &Array<U32>) -> U32 {
    let n0 = xs.length;
    xs.push(3u32);
    prove n0 == xs.length
    n0
}
export fn main() -> U32 { 0u32 }
"""),
        # Wave G4 regressions (driver & frontend lowering)
        ("g4_prove_assume_launder", "[UNDECIDED]", """
fn launder(x: U32) -> U32 {
    assume x < 10u32
    prove x < 10u32
    x
}
fn caller(x: U32) -> U32 {
    let r = launder(x);
    prove r < 10u32
    r
}
export fn main() -> U32 { 0u32 }
"""),
        ("g4_signed_i8_bmc", "[UNDECIDED]", """
lemma bogus_i8_nonneg(x: I8) {
    prove x >= 0i8
    by bmc(256)
}
export fn main() -> U32 { 0u32 }
"""),
        ("g4_omitted_param_requires", "[REFUTED]", """
fn needs_pos(dead: U32, x: U32) -> U32 {
    requires x > 0u32
    x
}
fn caller() -> U32 {
    needs_pos(1u32, 0u32)
}
export fn main() -> U32 { 0u32 }
"""),
        ("g4_fn_ptr_requires", "[UNDECIDED]", """
fn needs_pos(x: U32) -> U32 {
    requires x > 0u32
    x
}
fn take_ptr() -> fn(U32) -> U32 { needs_pos }
export fn main() -> U32 { 0u32 }
"""),
        ("g4_spec_fn_direct_call", "[UNDECIDED]", """
spec fn ghost_add(x: U32) -> U32 { x + 1u32 }
fn runtime_caller(x: U32) -> U32 { ghost_add(x) }
export fn main() -> U32 { 0u32 }
"""),
        ("g4_old_expr_fail_closed", "[UNDECIDED]", """
fn use_old() -> U32 {
    var v = 1u32;
    v = 2u32;
    prove old(v) == 2u32
    v
}
export fn main() -> U32 { 0u32 }
"""),
        # Wave G5 regressions (proof_eval & proof_jit)
        ("g5_u8_bmc_wrap", "[REFUTED]", """
lemma u8_wrap(x: U8) {
    requires x <= 200u8
    prove (x + 100u8) > 100u8
    by bmc(201)
}
export fn main() -> U32 { 0u32 }
"""),
        # Round-4 / Waves I1-I3 regressions:
        ("r4_early_ret_plus_tail_ret", "[REFUTED]", """
fn bad_ret(c: Bool) -> U32 {
    returns(t => t <= 10u32)
    if c { return 1u32; }
    999u32
}
export fn main() -> U32 { bad_ret(false) }
"""),
        ("r4_guard_body_false_prove", "[REFUTED]", """
fn bad_guard(xs: &Array<U32>) -> U32 {
    guard xs.length == 0u32 return 0u32
    prove false
    xs[0]
}
export fn main() -> U32 { let a: Array<U32> = [1u32]; bad_guard(&a) }
"""),
        ("r4_generic_spec_false_prove", "[REFUTED]", """
fn id_bad<t>(x: t) -> t {
    prove false
    x
}
export fn main() -> U32 { id_bad::<U32>(1u32) }
"""),
        ("r4_address_taken_requires", "[UNDECIDED]", """
fn guarded_fn(x: U32) -> U32 {
    requires x <= 10u32
    x + 1u32
}
export fn main() -> U32 {
    let fp: fn(U32) -> U32 = guarded_fn;
    fp(100u32)
}
"""),
        ("r4_assume_launder_blocked", "[UNDECIDED]", """
fn cheater(xs: &Array<U32>) -> U32 {
    assume xs.length <= 5u32
    returns(t => t <= 5u32)
    xs.length
}
fn caller(xs: &Array<U32>) -> U32 {
    let y = cheater(xs);
    prove y <= 5u32
    y
}
export fn main() -> U32 { let a: Array<U32> = [1u32, 2u32, 3u32, 4u32, 5u32, 6u32]; caller(&a) }
"""),
        ("r4_omitted_param_refuted", "[REFUTED]", """
fn g_omit(unused: U32, b: U32) -> U32 { b / 20u32 }
proof "omitted param exact" { prove g_omit(99u32, 40u32) == 4u32 }
export fn main() -> U32 { g_omit(99u32, 40u32) }
"""),
        ("r4_prove_inside_loop_bad", "[UNDECIDED]", """
fn bad_loop0(n: U32) -> U32 {
    var i = 0u32;
    while i < n {
        prove i == 0u32
        i = i + 1u32;
    }
    i
}
export fn main() -> U32 { bad_loop0(5u32) }
"""),
        ("r4_array_push_returns_len_refuted", "[REFUTED]", """
spec fn push_ret() -> U32 {
    let a: Array<U32> = [];
    a.push(30u32)
}
proof "push returns 1 not 0" { prove push_ret() == 0u32 }
export fn main() -> U32 { 0u32 }
"""),
        ("r4_array_reserve_ovf_refuted", "[REFUTED]", """
spec fn reserve_ovf() -> Bool {
    let a: Array<U32> = [];
    a.reserve(0xFFFF_FFFFu32)
}
proof "reserve overflow returns false" { prove reserve_ovf() }
export fn main() -> U32 { 0u32 }
"""),
        ("r4_continue_while_true_bad_inv", "[REFUTED]", """
fn bad_cont(n: U32) -> U32 {
    var i = 0u32;
    while true {
        invariant i == 0u32
        i = i + 1u32;
        if i < n { continue; }
        break;
    }
    i
}
export fn main() -> U32 { bad_cont(3u32) }
"""),
        ("r4_preloop_truncate_stale_len", "[UNDECIDED]", """
fn stale_len(xs: &Array<U32>) -> U32 {
    let n = xs.length;
    let _ = xs.truncate(0u32);
    var i = n;
    while i > 0u32 {
        invariant i <= xs.length
        i = i - 1u32;
    }
    i
}
export fn main() -> U32 { let a: Array<U32> = [1u32, 2u32]; stale_len(&a) }
"""),
        ("r4_local_array_alias_truncate", "[UNDECIDED]", """
fn clear_local(p: &Array<U32>) -> Unit { let _ = p.truncate(0u32); }
fn bad_local_alias() -> U32 {
    let a: Array<U32> = [10u32, 20u32, 30u32];
    let n = a.length;
    clear_local(&a);
    prove n == a.length
    0u32
}
export fn main() -> U32 { bad_local_alias() }
"""),
        ("r4_trampoline_mutual_recur", "[UNDECIDED]", """
fn tramp(n: U32) -> U32 { rec_f(n) }
recursive fn rec_f(n: U32) -> U32 {
    decreases n
    if n == 0u32 { return 0u32; }
    tramp(n)
}
export fn main() -> U32 { 0u32 }
"""),
        ("r4_wrong_scrutinee_enum_returns", "[UNDECIDED]", """
enum OptU { None; Some(U32); }
fn bad_scrut(xs: &Array<U32>, other: OptU) -> OptU {
    returns(t => match other {
        OptU::Some(idx) => idx < xs.length;
        OptU::None => true;
    })
    OptU::Some(999u32)
}
export fn main() -> U32 { let a: Array<U32> = [1u32]; let _ = bad_scrut(&a, OptU::None); 0u32 }
"""),
        # Round-5 / Wave I5 regressions:
        ("r5_preproof_compaction_stale_pside", "[UNDECIDED]", """
export fn one_or_two(b: Bool) -> U32 {
    if b { return 1u32; }
    2u32
}
export fn stale_pside_bug(b: Bool, x: U32) -> U32 {
    let d = one_or_two(b);
    let q = 10u32 / d;
    let v = x + 1u32;
    let c = 777u32;
    prove v == 777u32
    q + v + c
}
export fn main() -> U32 { stale_pside_bug(false, 0u32) }
"""),
        ("r5_req_push_time_travel", "[UNDECIDED]", """
fn req_push_poison(xs: &Array<U32>, k: U32) -> U32 {
    requires k == xs.length
    returns(r => r == 1u32)
    let _ = xs.push(42u32);
    let ok = k == xs.length;
    let r = if ok { 1u32 } else { 0u32 };
    prove r == 1u32
    r
}
export fn main() -> U32 { let a: Array<U32> = [10u32]; req_push_poison(&a, 1u32) }
"""),
        ("r5_dead_guard_prove_false", "[REFUTED]", """
fn dead_guarded_bug(x: U32) -> U32 {
    guard x == 0u32 return 0u32
    prove false
    x
}
export fn main() -> U32 { 0u32 }
"""),
        ("r5_ghost_arg_replay_poison", "[UNDECIDED]", """
fn bad_fn(x: U32, y: U32) -> U32 {
    returns(r => r == 5u32)
    prove x == 5u32
    if y == 0u32 { x } else { x + 1u32 }
}
proof "ghost call" { prove bad_fn(5u32, 0u32) == 5u32 }
export fn main() -> U32 { 0u32 }
"""),
        ("r5_conditional_assume_hoist", "[UNDECIDED]", """
export fn conditional_assume_hoist(x: U32) -> U32 {
    if x == 0u32 {
        assume x == 42u32
    }
    prove x == 42u32
    x
}
export fn main() -> U32 { conditional_assume_hoist(1u32) }
"""),
        ("r5_cond_implies_nondom", "[UNDECIDED]", """
fn bug_cond_implies(c0: Bool, x: U32, lim: U32) -> U32 {
    requires x <= lim
    let cond = if c0 {
        if x < lim { return 0u32; }
        false
    } else {
        true
    };
    let next = if cond { x + 1u32 } else { x };
    prove next <= lim
    next
}
export fn main() -> U32 { bug_cond_implies(false, 10u32, 10u32) }
"""),
        ("r5_stale_cond_truncate", "[UNDECIDED]", """
fn stale_cond_truncate(xs: &Array<U32>, idx: U32) -> U32 {
    let ok = idx < xs.length;
    let _ = xs.truncate(0u32);
    if ok {
        prove idx < xs.length
        return 1u32;
    }
    0u32
}
export fn main() -> U32 { let a: Array<U32> = [10u32]; stale_cond_truncate(&a, 0u32) }
"""),
        ("r5_infinite_recur_push", "[UNDECIDED]", """
recursive fn inf_recur(xs: &Array<U32>, idx: U32) -> U32 {
    requires idx > xs.length
    decreases idx
    let _ = xs.push(42u32);
    let n = xs.length;
    let empty: Array<U32> = [];
    if n > empty.length {
        return inf_recur(&empty, n);
    }
    0u32
}
export fn main() -> U32 { 0u32 }
"""),
        ("w3_multibit_and_not_12", "[UNDECIDED]", """
fn multibit_bad12(x: U32) -> U32 {
    let m = x & 12u32;
    if m == 0u32 { return 0u32; }
    prove m == 12u32;
    m
}
export fn main() -> U32 { multibit_bad12(4u32) }
"""),
        ("w3_multibit_and_not_8", "[UNDECIDED]", """
fn multibit_bad8(x: U32) -> U32 {
    let m = x & 12u32;
    if m == 0u32 { return 0u32; }
    prove m == 8u32;
    m
}
export fn main() -> U32 { multibit_bad8(4u32) }
"""),
        ("c3_box_arr_alias_trunc", "[UNDECIDED]", """
struct Box {
    arr: Array<U32>
}
fn bad_trunc(b: &Box, r: &Array<U32>) -> Unit {
    requires r.length >= 2u32
    let _ = b.arr.truncate(0u32);
    prove r.length >= 2u32
}
export fn main() -> U32 {
    let b = Box::{ arr: [1u32, 2u32] };
    bad_trunc(&b, &b.arr);
    0u32
}
"""),
        ("c3_box_arr_alias_repl", "[UNDECIDED]", """
struct Box {
    mut arr: Array<U32>
}
fn bad_repl(b: &Box, r: &Array<U32>) -> Unit {
    requires r.length >= 2u32
    b.arr = [];
    prove r.length >= 2u32
}
export fn main() -> U32 {
    let b = Box::{ arr: [1u32, 2u32] };
    bad_repl(&b, &b.arr);
    0u32
}
"""),
        ("c3_box_arr_alias_loop", "[UNDECIDED]", """
struct Box {
    mut arr: Array<U32>
}
fn bad_loop(b: &Box, r: &Array<U32>) -> U32 {
    var i = 0u32;
    while i < r.length {
        b.arr = [];
        i = i + 1u32;
    }
    prove i <= r.length
    i
}
export fn main() -> U32 {
    let b = Box::{ arr: [1u32, 2u32] };
    bad_loop(&b, &b.arr)
}
"""),
        ("c4_wrap_arr_trunc", "[UNDECIDED]", """
struct Wrap {
    r: &Array<U32>
}
fn bad(a: &Array<U32>, w: Wrap) -> U32 {
    let n = a.length;
    let _ = w.r.truncate(0u32);
    prove a.length == n;
    a.length
}
export fn main() -> U32 {
    let a: Array<U32> = [1u32, 2u32];
    let w = Wrap::{ r: &a };
    bad(&a, w)
}
"""),
        ("c4_wrap_arr_trunc_rev", "[UNDECIDED]", """
struct Wrap {
    r: &Array<U32>
}
fn bad(a: &Array<U32>, w: Wrap) -> U32 {
    let n = w.r.length;
    let _ = a.truncate(0u32);
    prove w.r.length == n;
    w.r.length
}
export fn main() -> U32 {
    let a: Array<U32> = [1u32, 2u32];
    let w = Wrap::{ r: &a };
    bad(&a, w)
}
"""),
        ("c4_local_wrap_escape", "[UNDECIDED]", """
struct Wrap {
    r: &Array<U32>
}
fn bad() -> U32 {
    let a: Array<U32> = [1u32, 2u32];
    let w = Wrap::{ r: &a };
    let wr = &w;
    let n = a.length;
    let _ = wr.r.truncate(0u32);
    prove a.length == n;
    a.length
}
export fn main() -> U32 { bad() }
"""),
        ("c5_black_box_arr_alias", "[UNDECIDED]", """
fn bad() -> U32 {
    let a: Array<U32> = [1u32, 2u32];
    let b: &Array<U32> = black_box(&a);
    let n = a.length;
    let _ = b.truncate(0u32);
    prove a.length == n;
    a.length
}
export fn main() -> U32 { bad() }
"""),
        ("c5_black_box_arr_alias_rev", "[UNDECIDED]", """
fn bad() -> U32 {
    let a: Array<U32> = [1u32, 2u32];
    let b: &Array<U32> = black_box(&a);
    let n = b.length;
    let _ = a.truncate(0u32);
    prove b.length == n;
    b.length
}
export fn main() -> U32 { bad() }
"""),
        ("c5_black_box_prove_false", "[REFUTED]", """
fn bad() -> U32 {
    let a: Array<U32> = [];
    let b: &Array<U32> = black_box(&a);
    let _ = b.push(42u32);
    if a.length == 1u32 { prove false; }
    a.length
}
export fn main() -> U32 { bad() }
"""),
    ]
    for name, expected_tag, src_text in neg_cases:
        p = tmp / f"prover_neg_{name}.dew"
        p.write_text(src_text)
        r = subprocess.run(
            [str(compiler), "--prove-only", str(p)],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=10,
            check=False,
        )
        if r.returncode != 4 or expected_tag not in r.stderr:
            raise RuntimeError(
                f"negative prover case `{name}` expected exit 4 + {expected_tag}, got {r.returncode}:\n{r.stderr}"
            )

    # Wave G4 compile-error regressions: late `invariant` & impure host-var mutation in `prove` must be rejected!
    late_inv = tmp / "g4_late_invariant.dew"
    late_inv.write_text(
        "fn late() -> U32 {\n"
        "    var i = 0u32;\n"
        "    while i < 5u32 { i = i + 1u32; invariant i <= 5u32; }\n"
        "    i\n"
        "}\n"
        "export fn main() -> U32 { late() }\n"
    )
    r_late = subprocess.run(
        [str(compiler), "--prove-only", str(late_inv)],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=10,
        check=False,
    )
    if r_late.returncode == 0:
        raise RuntimeError("g4_late_invariant must fail to compile, got exit 0")

    mut_prove = tmp / "g4_host_var_mut_in_prove.dew"
    mut_prove.write_text(
        "fn mut_in_prove() -> U32 {\n"
        "    var v = 0u32;\n"
        "    prove if true { v = 5u32; true } else { false }\n"
        "    v\n"
        "}\n"
        "export fn main() -> U32 { 0u32 }\n"
    )
    r_mut = subprocess.run(
        [str(compiler), "--prove-only", str(mut_prove)],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=10,
        check=False,
    )
    if r_mut.returncode == 0 or "proof statement must be pure" not in r_mut.stderr:
        raise RuntimeError(f"g4_host_var_mut_in_prove must reject impure proof (rc={r_mut.returncode}):\n{r_mut.stderr}")

    # C4 regression: taking `fn_ptr(spec_fn)` in a pure-Dew `--prove` module must be rejected by
    # `plan_reachability` (`DIAG_PROOF_POSITION`, exit 1) via `MOD_INFO_PROOF_CONTRACTS_HEAD`.
    fn_ptr_spec = tmp / "c4_fn_ptr_spec_fn.dew"
    fn_ptr_spec.write_text(
        "spec fn ghost_add(x: U32) -> U32 { x + 1u32 }\n"
        "export fn main() -> U32 {\n"
        "    let f = fn_ptr(ghost_add);\n"
        "    f(1u32)\n"
        "}\n"
    )
    r_fps = subprocess.run(
        [str(compiler), "--target=x86_64", "--prove", str(fn_ptr_spec)],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        timeout=10,
        check=False,
    )
    if r_fps.returncode != 1 or "proof header" not in r_fps.stderr:
        raise RuntimeError(
            f"c4_fn_ptr_spec_fn must fail in plan_reachability with exit 1 + DIAG_PROOF_POSITION, "
            f"got rc={r_fps.returncode}:\n{r_fps.stderr}"
        )

    # Wave G4/G5 positive regressions: flag-off `assume[0] = 42`, `by bmc(28)`, early-return before `prove`,
    # dead-stripped `F64` param in JIT-eligible fn, and cross-target `--target=wasm32 --prove`!
    g4_flag_off = tmp / "g4_flag_off_assume_ident.dew"
    g4_flag_off.write_text(
        "export fn main() -> U32 {\n"
        "    let assume: Array<U32> = [0u32];\n"
        "    assume[0] = 42u32;\n"
        "    assume[0]\n"
        "}\n"
    )
    g4_flag_off_bin = tmp / "g4_flag_off_assume_ident_bin"
    run([str(ROOT / "build/dew"), "build", "-o", str(g4_flag_off_bin), str(g4_flag_off)])
    g4_flag_off_rc = subprocess.run([str(g4_flag_off_bin)], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10, check=False).returncode
    if g4_flag_off_rc != 42:
        raise RuntimeError(f"g4_flag_off_assume_ident expected exit 42, got {g4_flag_off_rc}")

    g5_pos = tmp / "g5_positive_regressions.dew"
    g5_pos.write_text(
        "fn keep_u32(a: U32, dead: F64) -> U32 { a + 1u32 }\n"
        "lemma bmc_budget_28(x: U32) {\n"
        "    requires x < 28u32\n"
        "    prove x + 1u32 > x\n"
        "    by bmc(28)\n"
        "}\n"
        "lemma dead_f64_param_jit(x: U32) {\n"
        "    requires x < 10u32\n"
        "    prove keep_u32(x, 1.5) == x + 1u32\n"
        "    by bmc(10)\n"
        "}\n"
        "fn early_ret_prove(x: U32) -> U32 {\n"
        "    requires x <= 10u32\n"
        "    if x == 0u32 { return 0u32; }\n"
        "    prove x > 0u32\n"
        "    by bmc(11)\n"
        "    x\n"
        "}\n"
        "export fn main() -> U32 { early_ret_prove(5u32) }\n"
    )
    for tgt in ("x86_64", "wasm32-wasi", "aarch64"):
        r_g5 = subprocess.run(
            [str(compiler), "--prove", f"--target={tgt}", str(g5_pos)],
            cwd=ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            timeout=15,
            check=False,
        )
        if r_g5.returncode != 0:
            raise RuntimeError(f"g5_positive_regressions failed on --target={tgt} (rc={r_g5.returncode}):\n{r_g5.stderr}")

    # Verify --opt=release --prove preserves OP_GUARD_DIV_OVERFLOW (both in dumped IR and runtime exit 70)
    # for unconstrained I8, I16, I32, ISize, and i32_from_i8 MIN / -1 (`export fn d` defeats IPCP folding)!
    div_ovf_cases = [
        ("i8_unconstrained", "export fn d(a: I8, b: I8) -> I8 { prove true; a / b }\nexport fn main() -> U32 { let _ = d(-128i8, -1i8); 0u32 }\n"),
        ("i16_unconstrained", "export fn d(a: I16, b: I16) -> I16 { prove true; a / b }\nexport fn main() -> U32 { let _ = d(-32768i16, -1i16); 0u32 }\n"),
        ("i32_unconstrained", "export fn d(a: I32, b: I32) -> I32 { prove true; a / b }\nexport fn main() -> U32 { let _ = d(-2147483647 - 1, -1); 0u32 }\n"),
        ("i64_unconstrained", "export fn d(a: I64, b: I64) -> I64 { prove true; a / b }\nexport fn main() -> U32 { let _ = d(-9223372036854775807i64 - 1i64, -1i64); 0u32 }\n"),
        ("isize_unconstrained", "export fn d(a: ISize, b: ISize) -> ISize { prove true; a / b }\nexport fn main() -> U32 { let _ = d(-9223372036854775807isize - 1isize, -1isize); 0u32 }\n"),
        ("i32_from_i8_div_ovf", "export fn d(a: I32, x: I8) -> I32 { prove true; a / i32_from_i8(x) }\nexport fn main() -> U32 { let _ = d(-2147483647 - 1, -1i8); 0u32 }\n"),
    ]
    for dname, dsrc in div_ovf_cases:
        dp = tmp / f"div_ovf_opt_{dname}.dew"
        dp.write_text(dsrc)
        dir_ir = run([str(ROOT / "build/dew"), "dump", "ir", "--guards", "--prove", str(dp)])
        if "guard.div " not in dir_ir.stdout:
            raise RuntimeError(f"{dname} must retain guard.div in --prove IR:\n{dir_ir.stdout}")
        dbin = tmp / f"div_ovf_opt_{dname}_bin"
        run([str(ROOT / "build/dew"), "build", "--opt=release", "--prove", "-o", str(dbin), str(dp)])
        drun = subprocess.run([str(dbin)], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10, check=False)
        if drun.returncode != 70:
            raise RuntimeError(f"{dname} MIN / -1 under --opt=release --prove must trap with exit 70, got {drun.returncode}")

    # Verify direct truncate(0) AND helper-call clear_arr(xs) both retain `guard.bounds` in IR
    # and trap with exit 70 under --opt=release --prove!
    bounds_retain_cases = [
        (
            "oob_after_truncate",
            "fn oob_trunc(xs: &Array<U32>) -> U32 {\n"
            "    prove true\n"
            "    if xs.length > 0u32 {\n"
            "        let _ = xs.truncate(0u32);\n"
            "        return xs[0];\n"
            "    }\n"
            "    0u32\n"
            "}\n"
            "export fn main() -> U32 {\n"
            "    let a: Array<U32> = [1u32, 2u32];\n"
            "    oob_trunc(&a)\n"
            "}\n",
        ),
        (
            "oob_after_helper_clear",
            "fn clear_arr(xs: &Array<U32>) -> Unit { let _ = xs.truncate(0u32); }\n"
            "fn oob_helper(xs: &Array<U32>) -> U32 {\n"
            "    prove true\n"
            "    if xs.length > 0u32 {\n"
            "        clear_arr(xs);\n"
            "        return xs[0];\n"
            "    }\n"
            "    0u32\n"
            "}\n"
            "export fn main() -> U32 {\n"
            "    let a: Array<U32> = [1u32, 2u32];\n"
            "    oob_helper(&a)\n"
            "}\n",
        ),
        (
            "oob_after_enum_shrink",
            "enum OptIdx {\n"
            "    None\n"
            "    Some { i: U32 }\n"
            "}\n"
            "fn find_zero(xs: &Array<U32>) -> OptIdx {\n"
            "    returns(t => match t {\n"
            "        OptIdx::Some { i } => i < xs.length;\n"
            "        OptIdx::None => true;\n"
            "    })\n"
            "    if xs.length > 0u32 { return OptIdx::Some::{ i: 0u32 }; }\n"
            "    OptIdx::None\n"
            "}\n"
            "fn oob_enum(xs: &Array<U32>) -> U32 {\n"
            "    prove true\n"
            "    let res = find_zero(xs);\n"
            "    let _ = xs.truncate(0u32);\n"
            "    match res {\n"
            "        OptIdx::Some { i } => xs[i]\n"
            "        OptIdx::None => 0u32\n"
            "    }\n"
            "}\n"
            "export fn main() -> U32 {\n"
            "    let a: Array<U32> = [1u32, 2u32];\n"
            "    oob_enum(&a)\n"
            "}\n",
        ),
    ]
    for bname, bsrc in bounds_retain_cases:
        bp = tmp / f"{bname}.dew"
        bp.write_text(bsrc)
        bir = run([str(ROOT / "build/dew"), "dump", "ir", "--guards", "--prove", str(bp)])
        if "guard.bounds" not in bir.stdout:
            raise RuntimeError(f"{bname} must retain guard.bounds in --prove IR:\n{bir.stdout}")
        bbin = tmp / f"{bname}_bin"
        run([str(ROOT / "build/dew"), "build", "--opt=release", "--prove", "-o", str(bbin), str(bp)])
        brun = subprocess.run([str(bbin)], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10, check=False)
        if brun.returncode != 70:
            raise RuntimeError(f"{bname} under --opt=release --prove must trap with exit 70, got {brun.returncode}")

    # Verify our comment/string-stripping `assume` scanner catches non-nested `/* /* */ assume true /* */`
    # AND does not split lines on `\x0c` inside string literals!
    if not _ASSUME_KW_RE.search(strip_comments_and_strings("fn f() { /* /* */ assume true /* */ 0 }")):
        raise RuntimeError("strip_comments_and_strings failed to detect non-nested block-comment assume bypass!")
    ff_bypass = tmp / "ff_assume_bypass.dew"
    ff_bypass.write_text('fn f(x: U32) -> U32 { let _s = "a\x0cb"; assume x > 0u32; x }\n', encoding="utf-8")
    try:
        assert_no_assume_statements(ff_bypass, "ff_assume_bypass.dew")
    except RuntimeError:
        pass
    else:
        raise RuntimeError("assert_no_assume_statements failed to catch `assume` after `\\x0c` inside string literal!")
    assert_no_assume_statements(ROOT / "fixtures/formal/verified_suite.dew", "fixtures/formal/verified_suite.dew")

    # Proof JIT gas system regressions: bounded single & nested loops execute natively
    # with `--verify-ir`, while infinite loops & over-budget loops fail closed with [UNDECIDED].
    pos_jit_gas = tmp / "prover_pos_jit_gas.dew"
    pos_jit_gas.write_text(
        """
export fn lcg_steps(seed: U32, steps: U32) -> U32 {
    var x = seed;
    var i = 0u32;
    while i < steps {
        x = (x * 1664525u32 + 1013904223u32) ^ i;
        i = i + 1u32;
    }
    x
}

export fn sum_to(n: U32) -> U32 {
    var i = 0u32;
    var acc = 0u32;
    while i <= n {
        acc = acc + i;
        i = i + 1u32;
    }
    acc
}

export fn nested_count(a: U32, b: U32) -> U32 {
    var acc = 0u32;
    var i = 0u32;
    while i < a {
        var j = 0u32;
        while j < b {
            acc = (acc + 1u32) ^ (i & 1u32);
            j = j + 1u32;
        }
        i = i + 1u32;
    }
    acc
}

lemma sum_to_gauss(n: U32) {
    requires n <= 100u32
    prove sum_to(n) * 2u32 == n * (n + 1u32)
    by bmc(101)
}

proof "gas-metered JIT executes bounded single and nested loops" {
    prove sum_to(10u32) == 55u32
    prove sum_to(1000u32) == 500500u32
    prove sum_to(10000u32) == 50005000u32
    prove lcg_steps(1u32, 0u32) == 1u32
    prove lcg_steps(1u32, 10000u32) == 3048828113u32
    prove nested_count(80u32, 80u32) == 3200u32
}
"""
    )
    r_gas_pos = subprocess.run(
        [str(compiler), "--target=x86_64", "--verify-ir", "--prove-only", str(pos_jit_gas)],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=15,
        check=False,
    )
    if r_gas_pos.returncode != 0 or r_gas_pos.stdout:
        raise RuntimeError(f"JIT gas positive suite failed (rc={r_gas_pos.returncode}):\n{r_gas_pos.stderr}")

    gas_neg_cases = [
        ("jit_gas_infloop", "[UNDECIDED]", """
export fn spin(x: U32) -> U32 {
    var v = x;
    while true { v = v * 1664525u32 + 1013904223u32; }
    v
}
proof "spin out of gas" { prove spin(1u32) == 0u32 }
"""),
        ("jit_gas_exceed_single", "[UNDECIDED]", """
export fn lcg_steps(seed: U32, steps: U32) -> U32 {
    var x = seed;
    var i = 0u32;
    while i < steps {
        x = (x * 1664525u32 + 1013904223u32) ^ i;
        i = i + 1u32;
    }
    x
}
proof "exceed gas" { prove lcg_steps(1u32, 40000u32) == lcg_steps(1u32, 40000u32) }
"""),
        ("jit_gas_exceed_nested", "[UNDECIDED]", """
export fn nested_count(a: U32, b: U32) -> U32 {
    var acc = 0u32;
    var i = 0u32;
    while i < a {
        var j = 0u32;
        while j < b {
            acc = (acc + 1u32) ^ (i & 1u32);
            j = j + 1u32;
        }
        i = i + 1u32;
    }
    acc
}
proof "nested exceed gas" { prove nested_count(200u32, 200u32) == nested_count(200u32, 200u32) }
"""),
        ("jit_gas_refute_loop", "[REFUTED]", """
export fn sum_to(n: U32) -> U32 {
    var i = 0u32;
    var acc = 0u32;
    while i <= n { acc = acc + i; i = i + 1u32; }
    acc
}
proof "wrong sum" { prove sum_to(10u32) == 54u32 }
"""),
    ]
    for name, expected_tag, src_text in gas_neg_cases:
        p = tmp / f"prover_neg_{name}.dew"
        p.write_text(src_text)
        r = subprocess.run(
            [str(compiler), "--target=x86_64", "--prove-only", str(p)],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=10,
            check=False,
        )
        if r.returncode != 4 or expected_tag not in r.stderr:
            raise RuntimeError(
                f"JIT gas case `{name}` expected exit 4 + {expected_tag}, got rc={r.returncode}:\n{r.stderr}"
            )

    # Round-4 positive regressions: omitted-param eval, array push/reserve semantics, and
    # `guard`-split `unchecked` body inheriting checked-wrapper guard preconditions cleanly!
    r4_pos = tmp / "r4_positive_regressions.dew"
    r4_pos.write_text(
        """
fn g_omit_ok(unused: U32, b: U32) -> U32 { b / 20u32 }

spec fn push_len_ok() -> U32 {
    let a: Array<U32> = [];
    let n1 = a.push(30u32);
    let n2 = a.push(40u32);
    n1 * 10u32 + n2
}

spec fn reserve_ovf_ok() -> Bool {
    let a: Array<U32> = [];
    !a.reserve(0xFFFF_FFFFu32) && a.reserve(16u32)
}

fn guard_with_loop(xs: &Array<U32>, off: U32, need: U32) -> U32 {
    guard off > xs.length return 0u32
    guard need > xs.length - off return 0u32
    var i = 0u32;
    var acc = 0u32;
    while i < need {
        invariant i <= need
        decreases need - i
        acc = acc + xs[off + i];
        i = i + 1u32;
    }
    acc
}

proof "R4 positive regressions: omitted params, array push/reserve" {
    prove g_omit_ok(99u32, 40u32) == 2u32
    prove push_len_ok() == 12u32
    prove reserve_ovf_ok()
}

export fn main() -> U32 {
    let a: Array<U32> = [1u32, 2u32, 3u32, 4u32];
    guard_with_loop(&a, 1u32, 3u32)
}
"""
    )
    r_r4_pos = subprocess.run(
        [str(compiler), "--target=x86_64", "--prove-only", str(r4_pos)],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=15,
        check=False,
    )
    if r_r4_pos.returncode != 0 or r_r4_pos.stdout:
        raise RuntimeError(f"R4 positive regressions failed (rc={r_r4_pos.returncode}):\n{r_r4_pos.stderr}")

    # Nested `prove` inside `prove` AND `requires`/`returns` after `guard` must be rejected cleanly by frontend!
    nested_p = tmp / "r4_nested_prove.dew"
    nested_p.write_text("fn f() -> U32 { prove { prove true; true }; 0u32 }\nexport fn main() -> U32 { f() }\n")
    r_np = subprocess.run(
        [str(compiler), "--prove-only", str(nested_p)],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=10,
        check=False,
    )
    if r_np.returncode == 0:
        raise RuntimeError("nested `prove` inside `prove` must be rejected!")

    guard_req_p = tmp / "r5_guard_after_requires.dew"
    guard_req_p.write_text(
        "fn bad_g(x: U32) -> U32 {\n"
        "    guard x == 0u32 return 999u32\n"
        "    returns(r => r == 1u32)\n"
        "    1u32\n"
        "}\n"
        "export fn main() -> U32 { bad_g(0u32) }\n"
    )
    r_gr = subprocess.run(
        [str(compiler), "--prove-only", str(guard_req_p)],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=10,
        check=False,
    )
    if r_gr.returncode == 0:
        raise RuntimeError("`returns`/`requires` after `guard` must be rejected!")

    # Wave E (#4/#8): `assume` MUST NOT drive Pass D guard elision (`guard.zero` must remain intact!).
    assume_passd = tmp / "wave_e_assume_no_elision.dew"
    assume_passd.write_text(
        "export fn div_assume(a: U32, b: U32) -> U32 {\n"
        "    assume b > 0u32\n"
        "    a / b\n"
        "}\n"
        "export fn main() -> U32 { div_assume(10u32, 2u32) }\n"
    )
    ir_assume = run([str(dew_cli), "dump", "ir", "--guards", "--prove", str(assume_passd)], check=False)
    if ir_assume.returncode != 0:
        raise RuntimeError(f"wave_e_assume_no_elision failed to dump IR:\n{ir_assume.stderr}")
    if "guard.zero" not in ir_assume.stdout:
        raise RuntimeError(f"Wave E regression (#4/#8): `assume` unexpectedly elided div-by-zero guard:\n{ir_assume.stdout}")

    # Wave E (#60): unsupported `by split` hint must fail closed cleanly at lowering time.
    by_split_p = tmp / "wave_e_by_split.dew"
    by_split_p.write_text(
        "lemma bad_split(x: U32) { prove x == x; by split(x) }\n"
        "export fn main() -> U32 { 0u32 }\n"
    )
    r_bs = subprocess.run(
        [str(compiler), "--prove-only", str(by_split_p)],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=10,
        check=False,
    )
    if r_bs.returncode == 0:
        raise RuntimeError("Wave E regression (#60): unsupported `by split` must fail closed!")

    # Wave Layer-0 prover upgrades: positive suite (must pass `--prove-only --prove-strict`)
    wave_l0_pos = tmp / "wave_l0_prover_pos.dew"
    wave_l0_pos.write_text(
        """
struct PairVal {
    tag: U32
    bits: U64
}

fn nested_sel(x: U32) -> U32 {
    returns(r => r <= 30u32)
    if x < 10u32 { x } else if x < 20u32 { x - 5u32 } else { 30u32 }
}

fn bit_nonzero(flags: U32) -> Bool {
    returns(r => !r || flags != 0u32)
    (flags & 0xF0u32) != 0u32
}

fn valid_row(x: U32) -> Bool {
    returns(r => !r || x >= 7u32)
    x >= 7u32 && (x % 7u32) == 0u32
}

fn use_negated_pred(x: U32) -> U32 {
    if !valid_row(x) { return 0u32; }
    prove x >= 7u32
    x - 7u32
}

fn idom_past_diamonds_and_loop(n: U32) -> U32 {
    if n <= 7u32 { return 0u32; }
    if n == 10u32 || (n >= 20u32 && n <= 30u32) || n == 40u32 {
        prove n >= 8u32
        return 1u32;
    }
    var k = 0u32;
    while k < 4u32 {
        invariant k <= 4u32
        decreases 4u32 - k
        k = k + 1u32;
    }
    var ci = 7u32;
    while ci < n {
        invariant ci <= n
        decreases n - ci
        ci = ci + 1u32;
    }
    ci
}

fn disj_hull_fn(op: U32) -> Bool {
    returns(r => !r || (op >= 10u32 && op <= 50u32))
    op == 10u32 || (op >= 20u32 && op <= 30u32) || op == 50u32
}

fn must_one_flags(c1: Bool, c2: Bool) -> U32 {
    returns(f => (f & 128u32) != 0u32)
    var f = 128u32;
    if c1 { f = f | 1u32; }
    if c2 { f = f | 64u32; }
    f
}

fn fresh_empty_arr() -> U32 {
    let a: Array<U32> = [];
    prove a.length == 0u32
    a.length
}

fn ret_packed_hi(c: Bool) -> U64 {
    returns(r => u32_high(r) <= 1u32)
    if c { u32_pair(42u32, 1u32) } else { u32_pair(0u32, 0u32) }
}

fn use_packed_hi(c: Bool) -> U32 {
    let p = ret_packed_hi(c);
    prove u32_high(p) <= 1u32
    u32_high(p)
}

fn err_writer(err: &Array<U32>) -> Bool {
    returns(r => !r)
    if err.length > 0u32 { err[0] = 1u32; }
    false
}

fn guard_past_early_call(xs: &Array<U32>, err: &Array<U32>) -> Bool {
    if xs.length < 7u32 { return err_writer(err); }
    prove xs.length >= 7u32
    true
}

fn make_pair(t: U32, v: U64) -> PairVal {
    returns(res => res.tag == t && res.bits == v)
    PairVal::{ tag: t; bits: v }
}

fn pair_roundtrip(v: U64) -> U64 {
    returns(r => r == v)
    u32_pair(u32_low(v), u32_high(v))
}

fn xor_inj(a: U32, b: U32) -> Bool {
    if (a ^ 0x80000000u32) < (b ^ 0x80000000u32) {
        prove a != b
        return true;
    }
    false
}

fn bitmask_cover_multihop(x: U64) -> U64 {
    returns(v => v >= x)
    var v = x;
    v = v | (v >> 1u64);
    v = v | (v >> 2u64);
    v = v | (v >> 4u64);
    v = v | (v >> 8u64);
    v = v | (v >> 16u64);
    v = v | (v >> 32u64);
    v
}

fn lowbit_backprop_high_tag(enc: U32) -> U32 {
    if (enc & 0x80000000u32) != 0u32 {
        prove enc >= 0x80000000u32
        return enc & 0x7FFFFFFFu32;
    }
    0u32
}

fn andnot_upper_bound(a: U64, b: U64) -> U64 {
    returns(r => r <= a)
    a & (0xFFFFFFFFFFFFFFFFu64 ^ b)
}

export fn main() -> U32 {
    returns(r => r <= 30u32)
    let _ = bit_nonzero(16u32);
    let _ = use_negated_pred(14u32);
    let _ = idom_past_diamonds_and_loop(12u32);
    let _ = disj_hull_fn(25u32);
    let _ = must_one_flags(true, false);
    let _ = fresh_empty_arr();
    let _ = use_packed_hi(true);
    let a: Array<U32> = [];
    let b: Array<U32> = [];
    let _ = guard_past_early_call(&a, &b);
    let _ = make_pair(3u32, 9u64);
    let _ = pair_roundtrip(9u64);
    let _ = xor_inj(1u32, 2u32);
    let _ = bitmask_cover_multihop(5u64);
    let _ = lowbit_backprop_high_tag(0x80000001u32);
    let _ = andnot_upper_bound(99u64, 3u64);
    nested_sel(5u32)
}
"""
    )
    r_l0p = run([str(compiler), "--prove-only", "--prove-strict", str(wave_l0_pos)], check=False)
    if r_l0p.returncode != 0:
        raise RuntimeError(f"Layer-0 prover upgrade positive suite failed (rc={r_l0p.returncode}):\n{r_l0p.stderr}")

    # Wave Layer-0 prover upgrades: adversarial negative soundness checks (all MUST fail with rc=4!)
    wave_l0_negs = [
        ("disj_hull_unbounded_limb", """
fn bad_disj(x: U32, y: U32) -> U32 {
    if x == 1u32 || y == 2u32 {
        prove x <= 10u32
        return 1u32;
    }
    0u32
}
export fn main() -> U32 { bad_disj(100u32, 2u32) }
"""),
        ("fresh_arr_loop_carried_push", """
fn bad_fresh_loop() -> U32 {
    let a: Array<U32> = [];
    var i = 0u32;
    while i < 3u32 {
        prove a.length == 0u32
        a.push(1u32);
        i = i + 1u32;
    }
    a.length
}
export fn main() -> U32 { bad_fresh_loop() }
"""),
        ("nonempty_arr_not_zero", """
fn bad_nonempty() -> U32 {
    let a: Array<U32> = [1u32];
    prove a.length == 0u32
    a.length
}
export fn main() -> U32 { bad_nonempty() }
"""),
        ("must_one_bit_boundary_cross", """
fn bad_bit_cross(x: U32) -> U32 {
    requires x >= 128u32 && x <= 256u32
    prove (x & 128u32) != 0u32
    x
}
export fn main() -> U32 { bad_bit_cross(256u32) }
"""),
        ("direct_edge_taken_arm_mutates", """
fn bad_taken_mut(xs: &Array<U32>) -> Bool {
    if xs.length < 7u32 { return false; }
    let _ = xs.truncate(0u32);
    prove xs.length >= 7u32
    true
}
export fn main() -> U32 { 0u32 }
"""),
        ("lowbit_backprop_multi_bit_mask_overshoot", """
fn bad_lowbit(x: U32) -> U32 {
    if (x & 0x0000000Cu32) != 0u32 {
        // lowbit(0xC) is 4, NOT 8; x = 4 satisfies (x & 0xC) != 0!
        prove x >= 8u32
        return x;
    }
    0u32
}
export fn main() -> U32 { bad_lowbit(4u32) }
"""),
        ("andnot_not_le_inverted_rhs", """
fn bad_andnot(a: U64, b: U64) -> U64 {
    returns(r => r <= b)
    a & (0xFFFFFFFFFFFFFFFFu64 ^ b)
}
export fn main() -> U32 { let _ = bad_andnot(10u64, 0u64); 0u32 }
"""),
    ]
    for name, src in wave_l0_negs:
        p = tmp / f"l0_neg_{name}.dew"
        p.write_text(src)
        r_n = run([str(compiler), "--prove-only", str(p)], check=False)
        if r_n.returncode != 4:
            raise RuntimeError(f"Adversarial soundness case `{name}` MUST fail with rc=4, got rc={r_n.returncode}:\n{r_n.stderr}")

    print("  [ok] prover soundness & regression tests passed (signed I32, BMC requires/no-hang, let-spec, rem guard, diamond inv, JIT gas, R4, Wave E assume/split, Layer-0 upgrades + adversarial negatives, --prove-only)")


def _read_manifest(rel_path: str, prefix: str = "") -> list[str]:
    lines = (ROOT / rel_path).read_text(encoding="utf-8").splitlines()
    out = []
    for line in lines:
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        out.append(str(ROOT / prefix / s) if prefix else str(ROOT / s))
    return out


def check_cli_tools_prove(compiler: Path) -> None:
    """Formally verify all 90 CLI tool `.dew` files (34 manifests/targets) with `--prove-only --prove-strict` and 0 assumes."""
    # Audit: zero `assume` shortcuts anywhere in tooling/ or dewbug/
    checked_files = 0
    for base in (ROOT / "tooling", ROOT / "dewbug"):
        for src in sorted(base.rglob("*.dew")):
            checked_files += 1
            assert_no_assume_statements(src, str(src.relative_to(ROOT)))

    std_deps = _read_manifest("scripts/dew/std_deps.rsp")
    dewbug_srcs = _read_manifest("dewbug/sources.txt")

    sys.path.insert(0, str(ROOT / "scripts"))
    import checked_runtime as cr  # noqa: E402

    def _native_host_files(host: str, adapter: str) -> list[str]:
        foundation = ROOT / "runtime/foundation"
        checked = ROOT / "runtime/checked"
        files = [foundation / "unit.dew", foundation / "native_memory.dew"]
        files.extend(checked / f"{m}.dew" for m in cr.SHARED)
        files.extend([checked / "native.dew", checked / f"{host}.dew"])
        if host != "linux":
            files.extend([foundation / f"{host}_platform.dew", checked / "desktop_memory.dew"])
        if host == "windows":
            files.append(foundation / "windows_arguments.dew")
        files.extend([
            checked / f"stdlib_io_{host}.dew",
            checked / "files.dew",
            checked / f"net_{host}.dew",
            checked / ("tls_linux.dew" if host == "linux" else "tls_unsupported.dew"),
            checked / f"stdlib_proc_{host}.dew",
            ROOT / "dewbug/native" / adapter,
        ])
        return [str(p) for p in files]

    manifests: list[tuple[str, list[str]]] = [
        ("dew", _read_manifest("tooling/cli/sources.txt")),
        ("dewlink", _read_manifest("tooling/cli/sources_link.txt")),
        ("dewtest", _read_manifest("tooling/cli/sources_test.txt")),
        ("dewbench", _read_manifest("tooling/cli/sources_bench.txt")),
        ("dewfuzz", _read_manifest("tooling/fuzz/sources.txt")),
        ("dewtapefuzz", _read_manifest("tooling/fuzz/sources_tape.txt")),
        ("dewpkg", _read_manifest("tooling/dewpkg/sources.txt")),
        ("dewpkg --test", ["--test"] + _read_manifest("tooling/dewpkg/sources.txt") + [str(ROOT / "tooling/dewpkg/tests.dew")]),
        ("dewdis", _read_manifest("tooling/dis/sources.txt")),
        ("dewdis wasm-js", ["--target=wasm32-js"] + _read_manifest("tooling/dis/sources_wasm.txt")),
        ("dewfmt freestanding", [
            str(ROOT / "runtime/foundation/unit.dew"),
            str(ROOT / "runtime/foundation/native_memory.dew"),
            str(ROOT / "tooling/common/syntax_lex.dew"),
            str(ROOT / "tooling/fmt/format_core.dew"),
            str(ROOT / "tooling/fmt/dew_fmt.dew"),
        ]),
        ("dewfmt portable", _read_manifest("tooling/fmt/sources_portable.txt")),
        ("analysis wasm32", ["--target=wasm32-unknown"] + _read_manifest("tooling/analysis/sources.txt", "tooling/analysis")),
        ("analysis wasm32-js", ["--target=wasm32-js"] + _read_manifest("tooling/analysis/sources.txt", "tooling/analysis")),
        ("dewbug default", dewbug_srcs),
        ("dewbug cli", ["-Fmode=cli"] + dewbug_srcs),
        ("dewbug inspect_elf", ["-Fmode=inspect_elf"] + dewbug_srcs),
        ("dewbug test", ["-Fmode=test"] + dewbug_srcs),
        ("dewbug dap", ["-Fmode=dap"] + dewbug_srcs),
        ("dewbug live_debug", ["-Fmode=live_debug"] + dewbug_srcs),
        ("dewbug wasm-js", ["--target=wasm32-js"] + _read_manifest("dewbug/sources_wasm.txt")),
        ("dewbug self_test", ["--test"] + dewbug_srcs + [str(ROOT / "dewbug/tests/self_test.dew")]),
        ("dewbug ptrace_host x64", ["--target=x86_64", "-Fvectors_enabled=on"] + _native_host_files("linux", "ptrace_host.dew")),
        ("dewbug ptrace_host a64", ["--target=aarch64", "-Fvectors_enabled=on"] + _native_host_files("linux", "ptrace_host.dew")),
        ("dewbug macos_host a64", ["--target=aarch64", "--os=macos", "-Fvectors_enabled=on"] + _native_host_files("macos", "macos_mach_host.dew")),
        ("dewbug macos_host x64", ["--target=x86_64", "--os=macos", "-Fvectors_enabled=on"] + _native_host_files("macos", "macos_mach_host.dew")),
        ("dewbug win_host x64", ["--target=x86_64", "--os=windows", "-Fvectors_enabled=on"] + _native_host_files("windows", "windows_debug_host.dew")),
        ("dewbug win_host a64", ["--target=aarch64", "--os=windows", "-Fvectors_enabled=on"] + _native_host_files("windows", "windows_debug_host.dew")),
        ("tests_bench", ["--test", str(ROOT / "tooling/cli/tests_bench.dew"), str(ROOT / "tooling/cli/bench_stats.dew")] + std_deps),
        ("tests_package", ["--test", str(ROOT / "tooling/cli/tests_package.dew"), str(ROOT / "tooling/cli/source_args.dew"), str(ROOT / "tooling/cli/package_link.dew"), str(ROOT / "tooling/cli/tune_align.dew")] + std_deps + [str(ROOT / "stdlib/json.dew")]),
        ("tests_elf_wasm", ["--test", str(ROOT / "tooling/cli/tests_elf_wasm.dew"), str(ROOT / "tooling/common/byte_pack.dew"), str(ROOT / "tooling/cli/elf_wasm.dew"), str(ROOT / "tooling/cli/checked_runtime.dew"), str(ROOT / "tooling/cli/wasm_debug.dew"), str(ROOT / "tooling/cli/link_wasm.dew"), str(ROOT / "tooling/cli/link_wasm_js.dew")] + std_deps + [str(ROOT / "stdlib/json.dew")]),
        ("tests_elf_linker", ["--test", str(ROOT / "tooling/cli/tests_elf_linker.dew"), str(ROOT / "tooling/common/byte_pack.dew"), str(ROOT / "tooling/cli/dwarf_crypto.dew"), str(ROOT / "tooling/cli/elf_wasm.dew"), str(ROOT / "tooling/cli/elf_linker.dew"), str(ROOT / "stdlib/binbuf.dew")] + std_deps),
        ("tests_dwarf_elf", ["--test", str(ROOT / "tooling/cli/tests_dwarf_elf.dew"), str(ROOT / "tooling/common/byte_pack.dew"), str(ROOT / "tooling/cli/dwarf_crypto.dew"), str(ROOT / "tooling/cli/dwarf_elf.dew"), str(ROOT / "tooling/cli/dwarf_obj.dew"), str(ROOT / "tooling/cli/elf_wasm.dew"), str(ROOT / "tooling/cli/elf_linker.dew"), str(ROOT / "stdlib/binbuf.dew")] + std_deps),
        ("tests_c_pp", ["--test", str(ROOT / "tooling/cli/tests_c_pp.dew"), str(ROOT / "tooling/common/c_pp.dew")] + std_deps),
    ]

    t0 = time.monotonic()

    def _run_manifest(entry: tuple[str, list[str]]) -> tuple[str, subprocess.CompletedProcess[bytes]]:
        name, cli_args = entry
        res = subprocess.run(
            [str(compiler), "--prove-only", "--prove-strict"] + cli_args,
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
            check=False,
        )
        return name, res

    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
        for name, res in pool.map(_run_manifest, manifests):
            if res.returncode != 0 or len(res.stdout) != 0:
                raise RuntimeError(
                    f"CLI --prove-only --prove-strict failed for `{name}` (rc={res.returncode}, stdout_bytes={len(res.stdout)}):\n"
                    f"{res.stderr.decode('utf-8', 'replace')}"
                )
    dt = time.monotonic() - t0
    print(f"  [ok] CLI tools --prove-only --prove-strict verified ({len(manifests)} manifests, {checked_files} files, 0 assumes; {dt:.2f}s)")


def check_runtime_prove(compiler: Path, tmp: Path) -> None:
    """Formally verify 100% of `runtime/**/*.dew` across checked, driver, foundation, and bench configs."""
    all_rt = sorted(ROOT.joinpath("runtime").rglob("*.dew"))
    for src in all_rt:
        assert_no_assume_statements(src, str(src.relative_to(ROOT)))

    sys.path.insert(0, str(ROOT / "scripts"))
    import checked_runtime as cr  # noqa: E402
    from debug_runtime_layout import dew_layout  # noqa: E402

    f_dir = ROOT / "runtime/foundation"
    c_dir = ROOT / "runtime/checked"
    d_dir = ROOT / "runtime/driver"
    b_dir = ROOT / "runtime/bench"
    shared = [c_dir / f"{m}.dew" for m in cr.SHARED]
    core = [c_dir / f"{m}.dew" for m in cr.COMPILER_CORE]
    drv_common = [d_dir / f"{m}.dew" for m in cr.DRIVER_SOURCES]
    layout_dew = dew_layout(tmp)

    mac_stub = tmp / "rt_mac_stub.dew"
    mac_stub.write_text(
        "fn desktop_witness(path: Address) -> U32 {\n"
        "    returns(r => r == 0u32)\n"
        "    0u32\n"
        "}\n"
    )
    win_stub = tmp / "rt_win_stub.dew"
    win_stub.write_text(
        'extern "dew.platform" { fn static_context() -> Address = "ddf_context"; }\n'
        "fn desktop_witness(path: Address) -> U32 {\n"
        "    returns(r => r == 0u32)\n"
        "    0u32\n"
        "}\n"
    )

    configs: list[tuple[str, list[str], list[Path]]] = [
        (
            "checked-linux-full",
            ["--target=x86_64", "--os=linux", "-Fvectors_enabled=on", "-Fhost_libc=on", "-Ftasks_enabled=on", "-Fdebug_inspection=on", "-Fbench_stats=on"],
            [f_dir / "unit.dew", f_dir / "native_memory.dew", *shared, c_dir / "native.dew", c_dir / "linux.dew",
             c_dir / "stdlib_io_linux.dew", c_dir / "files.dew", c_dir / "net_linux.dew", c_dir / "tls_linux.dew", c_dir / "stdlib_proc_linux.dew",
             c_dir / "tasks.dew", c_dir / "tasks_linux.dew", c_dir / "debug_inspect.dew", c_dir / "debug_tasks.dew", c_dir / "tasks_inspect.dew", layout_dew],
        ),
        (
            "checked-macos-full",
            ["--target=aarch64", "--os=macos", "-Fvectors_enabled=on", "-Ftasks_enabled=on", "-Fdebug_inspection=on"],
            [f_dir / "unit.dew", f_dir / "native_memory.dew", *shared, c_dir / "native.dew", c_dir / "macos.dew",
             f_dir / "macos_platform.dew", c_dir / "desktop_memory.dew",
             c_dir / "stdlib_io_macos.dew", c_dir / "files.dew", c_dir / "net_macos.dew", c_dir / "tls_unsupported.dew", c_dir / "stdlib_proc_macos.dew",
             c_dir / "tasks.dew", c_dir / "tasks_macos.dew", c_dir / "debug_inspect.dew", c_dir / "debug_tasks.dew", c_dir / "tasks_inspect.dew", layout_dew],
        ),
        (
            "checked-windows-full",
            ["--target=x86_64", "--os=windows", "-Fvectors_enabled=on", "-Ftasks_enabled=on", "-Fdebug_inspection=on"],
            [f_dir / "unit.dew", f_dir / "native_memory.dew", *shared, c_dir / "native.dew", c_dir / "windows.dew",
             f_dir / "windows_platform.dew", c_dir / "desktop_memory.dew", f_dir / "windows_arguments.dew",
             c_dir / "stdlib_io_windows.dew", c_dir / "files.dew", c_dir / "net_windows.dew", c_dir / "tls_unsupported.dew", c_dir / "stdlib_proc_windows.dew",
             c_dir / "tasks.dew", c_dir / "tasks_windows.dew", c_dir / "debug_inspect.dew", c_dir / "debug_tasks.dew", c_dir / "tasks_inspect.dew", layout_dew],
        ),
        (
            "checked-wasi1",
            ["--target=wasm32-wasi", "-Fvectors_enabled=on", "-Fdebug_inspection=on"],
            [f_dir / "unit.dew", *shared, c_dir / "wasm.dew",
             c_dir / "stdlib_io_wasi.dew", c_dir / "files.dew", c_dir / "net_wasi.dew", c_dir / "tls_unsupported.dew", c_dir / "stdlib_proc_wasi.dew",
             c_dir / "debug_wasm.dew"],
        ),
        (
            "checked-wasi2",
            ["--target=wasm32-wasi", "-Fvectors_enabled=on"],
            [f_dir / "unit.dew", *shared, c_dir / "wasm.dew",
             c_dir / "wasi2_cabi.dew", c_dir / "stdlib_io_wasip2.dew", c_dir / "files.dew", c_dir / "net_wasip2.dew",
             c_dir / "tls_unsupported.dew", c_dir / "stdlib_proc_unsupported.dew"],
        ),
        (
            "checked-wasm-js",
            ["--target=wasm32-js", "-Fvectors_enabled=on"],
            [f_dir / "unit.dew", *shared, c_dir / "wasm_js.dew",
             c_dir / "stdlib_io_unsupported.dew", c_dir / "net_unsupported.dew", c_dir / "tls_unsupported.dew", c_dir / "stdlib_proc_unsupported.dew"],
        ),
        (
            "driver-linux",
            ["--target=x86_64", "--os=linux", "-Fvectors_enabled=on", "-Fcompiler_host=on"],
            [f_dir / "unit.dew", f_dir / "native_memory.dew", *core, c_dir / "native.dew", c_dir / "linux.dew", *drv_common, d_dir / "linux.dew", d_dir / "test_command.dew"],
        ),
        (
            "driver-macos",
            ["--target=aarch64", "--os=macos", "-Fvectors_enabled=on", "-Fcompiler_host=on"],
            [f_dir / "unit.dew", f_dir / "native_memory.dew", *core, c_dir / "native.dew", c_dir / "macos.dew", f_dir / "macos_platform.dew", c_dir / "desktop_memory.dew", *drv_common, d_dir / "macos.dew", d_dir / "test_command.dew"],
        ),
        (
            "driver-windows",
            ["--target=x86_64", "--os=windows", "-Fvectors_enabled=on", "-Fcompiler_host=on"],
            [f_dir / "unit.dew", f_dir / "native_memory.dew", *core, c_dir / "native.dew", c_dir / "windows.dew", f_dir / "windows_platform.dew", c_dir / "desktop_memory.dew", f_dir / "windows_arguments.dew", *drv_common, d_dir / "windows.dew"],
        ),
        (
            "driver-wasm",
            ["--target=wasm32-wasi", "-Fvectors_enabled=on", "-Fcompiler_host=on"],
            [f_dir / "unit.dew", *core, c_dir / "wasm.dew", *drv_common, d_dir / "wasm.dew"],
        ),
        ("foundation-linux", ["--target=x86_64", "--os=linux"], [f_dir / "unit.dew", f_dir / "native_memory.dew", f_dir / "native_scratch.dew", f_dir / "linux.dew"]),
        ("foundation-linux-services", ["--target=x86_64", "--os=linux"], [f_dir / "unit.dew", f_dir / "native_memory.dew", f_dir / "native_scratch.dew", f_dir / "linux.dew", f_dir / "linux_services.dew"]),
        ("foundation-linux-worker", ["--target=x86_64", "--os=linux"], [f_dir / "unit.dew", f_dir / "native_memory.dew", f_dir / "native_scratch.dew", f_dir / "linux.dew", f_dir / "linux_worker.dew"]),
        ("foundation-macos", ["--target=aarch64", "--os=macos"], [f_dir / "unit.dew", f_dir / "native_memory.dew", f_dir / "native_scratch.dew", f_dir / "macos_platform.dew", mac_stub, f_dir / "macos.dew"]),
        ("foundation-windows", ["--target=x86_64", "--os=windows"], [f_dir / "unit.dew", f_dir / "native_memory.dew", f_dir / "native_scratch.dew", f_dir / "windows_platform.dew", f_dir / "windows_arguments.dew", win_stub, f_dir / "windows.dew"]),
        ("foundation-wasm", ["--target=wasm32-unknown"], [f_dir / "unit.dew", f_dir / "wasm.dew"]),
        ("foundation-wasi", ["--target=wasm32-wasi"], [f_dir / "unit.dew", f_dir / "wasm.dew", f_dir / "wasi.dew"]),
        ("foundation-wasm-socket", ["--target=wasm32-wasi"], [f_dir / "unit.dew", f_dir / "wasm.dew", f_dir / "wasm_socket.dew"]),
        ("foundation-per-hart", ["--target=riscv64", "--os=none", "--profile=kernel", "--per-hart=tp"], [f_dir / "per_hart_scratch.dew"]),
        ("bench-harness", ["--target=x86_64", "--os=linux"], [b_dir / "native_harness.dew"]),
    ]

    t0 = time.monotonic()
    covered: set[str] = set()
    for _, _, files in configs:
        for p in files:
            if p.is_relative_to(ROOT / "runtime"):
                covered.add(str(p.relative_to(ROOT)))

    def _run_rt_config(entry: tuple[str, list[str], list[Path]]) -> tuple[str, subprocess.CompletedProcess[bytes]]:
        name, flags, files = entry
        res = subprocess.run(
            [str(compiler), "--prove-only", "--prove-strict", *flags, *(str(p) for p in files)],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
            check=False,
        )
        return name, res

    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
        for name, res in pool.map(_run_rt_config, configs):
            if res.returncode != 0 or len(res.stdout) != 0:
                raise RuntimeError(
                    f"runtime --prove-only --prove-strict failed for `{name}` (rc={res.returncode}, stdout_bytes={len(res.stdout)}):\n"
                    f"{res.stderr.decode('utf-8', 'replace')}"
                )

    expected = {str(p.relative_to(ROOT)) for p in all_rt}
    missing = sorted(expected - covered)
    if missing:
        raise RuntimeError(f"Unchecked runtime/*.dew files missing from check_runtime_prove: {missing}")

    dt = time.monotonic() - t0
    print(f"  [ok] runtime --prove-only --prove-strict verified ({len(configs)} configs, {len(covered)}/{len(expected)} files, 0 assumes; {dt:.2f}s)")


def check_stdlib_prove(compiler: Path, tmp: Path) -> None:
    """Formally verify 100% of `stdlib/*.dew` modules (all 78 modules, multi-target libc, and generic instantiations)."""
    import json  # noqa: E402
    all_std = sorted(ROOT.joinpath("stdlib").glob("*.dew"))
    for src in all_std:
        assert_no_assume_statements(src, str(src.relative_to(ROOT)))

    manifest = json.loads((ROOT / "stdlib/manifest.json").read_text(encoding="utf-8"))["modules"]

    def _transitive_deps(name: str, seen: list[str] | None = None) -> list[str]:
        if seen is None:
            seen = []
        for dep in manifest[name].get("deps", []):
            if dep not in seen:
                _transitive_deps(dep, seen)
                if dep not in seen:
                    seen.append(dep)
        return seen

    drv = tmp / "stdlib_prove_drv.dew"
    drv.write_text("pub fn main() -> I32 {\n    returns(r => r == 0i32)\n    0i32\n}\n")

    t0 = time.monotonic()
    covered: set[str] = set()
    # Verify every non-libc module individually with its exact manifest dependency closure
    std_tasks: list[tuple[str, list[str]]] = []
    for mod in sorted(manifest):
        if mod.startswith("libc_"):
            continue
        deps = _transitive_deps(mod)
        files = [ROOT / f"stdlib/{d}.dew" for d in deps] + [ROOT / f"stdlib/{mod}.dew", drv]
        covered.add(f"stdlib/{mod}.dew")
        std_tasks.append((
            f"stdlib --prove-only --prove-strict failed for `{mod}`",
            [str(compiler), "--prove-only", "--prove-strict", "--target=x86_64", "--os=linux", *(str(p) for p in files)],
        ))

    # Verify all 11 pure-Dew C99 libc modules across all 7 target/OS `#feature` configs
    libc_mods = sorted(m for m in manifest if m.startswith("libc_"))
    libc_files = [ROOT / "stdlib/math.dew", ROOT / "stdlib/time.dew"] + [ROOT / f"stdlib/{m}.dew" for m in libc_mods] + [drv]
    for m in libc_mods:
        covered.add(f"stdlib/{m}.dew")
    libc_targets = [
        ["--target=x86_64", "--os=linux"],
        ["--target=aarch64", "--os=linux"],
        ["--target=riscv64", "--os=linux"],
        ["--target=x86_64", "--os=macos"],
        ["--target=aarch64", "--os=macos"],
        ["--target=x86_64", "--os=windows"],
        ["--target=wasm32-wasi"],
    ]
    for flags in libc_targets:
        std_tasks.append((
            f"stdlib libc --prove-only --prove-strict failed for {flags}",
            [str(compiler), "--prove-only", "--prove-strict", *flags, *(str(p) for p in libc_files)],
        ))

    # Verify generic instantiation of stdlib generic modules (sort, fast_sort, arrays, option, types, ptr, addr, slice, atomic, alloc_foundation, collections)
    gen_drv = tmp / "stdlib_generics_drv.dew"
    gen_drv.write_text(
        """
pub fn main() -> I32 {
    returns(r => r == 0i32)
    let a: Array<U32> = [3u32, 1u32, 2u32];
    sort(&a);
    let _ = is_sorted(&a);
    let _ = binary_search(&a, 2u32);
    let _ = array_contains(&a, 2u32);
    let _ = array_index_of(&a, 2u32);
    array_reverse(&a);
    let b: Array<I64> = [3i64, -1i64, 2i64];
    fast_sort_i64(&b);
    let o: Option<U32> = Option::Some(7u32);
    let _ = option_unwrap_or(o, 0u32);
    let _ = option_is_some(o);
    let tr: ByteTrie<U32> = ByteTrie::new();
    let k: Array<U8> = [97u8];
    let _ = tr.put_slice(&k, 0u32, 1u32, 1u32);
    let _ = tr.get_slice_opt(&k, 0u32, 1u32);
    let p = Ptr::null_ptr::<U64>();
    let _ = p.is_null();
    let _ = PhysAddr::new(4096u64).align_down();
    let s = Slice::empty::<U64>();
    let _ = s.len();
    let _ = s.is_empty();
    let at = AtomicU32::init(1u32);
    let _ = at.value;
    0i32
}
"""
    )
    gen_files = [
        ROOT / "stdlib/types.dew",
        ROOT / "stdlib/arrays.dew",
        ROOT / "stdlib/option.dew",
        ROOT / "stdlib/sort.dew",
        ROOT / "stdlib/fast_sort.dew",
        ROOT / "stdlib/trie.dew",
        ROOT / "stdlib/ptr.dew",
        ROOT / "stdlib/addr.dew",
        ROOT / "stdlib/slice.dew",
        ROOT / "stdlib/atomic.dew",
        ROOT / "stdlib/alloc_foundation.dew",
        gen_drv,
    ]
    std_tasks.append((
        "stdlib generic instantiation --prove-only --prove-strict failed",
        [str(compiler), "--prove-only", "--prove-strict", "--target=x86_64", "--os=linux", "--max-specializations=2048", *(str(p) for p in gen_files)],
    ))

    def _run_std_task(entry: tuple[str, list[str]]) -> tuple[str, subprocess.CompletedProcess[bytes]]:
        err_prefix, cmd = entry
        res = subprocess.run(
            cmd,
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
            check=False,
        )
        return err_prefix, res

    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
        for err_prefix, res in pool.map(_run_std_task, std_tasks):
            if res.returncode != 0 or len(res.stdout) != 0:
                raise RuntimeError(
                    f"{err_prefix} (rc={res.returncode}):\n"
                    f"{res.stderr.decode('utf-8', 'replace')}"
                )

    expected = {str(p.relative_to(ROOT)) for p in all_std}
    missing = sorted(expected - covered)
    if missing:
        raise RuntimeError(f"Unchecked stdlib/*.dew files missing from check_stdlib_prove: {missing}")

    dt = time.monotonic() - t0
    print(f"  [ok] stdlib --prove-only --prove-strict verified ({len(covered)}/{len(expected)} modules, 7 libc targets + generics, 0 assumes; {dt:.2f}s)")


def check_scripts_dew_prove(compiler: Path) -> None:
    """Formally verify 100% of `scripts/dew/*.dew` developer & CI scripts under `--prove-only --prove-strict`."""
    all_scripts = sorted(ROOT.joinpath("scripts/dew").glob("*.dew"))
    for src in all_scripts:
        assert_no_assume_statements(src, str(src.relative_to(ROOT)))

    std_deps = _read_manifest("scripts/dew/std_deps.rsp")
    rv_deps = [
        str(ROOT / p)
        for p in (
            "stdlib/types.dew",
            "stdlib/bytes.dew",
            "stdlib/arrays.dew",
            "stdlib/crypto.dew",
            "stdlib/strlist.dew",
            "stdlib/math.dew",
            "stdlib/numbers.dew",
            "stdlib/io.dew",
            "stdlib/fs.dew",
            "stdlib/files.dew",
            "stdlib/args.dew",
            "stdlib/env.dew",
            "stdlib/path.dew",
            "stdlib/process.dew",
            "stdlib/platform.dew",
            "tooling/cli/cli_util.dew",
            "self_host/00_schema/ir_opcodes.dew",
            "self_host/00_schema/native_bytes.dew",
            "self_host/30_backends/riscv64.dew",
        )
    ]
    x86_deps = [
        str(ROOT / p)
        for p in (
            "stdlib/types.dew",
            "stdlib/bytes.dew",
            "stdlib/arrays.dew",
            "stdlib/crypto.dew",
            "stdlib/strlist.dew",
            "stdlib/math.dew",
            "stdlib/numbers.dew",
            "stdlib/io.dew",
            "stdlib/fs.dew",
            "stdlib/files.dew",
            "stdlib/args.dew",
            "stdlib/env.dew",
            "stdlib/path.dew",
            "stdlib/process.dew",
            "stdlib/platform.dew",
            "stdlib/compress.dew",
            "tooling/cli/cli_util.dew",
            "self_host/00_schema/ir_opcodes.dew",
            "self_host/00_schema/native_bytes.dew",
            "self_host/30_backends/x86.dew",
        )
    ]
    arm64_deps = [
        str(ROOT / rel)
        for rel in (
            "stdlib/types.dew",
            "stdlib/bytes.dew",
            "stdlib/arrays.dew",
            "stdlib/crypto.dew",
            "stdlib/strlist.dew",
            "stdlib/math.dew",
            "stdlib/numbers.dew",
            "stdlib/io.dew",
            "stdlib/fs.dew",
            "stdlib/files.dew",
            "stdlib/args.dew",
            "stdlib/env.dew",
            "stdlib/path.dew",
            "stdlib/process.dew",
            "stdlib/platform.dew",
            "stdlib/compress.dew",
            "tooling/cli/cli_util.dew",
            "self_host/00_schema/ir_opcodes.dew",
            "self_host/00_schema/native_bytes.dew",
            "self_host/30_backends/aarch64.dew",
        )
    ]

    entries: list[tuple[str, list[str]]] = [
        ("build_dewbug.dew", std_deps + [str(ROOT / "scripts/dew/build_dewbug.dew")]),
        ("build_fmt.dew", std_deps + [str(ROOT / "scripts/dew/build_fmt.dew")]),
        ("build_language_service.dew", std_deps + [str(ROOT / "scripts/dew/build_language_service.dew")]),
        ("check_cli_consistency.dew", std_deps + [str(ROOT / "scripts/dew/check_cli_consistency.dew")]),
        ("check_dew_tests.dew", std_deps + [str(ROOT / "scripts/dew/check_dew_tests.dew")]),
        ("check_diagnostics.dew", std_deps + [str(ROOT / "scripts/dew/check_diagnostics.dew")]),
        ("check_loop_alignment.dew", std_deps + [str(ROOT / "scripts/dew/check_loop_alignment.dew")]),
        ("check_register_clobbers.dew", std_deps + [str(ROOT / "scripts/dew/check_register_clobbers.dew")]),
        ("check_register_spills.dew", std_deps + [str(ROOT / "scripts/dew/check_register_spills.dew")]),
        ("self_host_matrix.dew", std_deps + [str(ROOT / "scripts/dew/self_host_matrix.dew")]),
        ("check_rv64_priv_encoder.dew", rv_deps + [str(ROOT / "scripts/dew/check_rv64_priv_encoder.dew")]),
        ("check_rv64_bitmanip_encoder.dew", rv_deps + [str(ROOT / "scripts/dew/check_rv64_bitmanip_encoder.dew")]),
        ("check_arm64_priv_encoder.dew", arm64_deps + [str(ROOT / "scripts/dew/check_arm64_priv_encoder.dew")]),
        ("check_x86_encoder.dew", x86_deps + [str(ROOT / "scripts/dew/check_x86_encoder.dew")]),
    ]

    t0 = time.monotonic()
    covered: set[str] = {f"scripts/dew/{name}" for name, _ in entries}

    def _run_script_entry(entry: tuple[str, list[str]]) -> tuple[str, subprocess.CompletedProcess[bytes]]:
        name, files = entry
        res = subprocess.run(
            [str(compiler), "--prove-only", "--prove-strict", "--target=x86_64", "--os=linux", *files],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
            check=False,
        )
        return name, res

    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
        for name, res in pool.map(_run_script_entry, entries):
            if res.returncode != 0 or len(res.stdout) != 0:
                raise RuntimeError(
                    f"scripts/dew --prove-only --prove-strict failed for `{name}` (rc={res.returncode}):\n"
                    f"{res.stderr.decode('utf-8', 'replace')}"
                )

    expected = {str(p.relative_to(ROOT)) for p in all_scripts}
    missing = sorted(expected - covered)
    if missing:
        raise RuntimeError(f"Unchecked scripts/dew/*.dew files missing from check_scripts_dew_prove: {missing}")

    dt = time.monotonic() - t0
    print(f"  [ok] scripts/dew --prove-only --prove-strict verified ({len(covered)}/{len(expected)} scripts, 0 assumes; {dt:.2f}s)")


def check_self_host_prove(compiler: Path, tmp: Path) -> None:
    """Formally verify all self_host/ compiler sources with `--prove-strict` across x86_64 + wasm32."""
    manifest = ROOT / "self_host/sources.txt"
    rel_files = [
        line.strip()
        for line in manifest.read_text().splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    sources = [str(ROOT / "self_host" / rel) for rel in rel_files]

    # Audit: zero `assume` shortcuts anywhere in self_host/
    for rel, src_path in zip(rel_files, sources):
        assert_no_assume_statements(Path(src_path), f"self_host/{rel}")

    obj_rel = tmp / "self_host_prove_rel.o"
    obj_dbg = tmp / "self_host_prove_dbg.o"

    def _run_prove(cmd: list[str], out_path: Path | None, label: str) -> float:
        t_start = time.monotonic()
        if out_path is not None:
            with out_path.open("wb") as f:
                res = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE, text=True, check=False)
        else:
            res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"{label} failed (rc={res.returncode}):\n{res.stderr}")
        return time.monotonic() - t_start

    # Run x86_64 release, wasm32 release, and x86_64 release+debug-info=full concurrently.
    with ThreadPoolExecutor(max_workers=3) as pool:
        f_x86 = pool.submit(
            _run_prove,
            [str(compiler), "--opt=release", "--prove-strict", "--target=x86_64"] + sources,
            obj_rel,
            "self_host --prove-strict --target=x86_64",
        )
        f_wasm = pool.submit(
            _run_prove,
            [str(compiler), "--opt=release", "--prove-strict"] + sources,
            None,
            "self_host --prove-strict (wasm32)",
        )
        f_dbg = pool.submit(
            _run_prove,
            [str(compiler), "--opt=release", "--prove-strict", "--debug-info=full", "--target=x86_64"] + sources,
            obj_dbg,
            "self_host --prove-strict --debug-info=full",
        )
        dt_x86 = f_x86.result()
        dt_wasm = f_wasm.result()
        f_dbg.result()

    # Verify --opt=release --prove-strict --debug-info=full emits byte-identical .text to --opt=release --prove-strict
    run([_objcopy_bin(), "-O", "binary", "--only-section=.text", str(obj_rel), str(tmp / "sh_rel.text")])
    run([_objcopy_bin(), "-O", "binary", "--only-section=.text", str(obj_dbg), str(tmp / "sh_dbg.text")])
    rel_bytes = (tmp / "sh_rel.text").read_bytes()
    dbg_bytes = (tmp / "sh_dbg.text").read_bytes()
    if rel_bytes != dbg_bytes:
        raise RuntimeError("self_host --prove-strict --debug-info=full .text differs from --prove-strict release .text!")

    print(
        f"  [ok] self_host --prove-strict verified ({len(sources)} files, 0 assumes; "
        f"x86_64={dt_x86:.2f}s, wasm32={dt_wasm:.2f}s, debug-info=full .text={len(rel_bytes)} bytes identical)"
    )


def check_prove_strict(compiler: Path, dew_cli: Path, tmp: Path) -> None:
    """Verify `--prove-strict` rejects any unproven function, `assume`, or empty proof unit as `[UNDECIDED]`."""
    strict_fail_cases = [
        (
            "no_formal_stmts",
            "[UNDECIDED]",
            "unproven function",
            """
fn add1(x: U32) -> U32 {
    x + 1u32
}

export fn main() -> U32 {
    returns(r => r == 2u32)
    add1(1u32)
}
""",
        ),
        (
            "const_folded_no_formal_stmts",
            "[UNDECIDED]",
            "unproven function",
            """
fn answer() -> U32 {
    42u32
}

export fn main() -> U32 {
    returns(r => r == 42u32)
    answer()
}
""",
        ),
        (
            "requires_only_unproven",
            "[UNDECIDED]",
            "unproven function",
            """
fn safe_div(a: U32, b: U32) -> U32 {
    requires b > 0u32
    a / b
}

export fn main() -> U32 {
    returns(r => r == 5u32)
    safe_div(10u32, 2u32)
}
""",
        ),
        (
            "assume_forbidden",
            "[UNDECIDED]",
            "assume (forbidden under --prove-strict)",
            """
fn cheated(x: U32) -> U32 {
    assume x <= 10u32
    prove x <= 10u32
    x
}

export fn main() -> U32 {
    returns(r => r == 1u32)
    cheated(1u32)
}
""",
        ),
        (
            "empty_proof_unit",
            "[UNDECIDED]",
            "unproven function",
            """
proof "empty" {
}

export fn main() -> U32 {
    returns(r => r == 0u32)
    0u32
}
""",
        ),
        (
            "guard_fn_unproven",
            "[UNDECIDED]",
            "unproven function",
            """
fn guarded_inc(x: U32) -> U32 {
    guard x == 0u32 return 1u32
    x + 1u32
}

export fn main() -> U32 {
    returns(r => r == 1u32)
    guarded_inc(0u32)
}
""",
        ),
    ]

    for name, want_tag, want_detail, src in strict_fail_cases:
        p = tmp / f"strict_fail_{name}.dew"
        p.write_text(src)
        r = run([str(compiler), "--prove-strict", str(p)], check=False)
        if r.returncode != 4:
            raise RuntimeError(
                f"--prove-strict case `{name}` expected exit 4, got rc={r.returncode}:\n{r.stderr}"
            )
        if want_tag not in r.stderr or want_detail not in r.stderr:
            raise RuntimeError(
                f"--prove-strict case `{name}` missing `{want_tag}` / `{want_detail}`:\n{r.stderr}"
            )

    # Duplicate `--prove-strict` fails with usage error (exit 2)
    dup_src = tmp / "strict_fail_no_formal_stmts.dew"
    r_dup = run([str(compiler), "--prove-strict", "--prove-strict", str(dup_src)], check=False)
    if r_dup.returncode != 2 or "duplicate --prove-strict" not in r_dup.stderr:
        raise RuntimeError(f"duplicate --prove-strict expected rc=2, got rc={r_dup.returncode}:\n{r_dup.stderr}")

    # `fixtures/formal/verified_suite.dew` has unproven `main`/`use_found`/`safe_div` -> must fail `--prove-strict`!
    suite_path = ROOT / "fixtures/formal/verified_suite.dew"
    r_suite = run([str(compiler), "--prove-only", "--prove-strict", str(suite_path)], check=False)
    if r_suite.returncode != 4 or "[UNDECIDED]" not in r_suite.stderr:
        raise RuntimeError(
            f"verified_suite.dew should fail --prove-strict with [UNDECIDED] (rc=4), got rc={r_suite.returncode}:\n{r_suite.stderr}"
        )

    # Fully proven module (regular fn, guard-split fn, recursive fn, spec fn, proof block, main) PASSES!
    strict_ok = tmp / "strict_ok.dew"
    strict_ok.write_text(
        """
spec fn double_spec(x: U32) -> U32 {
    x + x
}

fn clamp_add(a: U32, b: U32) -> U32 {
    requires a <= 100u32
    requires b <= 100u32
    returns(r => r <= 200u32)
    a + b
}

fn guarded_sum(xs: &Array<U32>) -> U32 {
    guard xs.length == 0u32 return 0u32
    var i = 0u32;
    var acc = 0u32;
    while i < xs.length {
        invariant i <= xs.length
        decreases xs.length - i
        acc = acc + xs[i];
        i = i + 1u32;
    }
    acc
}

recursive fn gcd(a: U32, b: U32) -> U32 {
    decreases b
    if b == 0u32 { return a; }
    gcd(b, a % b)
}

proof "strict ok checks" {
    prove clamp_add(10u32, 20u32) == 30u32
    prove double_spec(7u32) == 14u32
    prove gcd(48u32, 18u32) == 6u32
}

export fn main() -> U32 {
    returns(r => r <= 200u32)
    let a: Array<U32> = [1u32, 2u32];
    let _ = guarded_sum(&a);
    let _ = gcd(48u32, 18u32);
    clamp_add(10u32, 20u32)
}
"""
    )
    for label, cmd in [
        ("dewdrop-dew --prove-strict", [str(compiler), "--prove-strict", str(strict_ok)]),
        ("dewdrop-dew --prove-only --prove-strict", [str(compiler), "--prove-only", "--prove-strict", str(strict_ok)]),
        ("dew prove --prove-strict", [str(dew_cli), "prove", "--prove-strict", "--no-auto-stdlib", str(strict_ok)]),
        ("dew check --prove-strict", [str(dew_cli), "check", "--prove-strict", "--no-auto-stdlib", str(strict_ok)]),
    ]:
        r_ok = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, check=False)
        if r_ok.returncode != 0:
            raise RuntimeError(f"{label} failed on fully proven module (rc={r_ok.returncode}):\n{r_ok.stderr}")

    print(f"  [ok] --prove-strict checks passed ({len(strict_fail_cases)} strict-reject + dup + suite-reject + 4 pass modes)")


def check_phase1_compositional_lemmas(dew_cli: Path, tmp: Path) -> None:
    """Verify Phase 1 compositional lemmas, `theorem`, `==>`, `<==>`, and `have` end-to-end."""
    fixture = ROOT / "fixtures/formal/phase1_compositional_lemmas.dew"

    # 1. Positive checks: --prove-only --prove-strict (via `dew prove --prove-strict`)
    r_strict = run(
        [str(dew_cli), "prove", "--prove-strict", "--no-auto-stdlib", str(fixture)],
        check=False,
    )
    if r_strict.returncode != 0:
        raise RuntimeError(
            f"phase1 fixture failed `dew prove --prove-strict` (rc={r_strict.returncode}):\n{r_strict.stderr}"
        )

    # 2. Build and run parity: --prove ON vs --prove OFF
    bin_on = tmp / "phase1_prove_on"
    bin_off = tmp / "phase1_prove_off"
    r_build_on = run(
        [str(dew_cli), "build", "--prove", "--no-auto-stdlib", "-o", str(bin_on), str(fixture)],
        check=False,
    )
    if r_build_on.returncode != 0:
        raise RuntimeError(
            f"phase1 fixture failed `dew build --prove` (rc={r_build_on.returncode}):\n{r_build_on.stderr}"
        )
    r_build_off = run(
        [str(dew_cli), "build", "--no-auto-stdlib", "-o", str(bin_off), str(fixture)],
        check=False,
    )
    if r_build_off.returncode != 0:
        raise RuntimeError(
            f"phase1 fixture failed `dew build` (--prove OFF) (rc={r_build_off.returncode}):\n{r_build_off.stderr}"
        )
    run_on = run([str(bin_on)], check=False)
    run_off = run([str(bin_off)], check=False)
    if run_on.returncode != 0 or run_off.returncode != 0 or run_on.stdout != run_off.stdout:
        raise RuntimeError(
            f"phase1 runtime parity mismatch: on=(rc={run_on.returncode}, out={run_on.stdout!r}), "
            f"off=(rc={run_off.returncode}, out={run_off.stdout!r})"
        )

    # 3. Negative checks (MUST fail closed!)
    neg_cases = [
        (
            "self_recursive_lemma",
            ["prove", "--no-auto-stdlib"],
            """
lemma loop_bad(x: U32) {
    loop_bad(x)
    prove false
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "mutually_cyclic_lemmas",
            ["prove", "--no-auto-stdlib"],
            """
lemma cyc_a(x: U32) {
    cyc_b(x)
    prove false
}
lemma cyc_b(x: U32) {
    cyc_a(x)
    prove false
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "exec_fn_calls_lemma",
            ["prove", "--no-auto-stdlib"],
            """
lemma helper_lem(x: U32) {
    prove x <= 255u32
}
fn exec_calls_lemma(x: U32) -> U32 {
    helper_lem(x);
    x
}
export fn main() -> U32 { exec_calls_lemma(1u32) }
""",
        ),
        (
            "lemma_unsatisfied_requires",
            ["prove", "--no-auto-stdlib"],
            """
lemma need_small(x: U32) {
    requires x <= 10u32
    prove x <= 20u32
}
lemma bad_caller(x: U32) {
    requires x <= 50u32
    need_small(x)
    prove x <= 50u32
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "lemma_assume_strict",
            ["prove", "--prove-strict", "--no-auto-stdlib"],
            """
lemma helper_assume(x: U32) {
    assume x <= 10u32
    prove x <= 10u32
}
lemma strict_caller(x: U32) {
    helper_assume(x)
    prove x <= 10u32
}
export fn main() -> U32 {
    returns(r => r == 0u32)
    0u32
}
""",
        ),
        (
            "false_implication",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_imp(x: U32) {
    prove (x < 10u32) ==> (x < 5u32)
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "false_iff",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_iff(x: U32) {
    prove (x < 10u32) <==> (x < 5u32)
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "false_have",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_have(x: U32) {
    requires x < 10u32
    have h: x < 5u32
    prove x < 10u32
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "imp_outside_proof_expr",
            ["check", "--no-auto-stdlib"],
            """
fn bad_imp_exec(a: Bool, b: Bool) -> Bool {
    a ==> b
}
export fn main() -> U32 { if bad_imp_exec(true, false) { 1u32 } else { 0u32 } }
""",
        ),
        (
            "iff_outside_proof_expr",
            ["check", "--no-auto-stdlib"],
            """
fn bad_iff_exec(a: Bool, b: Bool) -> Bool {
    a <==> b
}
export fn main() -> U32 { if bad_iff_exec(true, false) { 1u32 } else { 0u32 } }
""",
        ),
        (
            "unsound_i8_imp",
            ["prove", "--no-auto-stdlib"],
            """
lemma unsound_i8(x: I8) {
    prove (x >= -1i8) ==> false
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "unsound_i8_iff",
            ["prove", "--no-auto-stdlib"],
            """
lemma unsound_i8_iff(x: I8) {
    prove (x >= -1i8) <==> false
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "arr_elem_mut_after_lemma",
            ["prove", "--no-auto-stdlib"],
            """
lemma arr_zero(a: &Array<U32>) {
    requires a.length >= 1u32
    assume a[0u32] == 0u32
    prove a[0u32] == 0u32
}
fn bad_arr_mut(a: &Array<U32>) -> U32 {
    requires a.length >= 1u32
    proof { arr_zero(a) }
    a[0u32] = 99u32;
    prove a[0u32] == 0u32
    a[0u32]
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "lemma_spec_fn_cycle",
            ["prove", "--no-auto-stdlib"],
            """
lemma cyc_l(x: U32) {
    let _ = cyc_s(x);
    prove false
}
spec fn cyc_s(x: U32) -> U32 {
    cyc_l(x);
    x
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "branch_have_no_leak",
            ["prove", "--no-auto-stdlib"],
            """
fn bad_branch_have(x: U32) -> U32 {
    requires x <= 20u32
    if x < 10u32 {
        have h: x <= 9u32
        x
    } else {
        prove x <= 9u32
        x
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "if_pat_guard_stops_before_or",
            ["check", "--no-auto-stdlib"],
            """
enum M { Some(U32); None; }
fn f(opt: M, fallback: Bool) -> U32 {
    if opt is M::Some(v) && v > 0u32 || fallback { 1u32 } else { 0u32 }
}
export fn main() -> U32 { f(M::None, true) }
""",
        ),
    ]
    phase1_frontend_rejects = frozenset({
        "self_recursive_lemma",
        "mutually_cyclic_lemmas",
        "imp_outside_proof_expr",
        "iff_outside_proof_expr",
        "lemma_spec_fn_cycle",
        "if_pat_guard_stops_before_or",
    })
    for name, cli_flags, src in neg_cases:
        p = tmp / f"phase1_neg_{name}.dew"
        p.write_text(src)
        res = run([str(dew_cli)] + cli_flags + [str(p)], check=False)
        expected_rc = 1 if name in phase1_frontend_rejects else 4
        if res.returncode != expected_rc:
            raise RuntimeError(
                f"phase1 negative case `{name}` expected rc={expected_rc}, got rc={res.returncode}:\n{res.stderr}"
            )
    print(f"  [ok] Phase 1 compositional lemmas passed (strict + ON/OFF parity + {len(neg_cases)} fail-closed negatives)")


def check_phase2_generics_cases_calc_rw(dew_cli: Path, tmp: Path) -> None:
    """Verify Phase 2 generic lemmas/theorems, `by cases`, `calc`, and `by rw` end-to-end."""
    fixture = ROOT / "fixtures/formal/phase2_generics_cases_calc_rw.dew"
    assert_no_assume_statements(fixture, "fixtures/formal/phase2_generics_cases_calc_rw.dew")

    # 1. Positive checks: --prove-only --prove-strict (via `dew prove --prove-strict`)
    r_strict = run(
        [str(dew_cli), "prove", "--prove-strict", "--no-auto-stdlib", str(fixture)],
        check=False,
    )
    if r_strict.returncode != 0:
        raise RuntimeError(
            f"phase2 fixture failed `dew prove --prove-strict` (rc={r_strict.returncode}):\n{r_strict.stderr}"
        )

    # 2. Build and run parity: --prove ON vs --prove OFF
    bin_on = tmp / "phase2_prove_on"
    bin_off = tmp / "phase2_prove_off"
    r_build_on = run(
        [str(dew_cli), "build", "--prove", "--no-auto-stdlib", "-o", str(bin_on), str(fixture)],
        check=False,
    )
    if r_build_on.returncode != 0:
        raise RuntimeError(
            f"phase2 fixture failed `dew build --prove` (rc={r_build_on.returncode}):\n{r_build_on.stderr}"
        )
    r_build_off = run(
        [str(dew_cli), "build", "--no-auto-stdlib", "-o", str(bin_off), str(fixture)],
        check=False,
    )
    if r_build_off.returncode != 0:
        raise RuntimeError(
            f"phase2 fixture failed `dew build` (--prove OFF) (rc={r_build_off.returncode}):\n{r_build_off.stderr}"
        )
    run_on = run([str(bin_on)], check=False)
    run_off = run([str(bin_off)], check=False)
    if run_on.returncode != 0 or run_off.returncode != 0 or run_on.stdout != run_off.stdout:
        raise RuntimeError(
            f"phase2 runtime parity mismatch: on=(rc={run_on.returncode}, out={run_on.stdout!r}), "
            f"off=(rc={run_off.returncode}, out={run_off.stdout!r})"
        )

    # 3. Negative checks (MUST fail closed with non-zero exit and no crash/trap)
    neg_cases = [
        (
            "generic_lemma_false_inst",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_gen<T>(x: T) {
    prove x != x
}
lemma caller(a: U32) {
    bad_gen::<U32>(a)
    prove a != a
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "by_cases_one_arm_false",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_cases(x: U32) {
    requires x <= 20u32
    by cases x < 10u32
    prove x < 10u32
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "by_cases_unbounded_int",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_unbounded_cases(x: U32) {
    by cases x
    prove x == 0u32
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "calc_mixed_directions",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_calc_dir(a: U32, b: U32, c: U32) {
    requires a <= b && b >= c
    calc {
        a <= b
        >= c
    }
    prove a <= c
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "calc_false_step",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_calc_step(a: U32, b: U32, c: U32) {
    requires a <= b
    calc {
        a <= b
        == c
    }
    prove a <= c
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "rw_without_eq",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_rw_no_eq(a: U32, b: U32) {
    requires a <= 10u32 && b <= 10u32
    have h: a <= 10u32
    by rw [h]
    prove a + 1u32 == b + 1u32
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "rw_empty_brackets",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_rw_empty(a: U32, b: U32) {
    requires a == b
    by rw []
    prove a + 1u32 == b + 1u32
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "generic_lemma_called_from_exec_fn",
            ["prove", "--no-auto-stdlib"],
            """
lemma gen_id<T>(x: T) {
    prove x == x
}
fn exec_calls_gen(x: U32) -> U32 {
    gen_id::<U32>(x);
    x
}
export fn main() -> U32 { exec_calls_gen(1u32) }
""",
        ),
        (
            "calc_assume_false",
            ["prove", "--prove-strict", "--no-auto-stdlib"],
            """
lemma bad_calc_assume(a: U32, b: U32) {
    calc {
        a == b by { assume false; }
    }
    prove a == b
}
export fn main() -> U32 {
    returns(r => r == 0u32)
    0u32
}
""",
        ),
        (
            "rw_nonexistent_name",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_rw_missing(a: U32, b: U32) {
    requires a == b
    by rw [completely_nonexistent]
    prove a + 1u32 == b + 1u32
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "rw_unrelated_does_not_borrow_h_real",
            ["prove", "--no-auto-stdlib"],
            """
spec fn step_f(x: U8) -> U8 { x + 1u8 }
spec fn step_g(x: U8) -> U8 { 1u8 + x }
lemma lem_fg(x: U8) {
    prove step_f(x) == step_g(x)
    by bmc(256)
}
lemma bad_rw_unrelated(x: U8, y: U8, z: U8) {
    requires y == z
    have h_real: step_f(x) == step_g(x) { lem_fg(x) }
    have h_unrelated: y == z
    by rw [h_unrelated]
    prove step_f(x) + 1u8 == step_g(x) + 1u8
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "rw_impure_trapping_exec_fn",
            ["prove", "--no-auto-stdlib"],
            """
fn trap_div(x: U32) -> U32 {
    10u32 / x
}
lemma bad_rw_exec_call(a: U32, b: U32) {
    requires a == b
    have h1: a == b
    by rw [h1]
    prove trap_div(a) == trap_div(b)
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "rw_non_spec_recursive_call",
            ["prove", "--no-auto-stdlib"],
            """
recursive fn rec_exec(x: U32) -> U32 {
    if x == 0u32 { 0u32 } else { rec_exec(x - 1u32) + 1u32 }
}
lemma bad_rw_rec_exec_call(a: U32, b: U32) {
    requires a == b
    have h1: a == b
    by rw [h1]
    prove rec_exec(a) == rec_exec(b)
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "rw_arr_read_across_mutation",
            ["prove", "--no-auto-stdlib"],
            """
fn bad_rw_arr_mut(arr: &Array<U32>, y: U32) -> U32 {
    requires arr.length >= 1u32
    let old = arr[0u32];
    have h1: arr[0u32] == old
    arr[0u32] = y;
    by rw [h1]
    prove arr[0u32] == old
    arr[0u32]
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "by_cases_signed_i8_one_false",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_signed_i8_cases(x: I8) {
    requires x >= -3i8 && x <= 3i8
    by cases x
    prove (if x < 0i8 { 0i8 - x } else { x }) < 3i8
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "by_cases_enum_one_false",
            ["prove", "--no-auto-stdlib"],
            """
enum Color {
    Red;
    Green;
    Blue;
}
lemma bad_enum_cases(c: Color) {
    by cases c
    prove (match c {
        Color::Red => 1u32
        Color::Green => 2u32
        Color::Blue => 0u32
    }) >= 1u32
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "by_cases_non_dominating_branch",
            ["prove", "--no-auto-stdlib"],
            """
fn bad_branch_cases(tag: U32, dummy: U32, flag: Bool) -> U32 {
    requires tag <= 7u32
    if flag {
        by cases tag
        dummy
    } else {
        prove (if tag == 0u32 { 1u32 } else if tag == 1u32 { 2u32 } else if tag == 2u32 { 4u32 } else if tag == 3u32 { 8u32 } else if tag == 4u32 { 16u32 } else if tag == 5u32 { 32u32 } else if tag == 6u32 { 64u32 } else { 128u32 }) == (1u32 << tag)
        tag
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "calc_le_chain_proves_strict_lt",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_calc_nonstrict(a: U32, b: U32, c: U32, d: U32) {
    requires a <= b && b <= c && c <= d
    calc {
        a <= b
        <= c
        <= d
    }
    prove a < d
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "float_nan_eq_self",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_f32_refl(x: F32, y: F64) {
    prove x == x && y == y
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "time_travel_store_unsound",
            ["prove", "--no-auto-stdlib"],
            """
fn bad_time_travel(arr: &Array<U32>, row: U32) -> U32 {
    requires arr.length >= 2u32 && row < arr.length
    let before = arr[row];
    prove before == 42u32
    arr[row] = 42u32;
    before
}
export fn main() -> U32 { 0u32 }
""",
        ),
    ]
    phase2_frontend_rejects = frozenset({
        "calc_mixed_directions",
        "rw_empty_brackets",
        "calc_assume_false",
        "rw_nonexistent_name",
    })
    for name, cli_flags, src in neg_cases:
        p = tmp / f"phase2_neg_{name}.dew"
        p.write_text(src)
        res = run([str(dew_cli)] + cli_flags + [str(p)], check=False)
        expected_rc = 1 if name in phase2_frontend_rejects else 4
        if res.returncode != expected_rc:
            raise RuntimeError(
                f"phase2 negative case `{name}` expected rc={expected_rc}, got rc={res.returncode}:\n{res.stderr}"
            )
    print(f"  [ok] Phase 2 generics/cases/calc/rw passed (strict + ON/OFF parity + {len(neg_cases)} fail-closed negatives)")


def check_phase3_inductive_lemmas(dew_cli: Path, tmp: Path) -> None:
    """Verify Phase 3 inductive `recursive lemma`/`theorem`/`spec fn` and lexicographic `decreases`."""
    fixture = ROOT / "fixtures/formal/phase3_inductive_lemmas.dew"
    assert_no_assume_statements(fixture, "fixtures/formal/phase3_inductive_lemmas.dew")

    # 1. Positive checks: --prove-strict
    r_strict = run(
        [str(dew_cli), "prove", "--prove-strict", "--no-auto-stdlib", str(fixture)],
        check=False,
    )
    if r_strict.returncode != 0:
        raise RuntimeError(
            f"phase3 fixture failed `dew prove --prove-strict` (rc={r_strict.returncode}):\n{r_strict.stderr}"
        )

    # 2. Build and run parity: --prove ON vs --prove OFF
    bin_on = tmp / "phase3_prove_on"
    bin_off = tmp / "phase3_prove_off"
    r_build_on = run(
        [str(dew_cli), "build", "--prove", "--no-auto-stdlib", "-o", str(bin_on), str(fixture)],
        check=False,
    )
    if r_build_on.returncode != 0:
        raise RuntimeError(
            f"phase3 fixture failed `dew build --prove` (rc={r_build_on.returncode}):\n{r_build_on.stderr}"
        )
    r_build_off = run(
        [str(dew_cli), "build", "--no-auto-stdlib", "-o", str(bin_off), str(fixture)],
        check=False,
    )
    if r_build_off.returncode != 0:
        raise RuntimeError(
            f"phase3 fixture failed `dew build` (--prove OFF) (rc={r_build_off.returncode}):\n{r_build_off.stderr}"
        )
    run_on = run([str(bin_on)], check=False)
    run_off = run([str(bin_off)], check=False)
    if run_on.returncode != 0 or run_off.returncode != 0 or run_on.stdout != run_off.stdout:
        raise RuntimeError(
            f"phase3 runtime parity mismatch: on=(rc={run_on.returncode}, out={run_on.stdout!r}), "
            f"off=(rc={run_off.returncode}, out={run_off.stdout!r})"
        )

    # 3. Negative checks (MUST fail closed with non-zero exit and no crash/trap)
    neg_cases = [
        (
            "non_recursive_self_call",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_self(n: U32) {
    requires n <= 10u32
    decreases n
    if n == 0u32 {
        prove n + n >= n
    } else {
        bad_self(n - 1u32)
        prove n + n >= n
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "recursive_no_decreases",
            ["prove", "--no-auto-stdlib"],
            """
recursive lemma bad_nodec(n: U32) {
    requires n <= 10u32
    if n == 0u32 {
        prove n + n >= n
    } else {
        bad_nodec(n - 1u32)
        prove n + n >= n
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "mutual_recursive_lemmas",
            ["prove", "--no-auto-stdlib"],
            """
recursive lemma mut_a(n: U32) {
    requires n <= 10u32
    decreases n
    if n == 0u32 {
        prove n >= 0u32
    } else {
        mut_b(n - 1u32)
        prove n >= 0u32
    }
}
recursive lemma mut_b(n: U32) {
    requires n <= 10u32
    decreases n
    if n == 0u32 {
        prove n >= 0u32
    } else {
        mut_a(n - 1u32)
        prove n >= 0u32
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "non_decreasing_self_call",
            ["prove", "--no-auto-stdlib"],
            """
recursive lemma bad_eq(n: U32) {
    requires n <= 10u32
    decreases n
    if n == 0u32 {
        prove n + n >= n
    } else {
        bad_eq(n)
        prove n + n >= n
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "increasing_self_call",
            ["prove", "--no-auto-stdlib"],
            """
recursive lemma bad_inc(n: U32) {
    requires n <= 10u32
    decreases n
    if n >= 10u32 {
        prove n + n >= n
    } else {
        bad_inc(n + 1u32)
        prove n + n >= n
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "unsigned_underflow_unguarded",
            ["prove", "--no-auto-stdlib"],
            """
recursive lemma bad_underflow(n: U32) {
    requires n <= 10u32
    decreases n
    bad_underflow(n - 1u32)
    prove n + n >= n
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "signed_negative_measure",
            ["prove", "--no-auto-stdlib"],
            """
recursive lemma bad_signed(n: I32) {
    requires n <= 10i32
    decreases n
    if n == 0i32 {
        prove n == 0i32
    } else {
        bad_signed(n - 1i32)
        prove n <= 10i32
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "lex_primary_increases",
            ["prove", "--no-auto-stdlib"],
            """
recursive lemma bad_lex_inc(m: U32, n: U32) {
    requires m <= 10u32 && n <= 10u32
    decreases (m, n)
    if n > 0u32 && m < 10u32 {
        bad_lex_inc(m + 1u32, n - 1u32)
        prove m <= 10u32
    } else {
        prove m <= 10u32
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "lex_both_equal",
            ["prove", "--no-auto-stdlib"],
            """
recursive lemma bad_lex_eq(m: U32, n: U32) {
    requires m <= 10u32 && n <= 10u32
    decreases (m, n)
    if m == 0u32 && n == 0u32 {
        prove m <= 10u32
    } else {
        bad_lex_eq(m, n)
        prove m <= 10u32
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "missing_base_case",
            ["prove", "--no-auto-stdlib"],
            """
recursive lemma bad_nobase(n: U32) {
    requires n <= 10u32
    decreases n
    if n > 0u32 {
        bad_nobase(n - 1u32)
        prove n == 999u32
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "mismatched_base_case",
            ["prove", "--no-auto-stdlib"],
            """
recursive lemma bad_base_mismatch(n: U32) {
    requires n <= 10u32
    decreases n
    if n == 0u32 {
        prove true
    } else {
        bad_base_mismatch(n - 1u32)
        prove n == 999u32
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "violated_requires_on_self_call",
            ["prove", "--no-auto-stdlib"],
            """
recursive lemma bad_req(n: U32) {
    requires n >= 5u32 && n <= 20u32
    decreases n
    if n == 5u32 {
        prove n >= 5u32
    } else {
        bad_req(n - 2u32)
        prove n >= 5u32
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "structural_enum_non_subterm",
            ["prove", "--no-auto-stdlib"],
            """
enum Peano { Zero; Succ(Peano) }
recursive lemma peano_bad(p: Peano, k: U32) {
    requires k <= 100u32
    decreases p
    match p {
        Zero => { prove k <= 100u32 };
        Succ(_) => { peano_bad(p, k); prove k <= 100u32 };
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "sum_to_ge_n_without_bound",
            ["prove", "--no-auto-stdlib"],
            """
recursive spec fn sum_to(n: U32) -> U32 {
    decreases n
    if n == 0u32 { 0u32 } else { n + sum_to(n - 1u32) }
}
recursive lemma bad_sum_wrap(n: U32) {
    decreases n
    if n == 0u32 {
        prove sum_to(n) >= n
    } else {
        bad_sum_wrap(n - 1u32)
        prove sum_to(n) >= n
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "disjoint_branch_proves_no_fold",
            ["prove", "--no-auto-stdlib"],
            """
recursive lemma bad_disjoint(n: U32) {
    decreases n
    if n == 0u32 {
        prove n == 0u32
    } else {
        bad_disjoint(n - 1u32)
        prove n >= 1u32
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "lex_neg_trailing_component",
            ["prove", "--no-auto-stdlib"],
            """
recursive lemma bad_lex_neg(m: U32, n: I32) {
    requires m <= 10u32 && n <= 10i32
    decreases (m, n)
    if m == 0u32 && n == 0i32 {
        prove m <= 10u32
    } else if n > 0i32 {
        bad_lex_neg(m, n - 1i32)
        prove m <= 10u32
    } else {
        bad_lex_neg(m - 1u32, 10i32)
        prove m <= 10u32
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "signed_int_min_underflow",
            ["prove", "--no-auto-stdlib"],
            """
recursive lemma bad_int_min(n: I32) {
    decreases n
    if n == 0i32 {
        prove n == 0i32
    } else {
        bad_int_min(n - 1i32)
        prove n <= 2147483647i32
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "compound_hi_lo_underflow",
            ["prove", "--no-auto-stdlib"],
            """
recursive lemma bad_hi_lo(lo: U32, hi: U32) {
    decreases hi - lo
    if lo == hi {
        prove lo == hi
    } else {
        bad_hi_lo(lo + 1u32, hi)
        prove lo <= hi
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "indirect_cycle_via_helper",
            ["prove", "--no-auto-stdlib"],
            """
recursive lemma cyc_a(n: U32) {
    requires n <= 10u32
    decreases n
    if n == 0u32 {
        prove n <= 10u32
    } else {
        let _ = cyc_helper(n - 1u32);
        prove n <= 10u32
    }
}
fn cyc_helper(n: U32) -> U32 {
    cyc_mid(n)
}
fn cyc_mid(n: U32) -> U32 {
    proof { cyc_a(n) }
    n
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "assume_tainted_recursive_lemma",
            ["prove", "--prove-strict", "--no-auto-stdlib"],
            """
recursive lemma tainted_rec(n: U32) {
    requires n <= 10u32
    decreases n
    assume n <= 10u32
    if n == 0u32 {
        prove n <= 10u32
    } else {
        tainted_rec(n - 1u32)
        prove n <= 10u32
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "zero_self_call_neg_signed_decreases",
            ["prove", "--no-auto-stdlib"],
            """
recursive spec fn bad_neg_spec(n: I32) -> I32 {
    decreases n
    n
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "prebranch_trap_spec_fn",
            ["prove", "--no-auto-stdlib"],
            """
recursive spec fn bad_trap_spec(n: U32) -> U32 {
    decreases n
    let _ = 1u32 / 0u32;
    if n == 0u32 { 0u32 } else { n + bad_trap_spec(n - 1u32) }
}
lemma use_bad_trap_spec() {
    prove bad_trap_spec(0u32) == 0u32
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "non_strict_add_zero_decrease",
            ["prove", "--no-auto-stdlib"],
            """
recursive lemma bad_add0(a: U32) {
    requires a <= 10u32
    decreases a
    if a == 0u32 {
        prove a <= 10u32
    } else {
        bad_add0(a + 0u32)
        prove a <= 10u32
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "thin_newtype_float_decreases",
            ["prove", "--no-auto-stdlib"],
            """
enum WrapFloat { Mk(F64) }
recursive lemma bad_wrap_float(w: WrapFloat) {
    decreases w
    prove true
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "while_lex_decreases",
            ["prove", "--no-auto-stdlib"],
            """
fn bad_while_lex(a: U32, b: U32) -> U32 {
    var x = a;
    var y = b;
    while x > 0u32 {
        decreases (x, y)
        x = x - 1u32;
    }
    x + y
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "feature_off_pub_recursive_lemma",
            ["prove", "--no-auto-stdlib"],
            """
#feature(off)
pub recursive lemma f() {
    prove true
}
export fn main() -> U32 { 0u32 }
""",
        ),
    ]
    phase3_frontend_rejects = frozenset({
        "non_recursive_self_call",
        "thin_newtype_float_decreases",
        "while_lex_decreases",
        "feature_off_pub_recursive_lemma",
    })
    for name, cli_flags, src in neg_cases:
        p = tmp / f"phase3_neg_{name}.dew"
        p.write_text(src)
        res = run([str(dew_cli)] + cli_flags + [str(p)], check=False)
        expected_rc = 1 if name in phase3_frontend_rejects else 4
        if res.returncode != expected_rc:
            raise RuntimeError(
                f"phase3 negative case `{name}` expected rc={expected_rc}, got rc={res.returncode}:\n{res.stderr}"
            )
    print(f"  [ok] Phase 3 inductive lemmas passed (strict + ON/OFF parity + {len(neg_cases)} fail-closed negatives)")


def check_phase4_quantifiers_and_old(dew_cli: Path, tmp: Path) -> None:
    """Verify Phase 4 `forall` / `exists` quantifiers, `witness`, `obtain`, and `old(...)`."""
    fixture = ROOT / "fixtures/formal/phase4_quantifiers_and_old.dew"
    assert_no_assume_statements(fixture, "fixtures/formal/phase4_quantifiers_and_old.dew")

    # 1. Positive checks: --prove-strict
    r_strict = run(
        [str(dew_cli), "prove", "--prove-strict", "--no-auto-stdlib", str(fixture)],
        check=False,
    )
    if r_strict.returncode != 0:
        raise RuntimeError(
            f"phase4 fixture failed `dew prove --prove-strict` (rc={r_strict.returncode}):\n{r_strict.stderr}"
        )

    # 2. Build and run parity: --prove ON vs --prove OFF (expected exit code 42)
    bin_on = tmp / "phase4_prove_on"
    bin_off = tmp / "phase4_prove_off"
    r_build_on = run(
        [str(dew_cli), "build", "--prove", "--no-auto-stdlib", "-o", str(bin_on), str(fixture)],
        check=False,
    )
    if r_build_on.returncode != 0:
        raise RuntimeError(
            f"phase4 fixture failed `dew build --prove` (rc={r_build_on.returncode}):\n{r_build_on.stderr}"
        )
    r_build_off = run(
        [str(dew_cli), "build", "--no-auto-stdlib", "-o", str(bin_off), str(fixture)],
        check=False,
    )
    if r_build_off.returncode != 0:
        raise RuntimeError(
            f"phase4 fixture failed `dew build` (--prove OFF) (rc={r_build_off.returncode}):\n{r_build_off.stderr}"
        )
    run_on = run([str(bin_on)], check=False)
    run_off = run([str(bin_off)], check=False)
    if run_on.returncode != 42 or run_off.returncode != 42 or run_on.stdout != run_off.stdout:
        raise RuntimeError(
            f"phase4 runtime parity mismatch: on=(rc={run_on.returncode}, out={run_on.stdout!r}), "
            f"off=(rc={run_off.returncode}, out={run_off.stdout!r})"
        )

    # 2b. Positive regression tests (both --prove-strict/--prove ON and --prove OFF)
    pos_cases = [
        (
            "obtain_user_fn_call",
            """
fn obtain(x: U32) -> Unit {
    prove x == x
    let _ = x;
}
export fn main() -> U32 {
    returns(r => r == 0u32)
    obtain(1u32);
    0u32
}
""",
        ),
        (
            "four_sequential_sibling_quantifiers",
            """
lemma four_siblings() {
    prove forall(i: U32 in 0u32..4u32, i < 4u32) &&
          forall(j: U32 in 0u32..4u32, j < 4u32) &&
          forall(k: U32 in 0u32..4u32, k < 4u32) &&
          forall(m: U32 in 0u32..4u32, m < 4u32)
}
export fn main() -> U32 {
    returns(r => r == 0u32)
    0u32
}
""",
        ),
    ]
    for name, src in pos_cases:
        p = tmp / f"phase4_pos_{name}.dew"
        p.write_text(src)
        r_ps = run([str(dew_cli), "prove", "--prove-strict", "--no-auto-stdlib", str(p)], check=False)
        if r_ps.returncode != 0:
            raise RuntimeError(f"phase4 positive case `{name}` failed --prove-strict (rc={r_ps.returncode}):\n{r_ps.stderr}")
        b_on = tmp / f"phase4_pos_{name}_on"
        b_off = tmp / f"phase4_pos_{name}_off"
        r_bon = run([str(dew_cli), "build", "--prove", "--no-auto-stdlib", "-o", str(b_on), str(p)], check=False)
        if r_bon.returncode != 0:
            raise RuntimeError(f"phase4 positive case `{name}` failed build --prove (rc={r_bon.returncode}):\n{r_bon.stderr}")
        r_boff = run([str(dew_cli), "build", "--no-auto-stdlib", "-o", str(b_off), str(p)], check=False)
        if r_boff.returncode != 0:
            raise RuntimeError(f"phase4 positive case `{name}` failed build OFF (rc={r_boff.returncode}):\n{r_boff.stderr}")
        e_on = run([str(b_on)], check=False)
        e_off = run([str(b_off)], check=False)
        if e_on.returncode != 0 or e_off.returncode != 0 or e_on.stdout != e_off.stdout:
            raise RuntimeError(
                f"phase4 positive case `{name}` runtime parity mismatch: "
                f"on=(rc={e_on.returncode}, out={e_on.stdout!r}), off=(rc={e_off.returncode}, out={e_off.stdout!r})"
            )

    # 3. Fail-closed negative checks (MUST exit non-zero without crash/trap)
    neg_cases = [
        (
            "false_bounded_forall",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_fa_b() {
    prove forall(i: U32 in 0u32..10u32, i < 5u32)
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "false_unbounded_forall",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_fa_u() {
    prove forall(x: U32, x < 100u32)
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "unprovable_symbolic_forall",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_fa_sym(lo: U32, hi: U32) {
    prove forall(i: U32 in lo..hi, i < 10u32)
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "empty_range_exists",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_ex_empty() {
    witness 5u32
    prove exists(k: U32 in 5u32..5u32, k == 5u32)
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "witness_out_of_range",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_wit_oob() {
    witness 10u32
    prove exists(k: U32 in 0u32..10u32, k == 10u32)
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "witness_predicate_false",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_wit_false() {
    witness 3u32
    prove exists(k: U32, k + k == 10u32)
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "false_bounded_exists",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_ex_bounded() {
    witness 3u32
    prove exists(k: U32 in 0u32..10u32, k * 2u32 == 7u32)
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "unproven_obtain",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_obtain(n: U32) {
    obtain(w: U32, hw) = exists(k: U32 in 1u32..10u32, k < n)
    prove w < n
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "obtain_skolem_escape",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_sk_escape(flag: Bool, n: U32) {
    requires exists(k: U32 in 1u32..10u32, k < n)
    if flag {
        obtain(w: U32, hw) = exists(k: U32 in 1u32..10u32, k < n)
        prove w < n
    }
    prove w < n
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "forall_inst_oob",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_fa_inst(n: U32, idx: U32) {
    requires forall(i: U32 in 0u32..n, i < 100u32)
    requires idx <= n
    prove idx < 100u32
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "old_len_after_push_eq",
            ["prove", "--no-auto-stdlib"],
            """
fn bad_old_push(xs: &Array<U32>, v: U32) -> U32 {
    returns(r => xs.length == old(xs.length) && r == xs.length)
    xs.push(v);
    xs.length
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "old_len_after_truncate_ge",
            ["prove", "--no-auto-stdlib"],
            """
fn bad_old_trunc(xs: &Array<U32>) -> U32 {
    returns(r => xs.length >= old(xs.length) && r == xs.length)
    xs.truncate(0u32);
    xs.length
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "old_len_conditional_push_eq_plus1",
            ["prove", "--no-auto-stdlib"],
            """
fn bad_old_cond_push(xs: &Array<U32>, flag: Bool, v: U32) -> Unit {
    returns(_ => xs.length == old(xs.length) + 1u32)
    if flag {
        xs.push(v);
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "old_len_after_call_eq",
            ["prove", "--no-auto-stdlib"],
            """
fn helper_mut(xs: &Array<U32>) -> Unit {
    xs.push(1u32);
}
fn bad_old_call(xs: &Array<U32>) -> U32 {
    returns(r => xs.length == old(xs.length) && r == xs.length)
    helper_mut(xs);
    xs.length
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "old_in_requires",
            ["prove", "--no-auto-stdlib"],
            """
fn bad_old_req(x: U32) -> U32 {
    requires old(x) < 10u32
    x
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "nested_old_old",
            ["prove", "--no-auto-stdlib"],
            """
fn bad_nested_old(x: U32) -> U32 {
    returns(r => r == old(old(x)))
    x
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "while_old_len_eq_mutated",
            ["prove", "--no-auto-stdlib"],
            """
fn bad_while_old(xs: &Array<U32>, n: U32) -> Unit {
    var i = 0u32;
    while i < n {
        invariant xs.length == old(xs.length)
        decreases n - i
        xs.push(i);
        i = i + 1u32;
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "signed_obtain_cross_zero",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_signed_obtain(lo: I32, hi: I32) {
    requires lo == -5i32 && hi == 5i32
    requires exists(k: I32 in lo..hi, k < 5i32)
    obtain(w: I32, hw) = exists(k: I32 in lo..hi, k < 5i32)
    prove w >= 0i32
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "stale_obtain_after_truncate",
            ["prove", "--no-auto-stdlib"],
            """
fn bad_stale_obtain(xs: &Array<U32>) -> Unit {
    requires exists(k: U32 in 0u32..xs.length, k == 0u32)
    xs.truncate(0u32);
    proof {
        obtain(w: U32, hw) = exists(k: U32 in 0u32..xs.length, k == 0u32)
        prove 0u32 < xs.length
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "stale_forall_after_truncate",
            ["prove", "--no-auto-stdlib"],
            """
fn bad_stale_forall(xs: &Array<U32>) -> Unit {
    requires forall(k: U32 in 0u32..10u32, k < xs.length)
    xs.truncate(0u32);
    prove 0u32 < xs.length
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "cross_type_skolem_forall_inst",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_xtype_skolem() {
    requires exists(k: I32 in 0i32..5i32, k >= 0i32)
    requires forall(j: U32 in 0u32..5u32, j < 3u32)
    obtain(w: I32, hw) = exists(k: I32 in 0i32..5i32, k >= 0i32)
    prove w < 3i32
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "old_len_add_wrap",
            ["prove", "--no-auto-stdlib"],
            """
fn f(xs: &Array<U32>) -> Unit {
    returns(_ => xs.length + 1u32 > old(xs.length))
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "indirect_nested_old",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad(x: U32) {
    let y = old(x) + 1u32;
    prove old(y) == x + 1u32
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "old_in_spec_fn",
            ["prove", "--no-auto-stdlib"],
            """
spec fn bad_s(x: U32) -> U32 { old(x) }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "witness_branch_leak",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad(flag: Bool) {
    if flag {
        witness 5u32
    } else {
        prove exists(k: U32, k + k == 10u32)
    }
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "cross_param_array_alias_old",
            ["prove", "--no-auto-stdlib"],
            """
fn bad(xs: &Array<U32>, ys: &Array<U32>) -> Unit {
    returns(_ => xs.length == old(xs.length))
    ys.push(1u32);
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "wrong_type_witness_i32_to_u32",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad() {
    witness -1i32
    prove exists(k: U32, k == 4294967295u32)
}
export fn main() -> U32 { 0u32 }
""",
        ),
    ]
    phase4_frontend_rejects = frozenset({
        "obtain_skolem_escape",
        "old_in_requires",
        "nested_old_old",
        "indirect_nested_old",
        "old_in_spec_fn",
    })
    for name, cli_flags, src in neg_cases:
        p = tmp / f"phase4_neg_{name}.dew"
        p.write_text(src)
        res = run([str(dew_cli)] + cli_flags + [str(p)], check=False)
        expected_rc = 1 if name in phase4_frontend_rejects else 4
        if res.returncode != expected_rc:
            raise RuntimeError(
                f"phase4 negative case `{name}` expected rc={expected_rc}, got rc={res.returncode}:\n{res.stderr}"
            )
    print(f"  [ok] Phase 4 quantifiers & old() passed (strict + ON/OFF parity + {len(pos_cases)} positive regressions + {len(neg_cases)} fail-closed negatives)")


def check_phase5_math_types_and_tactics(dew_cli: Path, tmp: Path) -> None:
    """Verify Phase 5 proof-only math types and proof-producing tactics."""
    fixture = ROOT / "fixtures/formal/phase5_math_types_and_tactics.dew"
    assert_no_assume_statements(fixture, "fixtures/formal/phase5_math_types_and_tactics.dew")

    # 1. Positive checks: --prove-strict
    r_strict = run(
        [str(dew_cli), "prove", "--prove-strict", "--no-auto-stdlib", str(fixture)],
        check=False,
    )
    if r_strict.returncode != 0:
        raise RuntimeError(
            f"phase5 fixture failed `dew prove --prove-strict` (rc={r_strict.returncode}):\n{r_strict.stderr}"
        )

    # 2. Build and run parity: --prove ON vs --prove OFF (expected exit code 42)
    bin_on = tmp / "phase5_prove_on"
    bin_off = tmp / "phase5_prove_off"
    r_build_on = run(
        [str(dew_cli), "build", "--prove", "--no-auto-stdlib", "-o", str(bin_on), str(fixture)],
        check=False,
    )
    if r_build_on.returncode != 0:
        raise RuntimeError(
            f"phase5 fixture failed `dew build --prove` (rc={r_build_on.returncode}):\n{r_build_on.stderr}"
        )
    r_build_off = run(
        [str(dew_cli), "build", "--no-auto-stdlib", "-o", str(bin_off), str(fixture)],
        check=False,
    )
    if r_build_off.returncode != 0:
        raise RuntimeError(
            f"phase5 fixture failed `dew build` (--prove OFF) (rc={r_build_off.returncode}):\n{r_build_off.stderr}"
        )
    run_on = run([str(bin_on)], check=False)
    run_off = run([str(bin_off)], check=False)
    if run_on.returncode != 42 or run_off.returncode != 42 or run_on.stdout != run_off.stdout:
        raise RuntimeError(
            f"phase5 runtime parity mismatch: on=(rc={run_on.returncode}, out={run_on.stdout!r}), "
            f"off=(rc={run_off.returncode}, out={run_off.stdout!r})"
        )

    # 3. Fail-closed negative checks (MUST exit non-zero without crash/trap)
    neg_cases = [
        (
            "math_int_param_exec_prove_on",
            ["build", "--prove", "--no-auto-stdlib", "-o", str(tmp / "p5_neg_mi_on")],
            """
fn bad_exec(x: MathInt) -> U32 { let _ = x; 0u32 }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "math_int_param_exec_prove_off",
            ["build", "--no-auto-stdlib", "-o", str(tmp / "p5_neg_mi_off")],
            """
fn bad_exec(x: MathInt) -> U32 { let _ = x; 0u32 }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "math_nat_ret_exec",
            ["build", "--no-auto-stdlib", "-o", str(tmp / "p5_neg_mn_ret")],
            """
fn bad_ret() -> MathNat { MathNat::from(0u32) }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "seq_local_exec",
            ["build", "--no-auto-stdlib", "-o", str(tmp / "p5_neg_seq_loc")],
            """
export fn main() -> U32 {
    let s = Seq::<U32>::empty();
    let _ = s;
    0u32
}
""",
        ),
        (
            "set_local_exec",
            ["build", "--no-auto-stdlib", "-o", str(tmp / "p5_neg_set_loc")],
            """
export fn main() -> U32 {
    let s = Set::<U32>::empty();
    let _ = s;
    0u32
}
""",
        ),
        (
            "map_local_exec",
            ["build", "--no-auto-stdlib", "-o", str(tmp / "p5_neg_map_loc")],
            """
export fn main() -> U32 {
    let m = Map::<U32, U32>::empty();
    let _ = m;
    0u32
}
""",
        ),
        (
            "borrow_math_int",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_ref(x: &MathInt) { let _ = x; }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "array_math_int",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_arr(xs: &Array<MathInt>) { let _ = xs; }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "struct_math_int_field",
            ["build", "--no-auto-stdlib", "-o", str(tmp / "p5_neg_struct")],
            """
struct Bad { x: MathInt }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "math_nat_from_neg_i32",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_nat_neg() {
    prove MathNat::from(-1i32) >= MathNat::from(0u32)
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "math_nat_from_signed_var",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_nat_signed(x: I32) {
    prove MathNat::from(x) >= MathNat::from(0u32)
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "false_by_linear",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_lin(a: MathInt, b: MathInt) {
    requires a + b == MathInt::from(10i32)
    prove a == MathInt::from(7i32) by linear
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "by_linear_u32_wrap",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_lin_wrap(a: U32) {
    prove a + 1u32 > a by linear
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "false_by_ring",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_ring(a: MathInt, b: MathInt) {
    prove (a + b) * (a + b) == a * a + b * b by ring
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "non_ring_div_by_ring",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_ring_div(a: U32, b: U32) {
    prove a / 2u32 == b by ring
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "false_by_bitvec",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_bv(x: U32, y: U32) {
    prove (x & y) == (x | y) by bitvec
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "oob_shift_by_bitvec",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_bv_shift(x: U32) {
    prove (x << 32u32) == 0u32 by bitvec
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "false_by_simp",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_simp(a: MathInt, b: MathInt) {
    prove a + b == a - b by simp
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "seq_push_get_no_lt",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_seq_get(s: Seq<U32>, v: U32, i: MathNat) {
    prove Seq::push(s, v).get(i) == s.get(i)
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "seq_push_len_wrong",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_seq_len(s: Seq<U32>, v: U32) {
    prove Seq::push(s, v).len() == s.len()
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "set_remove_contains",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_set_rm(s: Set<U32>, x: U32) {
    prove Set::remove(s, x).contains(x)
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "map_set_get_other_no_ne",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_map_other(m: Map<U32, U32>, k1: U32, k2: U32, v: U32) {
    prove Map::set(m, k1, v).get(k2) == m.get(k2)
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "map_set_get_self_wrong_key",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_map_self(m: Map<U32, U32>, k1: U32, k2: U32, v: U32) {
    prove Map::set(m, k1, v).get(k2) == v
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "compound_math_tuple_escape",
            ["build", "--no-auto-stdlib", "-o", str(tmp / "p5_neg_tuple_esc")],
            """
fn leak(p: (MathInt, U32)) -> U32 { let _ = p; 0u32 }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "compound_math_alias_escape",
            ["build", "--no-auto-stdlib", "-o", str(tmp / "p5_neg_alias_esc")],
            """
type P = (MathInt, U32);
fn leak2(p: P) -> U32 { let _ = p; 0u32 }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "seq_get_neg_literal",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_seq_neg_lit(s: Seq<U32>) {
    prove s.get(-1) == 0u32
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "seq_get_neg_math_int",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_seq_neg_var(s: Seq<U32>) {
    let i: MathInt = -1;
    prove s.get(i) == 0u32
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "recursive_lemma_diverge_neg_from_int",
            ["prove", "--no-auto-stdlib"],
            """
recursive lemma diverge(n: MathInt) {
    requires n >= MathInt::from(5000000000u64)
    decreases n
    diverge(n - MathInt::from(-1i32));
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "early_exit_false_self_poison",
            ["prove", "--no-auto-stdlib"],
            """
fn early_exit_false(c: Bool) -> U32 {
    if c {
        let y = 1u32;
        return y;
    } else {
        prove false;
        return 0u32;
    }
}
export fn main() -> U32 { early_exit_false(true) }
""",
        ),
        (
            "rec_calls_loop_only_decreases",
            ["prove", "--no-auto-stdlib"],
            """
recursive fn inner_loop(n: U32) -> U32 {
    var i = 0u32;
    while i < n {
        invariant i <= n
        decreases n - i
        i = i + 1u32;
    }
    if n > 0u32 { inner_loop(n - 1u32) } else { 0u32 }
}
recursive fn outer_rec(n: U32) -> U32 {
    decreases n
    if n > 0u32 { inner_loop(n) + outer_rec(n - 1u32) } else { 0u32 }
}
export fn main() -> U32 { outer_rec(1u32) }
""",
        ),
        (
            "mutual_rec_b_c_from_a",
            ["prove", "--no-auto-stdlib"],
            """
recursive fn mut_c(n: U32) -> U32 {
    decreases n
    if n > 0u32 { mut_b(n - 1u32) } else { 0u32 }
}
recursive fn mut_b(n: U32) -> U32 {
    decreases n
    if n > 0u32 { mut_c(n - 1u32) } else { 0u32 }
}
recursive fn mut_a(n: U32) -> U32 {
    decreases n
    if n > 0u32 { mut_b(n - 1u32) } else { 0u32 }
}
export fn main() -> U32 { mut_a(2u32) }
""",
        ),
        (
            "invariant_broken_step_by_linear",
            ["prove", "--no-auto-stdlib"],
            """
fn bad_inv(n: U32) -> U32 {
    requires n >= 2u32
    var i = 0u32;
    while i < n {
        invariant i == 0u32 by linear
        decreases n - i
        i = i + 1u32;
    }
    i
}
export fn main() -> U32 { bad_inv(2u32) }
""",
        ),
        (
            "refuted_false_by_linear",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_false_lin() {
    prove false by linear
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "refuted_eq_by_linear",
            ["prove", "--no-auto-stdlib"],
            """
lemma bad_eq_lin() {
    prove 1u32 == 2u32 by linear
}
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "seq_from_array_stale_after_push",
            ["prove", "--no-auto-stdlib"],
            """
fn stale_seq(xs: &Array<U32>) -> U32 {
    requires xs.length < 10u32
    let n0 = xs.length;
    prove Seq::from_array(xs).len() == MathNat::from(n0);
    xs.push(1u32);
    prove Seq::from_array(xs).len() == MathNat::from(n0);
    xs.length
}
export fn main() -> U32 {
    let xs: Array<U32> = [1u32];
    stale_seq(&xs)
}
""",
        ),
    ]
    phase5_frontend_rejects = frozenset({
        "math_int_param_exec_prove_on",
        "math_int_param_exec_prove_off",
        "math_nat_ret_exec",
        "seq_local_exec",
        "set_local_exec",
        "map_local_exec",
        "borrow_math_int",
        "array_math_int",
        "struct_math_int_field",
        "math_nat_from_neg_i32",
        "math_nat_from_signed_var",
        "compound_math_tuple_escape",
        "compound_math_alias_escape",
        "seq_get_neg_literal",
        "seq_get_neg_math_int",
    })
    for name, cli_flags, src in neg_cases:
        p = tmp / f"phase5_neg_{name}.dew"
        p.write_text(src)
        res = run([str(dew_cli)] + cli_flags + [str(p)], check=False)
        expected_rc = 1 if name in phase5_frontend_rejects else 4
        if res.returncode != expected_rc:
            raise RuntimeError(
                f"phase5 negative case `{name}` expected rc={expected_rc}, got rc={res.returncode}:\n{res.stderr}"
            )
    print(f"  [ok] Phase 5 math types & tactics passed (strict + ON/OFF parity + {len(neg_cases)} fail-closed negatives)")


def check_phase6_lean_parity(dew_cli: Path, tmp: Path) -> None:
    """Verify Phase 6 `spec enum`, Lean 4 port suite, stdlib proof modules, and goal-state diagnostics."""
    # 1. `phase6_spec_enum_and_ergonomics.dew`: --prove-strict + ON/OFF runtime parity (exit 42)
    p6_fixture = ROOT / "fixtures/formal/phase6_spec_enum_and_ergonomics.dew"
    assert_no_assume_statements(p6_fixture, "fixtures/formal/phase6_spec_enum_and_ergonomics.dew")
    r_p6_strict = run(
        [str(dew_cli), "prove", "--prove-strict", "--no-auto-stdlib", str(p6_fixture)],
        check=False,
    )
    if r_p6_strict.returncode != 0:
        raise RuntimeError(
            f"phase6 fixture failed `dew prove --prove-strict` (rc={r_p6_strict.returncode}):\n{r_p6_strict.stderr}"
        )
    p6_on = tmp / "phase6_prove_on"
    p6_off = tmp / "phase6_prove_off"
    for label, flags, out_bin in (
        ("--prove ON", ["build", "--prove", "--no-auto-stdlib", "-o", str(p6_on), str(p6_fixture)], p6_on),
        ("--prove OFF", ["build", "--no-auto-stdlib", "-o", str(p6_off), str(p6_fixture)], p6_off),
    ):
        rb = run([str(dew_cli)] + flags, check=False)
        if rb.returncode != 0:
            raise RuntimeError(f"phase6 fixture failed build ({label}, rc={rb.returncode}):\n{rb.stderr}")
        rr = run([str(out_bin)], check=False)
        if rr.returncode != 42:
            raise RuntimeError(f"phase6 fixture runtime ({label}) expected exit 42, got {rr.returncode}")

    # 2. All 4 ported Lean 4 fixtures: --prove-strict (0 assumes) + --prove OFF run (exit 42)
    lean_ports = [
        "nat_arithmetic.dew",
        "bitvec_identities.dew",
        "collections_and_sort.dew",
        "small_step_semantics.dew",
    ]
    for name in lean_ports:
        lp = ROOT / "fixtures/formal/lean_ports" / name
        assert_no_assume_statements(lp, f"fixtures/formal/lean_ports/{name}")
        rs = run([str(dew_cli), "prove", "--prove-strict", "--no-auto-stdlib", str(lp)], check=False)
        if rs.returncode != 0:
            raise RuntimeError(
                f"lean_ports/{name} failed `dew prove --prove-strict` (rc={rs.returncode}):\n{rs.stderr}"
            )
        lp_off = tmp / f"lean_port_{lp.stem}_off"
        rb = run([str(dew_cli), "build", "--no-auto-stdlib", "-o", str(lp_off), str(lp)], check=False)
        if rb.returncode != 0:
            raise RuntimeError(f"lean_ports/{name} failed `--prove` OFF build (rc={rb.returncode}):\n{rb.stderr}")
        rr = run([str(lp_off)], check=False)
        if rr.returncode != 42:
            raise RuntimeError(f"lean_ports/{name} `--prove` OFF expected exit 42, got {rr.returncode}")

    # 3. Consumer program calling lemmas from stdlib/proof_{arith,bitvec,seq,sort}.dew
    proof_stdlib_mods = [
        ROOT / "stdlib/proof_arith.dew",
        ROOT / "stdlib/proof_bitvec.dew",
        ROOT / "stdlib/proof_seq.dew",
        ROOT / "stdlib/proof_sort.dew",
    ]
    missing_mods = [str(m.relative_to(ROOT)) for m in proof_stdlib_mods if not m.exists()]
    if missing_mods:
        raise RuntimeError(f"missing Phase 6 stdlib proof modules: {', '.join(missing_mods)}")
    for mod in proof_stdlib_mods:
        assert_no_assume_statements(mod, str(mod.relative_to(ROOT)))
    consumer = tmp / "phase6_stdlib_consumer.dew"
    consumer.write_text(
        """
lemma use_stdlib_proofs_sym(x: U32, k: U32, lo: U32, hi: U32) {
    requires lo < hi
    proof_u32_add_comm(x, 2u32)
    proof_u32_xor_involution(x, k)
    proof_seq_empty_len()
    proof_sorted2_refl(x)
    proof_bsearch_mid_bounds(lo, hi)
    prove (x + 2u32 == 2u32 + x) && (((x ^ k) ^ k) == x)
}

fn use_stdlib_proofs() -> U32 {
    returns(r => r == 42u32)
    proof {
        proof_u32_add_comm(40u32, 2u32)
        proof_u32_xor_involution(40u32, 0xA5A5_5A5Au32)
        proof_seq_empty_len()
        proof_sorted2_refl(40u32)
        proof_bsearch_mid_bounds(0u32, 16u32)
        prove 40u32 + 2u32 == 42u32
    }
    42u32
}

export fn main() -> U32 {
    returns(r => r == 42u32)
    use_stdlib_proofs()
}
"""
    )
    mod_args = [str(m) for m in proof_stdlib_mods]
    r_cons_strict = run(
        [str(dew_cli), "prove", "--prove-strict", "--no-auto-stdlib", str(consumer)] + mod_args,
        check=False,
    )
    if r_cons_strict.returncode != 0:
        raise RuntimeError(
            f"phase6 stdlib proof consumer failed `--prove-strict` (rc={r_cons_strict.returncode}):\n{r_cons_strict.stderr}"
        )
    cons_off = tmp / "phase6_stdlib_consumer_off"
    r_cons_build = run(
        [str(dew_cli), "build", "--no-auto-stdlib", "-o", str(cons_off), str(consumer)] + mod_args,
        check=False,
    )
    if r_cons_build.returncode != 0:
        raise RuntimeError(
            f"phase6 stdlib proof consumer failed `--prove` OFF build (rc={r_cons_build.returncode}):\n{r_cons_build.stderr}"
        )
    r_cons_run = run([str(cons_off)], check=False)
    if r_cons_run.returncode != 42:
        raise RuntimeError(
            f"phase6 stdlib proof consumer `--prove` OFF expected exit 42, got {r_cons_run.returncode}"
        )

    # 3b. Auto-stdlib resolution check (no `--no-auto-stdlib`, no explicit `stdlib/proof_*.dew` args)
    r_cons_auto = run(
        [str(dew_cli), "prove", "--prove-strict", str(consumer)],
        check=False,
    )
    if r_cons_auto.returncode != 0:
        raise RuntimeError(
            f"phase6 stdlib proof consumer auto-stdlib resolution failed (rc={r_cons_auto.returncode}):\n"
            f"{r_cons_auto.stderr}"
        )

    # 4. Lean-style `goal state:` diagnostic check on an [UNDECIDED] obligation with bounded intervals
    goal_src = tmp / "phase6_goal_state_diag.dew"
    goal_src.write_text(
        """
fn f(x: U32, y: U32) -> U32 {
    requires x <= 100u32 && y <= 200u32
    prove x * y <= 100u32 by linear
    0u32
}
export fn main() -> U32 { 0u32 }
"""
    )
    r_goal = run([str(dew_cli), "prove", "--no-auto-stdlib", str(goal_src)], check=False)
    if (
        r_goal.returncode != 4
        or "[UNDECIDED]" not in r_goal.stderr
        or "goal state:" not in r_goal.stderr
        or "active hypotheses in scope" not in r_goal.stderr
        or "hyp param#" not in r_goal.stderr
    ):
        raise RuntimeError(
            f"expected rc=4 [UNDECIDED] with Lean-style `goal state:` and `hyp param#` on stderr "
            f"(rc={r_goal.returncode}):\n{r_goal.stderr}"
        )

    # 4b. P0 `MathNat` unboundedness negative tests (both MUST fail closed with rc=4)
    math_nat_neg_cases = [
        (
            "math_nat_bogus_i64_max_le",
            "lemma bogus_le(n: MathNat) { prove n <= MathNat::from(9223372036854775807u64) }\n"
            "export fn main() -> U32 { 0u32 }\n",
        ),
        (
            "math_nat_bogus_i64_max_gt",
            "lemma bogus_gt(n: MathNat) { requires n > MathNat::from(9223372036854775807u64); prove false }\n"
            "export fn main() -> U32 { 0u32 }\n",
        ),
    ]
    for name, src in math_nat_neg_cases:
        p = tmp / f"phase6_neg_{name}.dew"
        p.write_text(src)
        res = run([str(dew_cli), "prove", "--no-auto-stdlib", str(p)], check=False)
        if res.returncode != 4 or "dewdrop:" not in res.stderr:
            raise RuntimeError(
                f"phase6 MathNat negative case `{name}` expected rc=4 with diagnostic, "
                f"got rc={res.returncode}:\n{res.stderr}"
            )

    # 5. Fail-closed negative checks for `spec enum` and math-type escapes
    neg_cases = [
        (
            "spec_enum_exec_param",
            ["build", "--prove", "--no-auto-stdlib", "-o", str(tmp / "p6_neg_param")],
            """
spec enum EvenProof { Zero; Step(MathNat); }
fn bad_param(p: EvenProof) -> U32 { let _ = p; 0u32 }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "spec_enum_exec_return",
            ["build", "--prove", "--no-auto-stdlib", "-o", str(tmp / "p6_neg_ret")],
            """
spec enum EvenProof { Zero; Step(MathNat); }
fn bad_ret() -> EvenProof { EvenProof::Zero }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "spec_enum_exec_let_ctor",
            ["build", "--prove", "--no-auto-stdlib", "-o", str(tmp / "p6_neg_let")],
            """
spec enum EvenProof { Zero; Step(MathNat); }
export fn main() -> U32 {
    let p = EvenProof::Zero;
    let _ = p;
    0u32
}
""",
        ),
        (
            "spec_enum_in_array",
            ["prove", "--no-auto-stdlib"],
            """
spec enum EvenProof { Zero; Step(MathNat); }
lemma bad_arr(xs: &Array<EvenProof>) { let _ = xs; }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "spec_enum_in_ref",
            ["prove", "--no-auto-stdlib"],
            """
spec enum EvenProof { Zero; Step(MathNat); }
lemma bad_ref(p: &EvenProof) { let _ = p; }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "spec_enum_in_tuple",
            ["build", "--no-auto-stdlib", "-o", str(tmp / "p6_neg_tuple")],
            """
spec enum EvenProof { Zero; Step(MathNat); }
fn bad_tuple(p: (EvenProof, U32)) -> U32 { let _ = p; 0u32 }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "spec_enum_in_struct",
            ["build", "--no-auto-stdlib", "-o", str(tmp / "p6_neg_struct")],
            """
spec enum EvenProof { Zero; Step(MathNat); }
struct Bad { p: EvenProof }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "spec_enum_in_const",
            ["build", "--no-auto-stdlib", "-o", str(tmp / "p6_neg_const")],
            """
spec enum EvenProof { Zero; Step(MathNat); }
const BAD_P: EvenProof = EvenProof::Zero;
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "spec_enum_in_extern",
            ["build", "--no-auto-stdlib", "-o", str(tmp / "p6_neg_extern")],
            """
spec enum EvenProof { Zero; Step(MathNat); }
extern "C" { fn ext_bad(p: EvenProof) -> U32; }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "spec_enum_via_type_alias",
            ["build", "--prove", "--no-auto-stdlib", "-o", str(tmp / "p6_neg_alias")],
            """
spec enum EvenProof { Zero; Step(MathNat); }
type Alias = EvenProof;
fn f(x: Alias) -> U32 { 0u32 }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "spec_enum_generic_fn_inst",
            ["build", "--prove", "--no-auto-stdlib", "-o", str(tmp / "p6_neg_gen_fn")],
            """
spec enum EvenProof { Zero; Step(MathNat); }
fn id<T>(x: T) -> T { x }
fn bad(x: EvenProof) -> EvenProof { id::<EvenProof>(x) }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "spec_enum_generic_struct_inst",
            ["build", "--prove", "--no-auto-stdlib", "-o", str(tmp / "p6_neg_gen_struct")],
            """
spec enum EvenProof { Zero; Step(MathNat); }
struct Box<T> { x: T; }
fn bad(b: Box<EvenProof>) -> U32 { 0u32 }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "regular_newtype_enum_math",
            ["build", "--prove", "--no-auto-stdlib", "-o", str(tmp / "p6_neg_enum_math")],
            """
enum BadMath { Mk(MathInt); }
fn bad(x: BadMath) -> U32 { 0u32 }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "regular_newtype_enum_spec",
            ["build", "--prove", "--no-auto-stdlib", "-o", str(tmp / "p6_neg_enum_spec")],
            """
spec enum EvenProof { Zero; Step(MathNat); }
enum BadSpec { Mk(EvenProof); }
fn bad(x: BadSpec) -> U32 { 0u32 }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "spec_enum_fixed_array",
            ["build", "--prove", "--no-auto-stdlib", "-o", str(tmp / "p6_neg_fixed_arr")],
            """
spec enum EvenProof { Zero; Step(MathNat); }
struct BadArr { a: [EvenProof; 2]; }
fn bad(b: BadArr) -> U32 { 0u32 }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "spec_enum_fnptr",
            ["build", "--prove", "--no-auto-stdlib", "-o", str(tmp / "p6_neg_fnptr")],
            """
spec enum Wrap { Mk(U32); }
struct BadFn { f: fn(Wrap) -> U32; }
fn bad(b: BadFn) -> U32 { 0u32 }
export fn main() -> U32 { 0u32 }
""",
        ),
        (
            "spec_enum_static",
            ["build", "--prove", "--no-auto-stdlib", "-o", str(tmp / "p6_neg_static")],
            """
spec enum EvenProof { Zero; Step(MathNat); }
static S: EvenProof = EvenProof::Zero;
export fn main() -> U32 { 0u32 }
""",
        ),
    ]
    for name, cli_flags, src in neg_cases:
        p = tmp / f"phase6_neg_{name}.dew"
        p.write_text(src)
        res = run([str(dew_cli)] + cli_flags + [str(p)], check=False)
        if res.returncode != 1:
            raise RuntimeError(
                f"phase6 negative case `{name}` expected rc=1 (frontend spec-type rejection), got rc={res.returncode}:\n{res.stderr}"
            )
        if "dewdrop:" not in res.stderr:
            raise RuntimeError(
                f"phase6 negative case `{name}` missing `dewdrop:` diagnostic (rc={res.returncode}):\n{res.stderr}"
            )
    print(
        f"  [ok] Phase 6 Lean parity passed (spec enum + {len(lean_ports)} Lean ports + "
        f"4 stdlib proof modules (explicit + auto) + goal state diagnostic + "
        f"{len(math_nat_neg_cases)} MathNat unboundedness negatives + {len(neg_cases)} fail-closed negatives)"
    )


def check_wave3_prover_ergonomics(compiler: Path, dew_cli: Path, tmp: Path) -> None:
    # 1. Non-reentrant leaf `extern "rt"` intrinsics in recursive functions:
    #    - Positive: recursive fn calling a non-reentrant `extern "rt"` leaf (`ds_compiler_reset_words`)
    #      passes `--prove-only --prove-strict`.
    #    - Negative: recursive fn calling an arbitrary `extern "C"` fn OR a parallel/callback `extern "rt"`
    #      fn (`ds_compiler_par_run`) MUST fail closed (`[UNDECIDED]`, exit 4).
    pos_rt = tmp / "wave3_recur_rt_leaf_pos.dew"
    pos_rt.write_text(
        """
extern "rt" {
    fn reset_words(words: &Array<U32>, count: U32) -> Unit = "ds_compiler_reset_words";
}
recursive fn clear_countdown(buf: &Array<U32>, n: U32) -> U32 {
    decreases n
    if n == 0u32 {
        reset_words(buf, 0u32);
        return 0u32;
    }
    reset_words(buf, 0u32);
    clear_countdown(buf, n - 1u32)
}
"""
    )
    res_pos_rt = run([str(compiler), "--prove-only", "--prove-strict", str(pos_rt)], check=False)
    if res_pos_rt.returncode != 0:
        raise RuntimeError(
            f"Wave 3 non-reentrant extern \"rt\" leaf positive test failed (rc={res_pos_rt.returncode}):\n{res_pos_rt.stderr}"
        )

    neg_rt_cases = [
        (
            "par_rt",
            """
extern "rt" {
    fn par_run(nw: U32) -> U32 = "ds_compiler_par_run";
}
recursive fn bad_par(n: U32) -> U32 {
    decreases n
    if n == 0u32 { return 0u32; }
    let _ = par_run(1u32);
    bad_par(n - 1u32)
}
""",
        ),
        (
            "foreign_c",
            """
extern "C" {
    fn opaque_c(x: U32) -> U32 = "opaque_c";
}
recursive fn bad_c(n: U32) -> U32 {
    decreases n
    if n == 0u32 { return 0u32; }
    let _ = opaque_c(n);
    bad_c(n - 1u32)
}
""",
        ),
    ]
    for name, src in neg_rt_cases:
        p = tmp / f"wave3_recur_neg_{name}.dew"
        p.write_text(src)
        r = run([str(compiler), "--prove-only", "--prove-strict", str(p)], check=False)
        if r.returncode != 4 or "[UNDECIDED]" not in r.stderr:
            raise RuntimeError(
                f"Wave 3 recursive negative `{name}` must fail closed with exit 4 / [UNDECIDED], got rc={r.returncode}:\n{r.stderr}"
            )

    # 2. Trivial `0..n` counted-loop auto-inference under `--prove-strict`:
    #    - Positive: plain `var i = 0u32; while i < n { ... i = i + 1u32; }` and `while i < arr.length`
    #      verify cleanly under `--prove-strict` without manual `invariant`/`decreases`.
    #    - Negative: step-2 (`i = i + 2u32`), `<=` (`i <= n` wraps at U32_MAX), and array-mutating
    #      (`arr.push(...)`) loops without annotations MUST fail closed!
    pos_loop = tmp / "wave3_trivial_loop_pos.dew"
    pos_loop.write_text(
        """
fn sum_u32_trivial(n: U32) -> U32 {
    var acc = 0u32;
    var i = 0u32;
    while i < n {
        acc = acc + i;
        i = i + 1u32;
    }
    acc
}

fn sum_arr_trivial(a: &Array<U32>) -> U32 {
    var acc = 0u32;
    var i = 0u32;
    while i < a.length {
        acc = acc + a[i];
        i = i + 1u32;
    }
    acc
}
"""
    )
    res_pos_loop = run([str(compiler), "--prove-only", "--prove-strict", str(pos_loop)], check=False)
    if res_pos_loop.returncode != 0:
        raise RuntimeError(
            f"Wave 3 trivial 0..n loop positive test failed (rc={res_pos_loop.returncode}):\n{res_pos_loop.stderr}"
        )

    neg_loop_cases = [
        (
            "step2_wrap",
            """
fn bad_step2(n: U32) -> U32 {
    var acc = 0u32;
    var i = 0u32;
    while i < n {
        acc = acc + i;
        i = i + 2u32;
    }
    acc
}
""",
        ),
        (
            "le_wrap",
            """
fn bad_le(n: U32) -> U32 {
    var acc = 0u32;
    var i = 0u32;
    while i <= n {
        acc = acc + i;
        i = i + 1u32;
    }
    acc
}
""",
        ),
        (
            "mut_arr_len",
            """
fn bad_mut_arr(a: &Array<U32>) -> U32 {
    var i = 0u32;
    while i < a.length {
        a.push(1u32);
        i = i + 1u32;
    }
    i
}
""",
        ),
    ]
    for name, src in neg_loop_cases:
        p = tmp / f"wave3_loop_neg_{name}.dew"
        p.write_text(src)
        r = run([str(compiler), "--prove-only", "--prove-strict", str(p)], check=False)
        if r.returncode != 4 or "[UNDECIDED]" not in r.stderr:
            raise RuntimeError(
                f"Wave 3 loop negative `{name}` must fail closed with exit 4 / [UNDECIDED], got rc={r.returncode}:\n{r.stderr}"
            )
    print(
        f"  [ok] Wave 3 prover ergonomics passed (non-reentrant extern \"rt\" leaf + "
        f"{len(neg_rt_cases)} fail-closed recur negatives + trivial 0..n counted-loop inference + "
        f"{len(neg_loop_cases)} fail-closed loop negatives)"
    )


def check_wave4_scratch_and_checked_math(compiler: Path, dew_cli: Path, tmp: Path) -> None:
    # Item 5: `scratch { ... }` >600-iteration LIFO reclaim (no trap-70, quiet under --warn-loop-alloc)
    # + `--warn-loop-alloc` positive warning + 3 compile-time escape/control-flow negatives.
    ok_src = tmp / "wave4_scratch_ok.dew"
    ok_src.write_text(
        """
pub fn main() -> I32 {
    var outer: Array<U32> = [0u32];
    var i = 0u32;
    while i < 600u32 {
        let add = scratch {
            let tmp: Array<U32> = [i, i + 1u32, 2u32];
            tmp[0] + tmp[1] + tmp[2]
        };
        outer[0] = outer[0] + add;
        i = i + 1u32;
    }
    assert(outer[0] == 361200u32);
    0
}
"""
    )
    ok_bin = tmp / "wave4_scratch_ok"
    res_ok = run([str(dew_cli), "build", "--no-auto-stdlib", "--warn-loop-alloc", "-o", str(ok_bin), str(ok_src)], check=False)
    if res_ok.returncode != 0 or "loop allocates scratch slots" in res_ok.stderr:
        raise RuntimeError(f"Wave 4 scratch_ok failed or warned unexpectedly (rc={res_ok.returncode}):\n{res_ok.stderr}")
    ex_ok = run([str(ok_bin)], check=False)
    if ex_ok.returncode != 0:
        raise RuntimeError(f"Wave 4 scratch_ok runtime failed (rc={ex_ok.returncode}):\n{ex_ok.stderr}")

    warn_src = tmp / "wave4_warn_loop_alloc.dew"
    warn_src.write_text(
        """
pub fn main() -> I32 {
    var holder: Array<U32> = [0u32];
    var i = 0u32;
    while i < 10u32 {
        let tmp: Array<U32> = [i, i + 1u32];
        holder = tmp;
        i = i + 1u32;
    }
    if holder[0] == 9u32 { 0 } else { 1 }
}
"""
    )
    res_w = run([str(dew_cli), "build", "--no-auto-stdlib", "--warn-loop-alloc", "-o", str(tmp / "wave4_warn"), str(warn_src)], check=False)
    if res_w.returncode != 0 or "loop allocates scratch slots" not in res_w.stderr:
        raise RuntimeError(f"Wave 4 --warn-loop-alloc failed to warn (rc={res_w.returncode}):\n{res_w.stderr}")

    scratch_negs = [
        ("esc_ret", "pub fn main() -> I32 { let bad: Array<U32> = scratch { let a: Array<U32> = [1u32]; a }; if bad[0] == 1u32 { 0 } else { 1 } }"),
        ("esc_var", "pub fn main() -> I32 { var outer: Array<U32> = [0u32]; scratch { outer = [1u32]; } if outer[0] == 1u32 { 0 } else { 1 } }"),
        ("esc_brk", "pub fn main() -> I32 { var i = 0u32; while i < 5u32 { scratch { if i == 2u32 { break; } } i = i + 1u32; } 0 }"),
    ]
    for name, src in scratch_negs:
        p = tmp / f"wave4_{name}.dew"
        p.write_text(src)
        r = run([str(compiler), str(p)], check=False)
        if r.returncode != 1 or "scratch { ... }" not in r.stderr:
            raise RuntimeError(f"Wave 4 negative `{name}` must fail with rc=1 and scratch diagnostic, got rc={r.returncode}:\n{r.stderr}")

    # Item 9: prover-understood `window_in_bounds` / `add_no_overflow_u32` / `saturating_*`
    # + fail-closed rejection of a spoofed `window_in_bounds` returning `true`.
    for tgt_flags in ([], ["--target=x86_64"]):
        r_cm = run(
            [str(compiler)] + tgt_flags + [
                "--prove-only",
                str(ROOT / "stdlib/option.dew"),
                str(ROOT / "stdlib/numbers.dew"),
                str(ROOT / "stdlib/checked_math.dew"),
                str(ROOT / "fixtures/stdlib/checked_math.dew"),
            ],
            check=False,
        )
        if r_cm.returncode != 0:
            raise RuntimeError(f"Wave 4 checked_math prover check failed ({tgt_flags}):\n{r_cm.stderr}")

    spoof = tmp / "wave4_spoof_win.dew"
    spoof.write_text(
        """
fn window_in_bounds(off: U32, stride: U32, len: U32) -> Bool { true }
fn bad(buf: &Array<U32>, off: U32, stride: U32) -> U32 {
    if !window_in_bounds(off, stride, buf.length) { return 0u32; }
    prove off + stride <= buf.length;
    0u32
}
"""
    )
    r_sp = run([str(compiler), "--prove-only", str(spoof)], check=False)
    if r_sp.returncode != 4 or "[UNDECIDED]" not in r_sp.stderr:
        raise RuntimeError(f"Wave 4 spoofed window_in_bounds must fail closed (rc=4), got rc={r_sp.returncode}:\n{r_sp.stderr}")
    print("  [ok] Wave 4 scratch { ... }, --warn-loop-alloc, and checked_math prover checks passed (600-iter reclaim + 3 escape rejects + checked_math wasm/x86_64 + spoof reject)")


def check_prove_length_and_bitcount_regressions(compiler: Path, tmp: Path) -> None:
    """Regressions for duplicate arr.length reads, relational param.length returns, and CLZ/CTZ/POPCNT bounds."""
    pos_cases = [
        (
            "p1_prec_call",
            """
local fn get_end(tokens: &Array<U32>, idx: U32) -> U32 {
    returns(r => r >= 0u32)
    if idx < tokens.length { tokens[idx] } else { 0u32 }
}
pub fn f(input: &Array<U8>, tokens: &Array<U32>, s: U32, idx: U32) -> U32 {
    let e = get_end(tokens, idx);
    if s >= e || e > input.length { return 0u32; }
    prove s < e && e <= input.length;
    1u32
}
""",
        ),
        (
            "p1_len_eq_and_sub_post_mut",
            """
pub fn f_eq(input: &Array<U8>, s: U32, e: U32) -> U32 {
    let n = input.length;
    if s >= e || e > n { return 0u32; }
    prove n == input.length && s < e && e <= input.length;
    input.push(0u8);
    1u32
}
pub fn f_sub(input: &Array<U8>, e: U32) -> U32 {
    let n = input.length;
    if n == 0u32 || e >= n { return 0u32; }
    let lim = n - 1u32;
    prove lim < input.length;
    input.push(0u8);
    1u32
}
pub fn f_push_before_guard(input: &Array<U8>, s: U32, e: U32) -> U32 {
    input.push(0u8);
    if s >= e || e > input.length { return 0u32; }
    let n2 = input.length;
    prove s < e && e <= input.length && e <= n2;
    1u32
}
pub fn f_push_between_le(input: &Array<U8>, s: U32, e: U32) -> U32 {
    if s >= e || e > input.length { return 0u32; }
    input.push(0u8);
    prove s < e && e <= input.length;
    1u32
}
""",
        ),
        (
            "p2_rel_param_len",
            """
local fn eff_len(a: &Array<U32>) -> U32 {
    returns(r => r <= a.length)
    var n = a.length;
    while n > 0u32 && a[n - 1u32] == 0u32 {
        invariant n <= a.length
        decreases n
        n = n - 1u32;
    }
    n
}
local fn exact_len(a: &Array<U32>) -> U32 {
    returns(r => r == a.length)
    a.length
}
local fn last_idx(a: &Array<U32>) -> U32 {
    requires a.length > 0u32
    returns(r => r < a.length)
    a.length - 1u32
}
pub fn caller_basic(b: &Array<U32>) -> Unit {
    let nb = eff_len(b);
    prove nb <= b.length;
}
pub fn caller_bitlen(b: &Array<U32>) -> U32 {
    let nb = eff_len(b);
    if nb == 0u32 { return 0u32; }
    prove nb >= 1u32 && nb - 1u32 < b.length;
    b[nb - 1u32]
}
pub fn caller_loop(b: &Array<U32>) -> U32 {
    let nb = eff_len(b);
    var s = 0u32;
    var i = 0u32;
    while i < nb {
        invariant i <= nb
        decreases nb - i
        prove i < b.length;
        s = s + b[i];
        i = i + 1u32;
    }
    s
}
pub fn caller_push_preserves_le(b: &Array<U32>) -> Unit {
    let nb = eff_len(b);
    b.push(42u32);
    prove nb <= b.length;
}
pub fn caller_exact(b: &Array<U32>) -> Unit {
    let nb = exact_len(b);
    prove nb == b.length;
}
pub fn caller_lt(b: &Array<U32>) -> U32 {
    if b.length == 0u32 { return 0u32; }
    let idx = last_idx(b);
    prove idx < b.length;
    b[idx]
}
""",
        ),
        (
            "p3_bitcount_all6",
            """
pub fn popcnt32(x: U32) -> U32 {
    returns(r => r <= 32u32)
    var v = x - ((x >> 1u32) & 0x5555_5555u32);
    v = (v & 0x3333_3333u32) + ((v >> 2u32) & 0x3333_3333u32);
    v = (v + (v >> 4u32)) & 0x0F0F_0F0Fu32;
    (v * 0x0101_0101u32) >> 24u32
}
pub fn popcnt32_nz(x: U32) -> U32 {
    requires x != 0u32
    returns(r => r >= 1u32 && r <= 32u32)
    var v = x - ((x >> 1u32) & 0x5555_5555u32);
    v = (v & 0x3333_3333u32) + ((v >> 2u32) & 0x3333_3333u32);
    v = (v + (v >> 4u32)) & 0x0F0F_0F0Fu32;
    (v * 0x0101_0101u32) >> 24u32
}
pub fn clz32(x: U32) -> U32 {
    returns(r => r <= 32u32)
    var v = x;
    v = v | (v >> 1u32);
    v = v | (v >> 2u32);
    v = v | (v >> 4u32);
    v = v | (v >> 8u32);
    v = v | (v >> 16u32);
    let inv = v ^ 0xFFFF_FFFFu32;
    var p = inv - ((inv >> 1u32) & 0x5555_5555u32);
    p = (p & 0x3333_3333u32) + ((p >> 2u32) & 0x3333_3333u32);
    p = (p + (p >> 4u32)) & 0x0F0F_0F0Fu32;
    (p * 0x0101_0101u32) >> 24u32
}
pub fn clz32_nz(x: U32) -> U32 {
    requires x != 0u32
    returns(r => r <= 31u32)
    var v = x;
    v = v | (v >> 1u32);
    v = v | (v >> 2u32);
    v = v | (v >> 4u32);
    v = v | (v >> 8u32);
    v = v | (v >> 16u32);
    let inv = v ^ 0xFFFF_FFFFu32;
    var p = inv - ((inv >> 1u32) & 0x5555_5555u32);
    p = (p & 0x3333_3333u32) + ((p >> 2u32) & 0x3333_3333u32);
    p = (p + (p >> 4u32)) & 0x0F0F_0F0Fu32;
    (p * 0x0101_0101u32) >> 24u32
}
pub fn ctz32(x: U32) -> U32 {
    returns(r => r <= 32u32)
    let low = (x & (0u32 - x)) - 1u32;
    var p = low - ((low >> 1u32) & 0x5555_5555u32);
    p = (p & 0x3333_3333u32) + ((p >> 2u32) & 0x3333_3333u32);
    p = (p + (p >> 4u32)) & 0x0F0F_0F0Fu32;
    (p * 0x0101_0101u32) >> 24u32
}
pub fn ctz32_nz(x: U32) -> U32 {
    requires x != 0u32
    returns(r => r <= 31u32)
    let low = (x & (0u32 - x)) - 1u32;
    var p = low - ((low >> 1u32) & 0x5555_5555u32);
    p = (p & 0x3333_3333u32) + ((p >> 2u32) & 0x3333_3333u32);
    p = (p + (p >> 4u32)) & 0x0F0F_0F0Fu32;
    (p * 0x0101_0101u32) >> 24u32
}
pub fn popcnt64(x: U64) -> U64 {
    returns(r => r <= 64u64)
    var v = x - ((x >> 1u64) & 0x5555_5555_5555_5555u64);
    v = (v & 0x3333_3333_3333_3333u64) + ((v >> 2u64) & 0x3333_3333_3333_3333u64);
    v = (v + (v >> 4u64)) & 0x0F0F_0F0F_0F0F_0F0Fu64;
    (v * 0x0101_0101_0101_0101u64) >> 56u64
}
pub fn popcnt64_nz(x: U64) -> U64 {
    requires x != 0u64
    returns(r => r >= 1u64 && r <= 64u64)
    var v = x - ((x >> 1u64) & 0x5555_5555_5555_5555u64);
    v = (v & 0x3333_3333_3333_3333u64) + ((v >> 2u64) & 0x3333_3333_3333_3333u64);
    v = (v + (v >> 4u64)) & 0x0F0F_0F0F_0F0F_0F0Fu64;
    (v * 0x0101_0101_0101_0101u64) >> 56u64
}
pub fn clz64(x: U64) -> U64 {
    returns(r => r <= 64u64)
    var v = x;
    v = v | (v >> 1u64);
    v = v | (v >> 2u64);
    v = v | (v >> 4u64);
    v = v | (v >> 8u64);
    v = v | (v >> 16u64);
    v = v | (v >> 32u64);
    let inv = v ^ 0xFFFF_FFFF_FFFF_FFFFu64;
    var p = inv - ((inv >> 1u64) & 0x5555_5555_5555_5555u64);
    p = (p & 0x3333_3333_3333_3333u64) + ((p >> 2u64) & 0x3333_3333_3333_3333u64);
    p = (p + (p >> 4u64)) & 0x0F0F_0F0F_0F0F_0F0Fu64;
    (p * 0x0101_0101_0101_0101u64) >> 56u64
}
pub fn clz64_nz(x: U64) -> U64 {
    requires x != 0u64
    returns(r => r <= 63u64)
    var v = x;
    v = v | (v >> 1u64);
    v = v | (v >> 2u64);
    v = v | (v >> 4u64);
    v = v | (v >> 8u64);
    v = v | (v >> 16u64);
    v = v | (v >> 32u64);
    let inv = v ^ 0xFFFF_FFFF_FFFF_FFFFu64;
    var p = inv - ((inv >> 1u64) & 0x5555_5555_5555_5555u64);
    p = (p & 0x3333_3333_3333_3333u64) + ((p >> 2u64) & 0x3333_3333_3333_3333u64);
    p = (p + (p >> 4u64)) & 0x0F0F_0F0F_0F0F_0F0Fu64;
    (p * 0x0101_0101_0101_0101u64) >> 56u64
}
pub fn ctz64(x: U64) -> U64 {
    returns(r => r <= 64u64)
    let low = (x & (0u64 - x)) - 1u64;
    var p = low - ((low >> 1u64) & 0x5555_5555_5555_5555u64);
    p = (p & 0x3333_3333_3333_3333u64) + ((p >> 2u64) & 0x3333_3333_3333_3333u64);
    p = (p + (p >> 4u64)) & 0x0F0F_0F0F_0F0F_0F0Fu64;
    (p * 0x0101_0101_0101_0101u64) >> 56u64
}
pub fn ctz64_nz(x: U64) -> U64 {
    requires x != 0u64
    returns(r => r <= 63u64)
    let low = (x & (0u64 - x)) - 1u64;
    var p = low - ((low >> 1u64) & 0x5555_5555_5555_5555u64);
    p = (p & 0x3333_3333_3333_3333u64) + ((p >> 2u64) & 0x3333_3333_3333_3333u64);
    p = (p + (p >> 4u64)) & 0x0F0F_0F0F_0F0F_0F0Fu64;
    (p * 0x0101_0101_0101_0101u64) >> 56u64
}
""",
        ),
    ]
    for name, src in pos_cases:
        p = tmp / f"plb_pos_{name}.dew"
        p.write_text(src)
        for tgt_flags in ([], ["--target=x86_64"]):
            r = run([str(compiler)] + tgt_flags + ["--prove-only", "--prove-strict", str(p)], check=False)
            if r.returncode != 0:
                raise RuntimeError(
                    f"Positive regression `{name}` ({tgt_flags}) failed with rc={r.returncode}:\n{r.stderr}"
                )

    neg_cases = [
        (
            "p1_trunc_between",
            """
pub fn f(input: &Array<U8>, s: U32, e: U32) -> U32 {
    if s >= e || e > input.length { return 0u32; }
    input.truncate(0u32);
    prove s < e && e <= input.length;
    1u32
}
""",
        ),
        (
            "p1_push_between_eq",
            """
pub fn f(input: &Array<U8>) -> U32 {
    let n = input.length;
    input.push(1u8);
    prove n == input.length;
    1u32
}
""",
        ),
        (
            "p1_helper_mut_between",
            """
local fn shrinker(xs: &Array<U8>) -> Unit {
    xs.truncate(0u32);
    let n = xs.length;
    prove n == n;
}
pub fn f(input: &Array<U8>, s: U32, e: U32) -> U32 {
    if s >= e || e > input.length { return 0u32; }
    shrinker(input);
    prove s < e && e <= input.length;
    1u32
}
""",
        ),
        (
            "p1_alias_trunc_between",
            """
pub fn f(input: &Array<U8>, alias: &Array<U8>, s: U32, e: U32) -> U32 {
    if s >= e || e > input.length { return 0u32; }
    alias.truncate(0u32);
    prove s < e && e <= input.length;
    1u32
}
""",
        ),
        (
            "p1_loop_backedge_trunc",
            """
pub fn f(input: &Array<U8>, e: U32, k: U32) -> U32 {
    if e > input.length { return 0u32; }
    var i = 0u32;
    while i < k {
        invariant i <= k
        decreases k - i
        prove e <= input.length;
        input.truncate(0u32);
        i = i + 1u32;
    }
    1u32
}
""",
        ),
        (
            "p2_trunc_after_call",
            """
local fn eff_len(a: &Array<U32>) -> U32 {
    returns(r => r <= a.length)
    a.length
}
pub fn caller_bad(b: &Array<U32>) -> Unit {
    let nb = eff_len(b);
    b.truncate(0u32);
    prove nb <= b.length;
}
""",
        ),
        (
            "p2_push_after_eq_call",
            """
local fn exact_len(a: &Array<U32>) -> U32 {
    returns(r => r == a.length)
    a.length
}
pub fn caller_bad(b: &Array<U32>) -> Unit {
    let nb = exact_len(b);
    b.push(1u32);
    prove nb == b.length;
}
""",
        ),
        (
            "p2_pre_call_len_grow",
            """
local fn grow_and_len(a: &Array<U32>) -> U32 {
    returns(r => r <= a.length)
    a.push(1u32);
    a.length
}
pub fn caller_bad(b: &Array<U32>) -> Unit {
    let old_n = b.length;
    let nb = grow_and_len(b);
    prove nb <= old_n;
}
""",
        ),
        (
            "p2_helper_mut_after_call",
            """
local fn eff_len(a: &Array<U32>) -> U32 {
    returns(r => r <= a.length)
    a.length
}
local fn shrink(x: &Array<U32>) -> Unit {
    x.truncate(0u32);
    let n = x.length;
    prove n == n;
}
pub fn caller_bad(b: &Array<U32>) -> Unit {
    let nb = eff_len(b);
    shrink(b);
    prove nb <= b.length;
}
""",
        ),
        (
            "p2_loop_backedge_trunc_after_call",
            """
local fn eff_len(a: &Array<U32>) -> U32 {
    returns(r => r <= a.length)
    a.length
}
pub fn caller_bad(b: &Array<U32>, k: U32) -> Unit {
    let nb = eff_len(b);
    var i = 0u32;
    while i < k {
        invariant i <= k
        decreases k - i
        prove nb <= b.length;
        b.truncate(0u32);
        i = i + 1u32;
    }
}
""",
        ),
        (
            "p3_clz32_too_tight",
            """
pub fn clz32_bad(x: U32) -> U32 {
    returns(r => r <= 31u32)
    var v = x;
    v = v | (v >> 1u32);
    v = v | (v >> 2u32);
    v = v | (v >> 4u32);
    v = v | (v >> 8u32);
    v = v | (v >> 16u32);
    let inv = v ^ 0xFFFF_FFFFu32;
    var p = inv - ((inv >> 1u32) & 0x5555_5555u32);
    p = (p & 0x3333_3333u32) + ((p >> 2u32) & 0x3333_3333u32);
    p = (p + (p >> 4u32)) & 0x0F0F_0F0Fu32;
    (p * 0x0101_0101u32) >> 24u32
}
""",
        ),
        (
            "p3_clz64_too_tight",
            """
pub fn clz64_bad(x: U64) -> U64 {
    returns(r => r <= 63u64)
    var v = x;
    v = v | (v >> 1u64);
    v = v | (v >> 2u64);
    v = v | (v >> 4u64);
    v = v | (v >> 8u64);
    v = v | (v >> 16u64);
    v = v | (v >> 32u64);
    let inv = v ^ 0xFFFF_FFFF_FFFF_FFFFu64;
    var p = inv - ((inv >> 1u64) & 0x5555_5555_5555_5555u64);
    p = (p & 0x3333_3333_3333_3333u64) + ((p >> 2u64) & 0x3333_3333_3333_3333u64);
    p = (p + (p >> 4u64)) & 0x0F0F_0F0F_0F0F_0F0Fu64;
    (p * 0x0101_0101_0101_0101u64) >> 56u64
}
""",
        ),
        (
            "p3_popcnt32_too_tight",
            """
pub fn popcnt32_bad(x: U32) -> U32 {
    returns(r => r >= 1u32)
    var v = x - ((x >> 1u32) & 0x5555_5555u32);
    v = (v & 0x3333_3333u32) + ((v >> 2u32) & 0x3333_3333u32);
    v = (v + (v >> 4u32)) & 0x0F0F_0F0Fu32;
    (v * 0x0101_0101u32) >> 24u32
}
""",
        ),
        (
            "p3_ctz64_too_tight",
            """
pub fn ctz64_bad(x: U64) -> U64 {
    returns(r => r <= 63u64)
    let low = (x & (0u64 - x)) - 1u64;
    var p = low - ((low >> 1u64) & 0x5555_5555_5555_5555u64);
    p = (p & 0x3333_3333_3333_3333u64) + ((p >> 2u64) & 0x3333_3333_3333_3333u64);
    p = (p + (p >> 4u64)) & 0x0F0F_0F0F_0F0F_0F0Fu64;
    (p * 0x0101_0101_0101_0101u64) >> 56u64
}
""",
        ),
    ]
    for name, src in neg_cases:
        p = tmp / f"plb_neg_{name}.dew"
        p.write_text(src)
        r = run([str(compiler), "--prove-only", "--prove-strict", str(p)], check=False)
        if r.returncode != 4 or ("[UNDECIDED]" not in r.stderr and "[REFUTED]" not in r.stderr):
            raise RuntimeError(
                f"Adversarial negative `{name}` must fail closed with exit 4, got rc={r.returncode}:\n{r.stderr}"
            )
    print(
        f"  [ok] arr.length, relational param.length returns, and CLZ/CTZ/POPCNT regressions passed "
        f"({len(pos_cases)} positive x2 targets + {len(neg_cases)} adversarial fail-closed negatives)"
    )


def check_prove_inlining_and_codegen_parity(compiler: Path, tmp: Path) -> None:
    """Verify `--prove` preserves inlining, constant folding, dead pub pruning, and debug-info parity without weakening soundness."""
    def extract_text(obj: Path, out: Path) -> bytes:
        run([_objcopy_bin(), "-O", "binary", "--only-section=.text", str(obj), str(out)])
        return out.read_bytes()

    # 1. Contract-annotated callee folds/inlines identically to non-`--prove`, while invalid call still fails closed.
    div_pos = tmp / "prove_inl_div_pos.dew"
    div_pos.write_text(
        """
fn safe_div(a: U32, b: U32) -> U32 {
    requires b >= 1u32 && b <= 100u32
    returns(r => r <= a)
    a / b
}

export fn main() -> U32 {
    safe_div(420u32, 10u32)
}
"""
    )
    o0 = tmp / "div0.o"
    o1 = tmp / "div1.o"
    od = tmp / "divd.o"
    with o0.open("wb") as f0:
        r0 = subprocess.run([str(compiler), "--target=x86_64", "--os=linux", str(div_pos)], stdout=f0, stderr=subprocess.PIPE, text=True)
    with o1.open("wb") as f1:
        r1 = subprocess.run([str(compiler), "--prove", "--verify-ir", "--target=x86_64", "--os=linux", str(div_pos)], stdout=f1, stderr=subprocess.PIPE, text=True)
    with od.open("wb") as fd:
        rd = subprocess.run([str(compiler), "--prove", "--debug-info=full", "--target=x86_64", "--os=linux", str(div_pos)], stdout=fd, stderr=subprocess.PIPE, text=True)
    if r0.returncode != 0 or r1.returncode != 0 or rd.returncode != 0:
        raise RuntimeError(f"prove_inl_div_pos failed: r0={r0.returncode} r1={r1.returncode} rd={rd.returncode}\n{r1.stderr}{rd.stderr}")
    t0 = extract_text(o0, tmp / "div0.text")
    t1 = extract_text(o1, tmp / "div1.text")
    td = extract_text(od, tmp / "divd.text")
    if len(t1) > len(t0):
        raise RuntimeError(f"prove_inl_div_pos regressed .text size under --prove: {len(t0)}B -> {len(t1)}B")
    if t1 != td:
        raise RuntimeError("prove_inl_div_pos --prove --debug-info=full .text diverged from --prove release")
    ir1 = run([str(compiler), "--prove", "--dump-ir", "--target=x86_64", "--os=linux", str(div_pos)]).stdout
    if "call.direct" in ir1 or "func safe_div:" in ir1:
        raise RuntimeError(f"safe_div was not inlined/pruned under --prove:\n{ir1}")

    div_neg = tmp / "prove_inl_div_neg.dew"
    div_neg.write_text(
        """
fn safe_div(a: U32, b: U32) -> U32 {
    requires b >= 1u32 && b <= 100u32
    returns(r => r <= a)
    a / b
}

export fn main() -> U32 {
    safe_div(420u32, 0u32)
}
"""
    )
    r_neg = run([str(compiler), "--prove", "--target=x86_64", "--os=linux", str(div_neg)], check=False)
    if r_neg.returncode != 4:
        raise RuntimeError(f"safe_div(420, 0) must still fail --prove with exit 4, got rc={r_neg.returncode}:\n{r_neg.stderr}")

    # 2. 2-level multi-block inlining chain through a proof-annotated callee.
    chain_src = tmp / "prove_inl_chain.dew"
    chain_src.write_text(
        """
fn leaf(x: U32) -> U32 {
    returns(r => r <= 100u32)
    if x > 100u32 { return 100u32; }
    x
}

fn mid(x: U32) -> U32 {
    if x == 0u32 { return 1u32; }
    leaf(x) + 1u32
}

export fn main() -> U32 {
    mid(50u32)
}
"""
    )
    c0, c1, cd = tmp / "chain0.o", tmp / "chain1.o", tmp / "chaind.o"
    with c0.open("wb") as fc0:
        rc0 = subprocess.run([str(compiler), "--target=x86_64", "--os=linux", str(chain_src)], stdout=fc0, stderr=subprocess.PIPE, text=True)
    with c1.open("wb") as fc1:
        rc1 = subprocess.run([str(compiler), "--prove", "--verify-ir", "--target=x86_64", "--os=linux", str(chain_src)], stdout=fc1, stderr=subprocess.PIPE, text=True)
    with cd.open("wb") as fcd:
        rcd = subprocess.run([str(compiler), "--prove", "--debug-info=full", "--target=x86_64", "--os=linux", str(chain_src)], stdout=fcd, stderr=subprocess.PIPE, text=True)
    if rc0.returncode != 0 or rc1.returncode != 0 or rcd.returncode != 0:
        raise RuntimeError(f"prove_inl_chain failed: rc0={rc0.returncode} rc1={rc1.returncode} rcd={rcd.returncode}\n{rc1.stderr}")
    ct0 = extract_text(c0, tmp / "chain0.text")
    ct1 = extract_text(c1, tmp / "chain1.text")
    ctd = extract_text(cd, tmp / "chaind.text")
    if len(ct1) > len(ct0) or ct1 != ctd:
        raise RuntimeError(f"prove_inl_chain parity failed: no-prove={len(ct0)}B, prove={len(ct1)}B, dbg_eq={ct1 == ctd}")
    cir = run([str(compiler), "--prove", "--dump-ir", "--target=x86_64", "--os=linux", str(chain_src)]).stdout
    if "call.direct" in cir or "func leaf:" in cir or "func mid:" in cir:
        raise RuntimeError(f"2-level chain was not fully inlined/pruned under --prove:\n{cir}")

    # 3. Unused `pub fn` is verified BEFORE pruning: valid unused pub is pruned; broken unused pub still fails with exit 4.
    pub_ok = tmp / "prove_pub_ok.dew"
    pub_ok.write_text(
        """
pub fn unused_proven(x: U32) -> U32 {
    returns(r => r >= x)
    if x < 100u32 { x + 1u32 } else { x }
}

export fn main() -> U32 {
    7u32
}
"""
    )
    p0, p1 = tmp / "pub0.o", tmp / "pub1.o"
    with p0.open("wb") as fp0:
        rp0 = subprocess.run([str(compiler), "--target=x86_64", "--os=linux", str(pub_ok)], stdout=fp0, stderr=subprocess.PIPE, text=True)
    with p1.open("wb") as fp1:
        rp1 = subprocess.run([str(compiler), "--prove", "--verify-ir", "--target=x86_64", "--os=linux", str(pub_ok)], stdout=fp1, stderr=subprocess.PIPE, text=True)
    if rp0.returncode != 0 or rp1.returncode != 0:
        raise RuntimeError(f"prove_pub_ok failed: rp0={rp0.returncode} rp1={rp1.returncode}\n{rp1.stderr}")
    pt0 = extract_text(p0, tmp / "pub0.text")
    pt1 = extract_text(p1, tmp / "pub1.text")
    if len(pt1) > len(pt0):
        raise RuntimeError(f"unused pub fn was not pruned under --prove: {len(pt0)}B -> {len(pt1)}B")
    dewdis = ROOT / "build/dewdis"
    if dewdis.exists():
        dis_p1 = run([str(dewdis), "--x86_64", str(p1)]).stdout
        if "unused_proven" in dis_p1:
            raise RuntimeError(f"unused_proven should be pruned from emitted object after verification:\n{dis_p1}")
    else:
        llvm_nm = os.environ.get("LLVM_NM") or shutil.which("llvm-nm")
        if not llvm_nm:
            raise RuntimeError("neither build/dewdis nor llvm-nm found to verify unused_proven pruning")
        nm_p1 = run([llvm_nm, str(p1)]).stdout
        if "unused_proven" in nm_p1:
            raise RuntimeError(f"unused_proven should be pruned from emitted object after verification:\n{nm_p1}")

    pub_bad = tmp / "prove_pub_bad.dew"
    pub_bad.write_text(
        """
pub fn unused_broken(x: U32) -> U32 {
    returns(r => r > x)
    if x < 100u32 { x + 1u32 } else { x }
}

export fn main() -> U32 {
    7u32
}
"""
    )
    r_pbad = run([str(compiler), "--prove", "--target=x86_64", "--os=linux", str(pub_bad)], check=False)
    if r_pbad.returncode != 4:
        raise RuntimeError(f"broken unused pub fn must still fail --prove with exit 4, got rc={r_pbad.returncode}:\n{r_pbad.stderr}")

    # 4. Multi-target --verify-after-each-pass regression for IPCP + const-branch folding with result OP_CONST in dead block.
    fcb_src = tmp / "prove_fcb_const_result.dew"
    fcb_src.write_text(
        """
fn classify(op: U32) -> Bool {
    returns(r => (op < 65u32 || op >= 630u32 || r) && (!r || op < 630u32))
    if op >= 630u32 { return false; }
    if op >= 65u32 { return true; }
    (op & 1u32) != 0u32
}

fn scan_ex(xs: &Array<U32>, n: U32, allow_multi: Bool) -> Bool {
    if !allow_multi && n == 0u32 { return false; }
    if allow_multi {
        var i = 0u32;
        while i < n && i < xs.length {
            if classify(xs[i]) && xs[i] == 70u32 { return false; }
            i = i + 1u32;
        }
    }
    var j = 0u32;
    while j < n && j < xs.length {
        if xs[j] == 999u32 { return false; }
        j = j + 1u32;
    }
    true
}

export fn main() -> U32 {
    let a: Array<U32> = [1u32, 65u32, 70u32];
    if scan_ex(&a, 3u32, false) { 1u32 } else { 0u32 }
}
"""
    )
    for tgt in ("x86_64", "aarch64", "riscv64"):
        rf = subprocess.run(
            [str(compiler), "--prove", "--verify-after-each-pass", f"--target={tgt}", "--os=linux", str(fcb_src)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        if rf.returncode != 0:
            raise RuntimeError(f"prove_fcb_const_result failed on {tgt} (rc={rf.returncode}):\n{rf.stderr}")

    print("  [ok] --prove inlining, folding, unused pub pruning, debug-info parity & 3-target verify-ir regressions passed")


def check_warn_unused_diagnostics(compiler: Path, tmp: Path) -> None:
    """Verify `--warn-unused` across x86_64 and wasm32-wasi with and without `--prove`."""
    src = tmp / "warn_unused_case.dew"
    src.write_text(
        """const DEAD_CONST: U32 = 1u32
const USED_CONST: U32 = 3u32
pub const PUB_CONST: U32 = 4u32

spec fn dead_spec(x: U32) -> U32 { x + 1u32 }
spec fn _ignored_spec(x: U32) -> U32 { x }
spec fn used_spec(x: U32) -> U32 { x + 2u32 }

spec enum DeadSpecEnum { DZero; DSucc(U32) }
spec enum UsedSpecEnum { UZero; USucc(U32) }

fn dead_fn(a: U32) -> U32 { a + 1u32 }
local fn dead_local_fn() -> U32 { 7u32 }
recursive fn dead_rec(n: U32) -> U32 {
    if n == 0u32 { 0u32 } else { dead_rec(n - 1u32) }
}
recursive fn dead_guarded_rec(n: U32) -> U32 {
    guard n == 0u32 return 0u32;
    dead_guarded_rec(n - 1u32)
}
fn _ignored_fn() -> U32 { 0u32 }
fn dead_generic<T>(x: T) -> T { x }
pub fn pub_generic<T>(x: T) -> T { x }

fn guarded_helper(x: U32) -> U32 {
    guard x >= 100u32 return if x > 100u32 {
        let dead_in_guard = x;
        0u32
    } else {
        0u32
    }
    x + 1u32
}

fn used_helper(x: U32) -> U32 {
    requires x < 100u32
    returns(unused_ret => x < 100u32)
    let dead_local = x + 1u32;
    let _ok_local = x + 2u32;
    let only_in_prove = x + 3u32;
    var dead_var = 0u32;
    dead_var = 1u32;
    let arr: Array<U32> = [1u32, 2u32];
    for dead_loop_i in &arr {
        let _ = 0u32;
    }
    have implicit_have: x < 100u32;
    have used_have: x < 200u32;
    prove x < 200u32 by rw [used_have];
    prove used_spec(x) == x + 2u32;
    prove only_in_prove < 200u32;
    prove forall(dead_q: U32 in 0..3, x < 100u32);
    x + USED_CONST
}

lemma standalone_lemma(u: UsedSpecEnum) {
    match u {
        UsedSpecEnum::UZero => { prove true }
        UsedSpecEnum::USucc(n) => { prove n == n }
    }
}

pub fn main() -> U32 {
    used_helper(10u32) + guarded_helper(10u32) + pub_generic::<U32>(1u32)
}
""",
        encoding="utf-8",
    )

    def run_warn(cmd: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )

    # 1. Without `--warn-unused`: zero warnings on stderr.
    r_off = run_warn([str(compiler), "--target=x86_64", "--os=linux", str(src)])
    if r_off.returncode != 0 or r_off.stderr.strip():
        raise RuntimeError(
            f"--warn-unused off failed or emitted unexpected stderr (rc={r_off.returncode}):\n{r_off.stderr}"
        )

    # 2. `--warn-unused` WITHOUT `--prove`: warns on dead fn/const/var, NOT on proof items.
    r_no_prove = run_warn([
        str(compiler), "--target=x86_64", "--os=linux", "--warn-unused", "-D", "CLI_FLAG=1u32", str(src)
    ])
    if r_no_prove.returncode != 0:
        raise RuntimeError(f"--warn-unused (no --prove) failed (rc={r_no_prove.returncode}):\n{r_no_prove.stderr}")
    for expected in (
        "unused constant `DEAD_CONST`",
        "unused function `dead_fn`",
        "unused function `dead_local_fn`",
        "unused function `dead_rec`",
        "unused function `dead_guarded_rec`",
        "unused function `dead_generic`",
        "unused variable `dead_in_guard`",
        "unused variable `dead_local`",
        "unused variable `dead_var`",
        "unused variable `dead_loop_i`",
    ):
        if expected not in r_no_prove.stderr:
            raise RuntimeError(f"missing expected warning {expected!r} in:\n{r_no_prove.stderr}")
    if r_no_prove.stderr.count("unused variable `dead_in_guard`") != 1:
        raise RuntimeError(f"expected exactly 1 warning for dead_in_guard:\n{r_no_prove.stderr}")
    for forbidden in (
        "PUB_CONST", "USED_CONST", "CLI_FLAG", "_ignored_fn", "pub_generic",
        "used_helper", "main", "_ok_local", "dead_spec", "DeadSpecEnum",
        "standalone_lemma", "unused_ret", "implicit_have", "used_have", "dead_q",
    ):
        if f"`{forbidden}`" in r_no_prove.stderr:
            raise RuntimeError(f"unexpected false-positive warning for `{forbidden}` without --prove:\n{r_no_prove.stderr}")

    # 3. `--prove --warn-unused` across BOTH x86_64 and wasm32-wasi.
    for tgt_args in (["--target=x86_64", "--os=linux"], ["--target=wasm32-wasi"]):
        r_prove = run_warn([
            str(compiler), *tgt_args, "--prove", "--warn-unused", "-D", "CLI_FLAG=1u32", str(src)
        ])
        if r_prove.returncode != 0:
            raise RuntimeError(f"--prove --warn-unused ({tgt_args}) failed (rc={r_prove.returncode}):\n{r_prove.stderr}")
        for expected in (
            "unused constant `DEAD_CONST`",
            "unused function `dead_fn`",
            "unused function `dead_local_fn`",
            "unused function `dead_rec`",
            "unused function `dead_guarded_rec`",
            "unused function `dead_generic`",
            "unused variable `dead_in_guard`",
            "unused variable `dead_local`",
            "unused variable `dead_var`",
            "unused variable `dead_loop_i`",
            "unused proof item `dead_spec`",
            "unused proof item `DeadSpecEnum`",
            "unused proof item `unused_ret`",
            "unused proof item `dead_q`",
        ):
            if expected not in r_prove.stderr:
                raise RuntimeError(
                    f"missing expected warning {expected!r} on {tgt_args}:\n{r_prove.stderr}"
                )
        if r_prove.stderr.count("unused variable `dead_in_guard`") != 1:
            raise RuntimeError(f"expected exactly 1 warning for dead_in_guard on {tgt_args}:\n{r_prove.stderr}")
        for forbidden in (
            "PUB_CONST", "USED_CONST", "CLI_FLAG", "_ignored_fn", "_ignored_spec",
            "pub_generic", "used_helper", "main", "_ok_local", "only_in_prove",
            "used_spec", "UsedSpecEnum", "implicit_have", "used_have", "standalone_lemma",
        ):
            if f"`{forbidden}`" in r_prove.stderr:
                raise RuntimeError(
                    f"unexpected false-positive warning for `{forbidden}` on {tgt_args}:\n{r_prove.stderr}"
                )

    # 4. Real formal proof fixture with implicit `have` hypotheses must emit zero warnings.
    lemmas_fix = ROOT / "fixtures/formal/phase1_compositional_lemmas.dew"
    r_lemmas = run_warn([
        str(compiler), "--target=x86_64", "--os=linux", "--prove", "--warn-unused", str(lemmas_fix)
    ])
    if r_lemmas.returncode != 0 or r_lemmas.stderr.strip():
        raise RuntimeError(
            f"phase1_compositional_lemmas.dew emitted unexpected stderr under --prove --warn-unused (rc={r_lemmas.returncode}):\n{r_lemmas.stderr}"
        )
    print("  [ok] --warn-unused diagnostics verified (x86_64 + wasm32-wasi, with & without --prove)")


def check_wishlist_item2_64bit_report_and_fuel(compiler: Path, tmp: Path) -> None:
    import json

    src = tmp / "wishlist2_64bit_report.dew"
    src.write_text(
        """
fn page_align_down(addr: U64) -> U64 {
    requires addr <= 0x0000_000F_0000_0000u64
    returns(r => r <= 0x0000_000F_0000_0000u64)
    addr & 0xFFFF_FFFF_FFFF_F000u64
}

fn safe_div64(a: U64, b: U64) -> U64 {
    requires a <= 0x0000_000F_0000_0000u64 && b >= 0x0000_0001_0000_0000u64
    returns(r => r <= 15u64)
    a / b
}

fn signed_div64(a: I64, b: I64) -> I64 {
    requires a >= 0i64 && b >= 1i64
    returns(r => r >= 0i64)
    a / b
}

export fn main() -> U32 {
    let p = page_align_down(0x0000_0002_0000_1234u64);
    let q = safe_div64(p, 0x0000_0001_0000_0000u64);
    let s = signed_div64(100i64, 5i64);
    if q == 2u64 && s == 20i64 { 0u32 } else { 1u32 }
}
"""
    )
    # 1. --prove-report=json + --proof-fuel=32768 emits valid single-line JSON with K_CORE 64-bit facts & elided guards
    r_ok = subprocess.run(
        [str(compiler), "--target=x86_64", "--os=linux", "--prove", "--prove-report=json", "--proof-fuel=32768", str(src)],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    stderr_ok = r_ok.stderr.decode("utf-8", "replace")
    if r_ok.returncode != 0 or not r_ok.stdout.startswith(b"\x7fELF"):
        raise RuntimeError(f"64-bit --prove-report=json failed (rc={r_ok.returncode}):\n{stderr_ok}")
    json_lines = [ln for ln in stderr_ok.splitlines() if ln.startswith("{")]
    if len(json_lines) != 1:
        raise RuntimeError(f"expected 1 JSON report line on stderr, got {len(json_lines)}:\n{stderr_ok}")
    rep = json.loads(json_lines[0])
    if rep.get("schema") != "dewdrop.prove-report.v1":
        raise RuntimeError(f"unexpected JSON schema: {rep}")
    by_name = {f["name"]: f for f in rep.get("functions", [])}
    for req_fn in ("page_align_down", "safe_div64", "signed_div64"):
        if req_fn not in by_name:
            raise RuntimeError(f"missing {req_fn} in JSON report: {rep}")
        ent = by_name[req_fn]
        if ent.get("verdict") != "proven" or ent.get("k_core_facts", 0) < 1:
            raise RuntimeError(f"expected proven K_CORE 64-bit facts for {req_fn}: {ent}")
    if by_name["safe_div64"].get("guards_elided", 0) < 1:
        raise RuntimeError(f"expected 64-bit OP_GUARD_ZERO elision in safe_div64: {by_name['safe_div64']}")
    if by_name["signed_div64"].get("guards_elided", 0) < 2:
        raise RuntimeError(f"expected 64-bit OP_GUARD_ZERO + OP_GUARD_DIV_OVERFLOW elision in signed_div64: {by_name['signed_div64']}")

    # 2. Invalid --prove-report and --proof-fuel values must fail cleanly
    for bad_flag in (
        "--prove-report=xml",
        "--proof-fuel=0",
        "--proof-fuel=-1",
        "--proof-fuel=abc",
        "--proof-fuel=99999999999",
        "--proof-fuel=1048577",
    ):
        r_bad = run([str(compiler), "--target=x86_64", "--os=linux", "--prove", bad_flag, str(src)], check=False)
        if r_bad.returncode == 0:
            raise RuntimeError(f"expected {bad_flag} to fail, but succeeded")

    # 3. JSON escaping of quotes and backslashes in proof "..." names, plus constant-folded comparison guards_elided == 0
    esc_src = tmp / "wishlist2_json_escape_and_fold.dew"
    esc_src.write_text(
        r'''
fn fold_cmp_only(x: U64) -> Bool {
    requires x <= 5u64
    x <= 10u64
}

proof "escaped \"quote\" and \\backslash\\" {
    prove fold_cmp_only(3u64)
}

export fn main() -> U32 {
    if fold_cmp_only(5u64) { 0u32 } else { 1u32 }
}
'''
    )
    r_esc = subprocess.run(
        [str(compiler), "--target=x86_64", "--os=linux", "--prove", "--prove-report=json", str(esc_src)],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    stderr_esc = r_esc.stderr.decode("utf-8", "replace")
    if r_esc.returncode != 0 or not r_esc.stdout.startswith(b"\x7fELF"):
        raise RuntimeError(f"JSON escape / fold_cmp_only failed (rc={r_esc.returncode}):\n{stderr_esc}")
    esc_json = [ln for ln in stderr_esc.splitlines() if ln.startswith("{")]
    if len(esc_json) != 1:
        raise RuntimeError(f"expected 1 JSON line for esc_src, got {len(esc_json)}:\n{stderr_esc}")
    erep = json.loads(esc_json[0])
    emap = {f["name"]: f for f in erep.get("functions", [])}
    if "fold_cmp_only" not in emap:
        raise RuntimeError(f"missing fold_cmp_only in JSON report: {erep}")
    if emap["fold_cmp_only"].get("guards_elided") != 0:
        raise RuntimeError(f"constant-folded comparison must report guards_elided == 0: {emap['fold_cmp_only']}")
    if not any("quote" in name and "backslash" in name for name in emap):
        raise RuntimeError(f"missing escaped proof unit name in JSON report: {erep}")

    # 4. 0-function file produces valid {"schema":"dewdrop.prove-report.v1","functions":[]}
    empty_src = tmp / "wishlist2_empty_report.dew"
    empty_src.write_text("const EMPTY_REPORT_ONLY: U32 = 1u32;\n")
    r_empty = run(
        [str(compiler), "--target=x86_64", "--os=linux", "--prove-only", "--prove-report=json", str(empty_src)],
        check=False,
    )
    if r_empty.returncode != 0:
        raise RuntimeError(f"0-function --prove-only --prove-report=json failed:\n{r_empty.stderr}")
    empty_json = [ln for ln in r_empty.stderr.splitlines() if ln.startswith("{")]
    if len(empty_json) != 1:
        raise RuntimeError(f"expected 1 JSON line for 0-function file, got:\n{r_empty.stderr}")
    empty_rep = json.loads(empty_json[0])
    if empty_rep != {"schema": "dewdrop.prove-report.v1", "functions": []}:
        raise RuntimeError(f"unexpected 0-function JSON report: {empty_rep}")

    # 5. Failing proof with --prove-report=json still emits valid JSON with refuted/undecided verdict
    bad_src = tmp / "wishlist2_bad_report.dew"
    bad_src.write_text(
        """
fn bad_u64(x: U64) -> U64 {
    returns(r => r < 10u64)
    x
}
export fn main() -> U32 { 0u32 }
"""
    )
    r_fail = run([str(compiler), "--target=x86_64", "--os=linux", "--prove-only", "--prove-report=json", str(bad_src)], check=False)
    if r_fail.returncode == 0:
        raise RuntimeError("expected bad_u64 to fail verification")
    fail_json = [ln for ln in r_fail.stderr.splitlines() if ln.startswith("{")]
    if len(fail_json) != 1:
        raise RuntimeError(f"expected 1 JSON line on proof failure, got:\n{r_fail.stderr}")
    frep = json.loads(fail_json[0])
    fmap = {f["name"]: f for f in frep.get("functions", [])}
    if "bad_u64" not in fmap or fmap["bad_u64"].get("verdict") not in ("undecided", "refuted"):
        raise RuntimeError(f"expected bad_u64 failure verdict in JSON report: {frep}")
    print("  [ok] 64-bit K_CORE intervals, --prove-report=json, and --proof-fuel=N verified")


def check_dewos1_early_return_conjunction(compiler: Path, tmp: Path) -> None:
    """DEWOS-1 regression: conjunctive `returns(...)` / `prove` with dead early-return branches must prove cleanly,
    never misread unreached mini-tape `OP_PHI` slots as `[REFUTED]`, and still fail closed on genuine counterexamples."""
    pos_cases = [
        (
            "cm_cbpf_next_pc",
            """
pub fn cm_cbpf_next_pc(pc: U32, off: U32, prog_len: U32) -> U32 {
    requires prog_len >= 1u32 && prog_len <= 4096u32 && pc < prog_len
    returns(nxt => nxt >= pc && nxt < prog_len)
    if off >= 4096u32 { return pc; }
    let nxt = pc + 1u32 + off;
    if nxt <= pc { return pc; }
    if nxt >= prog_len { return pc; }
    nxt
}
""",
        ),
        (
            "dead_inner_branch_sentinel",
            """
pub fn dead_inner_branch_sentinel(pc: U32, off: U32, prog_len: U32) -> U32 {
    requires prog_len >= 1u32 && prog_len <= 4096u32 && pc < prog_len
    returns(nxt => nxt >= pc && nxt < prog_len)
    if off >= 4096u32 { return pc; }
    let nxt = pc + 1u32 + off;
    if nxt <= pc { return 0xFFFF_FFFFu32; }
    if nxt >= prog_len { return pc; }
    nxt
}
""",
        ),
        (
            "dead_simple_early_return",
            """
pub fn dead_simple_early_return(x: U32, y: U32) -> U32 {
    requires x < y && y < 100u32
    returns(r => r >= x && r < y)
    let z = x + 1u32;
    if z <= x { return x; }
    if z >= y { return x; }
    z
}
""",
        ),
        (
            "dead_branch_conj_prove",
            """
pub fn dead_branch_conj_prove(pc: U32, off: U32, prog_len: U32) -> U32 {
    requires prog_len >= 1u32 && prog_len <= 4096u32 && pc < prog_len
    if off >= 4096u32 { return pc; }
    let nxt = pc + 1u32 + off;
    if nxt <= pc {
        prove nxt >= pc && pc < prog_len
        return pc;
    }
    if nxt >= prog_len { return pc; }
    nxt
}
""",
        ),
    ]
    for name, src in pos_cases:
        p = tmp / f"dewos1_pos_{name}.dew"
        p.write_text(src)
        for targs in ([], ["--target=x86_64", "--os=linux"]):
            r = run([str(compiler), *targs, "--prove-only", "--prove-strict", str(p)], check=False)
            if r.returncode != 0:
                raise RuntimeError(
                    f"DEWOS-1 positive `{name}` ({targs or 'wasm32'}) failed (rc={r.returncode}):\n{r.stderr}"
                )

    neg_cases = [
        (
            "missing_upper_guard",
            False,
            """
pub fn cm_cbpf_next_pc_bad_upper(pc: U32, off: U32, prog_len: U32) -> U32 {
    requires prog_len >= 1u32 && prog_len <= 4096u32 && pc < prog_len
    returns(nxt => nxt >= pc && nxt < prog_len)
    if off >= 4096u32 { return pc; }
    let nxt = pc + 1u32 + off;
    if nxt <= pc { return pc; }
    nxt
}
""",
        ),
        (
            "missing_wrap_guard",
            False,
            """
pub fn cm_cbpf_next_pc_bad_wrap(pc: U32, off: U32, prog_len: U32) -> U32 {
    requires prog_len >= 1u32 && prog_len <= 4096u32 && pc < prog_len
    returns(nxt => nxt >= pc && nxt < prog_len)
    let nxt = pc + 1u32 + off;
    if nxt >= prog_len { return pc; }
    nxt
}
""",
        ),
        (
            "reachable_bad_early_return",
            True,
            """
pub fn cm_cbpf_next_pc_bad_early(pc: U32, off: U32, prog_len: U32) -> U32 {
    requires prog_len >= 1u32 && prog_len <= 4096u32 && pc < prog_len
    returns(nxt => nxt >= pc && nxt < prog_len)
    if off >= 4096u32 { return prog_len; }
    let nxt = pc + 1u32 + off;
    if nxt <= pc { return pc; }
    if nxt >= prog_len { return pc; }
    nxt
}
""",
        ),
        (
            "reachable_wrap_bad_return",
            True,
            """
pub fn cm_cbpf_next_pc_bad_wrap_early(pc: U32, off: U32, prog_len: U32) -> U32 {
    requires prog_len >= 1u32 && prog_len <= 4096u32 && pc < prog_len
    returns(nxt => nxt >= pc && nxt < prog_len)
    let nxt = pc + 1u32 + off;
    if nxt <= pc { return prog_len; }
    if nxt >= prog_len { return pc; }
    nxt
}
""",
        ),
    ]
    for name, must_refute, src in neg_cases:
        p = tmp / f"dewos1_neg_{name}.dew"
        p.write_text(src)
        r = run([str(compiler), "--prove-only", "--prove-strict", str(p)], check=False)
        if r.returncode != 4:
            raise RuntimeError(
                f"DEWOS-1 negative `{name}` must fail closed with exit 4, got rc={r.returncode}:\n{r.stderr}"
            )
        if must_refute:
            if "[REFUTED]" not in r.stderr:
                raise RuntimeError(f"DEWOS-1 negative `{name}` expected [REFUTED], got:\n{r.stderr}")
        elif "[UNDECIDED]" not in r.stderr and "[REFUTED]" not in r.stderr:
            raise RuntimeError(f"DEWOS-1 negative `{name}` expected [UNDECIDED] or [REFUTED], got:\n{r.stderr}")
    print(
        f"  [ok] DEWOS-1 early-return conjunctive returns/prove regressions passed "
        f"({len(pos_cases)} positive x2 targets + {len(neg_cases)} adversarial negatives)"
    )


def check_c2w2a_prover_soundness_regressions(compiler: Path, dew_cli: Path, tmp: Path) -> None:
    """Permanent adversarial + positive regression suite for prover & CBMC heap soundness fixes."""
    import json

    reg_dir = tmp / "prover_soundness_regressions"
    reg_dir.mkdir(parents=True, exist_ok=True)

    # 1. Loop invariant tactic (`by linear`): false invariant & broken inductive step must fail closed;
    #    valid inductive linear invariant must pass.
    neg_inv_cases = [
        (
            "false_inv_le_50",
            """
export fn bad_inv(n: U32) -> U32 {
    requires n <= 100u32
    var i = 0u32;
    while i < n {
        invariant i <= 50u32 by linear
        decreases n - i
        i = i + 1u32;
    }
    i
}
""",
        ),
        (
            "broken_step_acc_999",
            """
export fn bad_step_acc(start: U32, n: U32) -> U32 {
    requires start <= 1000u32 && n <= 1000u32
    var i = 0u32;
    var acc = start;
    while i < n {
        invariant i <= n
        invariant MathInt::from(acc) == MathInt::from(start) + MathInt::from(i) by linear
        decreases n - i
        acc = acc + 999u32;
        i = i + 1u32;
    }
    acc
}
""",
        ),
    ]
    for name, src in neg_inv_cases:
        p = reg_dir / f"neg_inv_{name}.dew"
        p.write_text(src)
        r = run([str(compiler), "--target=x86_64", "--os=linux", "--prove-only", str(p)], check=False)
        if r.returncode != 4:
            raise RuntimeError(
                f"adversarial loop invariant `{name}` must fail closed (exit 4), got rc={r.returncode}:\n{r.stderr}"
            )
        if "[UNDECIDED]" not in r.stderr and "[REFUTED]" not in r.stderr:
            raise RuntimeError(f"adversarial loop invariant `{name}` missing failure verdict:\n{r.stderr}")

    pos_inv = reg_dir / "pos_inv_linear.dew"
    pos_inv.write_text(
        """
export fn ok_step_acc(start: U32, n: U32) -> U32 {
    requires start <= 1000u32 && n <= 1000u32
    var i = 0u32;
    var acc = start;
    while i < n {
        invariant i <= n
        invariant MathInt::from(acc) == MathInt::from(start) + MathInt::from(i) by linear
        decreases n - i
        acc = acc + 1u32;
        i = i + 1u32;
    }
    acc
}

proof "ok_step_acc concrete check" {
    prove ok_step_acc(40u32, 2u32) == 42u32
}
"""
    )
    r_pos_inv = run(
        [str(compiler), "--target=x86_64", "--os=linux", "--prove-only", "--prove-strict", str(pos_inv)],
        check=False,
    )
    if r_pos_inv.returncode != 0:
        raise RuntimeError(f"positive inductive `by linear` invariant failed (rc={r_pos_inv.returncode}):\n{r_pos_inv.stderr}")

    # 2. Counted 0..n loop induction (`pind_check_trivial_0_n_loop`): non-dominating inner branch
    #    must fail closed; genuine dominating `while i < n` loop must pass.
    neg_nondom = reg_dir / "neg_nondom_loop.dew"
    neg_nondom.write_text(
        """
export fn bad_nondom(n: U32, flag: Bool) -> U32 {
    requires n <= 100u32
    var i = 0u32;
    while true {
        if flag {
            if i < n {
                i = i + 1u32;
            } else {
                break;
            }
        } else {
            i = i + 1u32;
            if i >= 200u32 { break; }
        }
    }
    prove i <= n
    i
}
"""
    )
    r_nondom = run([str(compiler), "--target=x86_64", "--os=linux", "--prove-only", str(neg_nondom)], check=False)
    if r_nondom.returncode != 4:
        raise RuntimeError(
            f"non-dominating inner-branch loop must fail closed (exit 4), got rc={r_nondom.returncode}:\n{r_nondom.stderr}"
        )

    pos_dom = reg_dir / "pos_dom_loop.dew"
    pos_dom.write_text(
        """
export fn ok_dom_loop(n: U32) -> U32 {
    requires n <= 100u32
    var i = 0u32;
    while i < n {
        invariant i <= n
        decreases n - i
        i = i + 1u32;
    }
    prove i <= n
    i
}
"""
    )
    r_dom = run(
        [str(compiler), "--target=x86_64", "--os=linux", "--prove-only", "--prove-strict", str(pos_dom)],
        check=False,
    )
    if r_dom.returncode != 0:
        raise RuntimeError(f"positive dominating counted loop failed (rc={r_dom.returncode}):\n{r_dom.stderr}")

    # 3. Narrow signed `I8` comparison `by bitvec`: unguarded `!(x < y)` must fail closed;
    #    valid signed (`x >= 0i8`) & unsigned `U8` counterparts must pass.
    neg_i8 = reg_dir / "neg_bad_i8.dew"
    neg_i8.write_text(
        """
export fn bad_i8(x: I8, y: I8) -> I8 {
    requires y == 0i8
    prove !(x < y) by bitvec
    x
}
"""
    )
    r_neg_i8 = run([str(compiler), "--target=x86_64", "--os=linux", "--prove-only", str(neg_i8)], check=False)
    if r_neg_i8.returncode != 4:
        raise RuntimeError(
            f"narrow signed I8 `!(x < y) by bitvec` must fail closed (exit 4), got rc={r_neg_i8.returncode}:\n{r_neg_i8.stderr}"
        )

    pos_i8 = reg_dir / "pos_i8_u8_bitvec.dew"
    pos_i8.write_text(
        """
export fn ok_i8(x: I8, y: I8) -> I8 {
    requires x >= 0i8 && y == 0i8
    prove !(x < y) by bitvec
    x
}

export fn ok_u8(x: U8, y: U8) -> U8 {
    requires y == 0u8
    prove !(x < y) by bitvec
    x
}
"""
    )
    r_pos_i8 = run(
        [str(compiler), "--target=x86_64", "--os=linux", "--prove-only", "--prove-strict", str(pos_i8)],
        check=False,
    )
    if r_pos_i8.returncode != 0:
        raise RuntimeError(f"positive I8/U8 bitvec checks failed (rc={r_pos_i8.returncode}):\n{r_pos_i8.stderr}")

    # 4. CBMC C99 adjacent-object off-by-one OOB (`peval_heap_*` virtual slots):
    #    `a[i]` with `i <= 4` must fail closed (exit 4) instead of silently reading adjacent `b[0]`,
    #    while `i < 4` passes, and `--prove-c-ub --prove-report=json` records early-return failures.
    cc_env = os.environ.copy()
    if compiler != (ROOT / "build/dewdrop-dew").resolve():
        dew_root = reg_dir / "dew_root"
        (dew_root / "build").mkdir(parents=True, exist_ok=True)
        for sub in ("stdlib", "runtime", "fixtures", "dew.json"):
            dst = dew_root / sub
            if not dst.exists() and not dst.is_symlink():
                dst.symlink_to(ROOT / sub)
        fake_comp = dew_root / "build/dewdrop-dew"
        if fake_comp.exists() or fake_comp.is_symlink():
            fake_comp.unlink()
        fake_comp.symlink_to(compiler)
        cc_env["DEW_ROOT"] = str(dew_root)

    neg_cbmc_oob = reg_dir / "neg_cbmc_adj_oob.c"
    neg_cbmc_oob.write_text(
        """
#include <cprover.h>
#include <stdint.h>

int harness_oob(void) {
    int a[4] = {1, 2, 3, 4};
    int b[4] = {10, 20, 30, 40};
    int i = nondet_int();
    __CPROVER_assume(i >= 0 && i <= 4);
    int v = a[i];
    __CPROVER_assert(v > 0, "must not read adjacent b[0]");
    return v + b[0];
}
"""
    )
    r_oob = run([str(dew_cli), "cc", "--prove-only", str(neg_cbmc_oob)], check=False, env=cc_env)
    if r_oob.returncode != 4:
        raise RuntimeError(
            f"CBMC adjacent-object OOB `a[4]` must fail closed (exit 4), got rc={r_oob.returncode}:\n{r_oob.stderr}"
        )

    pos_cbmc_ok = reg_dir / "pos_cbmc_adj_ok.c"
    pos_cbmc_ok.write_text(
        """
#include <cprover.h>
#include <stdint.h>

int harness_ok(void) {
    int a[4] = {1, 2, 3, 4};
    int b[4] = {10, 20, 30, 40};
    int i = nondet_int();
    __CPROVER_assume(i >= 0 && i < 4);
    int v = a[i];
    __CPROVER_assert(v >= 1 && v <= 4, "in bounds");
    return v + b[0];
}
"""
    )
    r_cbmc_ok = run([str(dew_cli), "cc", "--prove-only", str(pos_cbmc_ok)], check=False, env=cc_env)
    if r_cbmc_ok.returncode != 0:
        raise RuntimeError(f"positive CBMC in-bounds `a[i]` failed (rc={r_cbmc_ok.returncode}):\n{r_cbmc_ok.stderr}")

    cub_json_c = reg_dir / "neg_cub_report_json.c"
    cub_json_c.write_text("int bad_div(int a, int b) { return a / b; }\n")
    r_cub_json = run(
        [str(compiler), "--target=x86_64", "--os=linux", "--prove-only", "--prove-c-ub", "--prove-report=json", str(cub_json_c)],
        check=False,
    )
    if r_cub_json.returncode != 4:
        raise RuntimeError(f"expected bad_div --prove-c-ub to exit 4, got rc={r_cub_json.returncode}:\n{r_cub_json.stderr}")
    jlines = [ln for ln in r_cub_json.stderr.splitlines() if ln.startswith("{")]
    if len(jlines) != 1:
        raise RuntimeError(f"expected 1 JSON line for bad_div --prove-c-ub, got:\n{r_cub_json.stderr}")
    jrep = json.loads(jlines[0])
    jmap = {f["name"]: f for f in jrep.get("functions", [])}
    if "bad_div" not in jmap or jmap["bad_div"].get("verdict") not in ("undecided", "refuted"):
        raise RuntimeError(f"missing failing bad_div entry in --prove-report=json: {jrep}")

    print(
        "  [ok] Prover & CBMC heap soundness regressions passed "
        "(loop-inv linear, non-dom loop, signed I8 bitvec, adjacent-object CBMC OOB, early-return JSON report)"
    )


def check_prover_scratch_reclamation_regressions(compiler: Path, tmp: Path) -> None:
    reg_dir = tmp / "prover_scratch_reclaim"
    reg_dir.mkdir(exist_ok=True)

    # 1. Large single `proof` block with 150 call-bearing obligations (pre-fix trapped at 38 with exit 70).
    calls_lines = [
        "fn inc_u32(x: U32) -> U32 {",
        "    requires x < 1000000u32",
        "    returns(r => r == x + 1u32)",
        "    x + 1u32",
        "}",
        "fn mask_u64(x: U64, m: U64) -> U64 {",
        "    returns(r => r <= m)",
        "    x & m",
        "}",
        'proof "many_call_obligations_reclaim" {',
    ]
    for i in range(150):
        calls_lines.append(f"    prove inc_u32({i}u32) == {i + 1}u32;")
    for i in range(20):
        calls_lines.append(f"    prove inc_u32(inc_u32({i}u32)) == {i + 2}u32;")
    calls_lines.append("    prove mask_u64(0x1234u64, 0xFFu64) == 0x34u64;")
    calls_lines.append("}")
    calls_src = reg_dir / "many_call_proves.dew"
    calls_src.write_text("\n".join(calls_lines) + "\n")

    for target_args in (["--target=x86_64", "--os=linux"], ["--target=wasm32-wasi"]):
        r_calls = run(
            [str(compiler), *target_args, "--prove-only", "--prove-strict", str(calls_src)],
            check=False,
        )
        if r_calls.returncode != 0:
            raise RuntimeError(
                f"many_call_proves failed on {target_args} (rc={r_calls.returncode}):\n{r_calls.stderr}"
            )

    # 2. Large single `proof` block with 200 pure-arithmetic obligations (pre-fix trapped at ~120 with exit 70).
    arith_lines = ['proof "many_arith_obligations_reclaim" {']
    for i in range(200):
        arith_lines.append(f"    prove {i}u32 + 1u32 == {i + 1}u32;")
    arith_lines.append("}")
    arith_src = reg_dir / "many_arith_proves.dew"
    arith_src.write_text("\n".join(arith_lines) + "\n")
    r_arith = run(
        [str(compiler), "--target=x86_64", "--os=linux", "--prove-only", "--prove-strict", str(arith_src)],
        check=False,
    )
    if r_arith.returncode != 0:
        raise RuntimeError(
            f"many_arith_proves failed (rc={r_arith.returncode}):\n{r_arith.stderr}"
        )

    # 3. Static `--warn-loop-alloc` guard: prover modules, `module_eval.dew`, and `elf.dew` must emit zero warnings.
    sh_sources = [
        str(ROOT / "self_host" / ln.strip())
        for ln in (ROOT / "self_host/sources.txt").read_text().splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]
    r_warn = subprocess.run(
        [str(compiler), "--target=x86_64", "--os=linux", "--warn-loop-alloc", *sh_sources],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        check=False,
    )
    warn_stderr = r_warn.stderr.decode("utf-8", "replace")
    if r_warn.returncode != 0:
        raise RuntimeError(f"self_host --warn-loop-alloc compile failed (rc={r_warn.returncode}):\n{warn_stderr}")
    guarded_suffixes = (
        "/proof_lower.dew",
        "/proof_abstract.dew",
        "/proof_check.dew",
        "/proof_eval.dew",
        "/proof_induct.dew",
        "/proof_opt_bridge.dew",
        "/proof_tactics.dew",
        "/proof_jit.dew",
        "/proof_driver.dew",
        "/module_eval.dew",
        "/elf.dew",
    )
    offending = [
        ln.strip()
        for ln in warn_stderr.splitlines()
        if "-->" in ln and any(sfx in ln.replace("\\", "/") for sfx in guarded_suffixes)
    ]
    if offending:
        raise RuntimeError(
            "Unreclaimed scratch allocation loop(s) detected by --warn-loop-alloc:\n"
            + "\n".join(offending)
        )

    print(
        "  [ok] Prover scratch reclamation regressions passed "
        "(170 call proves x2 targets, 200 arith proves, 0 --warn-loop-alloc in prover/module_eval/elf)"
    )


def check_callee_returns_binding_collision_regressions(compiler: Path, tmp: Path) -> None:
    """Regression: `bind_scalar` hash-collision `OP_TOMBSTONE` rows (or `OP_BINDING` / `OP_DEBUG`)
    in `returns(...)` mini-tapes must never break `pdrv_callee_returns_matches_caller`."""
    reg_dir = tmp / "callee_returns_binding_collision"
    reg_dir.mkdir(parents=True, exist_ok=True)

    base = [
        "extern fn unknown_u64() -> U64;",
        "pub fn add_sat(base_ns: U64, delta_ns: U64) -> U64 {",
        "    returns(res => res >= base_ns)",
        "    returns(res => res >= delta_ns)",
        "    let _ = unknown_u64();",
        "    if base_ns > 0xFFFF_FFFF_FFFF_FFFFu64 - delta_ns {",
        "        return 0xFFFF_FFFF_FFFF_FFFFu64;",
        "    }",
        "    base_ns + delta_ns",
        "}",
    ]
    # Sweep 400 functions so `MOD_INFO_BINDING_GEN` deterministically hits `next` vs `a0..a4`/`delta_ns`
    # bucket collisions in `bind_scalar` (which previously injected `OP_TOMBSTONE` into the mini-tape).
    pos_lines = list(base)
    for i in range(400):
        pos_lines += [
            f"pub fn c_{i}(a0: U64, a1: U64, a2: U64, a3: U64, a4: U64, delta_ns: U64) -> U64 {{",
            "    returns(next => next >= delta_ns)",
            "    let cur = unknown_u64() ^ a0 ^ a1 ^ a2 ^ a3 ^ a4;",
            "    let next = add_sat(cur, delta_ns);",
            "    let _ = unknown_u64();",
            "    next",
            "}",
        ]
    pos_lines += [
        "pub fn chained_caller(a0: U64, a1: U64, a2: U64, a3: U64, a4: U64, delta_ns: U64) -> U64 {",
        "    returns(now => now >= delta_ns)",
        "    let now = c_375(a0, a1, a2, a3, a4, delta_ns);",
        "    let _ = unknown_u64();",
        "    now",
        "}",
    ]
    pos_src = reg_dir / "binding_collision_returns.dew"
    pos_src.write_text("\n".join(pos_lines) + "\n")

    for label, extra in [("default", []), ("debug-full", ["--debug-info=full"])]:
        r_pos = run(
            [str(compiler), "--target=x86_64", "--os=linux", "--prove-only", "--prove-strict", *extra, str(pos_src)],
            check=False,
        )
        if r_pos.returncode != 0:
            raise RuntimeError(
                f"binding_collision_returns ({label}) failed (rc={r_pos.returncode}):\n{r_pos.stderr}"
            )

    # Negative soundness checks: mismatched predicates or arg mappings must still fail closed (`rc=4`).
    neg_cases = [
        (
            "stronger_gt",
            [
                "pub fn bad_gt(delta_ns: U64) -> U64 {",
                "    returns(next => next > delta_ns)",
                "    let cur = unknown_u64();",
                "    let next = add_sat(cur, delta_ns);",
                "    next",
                "}",
            ],
        ),
        (
            "wrong_arg",
            [
                "pub fn bad_arg(a: U64, b: U64) -> U64 {",
                "    returns(next => next >= b)",
                "    let next = add_sat(a, a);",
                "    next",
                "}",
            ],
        ),
        (
            "shifted_bound",
            [
                "pub fn bad_shift(delta_ns: U64) -> U64 {",
                "    returns(next => next >= delta_ns + 1u64)",
                "    let cur = unknown_u64();",
                "    let next = add_sat(cur, delta_ns);",
                "    next",
                "}",
            ],
        ),
    ]
    for name, body in neg_cases:
        neg_src = reg_dir / f"neg_{name}.dew"
        neg_src.write_text("\n".join(base + body) + "\n")
        r_neg = run(
            [str(compiler), "--target=x86_64", "--os=linux", "--prove-only", "--prove-strict", str(neg_src)],
            check=False,
        )
        if r_neg.returncode != 4:
            raise RuntimeError(
                f"Expected rc=4 for negative callee returns case {name}, got rc={r_neg.returncode}:\n{r_neg.stderr}"
            )

    print(
        "  [ok] Callee returns binding-collision & mini-tape compaction regressions passed "
        "(400-fn cur_gen sweep + chained caller + --debug-info=full + 3 negative soundness checks)"
    )


def check_window_sub_bound_regressions(compiler: Path, tmp: Path) -> None:
    """Verify `PFACT_WINDOW_FIT` discharges duplicate `lim - off >= stride` / `> k` goals in mini-tapes."""
    reg_dir = tmp / "window_sub_bounds"
    reg_dir.mkdir(exist_ok=True)
    pos_src = reg_dir / "pos.dew"
    pos_src.write_text(
        "pub fn u32_tok_guard(tok: U64) -> Bool {\n"
        "    let first = u32_low(tok);\n"
        "    let stop = u32_high(tok);\n"
        "    if stop <= first || stop - first < 6u32 { return false; }\n"
        "    prove stop - first >= 6u32;\n"
        "    prove stop - first > 5u32;\n"
        "    true\n"
        "}\n"
        "pub fn u64_sym_guard(lo: U64, hi: U64, k: U64) -> Bool {\n"
        "    if hi < lo || hi - lo < k { return false; }\n"
        "    prove hi - lo >= k;\n"
        "    true\n"
        "}\n",
        encoding="utf-8",
    )
    for target in ("x86_64", "wasm32-wasi"):
        r_pos = run(
            [str(compiler), f"--target={target}", "--prove-only", "--prove-strict", str(pos_src)],
            check=False,
        )
        if r_pos.returncode != 0:
            raise RuntimeError(
                f"window_sub_bounds positive ({target}) failed (rc={r_pos.returncode}):\n{r_pos.stderr}"
            )

    neg_cases = [
        (
            "stronger_const",
            "pub fn bad(tok: U64) -> Bool {\n"
            "    let first = u32_low(tok);\n"
            "    let stop = u32_high(tok);\n"
            "    if stop <= first || stop - first < 6u32 { return false; }\n"
            "    prove stop - first >= 7u32;\n"
            "    true\n"
            "}\n",
        ),
        (
            "strict_gt_eq",
            "pub fn bad(tok: U64) -> Bool {\n"
            "    let first = u32_low(tok);\n"
            "    let stop = u32_high(tok);\n"
            "    if stop <= first || stop - first < 6u32 { return false; }\n"
            "    prove stop - first > 6u32;\n"
            "    true\n"
            "}\n",
        ),
        (
            "swapped_sub",
            "pub fn bad(first: U32, stop: U32) -> Bool {\n"
            "    if stop <= first || stop - first < 6u32 { return false; }\n"
            "    prove first - stop >= 6u32;\n"
            "    true\n"
            "}\n",
        ),
        (
            "wrong_base",
            "pub fn bad(first: U32, other: U32, stop: U32) -> Bool {\n"
            "    if stop <= first || stop - first < 6u32 { return false; }\n"
            "    prove stop - other >= 6u32;\n"
            "    true\n"
            "}\n",
        ),
    ]
    for name, src in neg_cases:
        neg_src = reg_dir / f"neg_{name}.dew"
        neg_src.write_text(src, encoding="utf-8")
        r_neg = run(
            [str(compiler), "--target=x86_64", "--os=linux", "--prove-only", "--prove-strict", str(neg_src)],
            check=False,
        )
        if r_neg.returncode != 4:
            raise RuntimeError(
                f"Expected rc=4 for negative window_sub_bounds case {name}, got rc={r_neg.returncode}:\n{r_neg.stderr}"
            )

    print("  [ok] PFACT_WINDOW_FIT subtraction mini-tape regressions passed (2 targets + 4 adversarial negatives)")


def check_dewos2_inliner_const_prover_regressions(compiler: Path, tmp: Path) -> None:
    """Verify Batch A DewOS findings: small local fn inlining + #inline, freestanding const [T; N] indexing, and prover 3a/3b/3c."""
    reg_dir = tmp / "dewos2_batch_a"
    reg_dir.mkdir(exist_ok=True)

    # 1. Small local fn inlining + #inline in freestanding kernel mode + debug-info .text parity
    f1_src = reg_dir / "f1_vt.dew"
    f1_src.write_text(
        "freestanding;\n"
        "local static mut VT_CELLS: [U32; 2048] = zeroed;\n"
        "local static mut VT_META: [U32; 2048] = zeroed;\n"
        "local fn vt_get(idx: U32) -> U32 {\n"
        "    requires idx < 2048u32\n"
        "    returns(r => r <= 0xFFFF_FFFFu32)\n"
        "    unsafe { raw_read::<U32>(addr_of(VT_CELLS) + (usize_from_u32(idx) << 2usize)) }\n"
        "}\n"
        "local fn vt_set(idx: U32, v: U32) -> Unit {\n"
        "    requires idx < 2048u32\n"
        "    prove idx < 2048u32\n"
        "    unsafe { raw_write::<U32>(addr_of(VT_CELLS) + (usize_from_u32(idx) << 2usize), v); }\n"
        "}\n"
        "local fn vt_mget(idx: U32) -> U32 {\n"
        "    requires idx < 2048u32\n"
        "    returns(r => r <= 0xFFFF_FFFFu32)\n"
        "    unsafe { raw_read::<U32>(addr_of(VT_META) + (usize_from_u32(idx) << 2usize)) }\n"
        "}\n"
        "local fn vt_mset(idx: U32, v: U32) -> Unit {\n"
        "    requires idx < 2048u32\n"
        "    prove idx < 2048u32\n"
        "    unsafe { raw_write::<U32>(addr_of(VT_META) + (usize_from_u32(idx) << 2usize), v); }\n"
        "}\n"
        "local fn vt_set_cell(row: U32, col: U32, ch: U32, attr: U32) -> Unit {\n"
        "    requires row < 25u32 && col < 80u32\n"
        "    let idx = row * 80u32 + col;\n"
        "    prove idx < 2048u32\n"
        "    vt_set(idx, ch);\n"
        "    vt_mset(idx, attr);\n"
        "}\n"
        "#inline\n"
        "pub fn vt_mix(a: U32, b: U32) -> U32 {\n"
        "    returns(r => r <= 0xFFFF_FFFFu32)\n"
        "    (a ^ b) + (a & 0xFFu32)\n"
        "}\n"
        "pub fn vt_feed_byte(row: U32, col: U32, ch: U32, attr: U32) -> U32 {\n"
        "    requires row < 25u32 && col < 80u32\n"
        "    returns(r => r <= 0xFFFF_FFFFu32)\n"
        "    vt_set_cell(row, col, ch, attr);\n"
        "    let idx = row * 80u32 + col;\n"
        "    prove idx < 2048u32\n"
        "    vt_mix(vt_get(idx), vt_mget(idx))\n"
        "}\n"
        "pub fn vt_feed_slice(row: U32, n: U32, ch: U32) -> U32 {\n"
        "    requires row < 25u32 && n <= 80u32\n"
        "    returns(r => r <= 0xFFFF_FFFFu32)\n"
        "    var c = 0u32;\n"
        "    var acc = 0u32;\n"
        "    while c < n {\n"
        "        invariant c <= n\n"
        "        decreases n - c\n"
        "        vt_set_cell(row, c, ch, c);\n"
        "        let idx = row * 80u32 + c;\n"
        "        prove idx < 2048u32\n"
        "        acc = acc ^ vt_get(idx) ^ vt_mget(idx);\n"
        "        c = c + 1u32;\n"
        "    }\n"
        "    acc\n"
        "}\n",
        encoding="utf-8",
    )
    f1_obj = reg_dir / "f1_vt.o"
    r_f1 = subprocess.run(
        [str(compiler), "--target=x86_64", "--os=none", "--profile=kernel", "--prove-strict", "--opt=release", str(f1_src)],
        capture_output=True,
        check=False,
    )
    if r_f1.returncode != 0:
        raise RuntimeError(f"dewos2 f1_vt compile failed (rc={r_f1.returncode}):\n{r_f1.stderr.decode('utf-8', 'replace')}")
    f1_obj.write_bytes(r_f1.stdout)
    objdump = shutil.which("llvm-objdump")
    if objdump:
        for sym in ("vt_feed_byte", "vt_feed_slice"):
            dis = run([objdump, "-d", f"--disassemble-symbols={sym}", str(f1_obj)], check=True).stdout
            if f"<{sym}>:" not in dis:
                raise RuntimeError(f"dewos2 f1_vt missing symbol {sym} in objdump output")
            if "\tcall" in dis or " callq\t" in dis:
                raise RuntimeError(f"dewos2 f1_vt expected 0 calls in {sym}, got:\n{dis}")

    # Negative #inline modifier combinations
    for name, bad_src in (
        ("inline_noinline", "#inline\n#noinline\npub fn f() -> U32 { 1u32 }\n"),
        ("inline_cold", "#inline\n#cold\npub fn f() -> U32 { 1u32 }\n"),
        ("inline_noreturn", "#inline\n#noreturn\npub fn f() -> Unit {}\n"),
        ("inline_dup", "#inline\n#inline\npub fn f() -> U32 { 1u32 }\n"),
        ("inline_extern", '#inline\nextern "C" { fn f() -> U32; }\n'),
    ):
        p_bad = reg_dir / f"bad_{name}.dew"
        p_bad.write_text(bad_src, encoding="utf-8")
        r_bad = run([str(compiler), "--target=x86_64", "--os=linux", str(p_bad)], check=False)
        if r_bad.returncode == 0:
            raise RuntimeError(f"Expected non-zero exit for invalid #inline case {name}")

    # 2. Freestanding const [U32; 256] / [U64; 4] / [Bool; 4] indexing across 3 ISAs + negative OOB guards
    vals256 = ", ".join(f"{i * 3 + 1}u32" for i in range(256))
    f2_src = reg_dir / "f2_const.dew"
    f2_src.write_text(
        "freestanding;\n"
        f"local const TABLE: [U32; 256] = [{vals256}];\n"
        "local const WIDE: [U64; 4] = [10u64, 20u64, 30u64, 40u64];\n"
        "local const FLAGS: [Bool; 4] = [true, false, true, false];\n"
        "pub fn lookup_guard(idx: U32) -> U32 {\n"
        "    returns(r => r <= 0xFFFF_FFFFu32)\n"
        "    if idx >= 256u32 { return 0u32; }\n"
        "    TABLE[idx]\n"
        "}\n"
        "pub fn lookup_mask(idx: U32) -> U32 {\n"
        "    returns(r => r <= 0xFFFF_FFFFu32)\n"
        "    TABLE[idx & 255u32]\n"
        "}\n"
        "pub fn lookup_u8(b: U8) -> U32 {\n"
        "    returns(r => r <= 0xFFFF_FFFFu32)\n"
        "    TABLE[u32_from_u8(b)]\n"
        "}\n"
        "pub fn lookup_prove(idx: U32) -> U32 {\n"
        "    requires idx < 256u32\n"
        "    returns(r => r <= 0xFFFF_FFFFu32)\n"
        "    TABLE[idx]\n"
        "}\n"
        "pub fn lookup_wide(idx: U32) -> U64 {\n"
        "    returns(r => r <= 0xFFFF_FFFF_FFFF_FFFFu64)\n"
        "    if idx >= 4u32 { return 0u64; }\n"
        "    WIDE[idx]\n"
        "}\n"
        "pub fn lookup_flag(idx: U32) -> Bool {\n"
        "    returns(r => r || !r)\n"
        "    if idx >= 4u32 { return false; }\n"
        "    FLAGS[idx]\n"
        "}\n",
        encoding="utf-8",
    )
    for arch in ("x86_64", "aarch64", "riscv64"):
        r_f2 = subprocess.run(
            [str(compiler), f"--target={arch}", "--os=none", "--profile=kernel", "--prove-strict", "--opt=release", str(f2_src)],
            capture_output=True,
            check=False,
        )
        if r_f2.returncode != 0:
            raise RuntimeError(f"dewos2 f2_const ({arch} release) failed (rc={r_f2.returncode}):\n{r_f2.stderr.decode('utf-8', 'replace')}")
    r_f2_dbg = subprocess.run(
        [str(compiler), "--target=x86_64", "--os=none", "--profile=kernel", "--prove-strict", "--opt=debug", str(f2_src)],
        capture_output=True,
        check=False,
    )
    if r_f2_dbg.returncode != 0:
        raise RuntimeError(f"dewos2 f2_const (x86_64 debug) failed (rc={r_f2_dbg.returncode}):\n{r_f2_dbg.stderr.decode('utf-8', 'replace')}")
    # Negative freestanding OOB checks (including u32_from_u16 / u32_from_i32_bits!)
    for name, body in (
        ("unguarded", "pub fn bad(idx: U32) -> U32 { TABLE[idx] }\n"),
        ("u16_cast", "pub fn bad(x: U16) -> U32 { TABLE[u32_from_u16(x)] }\n"),
        ("i32_cast", "pub fn bad(x: I32) -> U32 { TABLE[u32_from_i32_bits(x)] }\n"),
    ):
        p_bad = reg_dir / f"f2_bad_{name}.dew"
        p_bad.write_text(f"freestanding;\nlocal const TABLE: [U32; 256] = [{vals256}];\n{body}", encoding="utf-8")
        r_bad = run([str(compiler), "--target=x86_64", "--os=none", "--profile=kernel", "--opt=release", str(p_bad)], check=False)
        if r_bad.returncode == 0:
            raise RuntimeError(f"Expected freestanding rejection for OOB const array case {name}")

    # 3. Prover 3a (break export), 3b (flag correlation + 164 hyps + multi-continue), 3c (shift-vs-linear U32/U64)
    f3_src = reg_dir / "f3_pos.dew"
    hyps_164 = "".join(f"    if x == {k}u32 {{ return {k}u32; }}\n" for k in range(1, 165))
    f3_src.write_text(
        "pub fn f3a_break_export(c_in: U32, end: U32, b: Bool) -> U32 {\n"
        "    requires c_in <= end && end <= 128u32\n"
        "    var c = c_in;\n"
        "    while c < end {\n"
        "        invariant c <= end\n"
        "        decreases end - c\n"
        "        if b { c = c + 1u32; break; }\n"
        "        c = c + 1u32;\n"
        "    }\n"
        "    while c < end {\n"
        "        invariant c <= end\n"
        "        decreases end - c\n"
        "        c = c + 1u32;\n"
        "    }\n"
        "    c\n"
        "}\n"
        "pub fn f3b_many_hyps_flag_continue(lim: U32, x: U32, flag: U32) -> U32 {\n"
        "    requires lim <= 256u32\n"
        + hyps_164
        + "    var i = 0u32;\n"
        "    while i < lim {\n"
        "        invariant i <= lim\n"
        "        decreases lim - i\n"
        "        var fast_done = false;\n"
        "        if flag == 1u32 && i + 4u32 <= lim { i = i + 4u32; fast_done = true; }\n"
        "        if !fast_done {\n"
        "            if flag == 2u32 { i = i + 1u32; continue; }\n"
        "            if flag == 3u32 { i = i + 1u32; continue; }\n"
        "            if flag == 4u32 { i = i + 1u32; continue; }\n"
        "            i = i + 1u32;\n"
        "        }\n"
        "    }\n"
        "    i\n"
        "}\n"
        "pub fn f3c_shift_linear_u32(c0: U32, end: U32) -> U32 {\n"
        "    requires c0 <= end && end <= 128u32\n"
        "    let quads = (end - c0) >> 2u32;\n"
        "    var q = 0u32;\n"
        "    while q < quads {\n"
        "        invariant q <= quads\n"
        "        decreases quads - q\n"
        "        let c = c0 + (q << 2u32);\n"
        "        prove c + 4u32 <= 128u32\n"
        "        prove c + 4u32 <= end\n"
        "        q = q + 1u32;\n"
        "    }\n"
        "    q\n"
        "}\n"
        "pub fn f3c_shift_linear_u64(c0: U64, end: U64) -> U64 {\n"
        "    requires c0 <= end && end <= 1024u64\n"
        "    let chunks = (end - c0) >> 3u64;\n"
        "    var q = 0u64;\n"
        "    while q < chunks {\n"
        "        invariant q <= chunks\n"
        "        decreases chunks - q\n"
        "        let c = c0 + (q << 3u64);\n"
        "        prove c + 8u64 <= 1024u64\n"
        "        prove c + 8u64 <= end\n"
        "        q = q + 1u64;\n"
        "    }\n"
        "    q\n"
        "}\n",
        encoding="utf-8",
    )
    r_f3 = run([str(compiler), "--target=x86_64", "--os=linux", "--prove-only", "--prove-strict", str(f3_src)], check=False)
    if r_f3.returncode != 0:
        raise RuntimeError(f"dewos2 f3 positive failed (rc={r_f3.returncode}):\n{r_f3.stderr}")

    neg_f3 = [
        (
            "3a_c_plus_2_break",
            "pub fn bad(c_in: U32, end: U32, b: Bool) -> U32 {\n"
            "    requires c_in <= end && end <= 128u32\n"
            "    var c = c_in;\n"
            "    while c < end { invariant c <= end; decreases end - c; if b { c = c + 2u32; break; } c = c + 1u32; }\n"
            "    while c < end { invariant c <= end; decreases end - c; c = c + 1u32; }\n"
            "    c\n"
            "}\n",
        ),
        (
            "3b_i_plus_2_continue",
            "pub fn bad(n: U32, flag: U32) -> U32 {\n"
            "    requires n <= 256u32\n"
            "    var i = 0u32;\n"
            "    while i < n {\n"
            "        invariant i <= n; decreases n - i\n"
            "        var fast_done = false;\n"
            "        if flag == 1u32 && i + 4u32 <= n { i = i + 4u32; fast_done = true; }\n"
            "        if !fast_done { if flag == 2u32 { i = i + 2u32; continue; } i = i + 1u32; }\n"
            "    }\n"
            "    i\n"
            "}\n",
        ),
        (
            "3c_off_by_one_plus5",
            "pub fn bad(c0: U32, end: U32) -> U32 {\n"
            "    requires c0 <= end && end <= 128u32\n"
            "    let quads = (end - c0) >> 2u32;\n"
            "    var q = 0u32;\n"
            "    while q < quads { invariant q <= quads; decreases quads - q; let c = c0 + (q << 2u32); prove c + 5u32 <= 128u32; q = q + 1u32; }\n"
            "    q\n"
            "}\n",
        ),
        (
            "3c_le_quads",
            "pub fn bad(c0: U32, end: U32) -> U32 {\n"
            "    requires c0 <= end && end <= 128u32\n"
            "    let quads = (end - c0) >> 2u32;\n"
            "    var q = 0u32;\n"
            "    while q <= quads { invariant q <= quads + 1u32; decreases quads + 1u32 - q; let c = c0 + (q << 2u32); prove c + 4u32 <= 128u32; q = q + 1u32; }\n"
            "    q\n"
            "}\n",
        ),
    ]
    for name, src in neg_f3:
        p_neg = reg_dir / f"f3_neg_{name}.dew"
        p_neg.write_text(src, encoding="utf-8")
        r_neg = run([str(compiler), "--target=x86_64", "--os=linux", "--prove-only", "--prove-strict", str(p_neg)], check=False)
        if r_neg.returncode != 4:
            raise RuntimeError(f"Expected rc=4 for dewos2 negative case {name}, got rc={r_neg.returncode}:\n{r_neg.stderr}")

    print("  [ok] DewOS Batch A regressions passed (local fn/#inline + freestanding const [T; N] + prover 3a/3b/3c)")


def check_dewos3_crypto_spectre_cpu_regressions(compiler: Path, dew_cli: Path, tmp: Path) -> None:
    """Verify Batch B: speculation_barrier(), #constant_time + ct_select, #zeroed,
    hardware crypto ISA intrinsics, and --cpu=x86-64-v1|v2|v3."""
    reg_dir = tmp / "dewos3_crypto_spectre_cpu"
    reg_dir.mkdir(parents=True, exist_ok=True)
    objdump = shutil.which("llvm-objdump")

    # 1. speculation_barrier(), #constant_time, ct_select, #zeroed across x86_64, aarch64, riscv64
    p_b1 = reg_dir / "b1_ct_zeroed.dew"
    p_b1.write_text(
        "freestanding;\n"
        "#constant_time\n"
        "export fn ct_helper(c: Bool, a: U64, b: U64) -> U64 {\n"
        "    requires a <= 255u64 && b <= 255u64\n"
        "    returns(r => r <= 255u64)\n"
        "    speculation_barrier();\n"
        "    ct_select(c, a, b)\n"
        "}\n"
        "#constant_time\n"
        "#zeroed\n"
        "export fn ct_zeroed_work(c: Bool, a: U64, b: U64) -> U64 {\n"
        "    requires a <= 100u64 && b <= 100u64\n"
        "    returns(r => r <= 255u64)\n"
        "    var x = a ^ 0x55u64;\n"
        "    var y = b + 10u64;\n"
        "    var r = ct_helper(c, x, y);\n"
        "    r\n"
        "}\n"
        "#zeroed\n"
        "export fn zeroed_unit(a: U64) -> Unit {\n"
        "    requires a <= 1000u64\n"
        "    var k = a + 1u64;\n"
        "    prove k <= 1001u64\n"
        "    let _ = black_box(k);\n"
        "}\n",
        encoding="utf-8",
    )
    for target, expect_bar, expect_scrub in [
        ("x86_64", "lfence", "movq\t%r11, (%r10)"),
        ("aarch64", "csdb", "str\txzr, [x16], #0x8"),
        ("riscv64", "fence\trw, rw", "sd\tzero, 0x0(t0)"),
    ]:
        out_o = reg_dir / f"b1_{target}.o"
        r = subprocess.run(
            [str(compiler), f"--target={target}", "--os=linux", "--opt=release", "--verify-clobber", "--verify-ir", str(p_b1)],
            capture_output=True,
        )
        if r.returncode != 0:
            raise RuntimeError(f"Batch B1 compile failed for {target}: {r.stderr.decode('utf-8', 'replace')}")
        out_o.write_bytes(r.stdout)
        if objdump:
            d = run([objdump, "-d", str(out_o)])
            if expect_bar not in d.stdout:
                raise RuntimeError(f"Expected {expect_bar!r} in {target} disassembly:\n{d.stdout[:2000]}")
            if expect_scrub not in d.stdout:
                raise RuntimeError(f"Expected {expect_scrub!r} in {target} #zeroed disassembly:\n{d.stdout[:2000]}")
            if target == "riscv64":
                # Verify branchless ct_select inside ct_helper (zero beq/bne in ct_helper)
                ct_sec = d.stdout.split("<ct_helper>:", 1)[1].split("<ct_zeroed_work>:", 1)[0]
                if "\tbeq\t" in ct_sec or "\tbne\t" in ct_sec or "\tbeqz\t" in ct_sec or "\tbnez\t" in ct_sec:
                    raise RuntimeError(f"Expected branchless ct_select on riscv64, got branch:\n{ct_sec}")

    # Verify --prove-strict and --debug-info=full .text parity on #constant_time + #zeroed + speculation_barrier + ct_select
    r_pr = run([str(compiler), "--target=x86_64", "--os=linux", "--prove-only", "--prove-strict", str(p_b1)], check=False)
    if r_pr.returncode != 0:
        raise RuntimeError(f"Batch B1 --prove-strict failed (rc={r_pr.returncode}):\n{r_pr.stderr}")

    # 2. Negative checks: #constant_time rejects div/rem/fdiv/fsqrt, indirect call, non-CT callee; #inline #zeroed rejected
    neg_b1 = [
        ("ct_div", "#constant_time\nfn f(a: U64, b: U64) -> U64 { if b == 0u64 { return 0u64; } a / b }\n"),
        ("ct_rem", "#constant_time\nfn f(a: U32, b: U32) -> U32 { if b == 0u32 { return 0u32; } a % b }\n"),
        ("ct_fdiv", "#constant_time\nfn f(a: F64, b: F64) -> F64 { a / b }\n"),
        ("ct_nonct_call", "fn helper(x: U64) -> U64 { x + 1u64 }\n#constant_time\nfn f(x: U64) -> U64 { helper(x) }\n"),
        ("ct_indirect", "freestanding;\n#constant_time\nfn f(fp: fn(U64) -> U64, x: U64) -> U64 { fp(x) }\n"),
        ("ct_runtime_call", "#constant_time\nfn f(n: U32) -> U32 { let a: Array<U32> = [1u32, 2u32]; a[n] }\npub fn main() -> U32 { f(0u32) }\n"),
        ("ct_guarded_nonct", "freestanding;\nlocal fn g(x: U32) -> U32 { guard x == 0u32 return 0u32; x + 1u32 }\n#constant_time\npub fn f(x: U32) -> U32 { if x != 0u32 { g(x) } else { 0u32 } }\n"),
        ("inline_zeroed", "#inline\n#zeroed\nfn f(x: U64) -> U64 { x + 1u64 }\n"),
        ("bad_crypto_imm", "freestanding;\npub fn f(a: U64) -> U64 { simd_extract(reinterpret<U64x2>(x86_aeskeygenassist(reinterpret<U8x16>(simd_splat<U64x2>(a)), 0x1__0)), 0) }\n"),
    ]
    for name, src in neg_b1:
        p_neg = reg_dir / f"b1_neg_{name}.dew"
        p_neg.write_text(src, encoding="utf-8")
        r_neg = run([str(compiler), "--target=x86_64", "--os=linux", str(p_neg)], check=False)
        if r_neg.returncode == 0:
            raise RuntimeError(f"Expected compile rejection for Batch B negative case {name}")

    # 3. Live execution of #constant_time + #zeroed + speculation_barrier + ct_select + u64_mul_hi + add_carry across --cpu=v1|v2|v3
    p_live = reg_dir / "b2_live.dew"
    p_live.write_text(
        "#constant_time\n"
        "fn ct_sel(c: Bool, a: U64, b: U64) -> U64 {\n"
        "    speculation_barrier();\n"
        "    ct_select(c, a, b)\n"
        "}\n"
        "#constant_time\n"
        "#zeroed\n"
        "fn ct_work(c: Bool, a: U64, b: U64) -> U64 {\n"
        "    let hi = u64_mul_hi(a, b);\n"
        "    let c64 = u64_add_carry(a, b);\n"
        "    let c32 = u32_add_carry(u32_low(a), u32_low(b));\n"
        "    ct_sel(c, hi, c64 + u32_pair(c32, 0u32))\n"
        "}\n"
        "pub fn main() -> U32 {\n"
        "    let m = 0xFFFF_FFFF_FFFF_FFFFu64;\n"
        "    if ct_work(true, m, m) != 0xFFFF_FFFF_FFFF_FFFEu64 { return 1u32; }\n"
        "    if ct_work(false, m, 1u64) != 2u64 { return 2u32; }\n"
        "    if ct_work(false, 10u64, 20u64) != 0u64 { return 3u32; }\n"
        "    0u32\n"
        "}\n",
        encoding="utf-8",
    )
    for cpu in ["x86-64-v1", "x86-64-v2", "x86-64-v3"]:
        exe = reg_dir / f"b2_live_{cpu}"
        run([str(dew_cli), "build", "--opt=release", f"--cpu={cpu}", str(p_live), "-o", str(exe)])
        if sys.platform.startswith("linux") and os.uname().machine in ("x86_64", "amd64"):
            r_exe = run([str(exe)], check=False)
            if r_exe.returncode != 0:
                raise RuntimeError(f"Batch B live binary failed under --cpu={cpu} (rc={r_exe.returncode})")

    # 4. --cpu=x86-64-v1|v2|v3 disassembly gating + x86 crypto ISA encodings
    p_dis = reg_dir / "b2_dis.dew"
    p_dis.write_text(
        "freestanding;\n"
        "#constant_time\n"
        "export fn f_mul(a: U64, b: U64) -> U64 { u64_mul_hi(a, b) }\n"
        "export fn f_pop(x: U64) -> U64 {\n"
        "    let x1 = x - ((x >> 1u64) & 0x55555555_55555555u64);\n"
        "    let x2 = (x1 & 0x33333333_33333333u64) + ((x1 >> 2u64) & 0x33333333_33333333u64);\n"
        "    let x3 = (x2 + (x2 >> 4u64)) & 0x0F0F0F0F_0F0F0F0Fu64;\n"
        "    (x3 * 0x01010101_01010101u64) >> 56u64\n"
        "}\n"
        "export fn f_crypto(a0: U64, b0: U64) -> U64 {\n"
        "    let p = simd_splat<U64x2>(a0);\n"
        "    let q = simd_splat<U64x2>(b0);\n"
        "    let a = reinterpret<U8x16>(p);\n"
        "    let b = reinterpret<U8x16>(q);\n"
        "    let s0 = reinterpret<U32x4>(p);\n"
        "    let s1 = reinterpret<U32x4>(q);\n"
        "    let k1 = x86_aeskeygenassist(b, 0x01);\n"
        "    let imc = x86_aesimc(k1);\n"
        "    let e1 = x86_aesenc(a, imc);\n"
        "    let e2 = x86_aesenclast(e1, b);\n"
        "    let d1 = x86_aesdec(e2, imc);\n"
        "    let d2 = x86_aesdeclast(d1, a);\n"
        "    let cl = x86_pclmulqdq(p, q, 0x11);\n"
        "    let m1 = x86_sha256msg1(s0, s1);\n"
        "    let m2 = x86_sha256msg2(m1, s0);\n"
        "    let sr = x86_sha256rnds2(s0, s1, m2);\n"
        "    let d2_64 = reinterpret<U64x2>(d2);\n"
        "    simd_extract(d2_64, 0) ^ simd_extract(cl, 0) ^ u32_pair(simd_extract(sr, 0), simd_extract(sr, 1))\n"
        "}\n",
        encoding="utf-8",
    )
    for cpu, must_have, must_not in [
        ("x86-64-v1", ["mulq\t", "aeskeygenassist", "aesimc", "aesenc\t", "pclmulqdq", "sha256rnds2"], ["popcnt", "mulxq", "vaesenc", "vpclmulqdq"]),
        ("x86-64-v2", ["mulq\t", "popcntq", "aeskeygenassist", "aesimc", "aesenc\t", "pclmulqdq", "sha256rnds2"], ["mulxq", "vaesenc", "vpclmulqdq"]),
        ("x86-64-v3", ["mulxq", "popcntq", "vaeskeygenassist", "vaesimc", "vaesenc\t", "vpclmulqdq", "sha256rnds2", "sha256msg1", "sha256msg2"], []),
    ]:
        out_o = reg_dir / f"b2_dis_{cpu}.o"
        r = subprocess.run(
            [str(compiler), "--target=x86_64", "--os=linux", "--opt=release", f"--cpu={cpu}", "--verify-clobber", "--verify-ir", str(p_dis)],
            capture_output=True,
        )
        if r.returncode != 0:
            raise RuntimeError(f"Batch B2 compile failed for --cpu={cpu}: {r.stderr.decode('utf-8', 'replace')}")
        out_o.write_bytes(r.stdout)
        if objdump:
            d = run([objdump, "-d", str(out_o)])
            for tok in must_have:
                if tok not in d.stdout:
                    raise RuntimeError(f"Expected {tok!r} under --cpu={cpu}:\n{d.stdout[:2500]}")
            for tok in must_not:
                if tok in d.stdout:
                    raise RuntimeError(f"Unexpected {tok!r} under --cpu={cpu}:\n{d.stdout[:2500]}")

    # 5. Live hardware crypto vector test when host CPU supports aes + pclmulqdq + sha_ni
    cpu_flags: set[str] = set()
    if Path("/proc/cpuinfo").exists():
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("flags"):
                cpu_flags.update(line.split(":", 1)[1].split())
                break
    if {"aes", "pclmulqdq", "sha_ni"}.issubset(cpu_flags):
        p_hw = reg_dir / "b2_hw_vectors.dew"
        p_hw.write_text(
            "pub fn main() -> U32 {\n"
            "    let pa = reinterpret<U64x2>(simd_v128(5u64, 0x8000_0000_0000_0000u64));\n"
            "    let pb = reinterpret<U64x2>(simd_v128(3u64, 0x8000_0000_0000_0000u64));\n"
            "    let cl00 = x86_pclmulqdq(pa, pb, 0x00);\n"
            "    if simd_extract(cl00, 0) != 15u64 || simd_extract(cl00, 1) != 0u64 { return 1u32; }\n"
            "    let cl11 = x86_pclmulqdq(pa, pb, 0x11);\n"
            "    if simd_extract(cl11, 0) != 0u64 || simd_extract(cl11, 1) != 0x4000_0000_0000_0000u64 { return 2u32; }\n"
            "    let zero8 = simd_splat<U8x16>(0u8);\n"
            "    let sbox0 = x86_aesenclast(zero8, zero8);\n"
            "    if simd_extract(reinterpret<U64x2>(sbox0), 0) != 0x63636363_63636363u64 { return 3u32; }\n"
            "    if simd_extract(reinterpret<U64x2>(x86_aesdeclast(sbox0, zero8)), 0) != 0u64 { return 4u32; }\n"
            "    let kg0 = reinterpret<U32x4>(x86_aeskeygenassist(zero8, 0x01));\n"
            "    if simd_extract(kg0, 0) != 0x63636363u32 || simd_extract(kg0, 1) != 0x63636362u32 { return 5u32; }\n"
            "    let pt = reinterpret<U8x16>(simd_v128(0x01234567_89ABCDEFu64, 0xFEDCBA98_76543210u64));\n"
            "    let rk = reinterpret<U8x16>(simd_v128(0x11223344_55667788u64, 0x11223344_55667788u64));\n"
            "    let rt = reinterpret<U64x2>(x86_aesdeclast(simd_xor(x86_aesimc(x86_aesenc(pt, rk)), x86_aesimc(rk)), zero8));\n"
            "    if simd_extract(rt, 0) != 0x01234567_89ABCDEFu64 || simd_extract(rt, 1) != 0xFEDCBA98_76543210u64 { return 6u32; }\n"
            "    let z4 = simd_splat<U32x4>(0u32);\n"
            "    if simd_extract(x86_sha256msg1(simd_replace(z4, 1, 1u32), z4), 0) != 0x02004000u32 { return 7u32; }\n"
            "    let r2 = x86_sha256rnds2(z4, z4, simd_replace(z4, 0, 1u32));\n"
            "    if simd_extract(r2, 0) != 1u32 || simd_extract(r2, 1) != 0x04200080u32 || simd_extract(r2, 2) != 1u32 || simd_extract(r2, 3) != 0x44280480u32 { return 8u32; }\n"
            "    0u32\n"
            "}\n",
            encoding="utf-8",
        )
        for cpu in ["x86-64-v1", "x86-64-v3"]:
            exe = reg_dir / f"b2_hw_{cpu}"
            run([str(dew_cli), "build", "--opt=release", f"--cpu={cpu}", str(p_hw), "-o", str(exe)])
            r_hw = run([str(exe)], check=False)
            if r_hw.returncode != 0:
                raise RuntimeError(f"Batch B hardware crypto vector binary failed under --cpu={cpu} (rc={r_hw.returncode})")

    # 6. Audit & DewOS follow-up: addr_of_mut(local) != 0 folding, TY_BOOL OR folding, dangling/dup --cpu,
    #    --cpu=x86-64-v2 --no-simd popcnt, x86_pclmulqdq u8 suffix, and #zeroed --debug-info=full .text parity.
    p_nn = reg_dir / "b3_nonnull_fold.dew"
    p_nn.write_text(
        "freestanding;\n"
        "#inline\n"
        "local fn fe_add(out_p: USize, a_p: USize, b_p: USize) -> Unit {\n"
        "    if out_p == 0usize || a_p == 0usize || b_p == 0usize { return; }\n"
        "    unsafe { raw_write::<U64>(out_p, raw_read::<U64>(a_p) + raw_read::<U64>(b_p)); }\n"
        "}\n"
        "#inline\n"
        "local fn fe_add_or(out_p: USize, a_p: USize, b_p: USize) -> Unit {\n"
        "    if (out_p | a_p | b_p) == 0usize { return; }\n"
        "    unsafe { raw_write::<U64>(out_p, raw_read::<U64>(a_p) + raw_read::<U64>(b_p)); }\n"
        "}\n"
        "export fn ge_dbl(x: U64, y: U64) -> U64 {\n"
        "    var a = x; var b = y; var out = 0u64;\n"
        "    fe_add(addr_of_mut(out), addr_of_mut(a), addr_of_mut(b));\n"
        "    fe_add_or(addr_of_mut(out), addr_of_mut(out), addr_of_mut(a));\n"
        "    out\n"
        "}\n"
        "export fn masked_lo32(x: U64) -> U64 {\n"
        "    var a = x;\n"
        "    if (addr_of_mut(a) & 0xFFFF_FFFFusize) == 0usize { return 99u64; }\n"
        "    a\n"
        "}\n",
        encoding="utf-8",
    )
    o_nn = reg_dir / "b3_nonnull_fold.o"
    r_nn = subprocess.run(
        [str(compiler), "--target=x86_64", "--os=linux", "--opt=release", "--verify-ir", "--verify-clobber", str(p_nn)],
        capture_output=True,
    )
    if r_nn.returncode != 0:
        raise RuntimeError(f"nonnull fold compile failed: {r_nn.stderr.decode('utf-8', 'replace')}")
    o_nn.write_bytes(r_nn.stdout)
    if objdump:
        d_nn = run([objdump, "-d", str(o_nn)]).stdout
        ge_sec = d_nn.split("<ge_dbl>:")[1].split("\n\n")[0]
        if "\ttest" in ge_sec or "\tje" in ge_sec or "\tjne" in ge_sec:
            raise RuntimeError(f"Expected addr_of_mut(local) null checks to fold away in ge_dbl:\n{ge_sec}")
        m_sec = d_nn.split("<masked_lo32>:")[1].split("\n\n")[0]
        if "\ttest" not in m_sec and "\tcmp" not in m_sec:
            raise RuntimeError(f"Masked low-32 check must not be folded away:\n{m_sec}")

    r_dang_cpu = run([str(compiler), str(p_nn), "--cpu"], check=False)
    if r_dang_cpu.returncode == 0:
        raise RuntimeError("Expected dangling trailing --cpu to fail")
    r_dup_cpu = run([str(dew_cli), "build", "--cpu=x86-64-v1", "--cpu=x86-64-v2", str(p_live), "-o", str(reg_dir / "dup_cpu")], check=False)
    if r_dup_cpu.returncode == 0:
        raise RuntimeError("Expected duplicate --cpu to fail")

    p_v2ns = reg_dir / "b3_v2_nosimd.dew"
    p_v2ns.write_text(
        "freestanding;\n"
        "export fn pc(x: U64) -> U64 {\n"
        "    let x1 = x - ((x >> 1u64) & 0x55555555_55555555u64);\n"
        "    let x2 = (x1 & 0x33333333_33333333u64) + ((x1 >> 2u64) & 0x33333333_33333333u64);\n"
        "    let x3 = (x2 + (x2 >> 4u64)) & 0x0F0F0F0F_0F0F0F0Fu64;\n"
        "    (x3 * 0x01010101_01010101u64) >> 56u64\n"
        "}\n",
        encoding="utf-8",
    )
    o_v2ns = reg_dir / "b3_v2_nosimd.o"
    r_v2ns = subprocess.run(
        [str(compiler), "--target=x86_64", "--os=linux", "--cpu=x86-64-v2", "--no-simd", "--opt=release", str(p_v2ns)],
        capture_output=True,
    )
    if r_v2ns.returncode != 0:
        raise RuntimeError(f"v2 --no-simd compile failed: {r_v2ns.stderr.decode('utf-8', 'replace')}")
    o_v2ns.write_bytes(r_v2ns.stdout)
    if objdump and "popcnt" not in run([objdump, "-d", str(o_v2ns)]).stdout:
        raise RuntimeError("Expected hardware popcnt under explicit --cpu=x86-64-v2 --no-simd")

    objcopy = shutil.which("llvm-objcopy")
    if objcopy:
        for tgt in ["x86_64", "aarch64", "riscv64"]:
            o_rel = reg_dir / f"b3_par_{tgt}_rel.o"
            o_dbg = reg_dir / f"b3_par_{tgt}_dbg.o"
            r_rel = subprocess.run([str(compiler), f"--target={tgt}", "--os=linux", "--opt=release", str(p_b1)], capture_output=True)
            r_dbg = subprocess.run([str(compiler), f"--target={tgt}", "--os=linux", "--opt=release", "--debug-info=full", str(p_b1)], capture_output=True)
            if r_rel.returncode != 0 or r_dbg.returncode != 0:
                raise RuntimeError(f"#zeroed debug-info parity compile failed on {tgt}")
            o_rel.write_bytes(r_rel.stdout)
            o_dbg.write_bytes(r_dbg.stdout)
            t_rel = reg_dir / f"b3_par_{tgt}_rel.text"
            t_dbg = reg_dir / f"b3_par_{tgt}_dbg.text"
            run([objcopy, "-O", "binary", "-j", ".text", str(o_rel), str(t_rel)])
            run([objcopy, "-O", "binary", "-j", ".text", str(o_dbg), str(t_dbg)])
            if t_rel.read_bytes() != t_dbg.read_bytes():
                raise RuntimeError(f"#zeroed --opt=release --debug-info=full .text parity failed on {tgt}")

    # 7. DewOS follow-up: `dew compile --os=none --profile=kernel` with builtin `u64_mul_hi` (no numbers.dew auto-import),
    #    and SIMD `raw_read_unaligned`/`raw_write_unaligned` for 128-bit (`U32x4`) and 256-bit (`U32x8`).
    p_kmul = reg_dir / "b4_kern_mulhi.dew"
    p_kmul.write_text("freestanding;\npub fn kmul(a: U64, b: U64) -> U64 { u64_mul_hi(a, b) }\n", encoding="utf-8")
    o_kmul = reg_dir / "b4_kern_mulhi.o"
    run([str(dew_cli), "compile", "--target=x86_64", "--os=none", "--profile=kernel", "--opt=release", str(p_kmul), "-o", str(o_kmul)])
    if not o_kmul.exists() or o_kmul.stat().st_size == 0:
        raise RuntimeError("dew compile --os=none --profile=kernel with u64_mul_hi produced empty output")

    p_vraw = reg_dir / "b4_vec_raw.dew"
    p_vraw.write_text(
        "freestanding;\n"
        "#constant_time\n"
        "export fn xor16(dst: USize, src: USize, key: USize) -> Unit {\n"
        "    unsafe {\n"
        "        let a = raw_read_unaligned::<U32x4>(src);\n"
        "        let b = raw_read_unaligned::<U32x4>(key);\n"
        "        raw_write_unaligned::<U32x4>(dst, simd_xor(a, b));\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
    )
    for cpu, want_op in [("x86-64-v3", "vmovdqu"), ("x86-64-v1", "movdqu")]:
        o_vr = reg_dir / f"b4_vec_raw_{cpu}.o"
        r_vr = subprocess.run(
            [str(compiler), "--target=x86_64", "--os=linux", f"--cpu={cpu}", "--opt=release", "--verify-ir", "--verify-clobber", str(p_vraw)],
            capture_output=True,
        )
        if r_vr.returncode != 0:
            raise RuntimeError(f"vector raw_read_unaligned failed for {cpu}: {r_vr.stderr.decode('utf-8', 'replace')}")
        o_vr.write_bytes(r_vr.stdout)
        if objdump and want_op not in run([objdump, "-d", str(o_vr)]).stdout:
            raise RuntimeError(f"Expected {want_op} in xor16 under {cpu}")
    p_vraw256 = reg_dir / "b4_vec_raw256.dew"
    p_vraw256.write_text(
        "freestanding;\n"
        "export fn xor32(dst: USize, src: USize, key: USize) -> Unit {\n"
        "    unsafe {\n"
        "        let a = raw_read_unaligned::<U32x8>(src);\n"
        "        let b = raw_read_unaligned::<U32x8>(key);\n"
        "        raw_write_unaligned::<U32x8>(dst, simd_xor(a, b));\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
    )
    o_vr256 = reg_dir / "b4_vec_raw256.o"
    r_vr256 = subprocess.run(
        [str(compiler), "--target=x86_64", "--os=linux", "--cpu=x86-64-v3", "--opt=release", "--verify-ir", "--verify-clobber", str(p_vraw256)],
        capture_output=True,
    )
    if r_vr256.returncode != 0:
        raise RuntimeError(f"256-bit vector raw_read_unaligned failed: {r_vr256.stderr.decode('utf-8', 'replace')}")
    o_vr256.write_bytes(r_vr256.stdout)
    if objdump:
        d256 = run([objdump, "-d", str(o_vr256)]).stdout
        if "vmovdqu" not in d256 or "%ymm" not in d256:
            raise RuntimeError(f"Expected 256-bit vmovdqu %ymm in xor32:\n{d256}")
    if run([str(compiler), "--target=x86_64", "--cpu=x86-64-v1", str(p_vraw256)], check=False).returncode == 0:
        raise RuntimeError("Expected 256-bit raw_read_unaligned::<U32x8> to be rejected on x86-64-v1")
    if run([str(compiler), "--target=x86_64", "--no-simd", str(p_vraw)], check=False).returncode == 0:
        raise RuntimeError("Expected 128-bit raw_read_unaligned::<U32x4> to be rejected under --no-simd")

    # 8. Checkpoint 2: U32x8 simd_u32x8 / simd_shuffle (vpshufd, vpblendd, vpermd) / simd_rotl (vpshufb %ymm) + u64_bswap / u32_bswap
    p_cp2 = reg_dir / "b5_u32x8_bswap.dew"
    p_cp2.write_text(
        "#constant_time\n"
        "export fn chacha_qr8(a0: U32x8, b0: U32x8, c0: U32x8, d0: U32x8) -> U32x8 {\n"
        "    var a = a0; var b = b0; var c = c0; var d = d0;\n"
        "    a = simd_add(a, b); d = simd_rotl(simd_xor(d, a), 16);\n"
        "    c = simd_add(c, d); b = simd_rotl(simd_xor(b, c), 12);\n"
        "    a = simd_add(a, b); d = simd_rotl(simd_xor(d, a), 8);\n"
        "    c = simd_add(c, d); b = simd_rotl(simd_xor(b, c), 7);\n"
        "    b = simd_shuffle(b, b, 1, 2, 3, 0, 5, 6, 7, 4);\n"
        "    c = simd_shuffle(c, c, 2, 3, 0, 1, 6, 7, 4, 5);\n"
        "    d = simd_shuffle(d, d, 3, 0, 1, 2, 7, 4, 5, 6);\n"
        "    simd_xor(simd_xor(a, b), simd_xor(c, d))\n"
        "}\n"
        "#constant_time\n"
        "export fn shuf8_all(a: U32x8, b: U32x8) -> U32x8 {\n"
        "    let p1 = simd_shuffle(a, a, 7, 6, 5, 4, 3, 2, 1, 0);\n"
        "    let p2 = simd_shuffle(p1, b, 0, 9, 2, 11, 4, 13, 6, 15);\n"
        "    simd_shuffle(p2, b, 7, 15, 0, 8, 5, 13, 2, 10)\n"
        "}\n"
        "pub fn main() -> U32 {\n"
        "    let v0 = simd_u32x8(1u32, 2u32, 3u32, 4u32, 10u32, 20u32, 30u32, 40u32);\n"
        "    let v1 = simd_u32x8(5u32, 6u32, 7u32, 8u32, 50u32, 60u32, 70u32, 80u32);\n"
        "    let s1 = simd_shuffle(v0, v0, 1, 2, 3, 0, 5, 6, 7, 4);\n"
        "    assert(simd_extract(s1, 0) == 2u32 && simd_extract(s1, 3) == 1u32 && simd_extract(s1, 4) == 20u32 && simd_extract(s1, 7) == 10u32);\n"
        "    let rev = simd_shuffle(v0, v0, 7, 6, 5, 4, 3, 2, 1, 0);\n"
        "    assert(simd_extract(rev, 0) == 40u32 && simd_extract(rev, 7) == 1u32);\n"
        "    let bl = simd_shuffle(v0, v1, 0, 9, 2, 11, 4, 13, 6, 15);\n"
        "    assert(simd_extract(bl, 0) == 1u32 && simd_extract(bl, 1) == 6u32 && simd_extract(bl, 5) == 60u32);\n"
        "    let mx = simd_shuffle(v0, v1, 7, 15, 0, 8, 5, 13, 2, 10);\n"
        "    assert(simd_extract(mx, 0) == 40u32 && simd_extract(mx, 1) == 80u32 && simd_extract(mx, 2) == 1u32 && simd_extract(mx, 3) == 5u32);\n"
        "    assert(simd_extract(mx, 4) == 20u32 && simd_extract(mx, 5) == 60u32 && simd_extract(mx, 6) == 3u32 && simd_extract(mx, 7) == 7u32);\n"
        "    let r16 = simd_rotl(simd_u32x8(0x1234_5678u32, 0u32, 0u32, 0u32, 0xDEAD_BEEFu32, 0u32, 0u32, 0u32), 16);\n"
        "    assert(simd_extract(r16, 0) == 0x5678_1234u32 && simd_extract(r16, 4) == 0xBEEF_DEADu32);\n"
        "    let r8 = simd_rotl(simd_u32x8(0x1234_5678u32, 0u32, 0u32, 0u32, 0xDEAD_BEEFu32, 0u32, 0u32, 0u32), 8);\n"
        "    assert(simd_extract(r8, 0) == 0x3456_7812u32 && simd_extract(r8, 4) == 0xADBE_EFDEu32);\n"
        "    let _ = chacha_qr8(v0, v1, rev, mx);\n"
        "    let _ = shuf8_all(v0, v1);\n"
        "    assert(u64_bswap(black_box(0x0102_0304_0506_0708u64)) == 0x0807_0605_0403_0201u64);\n"
        "    assert(u32_bswap(black_box(0x1234_5678u32)) == 0x7856_3412u32);\n"
        "    0u32\n"
        "}\n",
        encoding="utf-8",
    )
    o_cp2 = reg_dir / "b5_u32x8_bswap.o"
    r_cp2 = subprocess.run(
        [str(compiler), "--target=x86_64", "--os=linux", "--cpu=x86-64-v3", "--opt=release", "--verify-ir", "--verify-clobber", str(p_cp2)],
        capture_output=True,
    )
    if r_cp2.returncode != 0:
        raise RuntimeError(f"Checkpoint 2 compile failed: {r_cp2.stderr.decode('utf-8', 'replace')}")
    o_cp2.write_bytes(r_cp2.stdout)
    if objdump:
        d_cp2 = run([objdump, "-d", str(o_cp2)]).stdout
        qr_sec = d_cp2.split("<dw_chacha_qr8>:")[1].split("\n\n")[0]
        for tok in ("vpshufb", "vpshufd", "%ymm"):
            if tok not in qr_sec:
                raise RuntimeError(f"Expected {tok!r} in dw_chacha_qr8:\n{qr_sec}")
        sh_sec = d_cp2.split("<dw_shuf8_all>:")[1].split("\n\n")[0]
        for tok in ("vpermd", "vpblendd"):
            if tok not in sh_sec:
                raise RuntimeError(f"Expected {tok!r} in dw_shuf8_all:\n{sh_sec}")
    if "avx2" in cpu_flags:
        exe_cp2 = reg_dir / "b5_u32x8_bswap"
        run([str(dew_cli), "build", "--opt=release", "--cpu=x86-64-v3", str(p_cp2), "-o", str(exe_cp2)])
        run([str(exe_cp2)])
    if run([str(compiler), "--target=x86_64", "--cpu=x86-64-v1", str(p_cp2)], check=False).returncode == 0:
        raise RuntimeError("Expected simd_u32x8 / U32x8 simd_shuffle to be rejected on x86-64-v1")

    p_kbswap = reg_dir / "b5_kern_bswap.dew"
    p_kbswap.write_text(
        "freestanding;\n"
        "#constant_time\n"
        "export fn kbswap(x: U64, y: U32) -> U64 { u64_bswap(x) ^ u32_pair(u32_bswap(y), 0u32) }\n",
        encoding="utf-8",
    )
    o_kbswap = reg_dir / "b5_kern_bswap.o"
    run([str(dew_cli), "compile", "--target=x86_64", "--os=none", "--profile=kernel", "--opt=release", str(p_kbswap), "-o", str(o_kbswap)])
    if objdump:
        d_kb = run([objdump, "-d", str(o_kbswap)]).stdout
        if "bswapq" not in d_kb or "bswapl" not in d_kb:
            raise RuntimeError(f"Expected bswapq and bswapl in kernel_bswap:\n{d_kb}")

    p_pbswap = reg_dir / "b5_prove_bswap.dew"
    p_pbswap.write_text(
        "#constant_time\n"
        "pub fn prove_bswap(x: U64, y: U32) -> Bool {\n"
        "    prove u64_bswap(u64_bswap(x)) == x;\n"
        "    prove u32_bswap(u32_bswap(y)) == y;\n"
        "    prove u64_bswap(0x0102_0304_0506_0708u64) == 0x0807_0605_0403_0201u64;\n"
        "    prove u32_bswap(0x1234_5678u32) == 0x7856_3412u32;\n"
        "    true\n"
        "}\n",
        encoding="utf-8",
    )
    run([str(compiler), "--prove-only", "--prove-strict", "--target=x86_64", "--os=linux", str(p_pbswap)])
    p_pbswap_neg = reg_dir / "b5_prove_bswap_neg.dew"
    for neg_i, neg_src in enumerate([
        "pub fn bad(x: U64) -> Bool { prove u64_bswap(x) == x; true }\n",
        "pub fn bad_ne(x: U64) -> Bool { requires(x == 0u64) prove u64_bswap(x) != 0u64; true }\n",
        "pub fn bad_eq(x: U64) -> Bool { requires(x == 0x80u64) prove u64_bswap(x) == 0u64; true }\n",
        "pub fn bad_lts(x: U32) -> Bool { requires(x == 0u32) prove signed_less(u32_bswap(x), 0u32); true }\n",
    ]):
        p_pbswap_neg.write_text(neg_src, encoding="utf-8")
        if run([str(compiler), "--prove-only", "--prove-strict", "--target=x86_64", "--os=linux", str(p_pbswap_neg)], check=False).returncode == 0:
            raise RuntimeError(f"Expected invalid bswap proof #{neg_i} to fail closed under --prove-strict: {neg_src.strip()}")

    # 9. Checkpoint 3: zero-spill 6-block U32x8 ChaCha20 (in-place vpshufd, min_base<=2),
    #    128-bit vmovdqu %xmm spill width for U32x4, and freestanding #zeroed %rcx allocation.
    p_cp3 = reg_dir / "b6_crypto_regalloc.dew"
    p_cp3.write_text(
        "freestanding;\n"
        "#constant_time\n"
        "export fn chacha_6x_u32x8(out_ptr: USize, in_ptr: USize, key_ptr: USize, ctr: U32, n0: U32, n1: U32) -> U32 {\n"
        "    let n2 = n0 ^ n1;\n"
        "    let c = simd_u32x8(0x61707865u32, 0x3320646eu32, 0x79622d32u32, 0x6b206574u32,\n"
        "                       0x61707865u32, 0x3320646eu32, 0x79622d32u32, 0x6b206574u32);\n"
        "    let k0 = unsafe { raw_read_unaligned::<U32x8>(key_ptr) };\n"
        "    let k1 = unsafe { raw_read_unaligned::<U32x8>(key_ptr + 32usize) };\n"
        "    let s3a = simd_u32x8(ctr, n0, n1, n2, ctr + 1u32, n0, n1, n2);\n"
        "    let s3b = simd_u32x8(ctr + 2u32, n0, n1, n2, ctr + 3u32, n0, n1, n2);\n"
        "    let s3c = simd_u32x8(ctr + 4u32, n0, n1, n2, ctr + 5u32, n0, n1, n2);\n"
        "    var a0 = c; var a1 = k0; var a2 = k1; var a3 = s3a;\n"
        "    var b0 = c; var b1 = k0; var b2 = k1; var b3 = s3b;\n"
        "    var c0 = c; var c1 = k0; var c2 = k1; var c3 = s3c;\n"
        "    var i = 0u32;\n"
        "    while i < 10u32 {\n"
        "        a0 = simd_add(a0, a1); a3 = simd_rotl(simd_xor(a3, a0), 16);\n"
        "        b0 = simd_add(b0, b1); b3 = simd_rotl(simd_xor(b3, b0), 16);\n"
        "        c0 = simd_add(c0, c1); c3 = simd_rotl(simd_xor(c3, c0), 16);\n"
        "        a2 = simd_add(a2, a3); a1 = simd_rotl(simd_xor(a1, a2), 12);\n"
        "        b2 = simd_add(b2, b3); b1 = simd_rotl(simd_xor(b1, b2), 12);\n"
        "        c2 = simd_add(c2, c3); c1 = simd_rotl(simd_xor(c1, c2), 12);\n"
        "        a0 = simd_add(a0, a1); a3 = simd_rotl(simd_xor(a3, a0), 8);\n"
        "        b0 = simd_add(b0, b1); b3 = simd_rotl(simd_xor(b3, b0), 8);\n"
        "        c0 = simd_add(c0, c1); c3 = simd_rotl(simd_xor(c3, c0), 8);\n"
        "        a2 = simd_add(a2, a3); a1 = simd_rotl(simd_xor(a1, a2), 7);\n"
        "        b2 = simd_add(b2, b3); b1 = simd_rotl(simd_xor(b1, b2), 7);\n"
        "        c2 = simd_add(c2, c3); c1 = simd_rotl(simd_xor(c1, c2), 7);\n"
        "        a1 = simd_shuffle(a1, a1, 1, 2, 3, 0, 5, 6, 7, 4);\n"
        "        b1 = simd_shuffle(b1, b1, 1, 2, 3, 0, 5, 6, 7, 4);\n"
        "        c1 = simd_shuffle(c1, c1, 1, 2, 3, 0, 5, 6, 7, 4);\n"
        "        a2 = simd_shuffle(a2, a2, 2, 3, 0, 1, 6, 7, 4, 5);\n"
        "        b2 = simd_shuffle(b2, b2, 2, 3, 0, 1, 6, 7, 4, 5);\n"
        "        c2 = simd_shuffle(c2, c2, 2, 3, 0, 1, 6, 7, 4, 5);\n"
        "        a3 = simd_shuffle(a3, a3, 3, 0, 1, 2, 7, 4, 5, 6);\n"
        "        b3 = simd_shuffle(b3, b3, 3, 0, 1, 2, 7, 4, 5, 6);\n"
        "        c3 = simd_shuffle(c3, c3, 3, 0, 1, 2, 7, 4, 5, 6);\n"
        "        a0 = simd_add(a0, a1); a3 = simd_rotl(simd_xor(a3, a0), 16);\n"
        "        b0 = simd_add(b0, b1); b3 = simd_rotl(simd_xor(b3, b0), 16);\n"
        "        c0 = simd_add(c0, c1); c3 = simd_rotl(simd_xor(c3, c0), 16);\n"
        "        a2 = simd_add(a2, a3); a1 = simd_rotl(simd_xor(a1, a2), 12);\n"
        "        b2 = simd_add(b2, b3); b1 = simd_rotl(simd_xor(b1, b2), 12);\n"
        "        c2 = simd_add(c2, c3); c1 = simd_rotl(simd_xor(c1, c2), 12);\n"
        "        a0 = simd_add(a0, a1); a3 = simd_rotl(simd_xor(a3, a0), 8);\n"
        "        b0 = simd_add(b0, b1); b3 = simd_rotl(simd_xor(b3, b0), 8);\n"
        "        c0 = simd_add(c0, c1); c3 = simd_rotl(simd_xor(c3, c0), 8);\n"
        "        a2 = simd_add(a2, a3); a1 = simd_rotl(simd_xor(a1, a2), 7);\n"
        "        b2 = simd_add(b2, b3); b1 = simd_rotl(simd_xor(b1, b2), 7);\n"
        "        c2 = simd_add(c2, c3); c1 = simd_rotl(simd_xor(c1, c2), 7);\n"
        "        a1 = simd_shuffle(a1, a1, 3, 0, 1, 2, 7, 4, 5, 6);\n"
        "        b1 = simd_shuffle(b1, b1, 3, 0, 1, 2, 7, 4, 5, 6);\n"
        "        c1 = simd_shuffle(c1, c1, 3, 0, 1, 2, 7, 4, 5, 6);\n"
        "        a2 = simd_shuffle(a2, a2, 2, 3, 0, 1, 6, 7, 4, 5);\n"
        "        b2 = simd_shuffle(b2, b2, 2, 3, 0, 1, 6, 7, 4, 5);\n"
        "        c2 = simd_shuffle(c2, c2, 2, 3, 0, 1, 6, 7, 4, 5);\n"
        "        a3 = simd_shuffle(a3, a3, 1, 2, 3, 0, 5, 6, 7, 4);\n"
        "        b3 = simd_shuffle(b3, b3, 1, 2, 3, 0, 5, 6, 7, 4);\n"
        "        c3 = simd_shuffle(c3, c3, 1, 2, 3, 0, 5, 6, 7, 4);\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    unsafe {\n"
        "        raw_write_unaligned::<U32x8>(out_ptr, simd_xor(simd_add(a0, c), raw_read_unaligned::<U32x8>(in_ptr)));\n"
        "        raw_write_unaligned::<U32x8>(out_ptr + 32usize, simd_xor(simd_add(a1, k0), raw_read_unaligned::<U32x8>(in_ptr + 32usize)));\n"
        "        raw_write_unaligned::<U32x8>(out_ptr + 64usize, simd_xor(simd_add(a2, k1), raw_read_unaligned::<U32x8>(in_ptr + 64usize)));\n"
        "        raw_write_unaligned::<U32x8>(out_ptr + 96usize, simd_xor(simd_add(a3, s3a), raw_read_unaligned::<U32x8>(in_ptr + 96usize)));\n"
        "        raw_write_unaligned::<U32x8>(out_ptr + 128usize, simd_xor(simd_add(b0, c), raw_read_unaligned::<U32x8>(in_ptr + 128usize)));\n"
        "        raw_write_unaligned::<U32x8>(out_ptr + 160usize, simd_xor(simd_add(b1, k0), raw_read_unaligned::<U32x8>(in_ptr + 160usize)));\n"
        "        raw_write_unaligned::<U32x8>(out_ptr + 192usize, simd_xor(simd_add(b2, k1), raw_read_unaligned::<U32x8>(in_ptr + 192usize)));\n"
        "        raw_write_unaligned::<U32x8>(out_ptr + 224usize, simd_xor(simd_add(b3, s3b), raw_read_unaligned::<U32x8>(in_ptr + 224usize)));\n"
        "        raw_write_unaligned::<U32x8>(out_ptr + 256usize, simd_xor(simd_add(c0, c), raw_read_unaligned::<U32x8>(in_ptr + 256usize)));\n"
        "        raw_write_unaligned::<U32x8>(out_ptr + 288usize, simd_xor(simd_add(c1, k0), raw_read_unaligned::<U32x8>(in_ptr + 288usize)));\n"
        "        raw_write_unaligned::<U32x8>(out_ptr + 320usize, simd_xor(simd_add(c2, k1), raw_read_unaligned::<U32x8>(in_ptr + 320usize)));\n"
        "        raw_write_unaligned::<U32x8>(out_ptr + 352usize, simd_xor(simd_add(c3, s3c), raw_read_unaligned::<U32x8>(in_ptr + 352usize)));\n"
        "    }\n"
        "    0u32\n"
        "}\n"
        "#constant_time\n"
        "export fn chacha_2x_u32x4(out_ptr: USize, in_ptr: USize, key_ptr: USize, ctr: U32, n0: U32, n1: U32) -> U32 {\n"
        "    let n2 = n0 ^ n1;\n"
        "    let c = simd_u32x4(0x61707865u32, 0x3320646eu32, 0x79622d32u32, 0x6b206574u32);\n"
        "    let k0 = unsafe { raw_read_unaligned::<U32x4>(key_ptr) };\n"
        "    let k1 = unsafe { raw_read_unaligned::<U32x4>(key_ptr + 16usize) };\n"
        "    let s3a = simd_u32x4(ctr, n0, n1, n2);\n"
        "    let s3b = simd_u32x4(ctr + 1u32, n0, n1, n2);\n"
        "    var a0 = c; var a1 = k0; var a2 = k1; var a3 = s3a;\n"
        "    var b0 = c; var b1 = k0; var b2 = k1; var b3 = s3b;\n"
        "    var i = 0u32;\n"
        "    while i < 10u32 {\n"
        "        a0 = simd_add(a0, a1); a3 = simd_rotl(simd_xor(a3, a0), 16);\n"
        "        b0 = simd_add(b0, b1); b3 = simd_rotl(simd_xor(b3, b0), 16);\n"
        "        a2 = simd_add(a2, a3); a1 = simd_rotl(simd_xor(a1, a2), 12);\n"
        "        b2 = simd_add(b2, b3); b1 = simd_rotl(simd_xor(b1, b2), 12);\n"
        "        a0 = simd_add(a0, a1); a3 = simd_rotl(simd_xor(a3, a0), 8);\n"
        "        b0 = simd_add(b0, b1); b3 = simd_rotl(simd_xor(b3, b0), 8);\n"
        "        a2 = simd_add(a2, a3); a1 = simd_rotl(simd_xor(a1, a2), 7);\n"
        "        b2 = simd_add(b2, b3); b1 = simd_rotl(simd_xor(b1, b2), 7);\n"
        "        a1 = simd_shuffle(a1, a1, 1, 2, 3, 0); b1 = simd_shuffle(b1, b1, 1, 2, 3, 0);\n"
        "        a2 = simd_shuffle(a2, a2, 2, 3, 0, 1); b2 = simd_shuffle(b2, b2, 2, 3, 0, 1);\n"
        "        a3 = simd_shuffle(a3, a3, 3, 0, 1, 2); b3 = simd_shuffle(b3, b3, 3, 0, 1, 2);\n"
        "        a0 = simd_add(a0, a1); a3 = simd_rotl(simd_xor(a3, a0), 16);\n"
        "        b0 = simd_add(b0, b1); b3 = simd_rotl(simd_xor(b3, b0), 16);\n"
        "        a2 = simd_add(a2, a3); a1 = simd_rotl(simd_xor(a1, a2), 12);\n"
        "        b2 = simd_add(b2, b3); b1 = simd_rotl(simd_xor(b1, b2), 12);\n"
        "        a0 = simd_add(a0, a1); a3 = simd_rotl(simd_xor(a3, a0), 8);\n"
        "        b0 = simd_add(b0, b1); b3 = simd_rotl(simd_xor(b3, b0), 8);\n"
        "        a2 = simd_add(a2, a3); a1 = simd_rotl(simd_xor(a1, a2), 7);\n"
        "        b2 = simd_add(b2, b3); b1 = simd_rotl(simd_xor(b1, b2), 7);\n"
        "        a1 = simd_shuffle(a1, a1, 3, 0, 1, 2); b1 = simd_shuffle(b1, b1, 3, 0, 1, 2);\n"
        "        a2 = simd_shuffle(a2, a2, 2, 3, 0, 1); b2 = simd_shuffle(b2, b2, 2, 3, 0, 1);\n"
        "        a3 = simd_shuffle(a3, a3, 1, 2, 3, 0); b3 = simd_shuffle(b3, b3, 1, 2, 3, 0);\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    unsafe {\n"
        "        raw_write_unaligned::<U32x4>(out_ptr, simd_xor(simd_add(a0, c), raw_read_unaligned::<U32x4>(in_ptr)));\n"
        "        raw_write_unaligned::<U32x4>(out_ptr + 16usize, simd_xor(simd_add(a1, k0), raw_read_unaligned::<U32x4>(in_ptr + 16usize)));\n"
        "        raw_write_unaligned::<U32x4>(out_ptr + 32usize, simd_xor(simd_add(a2, k1), raw_read_unaligned::<U32x4>(in_ptr + 32usize)));\n"
        "        raw_write_unaligned::<U32x4>(out_ptr + 48usize, simd_xor(simd_add(a3, s3a), raw_read_unaligned::<U32x4>(in_ptr + 48usize)));\n"
        "        raw_write_unaligned::<U32x4>(out_ptr + 64usize, simd_xor(simd_add(b0, c), raw_read_unaligned::<U32x4>(in_ptr + 64usize)));\n"
        "        raw_write_unaligned::<U32x4>(out_ptr + 80usize, simd_xor(simd_add(b1, k0), raw_read_unaligned::<U32x4>(in_ptr + 80usize)));\n"
        "        raw_write_unaligned::<U32x4>(out_ptr + 96usize, simd_xor(simd_add(b2, k1), raw_read_unaligned::<U32x4>(in_ptr + 96usize)));\n"
        "        raw_write_unaligned::<U32x4>(out_ptr + 112usize, simd_xor(simd_add(b3, s3b), raw_read_unaligned::<U32x4>(in_ptr + 112usize)));\n"
        "    }\n"
        "    0u32\n"
        "}\n"
        "#constant_time\n"
        "#zeroed\n"
        "export fn sha512_zeroed(state_ptr: USize, blocks_ptr: USize, nblocks: USize, k_ptr: USize, w_ptr: USize) -> U32 {\n"
        "    var blk = 0usize;\n"
        "    while blk < nblocks {\n"
        "        let base = blocks_ptr + (blk << 7usize);\n"
        "        var j = 0usize;\n"
        "        while j < 16usize {\n"
        "            unsafe { raw_write_unaligned::<U64>(w_ptr + (j << 3usize), u64_bswap(raw_read_unaligned::<U64>(base + (j << 3usize)))); }\n"
        "            j = j + 1usize;\n"
        "        }\n"
        "        var a = unsafe { raw_read_unaligned::<U64>(state_ptr) };\n"
        "        var b = unsafe { raw_read_unaligned::<U64>(state_ptr + 8usize) };\n"
        "        var c = unsafe { raw_read_unaligned::<U64>(state_ptr + 16usize) };\n"
        "        var d = unsafe { raw_read_unaligned::<U64>(state_ptr + 24usize) };\n"
        "        var e = unsafe { raw_read_unaligned::<U64>(state_ptr + 32usize) };\n"
        "        var f = unsafe { raw_read_unaligned::<U64>(state_ptr + 40usize) };\n"
        "        var g = unsafe { raw_read_unaligned::<U64>(state_ptr + 48usize) };\n"
        "        var h = unsafe { raw_read_unaligned::<U64>(state_ptr + 56usize) };\n"
        "        var r = 0usize;\n"
        "        while r < 80usize {\n"
        "            let s1 = ((e >> 14u64) | (e << 50u64)) ^ ((e >> 18u64) | (e << 46u64)) ^ ((e >> 41u64) | (e << 23u64));\n"
        "            let ch = (e & f) ^ ((e ^ 0xffffffffffffffffu64) & g);\n"
        "            let t1 = h + s1 + ch + unsafe { raw_read_unaligned::<U64>(k_ptr + (r << 3usize)) } + unsafe { raw_read_unaligned::<U64>(w_ptr + ((r & 15usize) << 3usize)) };\n"
        "            let s0 = ((a >> 28u64) | (a << 36u64)) ^ ((a >> 34u64) | (a << 30u64)) ^ ((a >> 39u64) | (a << 25u64));\n"
        "            let maj = (a & b) ^ (a & c) ^ (b & c);\n"
        "            h = g; g = f; f = e; e = d + t1;\n"
        "            d = c; c = b; b = a; a = t1 + s0 + maj;\n"
        "            r = r + 1usize;\n"
        "        }\n"
        "        unsafe {\n"
        "            raw_write_unaligned::<U64>(state_ptr, raw_read_unaligned::<U64>(state_ptr) + a);\n"
        "            raw_write_unaligned::<U64>(state_ptr + 8usize, raw_read_unaligned::<U64>(state_ptr + 8usize) + b);\n"
        "            raw_write_unaligned::<U64>(state_ptr + 16usize, raw_read_unaligned::<U64>(state_ptr + 16usize) + c);\n"
        "            raw_write_unaligned::<U64>(state_ptr + 24usize, raw_read_unaligned::<U64>(state_ptr + 24usize) + d);\n"
        "            raw_write_unaligned::<U64>(state_ptr + 32usize, raw_read_unaligned::<U64>(state_ptr + 32usize) + e);\n"
        "            raw_write_unaligned::<U64>(state_ptr + 40usize, raw_read_unaligned::<U64>(state_ptr + 40usize) + f);\n"
        "            raw_write_unaligned::<U64>(state_ptr + 48usize, raw_read_unaligned::<U64>(state_ptr + 48usize) + g);\n"
        "            raw_write_unaligned::<U64>(state_ptr + 56usize, raw_read_unaligned::<U64>(state_ptr + 56usize) + h);\n"
        "        }\n"
        "        blk = blk + 1usize;\n"
        "    }\n"
        "    0u32\n"
        "}\n",
        encoding="utf-8",
    )
    o_cp3 = reg_dir / "b6_crypto_regalloc.o"
    r_cp3 = subprocess.run(
        [str(compiler), "--target=x86_64", "--os=linux", "--cpu=x86-64-v3", "--opt=release", "--verify-ir", "--verify-clobber", str(p_cp3)],
        capture_output=True,
    )
    if r_cp3.returncode != 0:
        raise RuntimeError(f"Checkpoint 3 compile failed: {r_cp3.stderr.decode('utf-8', 'replace')}")
    o_cp3.write_bytes(r_cp3.stdout)
    if objcopy:
        o_cp3_dbg = reg_dir / "b6_crypto_regalloc_dbg.o"
        r_cp3_dbg = subprocess.run(
            [str(compiler), "--target=x86_64", "--os=linux", "--cpu=x86-64-v3", "--opt=release", "--debug-info=full", str(p_cp3)],
            capture_output=True,
        )
        if r_cp3_dbg.returncode != 0:
            raise RuntimeError(f"Checkpoint 3 debug-info compile failed: {r_cp3_dbg.stderr.decode('utf-8', 'replace')}")
        o_cp3_dbg.write_bytes(r_cp3_dbg.stdout)
        t_rel = reg_dir / "b6_rel.text"
        t_dbg = reg_dir / "b6_dbg.text"
        run([objcopy, "--only-section=.text", "-O", "binary", str(o_cp3), str(t_rel)])
        run([objcopy, "--only-section=.text", "-O", "binary", str(o_cp3_dbg), str(t_dbg)])
        if t_rel.read_bytes() != t_dbg.read_bytes():
            raise RuntimeError("Checkpoint 3 --debug-info=full .text parity mismatch")
    if objdump:
        d_cp3 = run([objdump, "-d", str(o_cp3)]).stdout
        c6_sec = d_cp3.split("<chacha_6x_u32x8>:")[1].split("\n\n")[0]
        c6_loop = c6_sec.split("vpaddd", 1)[1].split("\tjb\t", 1)[0]
        if "%rbp" in c6_loop:
            raise RuntimeError(f"Unexpected %rbp spill inside 6-block U32x8 ChaCha20 loop:\n{c6_loop}")
        shuf_matches = re.findall(r"vpshufd\t\$0x[0-9a-f]+,\s*%ymm(\d+),\s*%ymm(\d+)", c6_loop)
        if len(shuf_matches) < 18 or any(a != b for a, b in shuf_matches):
            raise RuntimeError(f"Expected 18 in-place vpshufd in 6-block U32x8 ChaCha20 loop, got {shuf_matches}")
        c4_sec = d_cp3.split("<chacha_2x_u32x4>:")[1].split("\n\n")[0]
        if re.search(r"vmovdqu\t.*%ymm.*%rbp|vmovdqu\t.*%rbp.*%ymm", c4_sec):
            raise RuntimeError(f"Expected 128-bit vmovdqu %xmm (never %ymm) spills in chacha_2x_u32x4:\n{c4_sec}")
        c4_loop = c4_sec.split("vpaddd", 1)[1].split("\tjb\t", 1)[0]
        if "%rbp" in c4_loop:
            raise RuntimeError(f"Unexpected %rbp spill inside 2-block U32x4 ChaCha20 loop:\n{c4_loop}")
        sha_sec = d_cp3.split("<sha512_zeroed>:")[1].split("\n\n")[0]
        sha_loop = sha_sec.split("rorxq", 1)[1].split("cmpq\t$0x50", 1)[0]
        if "%rcx" not in sha_loop:
            raise RuntimeError(f"Expected %rcx to be allocated in freestanding #zeroed SHA-512 inner loop:\n{sha_loop}")

    # 10. Checkpoint 3b: SHA-512 #zeroed stack-alloca + scalar OP_MEM_STORE %rcx unlock +
    #     in-place add;adc home coalescing (hoist carry before add + defer carry release).
    p_cp3b = reg_dir / "b6_cp3b_regalloc.dew"
    p_cp3b.write_text(
        "freestanding;\n"
        "#constant_time\n"
        "fn ct_zero(p: USize, n: U32) -> U32 {\n"
        "    var i = 0u32;\n"
        "    while i < n {\n"
        "        unsafe { raw_write::<U8>(p + usize_from_u32(i), 0u8); }\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    0u32\n"
        "}\n"
        "#constant_time\n"
        "#zeroed\n"
        "export fn sha512_stack_store(ctx: USize, blocks: USize, nblocks: U64, ktab: USize) -> U32 {\n"
        "    var w: [U64; 16] = zeroed;\n"
        "    let wp: USize = addr_of_mut(w);\n"
        "    var blk = 0u64;\n"
        "    while blk < nblocks {\n"
        "        var i = 0u64;\n"
        "        while i < 16u64 {\n"
        "            let v = unsafe { raw_read_unaligned::<U64>(blocks + usize_from_u64(blk * 128u64 + i * 8u64)) };\n"
        "            unsafe { raw_write::<U64>(wp + usize_from_u64(i * 8u64), u64_bswap(v)); }\n"
        "            i = i + 1u64;\n"
        "        }\n"
        "        var a = unsafe { raw_read::<U64>(ctx) };\n"
        "        var b = unsafe { raw_read::<U64>(ctx + 8usize) };\n"
        "        var c = unsafe { raw_read::<U64>(ctx + 16usize) };\n"
        "        var d = unsafe { raw_read::<U64>(ctx + 24usize) };\n"
        "        var e = unsafe { raw_read::<U64>(ctx + 32usize) };\n"
        "        var f = unsafe { raw_read::<U64>(ctx + 40usize) };\n"
        "        var g = unsafe { raw_read::<U64>(ctx + 48usize) };\n"
        "        var h = unsafe { raw_read::<U64>(ctx + 56usize) };\n"
        "        var r = 0u64;\n"
        "        while r < 80u64 {\n"
        "            if r >= 16u64 {\n"
        "                var u = 0u64;\n"
        "                while u < 8u64 {\n"
        "                    let idx = (r + u) & 15u64;\n"
        "                    let w0 = unsafe { raw_read::<U64>(wp + usize_from_u64(idx * 8u64)) };\n"
        "                    let w15 = unsafe { raw_read::<U64>(wp + usize_from_u64(((idx + 1u64) & 15u64) * 8u64)) };\n"
        "                    let w2 = unsafe { raw_read::<U64>(wp + usize_from_u64(((idx + 14u64) & 15u64) * 8u64)) };\n"
        "                    let w7 = unsafe { raw_read::<U64>(wp + usize_from_u64(((idx + 9u64) & 15u64) * 8u64)) };\n"
        "                    let s0 = ((w15 >> 1u64) | (w15 << 63u64)) ^ ((w15 >> 8u64) | (w15 << 56u64)) ^ (w15 >> 7u64);\n"
        "                    let s1 = ((w2 >> 19u64) | (w2 << 45u64)) ^ ((w2 >> 61u64) | (w2 << 3u64)) ^ (w2 >> 6u64);\n"
        "                    unsafe { raw_write::<U64>(wp + usize_from_u64(idx * 8u64), w0 + s0 + w7 + s1); }\n"
        "                    u = u + 1u64;\n"
        "                }\n"
        "            }\n"
        "            let wt = unsafe { raw_read::<U64>(wp + usize_from_u64((r & 15u64) * 8u64)) };\n"
        "            let S1 = ((e >> 14u64) | (e << 50u64)) ^ ((e >> 18u64) | (e << 46u64)) ^ ((e >> 41u64) | (e << 23u64));\n"
        "            let ch = (e & f) ^ ((e ^ 0xffffffffffffffffu64) & g);\n"
        "            let t1 = h + S1 + ch + unsafe { raw_read::<U64>(ktab + usize_from_u64(r * 8u64)) } + wt;\n"
        "            let S0 = ((a >> 28u64) | (a << 36u64)) ^ ((a >> 34u64) | (a << 30u64)) ^ ((a >> 39u64) | (a << 25u64));\n"
        "            let maj = (a & b) ^ (a & c) ^ (b & c);\n"
        "            h = g; g = f; f = e; e = d + t1; d = c; c = b; b = a; a = t1 + S0 + maj;\n"
        "            r = r + 1u64;\n"
        "        }\n"
        "        unsafe {\n"
        "            raw_write::<U64>(ctx, raw_read::<U64>(ctx) + a);\n"
        "            raw_write::<U64>(ctx + 8usize, raw_read::<U64>(ctx + 8usize) + b);\n"
        "            raw_write::<U64>(ctx + 16usize, raw_read::<U64>(ctx + 16usize) + c);\n"
        "            raw_write::<U64>(ctx + 24usize, raw_read::<U64>(ctx + 24usize) + d);\n"
        "            raw_write::<U64>(ctx + 32usize, raw_read::<U64>(ctx + 32usize) + e);\n"
        "            raw_write::<U64>(ctx + 40usize, raw_read::<U64>(ctx + 40usize) + f);\n"
        "            raw_write::<U64>(ctx + 48usize, raw_read::<U64>(ctx + 48usize) + g);\n"
        "            raw_write::<U64>(ctx + 56usize, raw_read::<U64>(ctx + 56usize) + h);\n"
        "        }\n"
        "        blk = blk + 1u64;\n"
        "    }\n"
        "    let _ = ct_zero(wp, 128u32);\n"
        "    0u32\n"
        "}\n"
        "#constant_time\n"
        "export fn fe_sq_coalesced(out: USize, a: USize) -> U32 {\n"
        "    let a0 = unsafe { raw_read::<U64>(a) };\n"
        "    let a1 = unsafe { raw_read::<U64>(a + 8usize) };\n"
        "    let a2 = unsafe { raw_read::<U64>(a + 16usize) };\n"
        "    let a3 = unsafe { raw_read::<U64>(a + 24usize) };\n"
        "    let a4 = unsafe { raw_read::<U64>(a + 32usize) };\n"
        "    let a0_2 = a0 * 2u64; let a1_2 = a1 * 2u64; let a2_38 = a2 * 38u64;\n"
        "    let a3_19 = a3 * 19u64; let a3_38 = a3 * 38u64; let a4_19 = a4 * 19u64;\n"
        "    var lo = a0 * a0; var hi = u64_mul_hi(a0, a0);\n"
        "    var p = a1_2 * a4_19; var q = u64_mul_hi(a1_2, a4_19); lo = lo + p; hi = hi + q + (if lo < p { 1u64 } else { 0u64 });\n"
        "    p = a2_38 * a3; q = u64_mul_hi(a2_38, a3); lo = lo + p; hi = hi + q + (if lo < p { 1u64 } else { 0u64 });\n"
        "    let c0 = (lo >> 51u64) | (hi << 13u64); let r0 = lo & 0x7ffffffffffffu64;\n"
        "    lo = a0_2 * a1; hi = u64_mul_hi(a0_2, a1);\n"
        "    lo = lo + c0; hi = hi + (if lo < c0 { 1u64 } else { 0u64 });\n"
        "    p = a2_38 * a4; q = u64_mul_hi(a2_38, a4); lo = lo + p; hi = hi + q + (if lo < p { 1u64 } else { 0u64 });\n"
        "    p = a3_19 * a3; q = u64_mul_hi(a3_19, a3); lo = lo + p; hi = hi + q + (if lo < p { 1u64 } else { 0u64 });\n"
        "    let c1 = (lo >> 51u64) | (hi << 13u64); let r1 = lo & 0x7ffffffffffffu64;\n"
        "    lo = a0_2 * a2; hi = u64_mul_hi(a0_2, a2);\n"
        "    lo = lo + c1; hi = hi + (if lo < c1 { 1u64 } else { 0u64 });\n"
        "    p = a1 * a1; q = u64_mul_hi(a1, a1); lo = lo + p; hi = hi + q + (if lo < p { 1u64 } else { 0u64 });\n"
        "    p = a3_38 * a4; q = u64_mul_hi(a3_38, a4); lo = lo + p; hi = hi + q + (if lo < p { 1u64 } else { 0u64 });\n"
        "    let c2 = (lo >> 51u64) | (hi << 13u64); let r2 = lo & 0x7ffffffffffffu64;\n"
        "    unsafe {\n"
        "        raw_write::<U64>(out, r0);\n"
        "        raw_write::<U64>(out + 8usize, r1);\n"
        "        raw_write::<U64>(out + 16usize, r2);\n"
        "        raw_write::<U64>(out + 24usize, c2);\n"
        "    }\n"
        "    0u32\n"
        "}\n"
        "#constant_time\n"
        "export fn mac_loop_carry(a_ptr: USize, b_ptr: USize, n: U64, out_ptr: USize) -> U32 {\n"
        "    var lo = 0u64; var hi = 0u64;\n"
        "    var i = 0u64;\n"
        "    while i < n {\n"
        "        let av = unsafe { raw_read::<U64>(a_ptr + usize_from_u64(i * 8u64)) };\n"
        "        let bv = unsafe { raw_read::<U64>(b_ptr + usize_from_u64(i * 8u64)) };\n"
        "        let p = av * bv; let q = u64_mul_hi(av, bv);\n"
        "        lo = lo + p;\n"
        "        hi = hi + q + (if lo < p { 1u64 } else { 0u64 });\n"
        "        i = i + 1u64;\n"
        "    }\n"
        "    unsafe { raw_write::<U64>(out_ptr, lo); raw_write::<U64>(out_ptr + 8usize, hi); }\n"
        "    0u32\n"
        "}\n",
        encoding="utf-8",
    )
    o_cp3b = reg_dir / "b6_cp3b_regalloc.o"
    r_cp3b = subprocess.run(
        [str(compiler), "--target=x86_64", "--os=linux", "--cpu=x86-64-v3", "--opt=release", "--verify-ir", "--verify-clobber", str(p_cp3b)],
        capture_output=True,
    )
    if r_cp3b.returncode != 0:
        raise RuntimeError(f"Checkpoint 3b compile failed: {r_cp3b.stderr.decode('utf-8', 'replace')}")
    o_cp3b.write_bytes(r_cp3b.stdout)
    if objcopy:
        o_cp3b_dbg = reg_dir / "b6_cp3b_regalloc_dbg.o"
        r_cp3b_dbg = subprocess.run(
            [str(compiler), "--target=x86_64", "--os=linux", "--cpu=x86-64-v3", "--opt=release", "--debug-info=full", str(p_cp3b)],
            capture_output=True,
        )
        if r_cp3b_dbg.returncode != 0:
            raise RuntimeError(f"Checkpoint 3b debug-info compile failed: {r_cp3b_dbg.stderr.decode('utf-8', 'replace')}")
        o_cp3b_dbg.write_bytes(r_cp3b_dbg.stdout)
        t_rel3b = reg_dir / "b6_3b_rel.text"
        t_dbg3b = reg_dir / "b6_3b_dbg.text"
        run([objcopy, "--only-section=.text", "-O", "binary", str(o_cp3b), str(t_rel3b)])
        run([objcopy, "--only-section=.text", "-O", "binary", str(o_cp3b_dbg), str(t_dbg3b)])
        if t_rel3b.read_bytes() != t_dbg3b.read_bytes():
            raise RuntimeError("Checkpoint 3b --debug-info=full .text parity mismatch")
    if objdump:
        d_cp3b = run([objdump, "-d", str(o_cp3b)]).stdout
        sq_sec = d_cp3b.split("<fe_sq_coalesced>:")[1].split("\n\n")[0]
        sq_lines = [l for l in sq_sec.splitlines() if "\t" in l]
        sq_adc = sum("\tadcq\t" in l for l in sq_lines)
        sq_setb = sum("\tsetb\t" in l for l in sq_lines)
        sq_mov_add = sum(1 for i in range(len(sq_lines) - 1) if "\tmovq\t%" in sq_lines[i] and "\taddq\t" in sq_lines[i + 1])
        sq_mov_adc = sum(1 for i in range(len(sq_lines) - 1) if "\tmovq\t%" in sq_lines[i] and "\tadcq\t" in sq_lines[i + 1])
        sq_add_mem = sum(1 for l in sq_lines if ("\taddq\t" in l or "\tadcq\t" in l) and "(%rbp)" in l)
        sq_st_fwd = 0
        for i in range(len(sq_lines) - 1):
            m_st = re.search(r"\tmovq\t%\w+,\s*(-0x[0-9a-f]+\(%rbp\))", sq_lines[i])
            if m_st and any(m_st.group(1) in sq_lines[j] for j in range(i + 1, min(len(sq_lines), i + 5))):
                sq_st_fwd += 1
        if sq_adc < 8 or sq_setb != 0 or sq_mov_add != 0 or sq_mov_adc != 0 or sq_add_mem != 0 or sq_st_fwd != 0:
            raise RuntimeError(
                f"Expected coalesced add;adc with 0 reg-mov copies and 0 store-forwarding stalls in fe_sq_coalesced "
                f"(adc={sq_adc}, setb={sq_setb}, mov_add={sq_mov_add}, mov_adc={sq_mov_adc}, add_mem={sq_add_mem}, st_fwd={sq_st_fwd}):\n{sq_sec}"
            )
        sha3b_sec = d_cp3b.split("<sha512_stack_store>:")[1].split("\n\n")[0]
        sha3b_loop = sha3b_sec.split("rorxq", 1)[1].split("cmpq\t$0x50", 1)[0]
        if "%rcx" not in sha3b_loop:
            raise RuntimeError(f"Expected %rcx allocated across scalar OP_MEM_STORE in sha512_stack_store:\n{sha3b_loop}")
    if sys.platform == "linux" and os.uname().machine in ("x86_64", "AMD64"):
        p_cp3b_run = reg_dir / "b6_cp3b_run.dew"
        p_cp3b_run.write_text(
            "#constant_time\n"
            "fn fe_sq_run(a0: U64, a1: U64, a2: U64, a3: U64, a4: U64) -> U64 {\n"
            "    let a0_2 = a0 * 2u64; let a1_2 = a1 * 2u64; let a2_38 = a2 * 38u64;\n"
            "    let a3_19 = a3 * 19u64; let a3_38 = a3 * 38u64; let a4_19 = a4 * 19u64;\n"
            "    var lo = a0 * a0; var hi = u64_mul_hi(a0, a0);\n"
            "    var p = a1_2 * a4_19; var q = u64_mul_hi(a1_2, a4_19); lo = lo + p; hi = hi + q + (if lo < p { 1u64 } else { 0u64 });\n"
            "    p = a2_38 * a3; q = u64_mul_hi(a2_38, a3); lo = lo + p; hi = hi + q + (if lo < p { 1u64 } else { 0u64 });\n"
            "    let c0 = (lo >> 51u64) | (hi << 13u64); let r0 = lo & 0x7ffffffffffffu64;\n"
            "    lo = a0_2 * a1; hi = u64_mul_hi(a0_2, a1);\n"
            "    lo = lo + c0; hi = hi + (if lo < c0 { 1u64 } else { 0u64 });\n"
            "    p = a2_38 * a4; q = u64_mul_hi(a2_38, a4); lo = lo + p; hi = hi + q + (if lo < p { 1u64 } else { 0u64 });\n"
            "    p = a3_19 * a3; q = u64_mul_hi(a3_19, a3); lo = lo + p; hi = hi + q + (if lo < p { 1u64 } else { 0u64 });\n"
            "    let c1 = (lo >> 51u64) | (hi << 13u64); let r1 = lo & 0x7ffffffffffffu64;\n"
            "    lo = a0_2 * a2; hi = u64_mul_hi(a0_2, a2);\n"
            "    lo = lo + c1; hi = hi + (if lo < c1 { 1u64 } else { 0u64 });\n"
            "    p = a1 * a1; q = u64_mul_hi(a1, a1); lo = lo + p; hi = hi + q + (if lo < p { 1u64 } else { 0u64 });\n"
            "    p = a3_38 * a4; q = u64_mul_hi(a3_38, a4); lo = lo + p; hi = hi + q + (if lo < p { 1u64 } else { 0u64 });\n"
            "    let c2 = (lo >> 51u64) | (hi << 13u64); let r2 = lo & 0x7ffffffffffffu64;\n"
            "    r0 ^ r1 ^ r2 ^ c2\n"
            "}\n"
            "#constant_time\n"
            "fn mac_loop_run() -> U64 {\n"
            "    var lo = 0u64; var hi = 0u64;\n"
            "    var i = 0u64;\n"
            "    while i < 4u64 {\n"
            "        let av = if i == 0u64 { 0xffff_ffff_ffff_ffffu64 } else if i == 1u64 { 0xffff_ffff_ffff_ffffu64 } else if i == 2u64 { 0x8000_0000_0000_0001u64 } else { 0x1234_5678_9abc_def0u64 };\n"
            "        let bv = if i == 0u64 { 0xffff_ffff_ffff_ffffu64 } else if i == 1u64 { 2u64 } else if i == 2u64 { 0x8000_0000_0000_0003u64 } else { 0xfedc_ba98_7654_3210u64 };\n"
            "        let p = av * bv; let q = u64_mul_hi(av, bv);\n"
            "        lo = lo + p;\n"
            "        hi = hi + q + (if lo < p { 1u64 } else { 0u64 });\n"
            "        i = i + 1u64;\n"
            "    }\n"
            "    lo ^ hi\n"
            "}\n"
            "pub fn main() -> U32 {\n"
            "    let want_sq = 0x0001_eac2_719f_c7c1u64 ^ 0x0005_097b_8844_c203u64 ^ 0x0006_0653_0f1f_90f9u64 ^ 0x0069_df50_3d13_67b2u64;\n"
            "    if fe_sq_run(0x0007_ffff_ffff_fffdu64, 0x0005_1234_5678_9abcu64, 0x0006_fedc_ba98_7654u64, 0x0004_aaaa_bbbb_ccccu64, 0x0003_ffff_ffff_ffffu64) != want_sq { return 1u32; }\n"
            "    let want_mac = 0x236d_88fe_5618_cf02u64 ^ 0x521f_a00a_d77d_7424u64;\n"
            "    if mac_loop_run() != want_mac { return 2u32; }\n"
            "    0u32\n"
            "}\n",
            encoding="utf-8",
        )
        for cpu3b in ["x86-64-v1", "x86-64-v3"]:
            exe3b = reg_dir / f"b6_cp3b_{cpu3b}"
            run([str(dew_cli), "build", "--opt=release", f"--cpu={cpu3b}", str(p_cp3b_run), "-o", str(exe3b)])
            r_run3b = run([str(exe3b)], check=False)
            if r_run3b.returncode != 0:
                raise RuntimeError(f"Checkpoint 3b live 128-bit arithmetic failed under --cpu={cpu3b} (rc={r_run3b.returncode})")

    print("  [ok] DewOS Batch B regressions passed (speculation_barrier + #constant_time/ct_select + #zeroed + crypto ISA + --cpu=v1/v2/v3 + nonnull fold + vec raw mem + U32x8 shuffle/rotl + bswap + Checkpoint 3/3b regalloc & add/adc coalescing)")


def check_adversarial_quantifier_tcb(compiler: Path, dew_cli: Path, tmp: Path) -> None:
    """Adversarial TCB regression suite for K_CORE quantifier capture and Skolem freshness."""
    neg_cases = [
        "forall_lhs_capture_zero_eq_one",
        "forall_rhs_capture",
        "forall_bitvec_capture",
        "forall_bounded_lo_and_hi_capture",
        "forall_select_cond_capture",
        "forall_phi_ctrl_dep",
        "forall_call_arg_capture",
        "forall_inst_compound_quant_term",
        "exists_elim_skolem_capture_zero_eq_one",
        "exists_elim_prior_fact_higher_fid",
        "exists_elim_bound_mentions_skolem",
        "exists_elim_conclusion_mentions_skolem",
        "exists_elim_requires_mentions_skolem",
        "skolem_under_forall_inversion",
        "exists_elim_before_branch_refine",
        "branch_refine_before_exists_elim",
        "branch_refine_one_hop_pseudo_param",
        "exists_elim_ret_binder_returns",
        "exists_elim_ret_binder_prove",
        "exists_elim_ret_binder_fallthrough_and_multi",
        "exists_elim_no_overflow_anchor",
        "exists_elim_ptr_bounds_anchor",
        "exists_elim_branched_const_store",
        "forall_branched_const_store",
        "export_filters_skolem_and_quant_facts",
        "forall_object_replace_store",
        "forall_object_region_store",
        "forall_mem_readers_and_scratch_mark",
        "forall_object_elided_linked_and_contiguous",
        "forall_folded_call_prop5",
        "forall_unassigned_opcode_gaps",
        "exists_elim_idx_lt_len_truncate",
        "exists_elim_idx_lt_len_push_mem_dep",
        "exists_elim_prior_kext_rel_eq_with_pside",
        "exists_elim_prior_tag_idx_and_kext_quant_body",
        "forall_fma_forward_and_invalid_prop3",
        "forall_malformed_zero_opnd_phi_and_cap",
        "exists_elim_mini_tape_masks_and_tag",
        "exists_elim_pob_obtain_and_mini_mem",
    ]
    pos_cases = [
        "valid_forall_reflexive_certify",
        "valid_forall_bounded_and_unbounded",
        "valid_exists_elim_fresh_both_modes",
        "valid_exists_chained_skolems",
        "valid_forall_normalized_phi_bound",
        "valid_exists_elim_with_pob_by_bmc",
        "valid_exists_elim_after_curried_pob_lemma_call",
        "valid_forall_packed_load_not_store",
        "valid_exists_elim_unrelated_branch_and_obtain",
        "valid_exists_elim_pside_phi_and_metadata",
        "valid_exists_elim_pside_unencoded_bool_proof",
        "valid_call_unencoded_pside_and_homed_prop5",
    ]
    all_cases = neg_cases + pos_cases
    dispatch = "\n".join(
        f"    fails = fails + qt_run(&w, {idx}u32, case_{name}(&last), &last);"
        for idx, name in enumerate(all_cases)
    )
    body = r"""
extern "rt" {
    fn qt_writer_init(w: &Array<U64>, kind: U32, handle: U32, cap: U32) -> U32 = "ds_writer_init"
    fn qt_writer_flush(w: &Array<U64>) -> I32 = "ds_writer_flush"
    fn qt_writer_byte(w: &Array<U64>, byte: U32) -> I32 = "ds_writer_write_byte"
    fn qt_writer_u64(w: &Array<U64>, value: U64) -> I32 = "ds_writer_write_dec_u64"
}

fn qt_run(w: &Array<U64>, id: U32, rc: U32, last: Words) -> U32 {
    if rc == 0u32 { return 0u32; }
    let _ = qt_writer_byte(w, 70u32); // 'F'
    let _ = qt_writer_byte(w, 32u32);
    let _ = qt_writer_u64(w, u32_pair(id, 0u32));
    let _ = qt_writer_byte(w, 32u32);
    let _ = qt_writer_u64(w, u32_pair(rc, 0u32));
    let _ = qt_writer_byte(w, 32u32);
    let _ = qt_writer_u64(w, u32_pair(last[0], 0u32));
    let _ = qt_writer_byte(w, 32u32);
    let _ = qt_writer_u64(w, u32_pair(last[1], 0u32));
    let _ = qt_writer_byte(w, 10u32);
    1u32
}

fn pr(t: &InstructionTape, op: U32, a: U32, b: U32, ty: U32) -> U32 {
    tcb_push_row(t, op, a, b, 0u32, 0u32, 0u32, ty)
}

fn mk_fl(ft: &Array<U32>, k: U32, tgt: U32, aux: U32, lo: U32, hi: U32, fl: U32) -> U32 {
    let id = ft.length / PFACT_REC_STRIDE;
    ft.push(k); ft.push(tgt); ft.push(aux); ft.push(lo); ft.push(hi); ft.push(fl);
    id
}

fn chk_rej(ok: Bool, err: Words, want_code: U32, want_step: U32, last: Words) -> U32 {
    last[0] = err[0];
    last[1] = err[1];
    if ok { return 1u32; }
    if err[0] != want_code { return 2u32; }
    if want_step != U32_MAX && err[1] != want_step { return 3u32; }
    0u32
}

fn chk_ok(ok: Bool, err: Words, last: Words) -> U32 {
    last[0] = err[0];
    last[1] = err[1];
    if !ok || err[0] != PCHK_OK { return 1u32; }
    0u32
}

fn expect_forall_bound_bad(t: &InstructionTape, q60: U32, c0: U32, lo_r: U32, hi_r: U32, last: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_c0 = mk_fact(&ft, PFACT_UINTERVAL, c0, 0u32, 0u32, 0u32);
    let f_b = mk_fact(&ft, PFACT_UINTERVAL, q60, 0u32, 0u32, U32_MAX);
    let f_fa = mk_fact(&ft, PFACT_QUANT_FORALL, lo_r, hi_r, f_b, TY_U32);
    push_step(&pt, PF_CONST, f_c0, c0, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, f_b, U32_MAX, U32_MAX);
    push_step(&pt, PF_FORALL_INTRO, f_fa, f_c0, f_b);
    let err: Array<U32> = [0u32, 0u32];
    chk_rej(proof_check_tape(&pt, &ft, 0u32, t, &err), &err, PCHK_ERR_BAD_QUANT, 2u32, last)
}

fn expect_exists_pside_bad(t: &InstructionTape, c0: U32, sk56: U32, pside: Words, anch: U32, last: Words) -> U32 {
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_w = mk_fact(&ft, PFACT_UINTERVAL, c0, 0u32, 0u32, 0u32);
    let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f_w, TY_U32);
    let f_sk = mk_fact(&ft, PFACT_UINTERVAL, sk56, 0u32, 0u32, 0u32);
    let f_ph = mk_fl(&ft, PFACT_REL_EQ, anch, 0u32, 0u32, 0u32, PFACT_SCOPE_ROW);
    push_step(&pt, PF_CONST, f_w, c0, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex, f_w, f_w);
    push_step(&pt, PF_EXISTS_ELIM, f_sk, f_ex, U32_MAX);
    push_step(&pt, PF_ARITH_TRANSFER, f_ph, U32_MAX, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f_ph, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    chk_rej(proof_check_tape_certify(&pt, &ft, 1u32, t, pside, &err), &err, PCHK_ERR_BAD_QUANT, 2u32, last)
}

fn case_forall_lhs_capture_zero_eq_one(last: Words) -> U32 {
    let t = InstructionTape::new();
    let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let c1 = pr(&t, OP_CONST, 1u32, 0u32, TY_U32);
    let qp0 = pr(&t, OP_I32_ADD, q60, c0, TY_U32);
    let ret_r = pr(&t, OP_RETURN, c0, 0u32, TY_U32);
    let pside: Array<U32> = [
        ret_r, 0u32, 1u32, 0u32,
        ret_r, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG, ret_r, 7u32, 0u32,
        OP_I32_EQ, c0, c1, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, q60, qp0, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_QUANT_FORALL, 0u32, 0u32, f0, TY_U32);
    let f2 = mk_fact(&ft, PFACT_REL_EQ, c0, qp0, 0u32, 0u32);
    let f3 = mk_fact(&ft, PFACT_REL_EQ, qp0, q60, 0u32, 0u32);
    let f4 = mk_fact(&ft, PFACT_QUANT_FORALL, 0u32, 0u32, f3, TY_U32);
    let f5 = mk_fact(&ft, PFACT_REL_EQ, qp0, c1, 0u32, 0u32);
    let f6 = mk_fact(&ft, PFACT_REL_EQ, c0, c1, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_FORALL_INTRO, f1, U32_MAX, f0);
    push_step(&pt, PF_FORALL_INST, f2, f1, U32_MAX);
    push_step(&pt, PF_RING_CERT, f3, U32_MAX, U32_MAX);
    push_step(&pt, PF_FORALL_INTRO, f4, U32_MAX, f3);
    push_step(&pt, PF_FORALL_INST, f5, f4, U32_MAX);
    push_step(&pt, PF_REL_TRANS, f6, f2, f5);
    push_step(&pt, PF_DISCHARGE, 0u32, f6, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    chk_rej(proof_check_tape_certify(&pt, &ft, 1u32, &t, &pside, &err), &err, PCHK_ERR_BAD_QUANT, 1u32, last)
}

fn case_forall_rhs_capture(last: Words) -> U32 {
    let t = InstructionTape::new();
    let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let qp0 = pr(&t, OP_I32_ADD, q60, c0, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, qp0, q60, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_QUANT_FORALL, 0u32, 0u32, f0, TY_U32);
    push_step(&pt, PF_RING_CERT, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_FORALL_INTRO, f1, U32_MAX, f0);
    let err: Array<U32> = [0u32, 0u32];
    chk_rej(proof_check_tape(&pt, &ft, 0u32, &t, &err), &err, PCHK_ERR_BAD_QUANT, 1u32, last)
}

fn case_forall_bitvec_capture(last: Words) -> U32 {
    let t = InstructionTape::new();
    let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);
    let c7 = pr(&t, OP_CONST, 7u32, 0u32, TY_U32);
    let qa7 = pr(&t, OP_I32_AND, q60, c7, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_LE, qa7, q60, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_QUANT_FORALL, 0u32, 0u32, f0, TY_U32);
    push_step(&pt, PF_BITVEC_CERT, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_FORALL_INTRO, f1, U32_MAX, f0);
    let err: Array<U32> = [0u32, 0u32];
    chk_rej(proof_check_tape(&pt, &ft, 0u32, &t, &err), &err, PCHK_ERR_BAD_QUANT, 1u32, last)
}

fn case_forall_bounded_lo_and_hi_capture(last: Words) -> U32 {
    let t = InstructionTape::new();
    let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let qp0 = pr(&t, OP_I32_ADD, q60, c0, TY_U32);
    let r1 = expect_forall_bound_bad(&t, q60, c0, c0, qp0, last);
    if r1 != 0u32 { return 10u32 + r1; }
    let r2 = expect_forall_bound_bad(&t, q60, c0, qp0, c0, last);
    if r2 != 0u32 { return 20u32 + r2; }
    0u32
}

fn case_forall_select_cond_capture(last: Words) -> U32 {
    let t = InstructionTape::new();
    let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let c1 = pr(&t, OP_CONST, 1u32, 0u32, TY_U32);
    let cmp = pr(&t, OP_I32_EQ, q60, c0, TY_BOOL);
    let sel = tcb_push_row(&t, OP_SELECT, c1, c1, cmp, 0u32, 0u32, TY_U32);
    expect_forall_bound_bad(&t, q60, c0, c0, sel, last)
}

fn case_forall_phi_ctrl_dep(last: Words) -> U32 {
    let t = InstructionTape::new();
    let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let c1 = pr(&t, OP_CONST, 1u32, 0u32, TY_U32);
    let cmp = pr(&t, OP_I32_EQ, q60, c0, TY_BOOL);
    let _ = tcb_push_row(&t, OP_BRANCH, cmp, 7u32, 0u32, 0u32, 0u32, 10u32);
    let _ = pr(&t, OP_BLOCK, 0u32, 0u32, 0u32);
    let e1 = pr(&t, OP_EDGE, 0u32, 13u32, 0u32);
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, c0, 0u32, 0u32, e1, 0u32, 14u32);
    let _ = pr(&t, OP_BLOCK, 0u32, 0u32, 0u32);
    let e2 = pr(&t, OP_EDGE, 0u32, 13u32, 0u32);
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, c1, 0u32, 0u32, e2, 0u32, 14u32);
    let bj = pr(&t, OP_BLOCK, 0u32, 0u32, 0u32);
    let phi = pr(&t, OP_PHI, 0u32, bj, TY_U32);
    expect_forall_bound_bad(&t, q60, c0, c0, phi, last)
}

fn case_forall_call_arg_capture(last: Words) -> U32 {
    let t = InstructionTape::new();
    let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let a0 = pr(&t, OP_ARG_LINK, q60, 0u32, TY_VOID);
    let call_r = pr(&t, OP_CALL, 0u32, a0, TY_U32);
    expect_forall_bound_bad(&t, q60, c0, c0, call_r, last)
}

fn case_forall_inst_compound_quant_term(last: Words) -> U32 {
    let t = InstructionTape::new();
    let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let qp0 = pr(&t, OP_I32_ADD, q60, c0, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_eq = mk_fact(&ft, PFACT_REL_EQ, q60, q60, 0u32, 0u32);
    let f_fa = mk_fact(&ft, PFACT_QUANT_FORALL, 0u32, 0u32, f_eq, TY_U32);
    let f_in = mk_fact(&ft, PFACT_REL_EQ, qp0, qp0, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, f_eq, U32_MAX, U32_MAX);
    push_step(&pt, PF_FORALL_INTRO, f_fa, U32_MAX, f_eq);
    push_step(&pt, PF_FORALL_INST, f_in, f_fa, U32_MAX);
    let err: Array<U32> = [0u32, 0u32];
    chk_rej(proof_check_tape(&pt, &ft, 0u32, &t, &err), &err, PCHK_ERR_BAD_QUANT, 2u32, last)
}

fn case_exists_elim_skolem_capture_zero_eq_one(last: Words) -> U32 {
    let t = InstructionTape::new();
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let c1 = pr(&t, OP_CONST, 1u32, 0u32, TY_U32);
    let sk_p1 = pr(&t, OP_I32_ADD, sk56, c1, TY_U32);
    let p1_sk = pr(&t, OP_I32_ADD, c1, sk56, TY_U32);
    let sk_m = pr(&t, OP_I32_SUB, sk56, sk56, TY_U32);
    let rhs_m = pr(&t, OP_I32_SUB, p1_sk, sk56, TY_U32);
    let ret_r = pr(&t, OP_RETURN, c0, 0u32, TY_U32);
    let pside: Array<U32> = [
        ret_r, 0u32, 1u32, 0u32,
        ret_r, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG, ret_r, 7u32, 0u32,
        OP_I32_EQ, c0, c1, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, sk_p1, p1_sk, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f0, TY_U32);
    let f2 = mk_fact(&ft, PFACT_REL_EQ, sk56, p1_sk, 0u32, 0u32);
    let f3 = mk_fact(&ft, PFACT_REL_EQ, sk56, sk56, 0u32, 0u32);
    let f4 = mk_fact(&ft, PFACT_REL_EQ, sk_m, rhs_m, 0u32, 0u32);
    let f5 = mk_fact(&ft, PFACT_REL_EQ, c0, sk_m, 0u32, 0u32);
    let f6 = mk_fact(&ft, PFACT_REL_EQ, rhs_m, c1, 0u32, 0u32);
    let f7 = mk_fact(&ft, PFACT_REL_EQ, c0, rhs_m, 0u32, 0u32);
    let f8 = mk_fact(&ft, PFACT_REL_EQ, c0, c1, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f1, f0, f0);
    push_step(&pt, PF_EXISTS_ELIM, f2, f1, U32_MAX);
    push_step(&pt, PF_RING_CERT, f3, U32_MAX, U32_MAX);
    push_step(&pt, PF_CONG, f4, f2, f3);
    push_step(&pt, PF_RING_CERT, f5, U32_MAX, U32_MAX);
    push_step(&pt, PF_RING_CERT, f6, U32_MAX, U32_MAX);
    push_step(&pt, PF_REL_TRANS, f7, f5, f4);
    push_step(&pt, PF_REL_TRANS, f8, f7, f6);
    push_step(&pt, PF_DISCHARGE, 0u32, f8, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    chk_rej(proof_check_tape_certify(&pt, &ft, 1u32, &t, &pside, &err), &err, PCHK_ERR_BAD_QUANT, 2u32, last)
}

fn case_exists_elim_prior_fact_higher_fid(last: Words) -> U32 {
    let t = InstructionTape::new();
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let c5 = pr(&t, OP_CONST, 5u32, 0u32, TY_U32);
    let c10 = pr(&t, OP_CONST, 10u32, 0u32, TY_U32);
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_w = mk_fact(&ft, PFACT_UINTERVAL, c5, 0u32, 5u32, 5u32);
    let f_b = mk_fact(&ft, PFACT_UINTERVAL, c5, 0u32, 0u32, 9u32);
    let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, c0, c10, f_b, TY_U32);
    let f_sk = mk_fact(&ft, PFACT_UINTERVAL, sk56, 0u32, 0u32, 9u32);
    let f_hi = mk_fact(&ft, PFACT_REL_EQ, sk56, sk56, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, f_hi, U32_MAX, U32_MAX);
    push_step(&pt, PF_CONST, f_w, c5, U32_MAX);
    push_step(&pt, PF_WEAKEN, f_b, f_w, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex, f_w, f_b);
    push_step(&pt, PF_EXISTS_ELIM, f_sk, f_ex, U32_MAX);
    let err: Array<U32> = [0u32, 0u32];
    chk_rej(proof_check_tape(&pt, &ft, 0u32, &t, &err), &err, PCHK_ERR_BAD_QUANT, 4u32, last)
}

fn case_exists_elim_bound_mentions_skolem(last: Words) -> U32 {
    let t = InstructionTape::new();
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let c1 = pr(&t, OP_CONST, 1u32, 0u32, TY_U32);
    let sk_or_1 = pr(&t, OP_I32_OR, sk56, c1, TY_U32);
    let rem = pr(&t, OP_I32_REM_U, c0, c1, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let h_c1 = mk_fact(&ft, PFACT_UINTERVAL, c1, 0u32, 1u32, 1u32);
    let h_le = mk_fact(&ft, PFACT_REL_LE, c1, sk_or_1, 0u32, 0u32);
    let h_r1 = mk_fact(&ft, PFACT_REL_LT, rem, c1, 0u32, 0u32);
    let h_ro = mk_fact(&ft, PFACT_REL_LT, rem, sk_or_1, 0u32, 0u32);
    let h_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, c0, sk_or_1, h_r1, TY_U32);
    let h_sk = mk_fact(&ft, PFACT_REL_LT, sk56, sk_or_1, 0u32, 0u32);
    push_step(&pt, PF_CONST, h_c1, c1, U32_MAX);
    push_step(&pt, PF_BITVEC_CERT, h_le, U32_MAX, U32_MAX);
    push_step(&pt, PF_ARITH_TRANSFER, h_r1, h_c1, U32_MAX);
    push_step(&pt, PF_REL_TRANS, h_ro, h_r1, h_le);
    push_step(&pt, PF_EXISTS_INTRO, h_ex, h_ro, h_r1);
    push_step(&pt, PF_EXISTS_ELIM, h_sk, h_ex, U32_MAX);
    let err: Array<U32> = [0u32, 0u32];
    chk_rej(proof_check_tape(&pt, &ft, 0u32, &t, &err), &err, PCHK_ERR_BAD_QUANT, 5u32, last)
}

fn case_exists_elim_conclusion_mentions_skolem(last: Words) -> U32 {
    let t = InstructionTape::new();
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let ret_r = pr(&t, OP_RETURN, c0, 0u32, TY_U32);
    let pside: Array<U32> = [
        ret_r, 0u32, 1u32, 0u32,
        ret_r, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG, ret_r, 7u32, 0u32,
        OP_I32_EQ, sk56, c0, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_w = mk_fact(&ft, PFACT_UINTERVAL, c0, 0u32, 0u32, 0u32);
    let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f_w, TY_U32);
    let f_sk = mk_fact(&ft, PFACT_UINTERVAL, sk56, 0u32, 0u32, 0u32);
    push_step(&pt, PF_CONST, f_w, c0, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex, f_w, f_w);
    push_step(&pt, PF_EXISTS_ELIM, f_sk, f_ex, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f_sk, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    chk_rej(proof_check_tape_certify(&pt, &ft, 1u32, &t, &pside, &err), &err, PCHK_ERR_BAD_QUANT, 2u32, last)
}

fn case_exists_elim_requires_mentions_skolem(last: Words) -> U32 {
    let t = InstructionTape::new();
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let ret_r = pr(&t, OP_RETURN, c0, 0u32, TY_U32);
    let pside: Array<U32> = [
        ret_r, 0u32, 1u32, 0u32,
        ret_r, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG, ret_r, 7u32, 0u32,
        OP_I32_EQ, PSIDE_PARAM_TAG | 56u32, c0, 0u32, 0u32, 0u32, TY_BOOL
    ];
    expect_exists_pside_bad(&t, c0, sk56, &pside, ret_r, last)
}

fn case_skolem_under_forall_inversion(last: Words) -> U32 {
    let t = InstructionTape::new();
    let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let c1 = pr(&t, OP_CONST, 1u32, 0u32, TY_U32);
    let qp0 = pr(&t, OP_I32_ADD, q60, c0, TY_U32);
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, qp0, q60, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f0, TY_U32);
    let f2 = mk_fact(&ft, PFACT_REL_EQ, sk56, q60, 0u32, 0u32);
    let f3 = mk_fact(&ft, PFACT_QUANT_FORALL, 0u32, 0u32, f2, TY_U32);
    let f4 = mk_fact(&ft, PFACT_REL_EQ, sk56, c0, 0u32, 0u32);
    let f5 = mk_fact(&ft, PFACT_REL_EQ, sk56, c1, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f1, f0, f0);
    push_step(&pt, PF_EXISTS_ELIM, f2, f1, U32_MAX);
    push_step(&pt, PF_FORALL_INTRO, f3, U32_MAX, f2);
    push_step(&pt, PF_FORALL_INST, f4, f3, U32_MAX);
    push_step(&pt, PF_FORALL_INST, f5, f3, U32_MAX);
    let err: Array<U32> = [0u32, 0u32];
    chk_rej(proof_check_tape(&pt, &ft, 0u32, &t, &err), &err, PCHK_ERR_BAD_QUANT, 1u32, last)
}

fn run_branch_refine_skolem_order(br_first: Bool, last: Words) -> U32 {
    let t = InstructionTape::new();
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);       // 2
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);          // 3
    let c1 = pr(&t, OP_CONST, 1u32, 0u32, TY_U32);          // 4
    let c0p0 = pr(&t, OP_I32_ADD, c0, c0, TY_U32);          // 5
    let skp0 = pr(&t, OP_I32_ADD, sk56, c0, TY_U32);        // 6
    let cmp = pr(&t, OP_I32_EQ, skp0, c1, TY_BOOL);         // 7
    let br = tcb_push_row(&t, OP_BRANCH, cmp, 9u32, 0u32, 0u32, 0u32, 11u32); // 8
    let bt = pr(&t, OP_BLOCK, 0u32, 0u32, 0u32);            // 9
    let ret_t = pr(&t, OP_RETURN, c0, 0u32, TY_U32);        // 10
    let _ = pr(&t, OP_BLOCK, 0u32, 0u32, 0u32);             // 11
    let _ = pr(&t, OP_RETURN, c0, 0u32, TY_U32);            // 12
    let pside: Array<U32> = [
        ret_t, 0u32, 1u32, 0u32,
        ret_t, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG, ret_t, 7u32, 0u32,
        OP_I32_EQ, c0, c1, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, c0p0, c0, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f0, TY_U32);
    let f2 = mk_fact(&ft, PFACT_REL_EQ, sk56, c0, 0u32, 0u32);
    let f3 = mk_fl(&ft, PFACT_REL_EQ, skp0, c1, bt, 0u32, PFACT_SCOPE_ROW);
    let f4 = mk_fl(&ft, PFACT_REL_EQ, c0, sk56, bt, 0u32, PFACT_SCOPE_ROW);
    let f5 = mk_fact(&ft, PFACT_REL_EQ, sk56, skp0, 0u32, 0u32);
    let f6 = mk_fl(&ft, PFACT_REL_EQ, sk56, skp0, bt, 0u32, PFACT_SCOPE_ROW);
    let f7 = mk_fl(&ft, PFACT_REL_EQ, c0, skp0, bt, 0u32, PFACT_SCOPE_ROW);
    let f8 = mk_fl(&ft, PFACT_REL_EQ, c0, c1, bt, 0u32, PFACT_SCOPE_ROW);
    if br_first { push_step(&pt, PF_BRANCH_REFINE, f3, U32_MAX, br | U32_SIGN_BIT); }
    push_step(&pt, PF_RING_CERT, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f1, f0, f0);
    push_step(&pt, PF_EXISTS_ELIM, f2, f1, U32_MAX);
    if !br_first { push_step(&pt, PF_BRANCH_REFINE, f3, U32_MAX, br | U32_SIGN_BIT); }
    push_step(&pt, PF_CONG, f4, f2, U32_MAX);
    push_step(&pt, PF_RING_CERT, f5, U32_MAX, U32_MAX);
    push_step(&pt, PF_CONG, f6, f5, U32_MAX);
    push_step(&pt, PF_REL_TRANS, f7, f4, f6);
    push_step(&pt, PF_REL_TRANS, f8, f7, f3);
    push_step(&pt, PF_DISCHARGE, 0u32, f8, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let want_c = if br_first { PCHK_ERR_BAD_BRANCH } else { PCHK_ERR_BAD_QUANT };
    let want_s = if br_first { 0u32 } else { 2u32 };
    chk_rej(proof_check_tape_certify(&pt, &ft, 1u32, &t, &pside, &err), &err, want_c, want_s, last)
}

fn case_exists_elim_before_branch_refine(last: Words) -> U32 { run_branch_refine_skolem_order(false, last) }
fn case_branch_refine_before_exists_elim(last: Words) -> U32 { run_branch_refine_skolem_order(true, last) }

fn run_one_hop_br(ord: U32, last: Words) -> U32 {
    let t = InstructionTape::new();
    let p = pr(&t, OP_PARAM, ord, 0u32, TY_U32);
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let c1 = pr(&t, OP_CONST, 1u32, 0u32, TY_U32);
    let pp0 = pr(&t, OP_I32_ADD, p, c0, TY_U32);
    let cmp = pr(&t, OP_I32_EQ, pp0, c1, TY_BOOL);
    let br = tcb_push_row(&t, OP_BRANCH, cmp, 8u32, 0u32, 0u32, 0u32, 9u32);
    let bt = pr(&t, OP_BLOCK, 0u32, 0u32, 0u32);
    let _ = pr(&t, OP_BLOCK, 0u32, 0u32, 0u32);
    let ft: Array<U32> = [PFACT_REL_EQ, pp0, c1, bt, 0u32, PFACT_SCOPE_ROW];
    let pt: Array<U32> = [PF_BRANCH_REFINE, 0u32, U32_MAX, br | U32_SIGN_BIT];
    let err: Array<U32> = [0u32, 0u32];
    chk_rej(proof_check_tape(&pt, &ft, 0u32, &t, &err), &err, PCHK_ERR_BAD_BRANCH, 0u32, last)
}

fn case_branch_refine_one_hop_pseudo_param(last: Words) -> U32 {
    let r1 = run_one_hop_br(56u32, last);
    if r1 != 0u32 { return 10u32 + r1; }
    let r2 = run_one_hop_br(60u32, last);
    if r2 != 0u32 { return 20u32 + r2; }
    0u32
}

fn run_ret_binder_case(ob_k: U32, last: Words) -> U32 {
    let t = InstructionTape::new();
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let ret_r = pr(&t, OP_RETURN, sk56, 0u32, TY_U32);
    let pside: Array<U32> = [
        ret_r, 0u32, 1u32, 0u32,
        ret_r, ob_k, 0u32, 0u32, PSIDE_LOCAL_TAG, ret_r, 7u32, 0u32,
        OP_I32_EQ, PSIDE_PARAM_TAG | PSIDE_RET_BINDER_ORD, c0, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_w = mk_fact(&ft, PFACT_UINTERVAL, c0, 0u32, 0u32, 0u32);
    let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f_w, TY_U32);
    let f_sk = mk_fact(&ft, PFACT_UINTERVAL, sk56, 0u32, 0u32, 0u32);
    push_step(&pt, PF_CONST, f_w, c0, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex, f_w, f_w);
    push_step(&pt, PF_EXISTS_ELIM, f_sk, f_ex, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f_sk, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    chk_rej(proof_check_tape_certify(&pt, &ft, 1u32, &t, &pside, &err), &err, PCHK_ERR_BAD_QUANT, 2u32, last)
}

fn case_exists_elim_ret_binder_returns(last: Words) -> U32 { run_ret_binder_case(POB_RETURNS, last) }
fn case_exists_elim_ret_binder_prove(last: Words) -> U32 { run_ret_binder_case(POB_PROVE, last) }

fn case_exists_elim_ret_binder_fallthrough_and_multi(last: Words) -> U32 {
    // (a) Implicit fallthrough (no OP_RETURN) with PSIDE_RET_BINDER_ORD in POB_PROVE.
    let t1 = InstructionTape::new();
    let c0 = pr(&t1, OP_CONST, 0u32, 0u32, TY_U32);
    let sk1 = pr(&t1, OP_PARAM, 56u32, 0u32, TY_U32);
    let ps1: Array<U32> = [
        c0, 0u32, 1u32, 0u32,
        c0, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG, c0, 7u32, 0u32,
        OP_I32_EQ, PSIDE_PARAM_TAG | PSIDE_RET_BINDER_ORD, c0, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let r1 = expect_exists_pside_bad(&t1, c0, sk1, &ps1, c0, last);
    if r1 != 0u32 { return 10u32 + r1; }
    // (b) Multi-return tape where one return is sk56 (single_ret == 0).
    let t2 = InstructionTape::new();
    let p0 = pr(&t2, OP_PARAM, 0u32, 0u32, TY_BOOL);
    let c0b = pr(&t2, OP_CONST, 0u32, 0u32, TY_U32);
    let sk2 = pr(&t2, OP_PARAM, 56u32, 0u32, TY_U32);
    let _ = tcb_push_row(&t2, OP_BRANCH, p0, 6u32, 0u32, 0u32, 0u32, 8u32);
    let _ = pr(&t2, OP_BLOCK, 0u32, 0u32, 0u32);
    let rt1 = pr(&t2, OP_RETURN, c0b, 0u32, TY_U32);
    let _ = pr(&t2, OP_BLOCK, 0u32, 0u32, 0u32);
    let _ = pr(&t2, OP_RETURN, sk2, 0u32, TY_U32);
    let ps2: Array<U32> = [
        rt1, 0u32, 1u32, 0u32,
        rt1, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG, rt1, 7u32, 0u32,
        OP_I32_EQ, PSIDE_PARAM_TAG | PSIDE_RET_BINDER_ORD, c0b, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let r2 = expect_exists_pside_bad(&t2, c0b, sk2, &ps2, rt1, last);
    if r2 != 0u32 { return 20u32 + r2; }
    // (c) Mini-tape OP_PARAM(63) on implicit fallthrough tape.
    let ps3: Array<U32> = [
        c0, 0u32, 1u32, 0u32,
        c0, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, c0, 14u32, 0u32,
        OP_PARAM, PSIDE_RET_BINDER_ORD, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_EQ, PSIDE_LOCAL_TAG, c0, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let r3 = expect_exists_pside_bad(&t1, c0, sk1, &ps3, c0, last);
    if r3 != 0u32 { return 30u32 + r3; }
    // (d)-(e) Tape ending in value-producing OP_MATCH_TABLE (not a terminator) falls through.
    let t4 = InstructionTape::new();
    let p0d = pr(&t4, OP_PARAM, 0u32, 0u32, TY_U32);
    let c0d = pr(&t4, OP_CONST, 0u32, 0u32, TY_U32);
    let sk4 = pr(&t4, OP_PARAM, 56u32, 0u32, TY_U32);
    let tbl = pr(&t4, OP_MATCH_ENTRY, 1u32, 0u32, 0u32);
    let _ = pr(&t4, OP_MATCH_ENTRY, 42u32, 0u32, 0u32);
    let mt = pr(&t4, OP_MATCH_TABLE, p0d, tbl, TY_U32);
    let ps4: Array<U32> = [
        mt, 0u32, 1u32, 0u32,
        mt, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG, mt, 7u32, 0u32,
        OP_I32_EQ, PSIDE_PARAM_TAG | PSIDE_RET_BINDER_ORD, c0d, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let r4 = expect_exists_pside_bad(&t4, c0d, sk4, &ps4, mt, last);
    if r4 != 0u32 { return 40u32 + r4; }
    let ps5: Array<U32> = [
        mt, 0u32, 1u32, 0u32,
        mt, POB_RETURNS, 0u32, 0u32, PSIDE_LOCAL_TAG, mt, 7u32, 0u32,
        OP_I32_EQ, PSIDE_PARAM_TAG | PSIDE_RET_BINDER_ORD, c0d, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft5: Array<U32> = [];
    let pt5: Array<U32> = [];
    let fw5 = mk_fact(&ft5, PFACT_UINTERVAL, c0d, 0u32, 0u32, 0u32);
    let fe5 = mk_fact(&ft5, PFACT_QUANT_EXISTS, 0u32, 0u32, fw5, TY_U32);
    let fs5 = mk_fact(&ft5, PFACT_UINTERVAL, sk4, 0u32, 0u32, 0u32);
    let fp5 = mk_fl(&ft5, PFACT_REL_EQ, mt, 0u32, 0u32, 0u32, PFACT_SCOPE_RETURN);
    push_step(&pt5, PF_CONST, fw5, c0d, U32_MAX);
    push_step(&pt5, PF_EXISTS_INTRO, fe5, fw5, fw5);
    push_step(&pt5, PF_EXISTS_ELIM, fs5, fe5, U32_MAX);
    push_step(&pt5, PF_ARITH_TRANSFER, fp5, U32_MAX, U32_MAX);
    push_step(&pt5, PF_DISCHARGE, 0u32, fp5, U32_MAX);
    let err5: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let r5 = chk_rej(proof_check_tape_certify(&pt5, &ft5, 1u32, &t4, &ps5, &err5), &err5, PCHK_ERR_BAD_QUANT, 2u32, last);
    if r5 != 0u32 { return 50u32 + r5; }
    0u32
}

fn case_exists_elim_no_overflow_anchor(last: Words) -> U32 {
    let t = InstructionTape::new();
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let cm = pr(&t, OP_CONST, U32_MAX, 0u32, TY_U32);
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let add = pr(&t, OP_I32_ADD, sk56, cm, TY_U32);
    let ret_r = pr(&t, OP_RETURN, c0, 0u32, TY_U32);
    let pside: Array<U32> = [
        ret_r, 0u32, 1u32, 0u32,
        add, POB_NO_OVERFLOW, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_w = mk_fact(&ft, PFACT_UINTERVAL, c0, 0u32, 0u32, 0u32);
    let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f_w, TY_U32);
    let f_sk = mk_fact(&ft, PFACT_UINTERVAL, sk56, 0u32, 0u32, 0u32);
    let f_cm = mk_fact(&ft, PFACT_UINTERVAL, cm, 0u32, U32_MAX, U32_MAX);
    let f_nw = mk_fact(&ft, PFACT_NO_WRAP, add, 0u32, 0u32, 0u32);
    push_step(&pt, PF_CONST, f_w, c0, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex, f_w, f_w);
    push_step(&pt, PF_EXISTS_ELIM, f_sk, f_ex, U32_MAX);
    push_step(&pt, PF_CONST, f_cm, cm, U32_MAX);
    push_step(&pt, PF_LINEAR_CERT, f_nw, f_sk, f_cm);
    push_step(&pt, PF_DISCHARGE, 0u32, f_nw, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    chk_rej(proof_check_tape_certify(&pt, &ft, 1u32, &t, &pside, &err), &err, PCHK_ERR_BAD_QUANT, 2u32, last)
}

fn case_exists_elim_ptr_bounds_anchor(last: Words) -> U32 {
    let t = InstructionTape::new();
    let p0 = pr(&t, OP_PARAM, 0u32, 0u32, TY_USIZE32);
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let add = pr(&t, OP_I32_ADD, p0, sk56, TY_USIZE32);
    let ml = pr(&t, OP_MEM_LOAD, add, 4u32, TY_U32);
    let ret_r = pr(&t, OP_RETURN, c0, 0u32, TY_U32);
    let pside: Array<U32> = [
        ret_r, 0u32, 2u32, 0u32,
        0u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 0u32, 14u32, 0u32,
        OP_CONST, 4u32, 0u32, 0u32, 0u32, 0u32, TY_USIZE32,
        OP_PROOF_PTR_OK, p0, PSIDE_LOCAL_TAG, PTR_OK_READ, 0u32, 0u32, TY_BOOL,
        ml, POB_PTR_BOUNDS, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_req = mk_fl(&ft, PFACT_REL_EQ, ret_r, 0u32, 0u32, 0u32, PFACT_SCOPE_PARAM);
    let f_pv = mk_fl(&ft, PFACT_PTR_VALID, p0, 0u32, 4u32, PTR_OK_READ, PFACT_SCOPE_PARAM);
    let f_w = mk_fact(&ft, PFACT_UINTERVAL, c0, 0u32, 0u32, 0u32);
    let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f_w, TY_U32);
    let f_sk = mk_fact(&ft, PFACT_UINTERVAL, sk56, 0u32, 0u32, 0u32);
    let f_ok = mk_fact(&ft, PFACT_PTR_OFFSET_OK, add, p0, 4u32, PTR_OK_READ);
    push_step(&pt, PF_ASSUME_PRE, f_req, U32_MAX, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f_req, U32_MAX);
    push_step(&pt, PF_PTR_PRE, f_pv, 0u32, U32_MAX);
    push_step(&pt, PF_CONST, f_w, c0, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex, f_w, f_w);
    push_step(&pt, PF_EXISTS_ELIM, f_sk, f_ex, U32_MAX);
    push_step(&pt, PF_PTR_BOUNDS, f_ok, f_pv, f_sk);
    push_step(&pt, PF_DISCHARGE, 1u32, f_ok, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    chk_rej(proof_check_tape_certify(&pt, &ft, 2u32, &t, &pside, &err), &err, PCHK_ERR_BAD_QUANT, 5u32, last)
}

fn mk_branched_store_load(t: &InstructionTape, ord: U32) -> U32 {
    let p = pr(t, OP_PARAM, ord, 0u32, TY_U32);             // 2
    let c0 = pr(t, OP_CONST, 0u32, 0u32, TY_U32);           // 3
    let c1 = pr(t, OP_CONST, 1u32, 0u32, TY_U32);           // 4
    let slot = pr(t, OP_STACK_ALLOCA, 4u32, 0u32, TY_USIZE64); // 5
    let _ = pr(t, OP_MEM_STORE, slot, c0, TY_UNIT);         // 6
    let cmp = pr(t, OP_I32_EQ, p, c0, TY_BOOL);             // 7
    let _ = tcb_push_row(t, OP_BRANCH, cmp, 9u32, 0u32, 0u32, 0u32, 12u32); // 8
    let _ = pr(t, OP_BLOCK, 0u32, 0u32, 0u32);              // 9
    let _ = pr(t, OP_MEM_STORE, slot, c1, TY_UNIT);         // 10
    let _ = pr(t, OP_EDGE, 0u32, 12u32, 0u32);              // 11
    let _ = pr(t, OP_BLOCK, 0u32, 0u32, 0u32);              // 12
    pr(t, OP_MEM_LOAD, slot, 4u32, TY_U32)                  // 13
}

fn case_exists_elim_branched_const_store(last: Words) -> U32 {
    let t = InstructionTape::new();
    let ld = mk_branched_store_load(&t, 56u32);
    let ldp0 = pr(&t, OP_I32_ADD, ld, 3u32, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, ldp0, ld, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f0, TY_U32);
    let f2 = mk_fact(&ft, PFACT_REL_EQ, 2u32, ld, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f1, f0, f0);
    push_step(&pt, PF_EXISTS_ELIM, f2, f1, U32_MAX);
    let pside: Array<U32> = [];
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    chk_rej(proof_check_tape_certify(&pt, &ft, 0u32, &t, &pside, &err), &err, PCHK_ERR_BAD_QUANT, 2u32, last)
}

fn case_forall_branched_const_store(last: Words) -> U32 {
    let t = InstructionTape::new();
    let ld = mk_branched_store_load(&t, 60u32);
    expect_forall_bound_bad(&t, 2u32, 3u32, 3u32, ld, last)
}

fn case_export_filters_skolem_and_quant_facts(last: Words) -> U32 {
    let t = InstructionTape::new();
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let c5 = pr(&t, OP_CONST, 5u32, 0u32, TY_U32);
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let skp0 = pr(&t, OP_I32_ADD, sk56, c0, TY_U32);
    let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);
    let qp0 = pr(&t, OP_I32_ADD, q60, c0, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_c5 = mk_fact(&ft, PFACT_UINTERVAL, c5, 0u32, 5u32, 5u32);
    let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f_c5, TY_U32);
    let f_sk = mk_fact(&ft, PFACT_UINTERVAL, sk56, 0u32, 5u32, 5u32);
    let f_ske = mk_fact(&ft, PFACT_REL_EQ, skp0, sk56, 0u32, 0u32);
    let f_qe = mk_fact(&ft, PFACT_REL_EQ, qp0, q60, 0u32, 0u32);
    push_step(&pt, PF_CONST, f_c5, c5, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex, f_c5, f_c5);
    push_step(&pt, PF_EXISTS_ELIM, f_sk, f_ex, U32_MAX);
    push_step(&pt, PF_RING_CERT, f_ske, U32_MAX, U32_MAX);
    push_step(&pt, PF_RING_CERT, f_qe, U32_MAX, U32_MAX);
    let pside: Array<U32> = [];
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    if !proof_check_tape_certify(&pt, &ft, 0u32, &t, &pside, &err) {
        last[0] = err[0]; last[1] = err[1]; return 1u32;
    }
    var saw_c5 = false;
    var i = 6u32;
    while i + PFACT_REC_STRIDE <= err.length {
        let tgt = err[i + 1u32];
        let aux = err[i + 2u32];
        if tgt == sk56 || tgt == skp0 || tgt == q60 || tgt == qp0 ||
            aux == sk56 || aux == skp0 || aux == q60 || aux == qp0 {
            last[0] = err[i]; last[1] = tgt; return 2u32;
        }
        if err[i] == PFACT_UINTERVAL && tgt == c5 { saw_c5 = true; }
        i = i + PFACT_REC_STRIDE;
    }
    if !saw_c5 { last[0] = err.length; last[1] = 0u32; return 3u32; }
    0u32
}

fn run_obj_mut_case(mut_op: U32, last: Words) -> U32 {
    let t = InstructionTape::new();
    let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let obj = pr(&t, OP_OBJECT_ALLOC, 1u32, 0u32, TY_U32);
    let _ = pr(&t, mut_op, obj, q60, TY_UNIT);
    let ld = pr(&t, OP_OBJECT_LOAD, obj, 0u32, TY_U32);
    expect_forall_bound_bad(&t, q60, c0, c0, ld, last)
}

fn case_forall_object_replace_store(last: Words) -> U32 { run_obj_mut_case(OP_OBJECT_REPLACE, last) }
fn case_forall_object_region_store(last: Words) -> U32 { run_obj_mut_case(OP_OBJECT_REGION, last) }

fn run_mem_reader_op(rop: U32, is_bin: Bool, last: Words) -> U32 {
    let t = InstructionTape::new();
    let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);
    let p0 = pr(&t, OP_PARAM, 0u32, 0u32, TY_USIZE64);
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let c4 = pr(&t, OP_CONST, 4u32, 0u32, TY_U32);
    let _ = pr(&t, OP_MEM_STORE, p0, q60, TY_UNIT);
    let rd = pr(&t, rop, p0, if is_bin { c4 } else { 0u32 }, TY_U32);
    expect_forall_bound_bad(&t, q60, c0, c0, rd, last)
}

fn case_forall_mem_readers_and_scratch_mark(last: Words) -> U32 {
    let r1 = run_mem_reader_op(OP_BYTES_COUNT, true, last); if r1 != 0u32 { return 10u32 + r1; }
    let r2 = run_mem_reader_op(OP_BYTES_REDUCE_SUM, true, last); if r2 != 0u32 { return 20u32 + r2; }
    let r3 = run_mem_reader_op(OP_BYTES_LEN, false, last); if r3 != 0u32 { return 30u32 + r3; }
    let r4 = run_mem_reader_op(OP_FAT_PTR_DATA, false, last); if r4 != 0u32 { return 40u32 + r4; }
    let r5 = run_mem_reader_op(OP_FAT_PTR_META, false, last); if r5 != 0u32 { return 50u32 + r5; }
    let r6 = run_mem_reader_op(OP_OBJECT_COPY, false, last); if r6 != 0u32 { return 60u32 + r6; }
    let r7 = run_mem_reader_op(OP_SEQ_FROM_ARRAY, false, last); if r7 != 0u32 { return 70u32 + r7; }
    // OP_SCRATCH_MARK fails closed conservatively.
    let ts = InstructionTape::new();
    let qs = pr(&ts, OP_PARAM, 60u32, 0u32, TY_U32);
    let cs = pr(&ts, OP_CONST, 0u32, 0u32, TY_U32);
    let sm = pr(&ts, OP_SCRATCH_MARK, 0u32, 0u32, TY_U32);
    let r8 = expect_forall_bound_bad(&ts, qs, cs, cs, sm, last); if r8 != 0u32 { return 80u32 + r8; }
    // OP_WASM_GLOBAL_SET(q60) -> OP_WASM_GLOBAL_GET.
    let tw = InstructionTape::new();
    let qw = pr(&tw, OP_PARAM, 60u32, 0u32, TY_U32);
    let cw = pr(&tw, OP_CONST, 0u32, 0u32, TY_U32);
    let aw = pr(&tw, OP_ARG_LINK, qw, 0u32, TY_VOID);
    let _ = pr(&tw, OP_WASM_GLOBAL_SET, 0u32, aw, TY_UNIT);
    let wg = pr(&tw, OP_WASM_GLOBAL_GET, 0u32, 0u32, TY_U32);
    let r9 = expect_forall_bound_bad(&tw, qw, cw, cw, wg, last); if r9 != 0u32 { return 90u32 + r9; }
    // OP_PACKED_STORE_U32(p0, q60) -> OP_MEM_LOAD(p0).
    let tp = InstructionTape::new();
    let qp = pr(&tp, OP_PARAM, 60u32, 0u32, TY_U32);
    let pp = pr(&tp, OP_PARAM, 0u32, 0u32, TY_USIZE64);
    let cp = pr(&tp, OP_CONST, 0u32, 0u32, TY_U32);
    let ap1 = pr(&tp, OP_ARG_LINK, qp, 0u32, TY_VOID);
    let ap0 = pr(&tp, OP_ARG_LINK, pp, ap1, TY_VOID);
    let _ = pr(&tp, OP_PACKED_STORE_U32, 0u32, ap0, TY_UNIT);
    let lp = pr(&tp, OP_MEM_LOAD, pp, 4u32, TY_U32);
    let r10 = expect_forall_bound_bad(&tp, qp, cp, cp, lp, last); if r10 != 0u32 { return 100u32 + r10; }
    0u32
}

fn case_forall_object_elided_linked_and_contiguous(last: Words) -> U32 {
    let t1 = InstructionTape::new();
    let q1 = pr(&t1, OP_PARAM, 60u32, 0u32, TY_U32);
    let c1 = pr(&t1, OP_CONST, 0u32, 0u32, TY_U32);
    let s1 = pr(&t1, OP_OBJECT_FIELD_SLOT, q1, 0u32, TY_U32);
    let s0 = pr(&t1, OP_OBJECT_FIELD_SLOT, c1, s1, TY_U32);
    let el1 = pr(&t1, OP_OBJECT_ELIDED, 2u32, s0, TY_U32);
    let ld1 = pr(&t1, OP_OBJECT_LOAD, el1, 1u32, TY_U32);
    let r1 = expect_forall_bound_bad(&t1, q1, c1, c1, ld1, last);
    if r1 != 0u32 { return 10u32 + r1; }
    let t2 = InstructionTape::new();
    let q2 = pr(&t2, OP_PARAM, 60u32, 0u32, TY_U32);
    let c2 = pr(&t2, OP_CONST, 0u32, 0u32, TY_U32);
    let cs0 = pr(&t2, OP_OBJECT_FIELD_SLOT, c2, 0u32, TY_U32);
    let _ = pr(&t2, OP_OBJECT_FIELD_SLOT, q2, 0u32, TY_U32);
    let el2 = pr(&t2, OP_OBJECT_ELIDED, 2u32, cs0, TY_U32);
    let ld2 = pr(&t2, OP_OBJECT_LOAD, el2, 1u32, TY_U32);
    let r2 = expect_forall_bound_bad(&t2, q2, c2, c2, ld2, last);
    if r2 != 0u32 { return 20u32 + r2; }
    0u32
}

fn case_forall_folded_call_prop5(last: Words) -> U32 {
    let t = InstructionTape::new();
    let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);
    let p0 = pr(&t, OP_PARAM, 0u32, 0u32, TY_USIZE64);
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let fc = tcb_push_row(&t, OP_CALL, 0u32, 0u32, 0u32, 0u32, U32_SIGN_BIT | q60, TY_U32);
    let r1 = expect_forall_bound_bad(&t, q60, c0, c0, fc, last);
    if r1 != 0u32 { return 10u32 + r1; }
    let ld = pr(&t, OP_MEM_LOAD, p0, 4u32, TY_U32);
    let r2 = expect_forall_bound_bad(&t, q60, c0, c0, ld, last);
    if r2 != 0u32 { return 20u32 + r2; }
    0u32
}

fn case_forall_unassigned_opcode_gaps(last: Words) -> U32 {
    let gaps: Array<U32> = [65u32, 141u32, 158u32, 167u32, 177u32, 300u32, 531u32, 675u32];
    var i = 0u32;
    while i < gaps.length {
        let t = InstructionTape::new();
        let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);
        let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
        let g = gaps[i];
        let b = if g == 531u32 { q60 } else { c0 };
        let c = if g == 531u32 { 0u32 } else { q60 };
        let bad = tcb_push_row(&t, g, c0, b, c, 0u32, 0u32, TY_U32);
        let r = expect_forall_bound_bad(&t, q60, c0, c0, bad, last);
        if r != 0u32 { return (i + 1u32) * 10u32 + r; }
        i = i + 1u32;
    }
    0u32
}

fn case_exists_elim_idx_lt_len_truncate(last: Words) -> U32 {
    let t = InstructionTape::new();
    let arr = pr(&t, OP_PARAM, 0u32, 0u32, TY_ARRAY_BASE + 1u32); // 2
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);             // 3
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);                // 4
    let a_sk = pr(&t, OP_ARG_LINK, sk56, 0u32, TY_VOID);          // 5
    let a_tr = pr(&t, OP_ARG_LINK, arr, a_sk, TY_VOID);           // 6
    let _ = pr(&t, OP_RUNTIME_CALL, SVC_ARRAY_TRUNCATE, a_tr, TY_UNIT); // 7
    let a_ln = pr(&t, OP_ARG_LINK, arr, 0u32, TY_VOID);           // 8
    let ln = pr(&t, OP_RUNTIME_CALL, SVC_ARRAY_LEN32, a_ln, TY_U32); // 9
    let cmp = pr(&t, OP_I32_LT_U, c0, ln, TY_BOOL);               // 10
    let br = tcb_push_row(&t, OP_BRANCH, cmp, 12u32, 0u32, 0u32, 0u32, 13u32); // 11
    let bt = pr(&t, OP_BLOCK, 0u32, 0u32, 0u32);                  // 12
    let _ = pr(&t, OP_BLOCK, 0u32, 0u32, 0u32);                   // 13
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fl(&ft, PFACT_IDX_LT_LEN, c0, arr, bt, 0u32, PFACT_SCOPE_ROW);
    let f1 = mk_fl(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f0, TY_U32, PFACT_SCOPE_ROW);
    let f2 = mk_fl(&ft, PFACT_IDX_LT_LEN, sk56, arr, bt, 0u32, PFACT_SCOPE_ROW);
    push_step(&pt, PF_BRANCH_REFINE, f0, U32_MAX, br | U32_SIGN_BIT);
    push_step(&pt, PF_EXISTS_INTRO, f1, f0, f0);
    push_step(&pt, PF_EXISTS_ELIM, f2, f1, U32_MAX);
    let pside: Array<U32> = [];
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    chk_rej(proof_check_tape_certify(&pt, &ft, 0u32, &t, &pside, &err), &err, PCHK_ERR_BAD_BRANCH, 0u32, last)
}

fn case_exists_elim_idx_lt_len_push_mem_dep(last: Words) -> U32 {
    // (a) K_CORE PFACT_IDX_LT_LEN via POB_REQUIRES with SVC_ARRAY_PUSH32(arr, sk56) (no PF_BRANCH_REFINE).
    let t = InstructionTape::new();
    let arr = pr(&t, OP_PARAM, 0u32, 0u32, TY_ARRAY_BASE + 1u32);
    let p1 = pr(&t, OP_PARAM, 1u32, 0u32, TY_U32);
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let a_sk = pr(&t, OP_ARG_LINK, sk56, 0u32, TY_VOID);
    let a_pu = pr(&t, OP_ARG_LINK, arr, a_sk, TY_VOID);
    let _ = pr(&t, OP_RUNTIME_CALL, SVC_ARRAY_PUSH32, a_pu, TY_UNIT);
    let ret_r = pr(&t, OP_RETURN, p1, 0u32, TY_U32);
    let pside: Array<U32> = [
        ret_r, 0u32, 1u32, 0u32,
        0u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 14u32, 0u32, 21u32, 0u32,
        OP_ARG_LINK, arr, 0u32, 0u32, 0u32, 0u32, 0u32,
        OP_RUNTIME_CALL, SVC_ARRAY_LEN32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_LT_U, p1, PSIDE_LOCAL_TAG | 7u32, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_req = mk_fl(&ft, PFACT_REL_EQ, ret_r, 0u32, 0u32, 0u32, PFACT_SCOPE_PARAM);
    let f_idx = mk_fact(&ft, PFACT_IDX_LT_LEN, p1, arr, 0u32, 0u32);
    let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f_idx, TY_U32);
    let f_sk = mk_fact(&ft, PFACT_IDX_LT_LEN, sk56, arr, 0u32, 0u32);
    push_step(&pt, PF_ASSUME_PRE, f_req, U32_MAX, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f_req, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, f_idx, U32_MAX, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex, f_idx, f_idx);
    push_step(&pt, PF_EXISTS_ELIM, f_sk, f_ex, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let r1 = chk_rej(proof_check_tape_certify(&pt, &ft, 1u32, &t, &pside, &err), &err, PCHK_ERR_BAD_QUANT, 4u32, last);
    if r1 != 0u32 { return 10u32 + r1; }
    // (b) Prior K_EXT PFACT_IDX_LT_LEN with has_pside == false and SVC_ARRAY_TRUNCATE(arr, sk56).
    let t2 = InstructionTape::new();
    let arr2 = pr(&t2, OP_PARAM, 0u32, 0u32, TY_ARRAY_BASE + 1u32);
    let c0 = pr(&t2, OP_CONST, 0u32, 0u32, TY_U32);
    let sk2 = pr(&t2, OP_PARAM, 56u32, 0u32, TY_U32);
    let as2 = pr(&t2, OP_ARG_LINK, sk2, 0u32, TY_VOID);
    let at2 = pr(&t2, OP_ARG_LINK, arr2, as2, TY_VOID);
    let _ = pr(&t2, OP_RUNTIME_CALL, SVC_ARRAY_TRUNCATE, at2, TY_UNIT);
    let ft2: Array<U32> = [];
    let pt2: Array<U32> = [];
    let fi = mk_fact(&ft2, PFACT_IDX_LT_LEN, c0, arr2, 0u32, 0u32);
    let fw = mk_fact(&ft2, PFACT_UINTERVAL, c0, 0u32, 0u32, 0u32);
    let fe = mk_fact(&ft2, PFACT_QUANT_EXISTS, 0u32, 0u32, fw, TY_U32);
    let fs = mk_fact(&ft2, PFACT_UINTERVAL, sk2, 0u32, 0u32, 0u32);
    push_step(&pt2, PF_ASSUME_PRE, fi, U32_MAX, U32_MAX);
    push_step(&pt2, PF_CONST, fw, c0, U32_MAX);
    push_step(&pt2, PF_EXISTS_INTRO, fe, fw, fw);
    push_step(&pt2, PF_EXISTS_ELIM, fs, fe, U32_MAX);
    let e2: Array<U32> = [0u32, 0u32];
    let r2 = chk_rej(proof_check_tape(&pt2, &ft2, 0u32, &t2, &e2), &e2, PCHK_ERR_BAD_QUANT, 3u32, last);
    if r2 != 0u32 { return 20u32 + r2; }
    // (c) PF_EXISTS_INTRO on PFACT_IDX_LT_LEN when SVC_ARRAY_PUSH32(arr, q60) is present.
    let t3 = InstructionTape::new();
    let arr3 = pr(&t3, OP_PARAM, 0u32, 0u32, TY_ARRAY_BASE + 1u32);
    let p1c = pr(&t3, OP_PARAM, 1u32, 0u32, TY_U32);
    let q60 = pr(&t3, OP_PARAM, 60u32, 0u32, TY_U32);
    let aq = pr(&t3, OP_ARG_LINK, q60, 0u32, TY_VOID);
    let ap = pr(&t3, OP_ARG_LINK, arr3, aq, TY_VOID);
    let _ = pr(&t3, OP_RUNTIME_CALL, SVC_ARRAY_PUSH32, ap, TY_UNIT);
    let rt3 = pr(&t3, OP_RETURN, p1c, 0u32, TY_U32);
    let ps3: Array<U32> = [
        rt3, 0u32, 1u32, 0u32,
        0u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 14u32, 0u32, 21u32, 0u32,
        OP_ARG_LINK, arr3, 0u32, 0u32, 0u32, 0u32, 0u32,
        OP_RUNTIME_CALL, SVC_ARRAY_LEN32, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_LT_U, p1c, PSIDE_LOCAL_TAG | 7u32, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft3: Array<U32> = [];
    let pt3: Array<U32> = [];
    let fr3 = mk_fl(&ft3, PFACT_REL_EQ, rt3, 0u32, 0u32, 0u32, PFACT_SCOPE_PARAM);
    let fi3 = mk_fact(&ft3, PFACT_IDX_LT_LEN, p1c, arr3, 0u32, 0u32);
    let fe3 = mk_fact(&ft3, PFACT_QUANT_EXISTS, 0u32, 0u32, fi3, TY_U32);
    push_step(&pt3, PF_ASSUME_PRE, fr3, U32_MAX, U32_MAX);
    push_step(&pt3, PF_DISCHARGE, 0u32, fr3, U32_MAX);
    push_step(&pt3, PF_ASSUME_PRE, fi3, U32_MAX, U32_MAX);
    push_step(&pt3, PF_EXISTS_INTRO, fe3, fi3, fi3);
    let e3: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let r3 = chk_rej(proof_check_tape_certify(&pt3, &ft3, 1u32, &t3, &ps3, &e3), &e3, PCHK_ERR_BAD_QUANT, 3u32, last);
    if r3 != 0u32 { return 30u32 + r3; }
    0u32
}

fn case_exists_elim_prior_kext_rel_eq_with_pside(last: Words) -> U32 {
    let t = InstructionTape::new();
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let c1 = pr(&t, OP_CONST, 1u32, 0u32, TY_U32);
    let c0p0 = pr(&t, OP_I32_ADD, c0, c0, TY_U32);
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let ret_r = pr(&t, OP_RETURN, c0, 0u32, TY_U32);
    let pside: Array<U32> = [
        ret_r, 0u32, 1u32, 0u32,
        ret_r, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG, ret_r, 7u32, 0u32,
        OP_I32_EQ, c0, c1, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_ext = mk_fact(&ft, PFACT_REL_EQ, sk56, c1, 0u32, 0u32);
    let f0 = mk_fact(&ft, PFACT_REL_EQ, c0p0, c0, 0u32, 0u32);
    let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f0, TY_U32);
    let f_sk = mk_fact(&ft, PFACT_REL_EQ, sk56, c0, 0u32, 0u32);
    let f_sym = mk_fact(&ft, PFACT_REL_EQ, c0, sk56, 0u32, 0u32);
    let f_bad = mk_fact(&ft, PFACT_REL_EQ, c0, c1, 0u32, 0u32);
    push_step(&pt, PF_ASSUME_PRE, f_ext, U32_MAX, U32_MAX);
    push_step(&pt, PF_RING_CERT, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex, f0, f0);
    push_step(&pt, PF_EXISTS_ELIM, f_sk, f_ex, U32_MAX);
    push_step(&pt, PF_CONG, f_sym, f_sk, U32_MAX);
    push_step(&pt, PF_REL_TRANS, f_bad, f_sym, f_ext);
    push_step(&pt, PF_DISCHARGE, 0u32, f_bad, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    chk_rej(proof_check_tape_certify(&pt, &ft, 1u32, &t, &pside, &err), &err, PCHK_ERR_BAD_QUANT, 3u32, last)
}

fn case_exists_elim_prior_tag_idx_and_kext_quant_body(last: Words) -> U32 {
    let t = InstructionTape::new();
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    // (a) PFACT_TAG_IDX_LT_LEN stores parameter ordinal in `lo`.
    let ft1: Array<U32> = [];
    let pt1: Array<U32> = [];
    let f_tag = mk_fact(&ft1, PFACT_TAG_IDX_LT_LEN, 1u32, 0u32, 56u32, 0u32);
    let fw1 = mk_fact(&ft1, PFACT_UINTERVAL, c0, 0u32, 0u32, 0u32);
    let fe1 = mk_fact(&ft1, PFACT_QUANT_EXISTS, 0u32, 0u32, fw1, TY_U32);
    let fs1 = mk_fact(&ft1, PFACT_UINTERVAL, sk56, 0u32, 0u32, 0u32);
    push_step(&pt1, PF_ASSUME_PRE, f_tag, U32_MAX, U32_MAX);
    push_step(&pt1, PF_CONST, fw1, c0, U32_MAX);
    push_step(&pt1, PF_EXISTS_INTRO, fe1, fw1, fw1);
    push_step(&pt1, PF_EXISTS_ELIM, fs1, fe1, U32_MAX);
    let e1: Array<U32> = [0u32, 0u32];
    let r1 = chk_rej(proof_check_tape(&pt1, &ft1, 0u32, &t, &e1), &e1, PCHK_ERR_BAD_QUANT, 3u32, last);
    if r1 != 0u32 { return 10u32 + r1; }
    // (b) K_EXT PFACT_QUANT_EXISTS whose body_fid is undefined in state_buf and mentions sk56.
    let ft2: Array<U32> = [];
    let pt2: Array<U32> = [];
    let f_undef = mk_fact(&ft2, PFACT_REL_EQ, sk56, c0, 0u32, 0u32);
    let f_kq = mk_fact(&ft2, PFACT_QUANT_EXISTS, 0u32, 0u32, f_undef, TY_U32);
    let fw2 = mk_fact(&ft2, PFACT_UINTERVAL, c0, 0u32, 0u32, 0u32);
    let fe2 = mk_fact(&ft2, PFACT_QUANT_EXISTS, 0u32, 0u32, fw2, TY_U32);
    let fs2 = mk_fact(&ft2, PFACT_UINTERVAL, sk56, 0u32, 0u32, 0u32);
    push_step(&pt2, PF_ASSUME_PRE, f_kq, U32_MAX, U32_MAX);
    push_step(&pt2, PF_CONST, fw2, c0, U32_MAX);
    push_step(&pt2, PF_EXISTS_INTRO, fe2, fw2, fw2);
    push_step(&pt2, PF_EXISTS_ELIM, fs2, fe2, U32_MAX);
    let e2: Array<U32> = [0u32, 0u32];
    let r2 = chk_rej(proof_check_tape(&pt2, &ft2, 0u32, &t, &e2), &e2, PCHK_ERR_BAD_QUANT, 3u32, last);
    if r2 != 0u32 { return 20u32 + r2; }
    0u32
}

fn case_forall_fma_forward_and_invalid_prop3(last: Words) -> U32 {
    // (a) Forward prop_3 = 6 = q60 (fma at row 4 < 6).
    let t1 = InstructionTape::new();
    let c0 = pr(&t1, OP_CONST, 0u32, 0u32, TY_U32);          // 2
    let cf = pr(&t1, OP_CONST, 0u32, 0u32, TY_F32);          // 3
    let fma = tcb_push_row(&t1, OP_F32_FMADD, cf, cf, 6u32, 0u32, 0u32, TY_F32); // 4
    let ri = pr(&t1, OP_I32_REINTERPRET_F32, fma, 0u32, TY_U32); // 5
    let q60 = pr(&t1, OP_PARAM, 60u32, 0u32, TY_U32);        // 6
    let r1 = expect_forall_bound_bad(&t1, q60, c0, c0, ri, last);
    if r1 != 0u32 { return 10u32 + r1; }
    // (b) Invalid prop_3 = 1 (TAPE_UNIT_NODE).
    let t2 = InstructionTape::new();
    let q2 = pr(&t2, OP_PARAM, 60u32, 0u32, TY_U32);
    let c0b = pr(&t2, OP_CONST, 0u32, 0u32, TY_U32);
    let cfb = pr(&t2, OP_CONST, 0u32, 0u32, TY_F32);
    let fma2 = tcb_push_row(&t2, OP_F32_FMADD, cfb, cfb, 1u32, 0u32, 0u32, TY_F32);
    let ri2 = pr(&t2, OP_I32_REINTERPRET_F32, fma2, 0u32, TY_U32);
    let r2 = expect_forall_bound_bad(&t2, q2, c0b, c0b, ri2, last);
    if r2 != 0u32 { return 20u32 + r2; }
    0u32
}

fn case_forall_malformed_zero_opnd_phi_and_cap(last: Words) -> U32 {
    let t = InstructionTape::new();
    let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let zadd = pr(&t, OP_I32_ADD, 0u32, 0u32, TY_U32);
    let r1 = expect_forall_bound_bad(&t, q60, c0, c0, zadd, last);
    if r1 != 0u32 { return 10u32 + r1; }
    let zsel = tcb_push_row(&t, OP_SELECT, c0, c0, 0u32, 0u32, 0u32, TY_U32);
    let r2 = expect_forall_bound_bad(&t, q60, c0, c0, zsel, last);
    if r2 != 0u32 { return 20u32 + r2; }
    // OP_PHI with non-OP_EDGE_MOVE prop_1 (even with a valid incoming OP_EDGE_MOVE).
    let tp = InstructionTape::new();
    let qp = pr(&tp, OP_PARAM, 60u32, 0u32, TY_U32);         // 2
    let cp = pr(&tp, OP_CONST, 0u32, 0u32, TY_U32);          // 3
    let e1 = pr(&tp, OP_EDGE, 0u32, 6u32, 0u32);             // 4
    let _ = tcb_push_row(&tp, OP_EDGE_MOVE, cp, 0u32, 0u32, e1, 0u32, 7u32); // 5
    let bj = pr(&tp, OP_BLOCK, 0u32, 0u32, 0u32);            // 6
    let bad_p1 = pr(&tp, OP_PHI, cp, bj, TY_U32);            // 7
    let r3 = expect_forall_bound_bad(&tp, qp, cp, cp, bad_p1, last);
    if r3 != 0u32 { return 30u32 + r3; }
    // OP_PHI with non-OP_BLOCK owner (prop_2).
    let _ = tcb_push_row(&tp, OP_EDGE_MOVE, cp, 0u32, 0u32, e1, 0u32, 9u32); // 8
    let bad_p2 = pr(&tp, OP_PHI, 0u32, cp, TY_U32);          // 9
    let r4 = expect_forall_bound_bad(&tp, qp, cp, cp, bad_p2, last);
    if r4 != 0u32 { return 40u32 + r4; }
    // Worklist cap = 512 exhaustion on a 520-node OP_I32_ADD chain.
    let tc = InstructionTape::new();
    let qc = pr(&tc, OP_PARAM, 60u32, 0u32, TY_U32);
    let cc = pr(&tc, OP_CONST, 0u32, 0u32, TY_U32);
    var cur = cc;
    var k = 0u32;
    while k < 520u32 {
        cur = pr(&tc, OP_I32_ADD, cur, cc, TY_U32);
        k = k + 1u32;
    }
    let r5 = expect_forall_bound_bad(&tc, qc, cc, cc, cur, last);
    if r5 != 0u32 { return 50u32 + r5; }
    0u32
}

fn case_exists_elim_mini_tape_masks_and_tag(last: Words) -> U32 {
    let t = InstructionTape::new();
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let ret_r = pr(&t, OP_RETURN, c0, 0u32, TY_U32);
    let mops: Array<U32> = [
        OP_VEC_SMIN, OP_VEC_UMAX, OP_VEC_SHUFFLE, OP_VEC_UAVG,
        OP_SCRATCH_MARK, OP_OBJECT_ELIDED, OP_OBJECT_FIELD_SLOT, 300u32
    ];
    var i = 0u32;
    while i < mops.length {
        let mop = mops[i];
        let is_fc = mop == OP_SCRATCH_MARK || mop == OP_OBJECT_ELIDED ||
            mop == OP_OBJECT_FIELD_SLOT || mop == 300u32;
        let mb = if is_fc { c0 } else { PSIDE_PARAM_TAG | 56u32 };
        let mc = if mop == 300u32 { PSIDE_PARAM_TAG | 56u32 } else { 0u32 };
        let ps: Array<U32> = [
            ret_r, 0u32, 1u32, 0u32,
            ret_r, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, ret_r, 14u32, 0u32,
            mop, c0, mb, mc, 0u32, 0u32, TY_U32,
            OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL
        ];
        let r = expect_exists_pside_bad(&t, c0, sk56, &ps, ret_r, last);
        if r != 0u32 { return (i + 1u32) * 10u32 + r; }
        i = i + 1u32;
    }
    // Encoded OP_BOOL_PROOF prop_1 in pside and host-tape OP_SPAN_MAKE(c0, sk56) stay scanned.
    let ts = InstructionTape::new();
    let cs = pr(&ts, OP_CONST, 0u32, 0u32, TY_U32);
    let sks = pr(&ts, OP_PARAM, 56u32, 0u32, TY_U32);
    let sk_cmp = pr(&ts, OP_I32_EQ, sks, cs, TY_BOOL);
    let sp = pr(&ts, OP_SPAN_MAKE, cs, sks, TY_U32);
    let rts = pr(&ts, OP_RETURN, cs, 0u32, TY_U32);
    let ps_bp: Array<U32> = [
        rts, 0u32, 1u32, 0u32,
        rts, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG, rts, 7u32, 0u32,
        OP_BOOL_PROOF, sk_cmp, 0u32, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let rbp = expect_exists_pside_bad(&ts, cs, sks, &ps_bp, rts, last);
    if rbp != 0u32 { return 90u32 + rbp; }
    let ps_sp: Array<U32> = [
        rts, 0u32, 1u32, 0u32,
        rts, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG, rts, 7u32, 0u32,
        OP_I32_EQ, sp, cs, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let rsp = expect_exists_pside_bad(&ts, cs, sks, &ps_sp, rts, last);
    if rsp != 0u32 { return 100u32 + rsp; }
    // Unknown operand tag 0xC000_0000 in POB_WITNESS cond.
    let psw: Array<U32> = [
        ret_r, 0u32, 1u32, 0u32,
        ret_r, POB_WITNESS, 0u32, 0u32, 0xC000_0000u32 | 56u32, ret_r, 0u32, 0u32
    ];
    let rw = expect_exists_pside_bad(&t, c0, sk56, &psw, ret_r, last);
    if rw != 0u32 { return 110u32 + rw; }
    0u32
}

fn case_exists_elim_pob_obtain_and_mini_mem(last: Words) -> U32 {
    let t = InstructionTape::new();
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let ret_r = pr(&t, OP_RETURN, c0, 0u32, TY_U32);
    // (a) POB_OBTAIN already claiming sk56 (lex idx 0).
    let ps1: Array<U32> = [
        ret_r, 0u32, 1u32, 0u32,
        ret_r, POB_OBTAIN, 0u32, 0u32, PSIDE_LOCAL_TAG, ret_r, 7u32, 0u32,
        OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let r1 = expect_exists_pside_bad(&t, c0, sk56, &ps1, ret_r, last);
    if r1 != 0u32 { return 10u32 + r1; }
    // (b) POB_OBTAIN claiming sk57 (lex idx 1) whose mini-tape mentions sk56.
    let ps2: Array<U32> = [
        ret_r, 0u32, 1u32, 0u32,
        ret_r, POB_OBTAIN, 0u32, 0u32, PSIDE_LOCAL_TAG, ret_r, 7u32, 1u32 << PSIDE_LEX_IDX_SHIFT,
        OP_I32_EQ, PSIDE_PARAM_TAG | 56u32, c0, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let r2 = expect_exists_pside_bad(&t, c0, sk56, &ps2, ret_r, last);
    if r2 != 0u32 { return 20u32 + r2; }
    // (c) Mini-tape OP_MEM_LOAD(p0) with host OP_MEM_STORE(p0, sk56).
    let tm = InstructionTape::new();
    let p0 = pr(&tm, OP_PARAM, 0u32, 0u32, TY_USIZE64);
    let cm = pr(&tm, OP_CONST, 0u32, 0u32, TY_U32);
    let skm = pr(&tm, OP_PARAM, 56u32, 0u32, TY_U32);
    let _ = pr(&tm, OP_MEM_STORE, p0, skm, TY_UNIT);
    let rtm = pr(&tm, OP_RETURN, cm, 0u32, TY_U32);
    let ps3: Array<U32> = [
        rtm, 0u32, 1u32, 0u32,
        rtm, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, rtm, 14u32, 0u32,
        OP_MEM_LOAD, p0, 4u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_EQ, PSIDE_LOCAL_TAG, cm, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let r3 = expect_exists_pside_bad(&tm, cm, skm, &ps3, rtm, last);
    if r3 != 0u32 { return 30u32 + r3; }
    // (d)-(e) Mini-tape OP_PROOF_PTR_OK / OP_PROOF_OBJ_SIZE read heap metadata mutated by host OP_CALL(99, sk56).
    let tp = InstructionTape::new();
    let pp0 = pr(&tp, OP_PARAM, 0u32, 0u32, TY_USIZE64);
    let cp0 = pr(&tp, OP_CONST, 0u32, 0u32, TY_U32);
    let cp4 = pr(&tp, OP_CONST, 4u32, 0u32, TY_U32);
    let skp = pr(&tp, OP_PARAM, 56u32, 0u32, TY_U32);
    let a_skp = pr(&tp, OP_ARG_LINK, skp, 0u32, TY_VOID);
    let _ = pr(&tp, OP_CALL, 99u32, a_skp, TY_UNIT);
    let rtp = pr(&tp, OP_RETURN, cp0, 0u32, TY_U32);
    let ps4: Array<U32> = [
        rtp, 0u32, 1u32, 0u32,
        rtp, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG, rtp, 7u32, 0u32,
        OP_PROOF_PTR_OK, pp0, cp4, PTR_OK_READ, 0u32, 0u32, TY_BOOL
    ];
    let r4 = expect_exists_pside_bad(&tp, cp0, skp, &ps4, rtp, last);
    if r4 != 0u32 { return 40u32 + r4; }
    let ps5: Array<U32> = [
        rtp, 0u32, 1u32, 0u32,
        rtp, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, rtp, 14u32, 0u32,
        OP_PROOF_OBJ_SIZE, pp0, 0u32, 0u32, 0u32, 0u32, TY_U32,
        OP_I32_EQ, PSIDE_LOCAL_TAG, cp0, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let r5 = expect_exists_pside_bad(&tp, cp0, skp, &ps5, rtp, last);
    if r5 != 0u32 { return 50u32 + r5; }
    0u32
}

fn case_valid_forall_reflexive_certify(last: Words) -> U32 {
    let t = InstructionTape::new();
    let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);
    let p0 = pr(&t, OP_PARAM, 0u32, 0u32, TY_U32);
    let ret_r = pr(&t, OP_RETURN, p0, 0u32, TY_U32);
    let pside: Array<U32> = [
        ret_r, 0u32, 1u32, 0u32,
        ret_r, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG, ret_r, 7u32, 0u32,
        OP_I32_EQ, p0, p0, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f0 = mk_fact(&ft, PFACT_REL_EQ, q60, q60, 0u32, 0u32);
    let f1 = mk_fact(&ft, PFACT_QUANT_FORALL, 0u32, 0u32, f0, TY_U32);
    let f2 = mk_fact(&ft, PFACT_REL_EQ, p0, p0, 0u32, 0u32);
    push_step(&pt, PF_RING_CERT, f0, U32_MAX, U32_MAX);
    push_step(&pt, PF_FORALL_INTRO, f1, U32_MAX, f0);
    push_step(&pt, PF_FORALL_INST, f2, f1, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f2, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let r = chk_ok(proof_check_tape_certify(&pt, &ft, 1u32, &t, &pside, &err), &err, last);
    if r != 0u32 { return r; }
    if err[4] != 1u32 || err[5] != 0u32 { return 2u32; }
    0u32
}

fn case_valid_forall_bounded_and_unbounded(last: Words) -> U32 {
    let t = InstructionTape::new();
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let c10 = pr(&t, OP_CONST, 10u32, 0u32, TY_U32);
    let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);
    let p0 = pr(&t, OP_PARAM, 0u32, 0u32, TY_U32);
    let c5 = pr(&t, OP_CONST, 5u32, 0u32, TY_U32);
    let p0p5 = pr(&t, OP_I32_ADD, p0, c5, TY_U32);
    let ret_r = pr(&t, OP_RETURN, p0p5, 0u32, TY_U32);
    let pside: Array<U32> = [
        ret_r, 0u32, 1u32, 0u32,
        ret_r, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG, ret_r, 7u32, 0u32,
        OP_I32_LE_U, c0, p0p5, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let fb = mk_fact(&ft, PFACT_UINTERVAL, q60, 0u32, 0u32, U32_MAX);
    let f_fab = mk_fact(&ft, PFACT_QUANT_FORALL, c0, c10, fb, TY_U32);
    let f_c5 = mk_fact(&ft, PFACT_UINTERVAL, c5, 0u32, 5u32, 5u32);
    let f_ib = mk_fact(&ft, PFACT_UINTERVAL, c5, 0u32, 0u32, U32_MAX);
    let f_fau = mk_fact(&ft, PFACT_QUANT_FORALL, 0u32, 0u32, fb, TY_U32);
    let f_iu = mk_fact(&ft, PFACT_UINTERVAL, p0p5, 0u32, 0u32, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, fb, U32_MAX, U32_MAX);
    push_step(&pt, PF_FORALL_INTRO, f_fab, U32_MAX, fb);
    push_step(&pt, PF_CONST, f_c5, c5, U32_MAX);
    push_step(&pt, PF_FORALL_INST, f_ib, f_fab, f_c5);
    push_step(&pt, PF_FORALL_INTRO, f_fau, U32_MAX, fb);
    push_step(&pt, PF_FORALL_INST, f_iu, f_fau, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f_iu, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let r = chk_ok(proof_check_tape_certify(&pt, &ft, 1u32, &t, &pside, &err), &err, last);
    if r != 0u32 { return r; }
    if err[4] != 1u32 || err[5] != 0u32 { return 2u32; }
    0u32
}

fn case_valid_exists_elim_fresh_both_modes(last: Words) -> U32 {
    let t = InstructionTape::new();
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let c5 = pr(&t, OP_CONST, 5u32, 0u32, TY_U32);
    let c10 = pr(&t, OP_CONST, 10u32, 0u32, TY_U32);
    let p0 = pr(&t, OP_PARAM, 0u32, 0u32, TY_U32);
    let rem = pr(&t, OP_I32_REM_U, p0, c10, TY_U32);
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let sk57 = pr(&t, OP_PARAM, 57u32, 0u32, TY_U32);
    let ret_r = pr(&t, OP_RETURN, rem, 0u32, TY_U32);
    let pside: Array<U32> = [
        ret_r, 0u32, 1u32, 0u32,
        ret_r, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG, ret_r, 7u32, 0u32,
        OP_I32_LT_U, rem, c10, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_c5 = mk_fact(&ft, PFACT_UINTERVAL, c5, 0u32, 5u32, 5u32);
    let f_c10 = mk_fact(&ft, PFACT_UINTERVAL, c10, 0u32, 10u32, 10u32);
    let f_w5 = mk_fact(&ft, PFACT_UINTERVAL, c5, 0u32, 0u32, 9u32);
    let f_ex1 = mk_fact(&ft, PFACT_QUANT_EXISTS, c0, c10, f_w5, TY_U32);
    let f_m1 = mk_fact(&ft, PFACT_UINTERVAL, sk56, 0u32, 0u32, 9u32);
    let f_m2 = mk_fact(&ft, PFACT_REL_LT, sk56, c10, 0u32, 0u32);
    let f_rl = mk_fact(&ft, PFACT_REL_LT, rem, c10, 0u32, 0u32);
    let f_ex2 = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f_rl, TY_U32);
    let f_s7 = mk_fact(&ft, PFACT_REL_LT, sk57, c10, 0u32, 0u32);
    push_step(&pt, PF_CONST, f_c5, c5, U32_MAX);
    push_step(&pt, PF_CONST, f_c10, c10, U32_MAX);
    push_step(&pt, PF_WEAKEN, f_w5, f_c5, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex1, f_c5, f_w5);
    push_step(&pt, PF_EXISTS_ELIM, f_m1, f_ex1, U32_MAX);
    push_step(&pt, PF_EXISTS_ELIM, f_m2, f_ex1, U32_MAX);
    push_step(&pt, PF_ARITH_TRANSFER, f_rl, f_c10, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex2, f_rl, f_rl);
    push_step(&pt, PF_EXISTS_ELIM, f_s7, f_ex2, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f_rl, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let r = chk_ok(proof_check_tape_certify(&pt, &ft, 1u32, &t, &pside, &err), &err, last);
    if r != 0u32 { return r; }
    if err[4] != 1u32 || err[5] != 0u32 { return 2u32; }
    0u32
}

fn case_valid_exists_chained_skolems(last: Words) -> U32 {
    let t = InstructionTape::new();
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let c5 = pr(&t, OP_CONST, 5u32, 0u32, TY_U32);
    let c10 = pr(&t, OP_CONST, 10u32, 0u32, TY_U32);
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let skp0 = pr(&t, OP_I32_ADD, sk56, c0, TY_U32);
    let sk57 = pr(&t, OP_PARAM, 57u32, 0u32, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_c5 = mk_fact(&ft, PFACT_UINTERVAL, c5, 0u32, 5u32, 5u32);
    let f_w5 = mk_fact(&ft, PFACT_UINTERVAL, c5, 0u32, 0u32, 9u32);
    let f_ex1 = mk_fact(&ft, PFACT_QUANT_EXISTS, c0, c10, f_w5, TY_U32);
    let f_s6 = mk_fact(&ft, PFACT_UINTERVAL, sk56, 0u32, 0u32, 9u32);
    let f_eq = mk_fact(&ft, PFACT_REL_EQ, skp0, sk56, 0u32, 0u32);
    let f_ex2 = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f_eq, TY_U32);
    let f_s7 = mk_fact(&ft, PFACT_REL_EQ, sk57, sk56, 0u32, 0u32);
    push_step(&pt, PF_CONST, f_c5, c5, U32_MAX);
    push_step(&pt, PF_WEAKEN, f_w5, f_c5, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex1, f_c5, f_w5);
    push_step(&pt, PF_EXISTS_ELIM, f_s6, f_ex1, U32_MAX);
    push_step(&pt, PF_RING_CERT, f_eq, U32_MAX, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex2, f_eq, f_eq);
    push_step(&pt, PF_EXISTS_ELIM, f_s7, f_ex2, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f_s7, U32_MAX);
    let err: Array<U32> = [0u32, 0u32];
    chk_ok(proof_check_tape(&pt, &ft, 1u32, &t, &err), &err, last)
}

fn case_valid_forall_normalized_phi_bound(last: Words) -> U32 {
    let t = InstructionTape::new();
    let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);         // 2
    let p0 = pr(&t, OP_PARAM, 0u32, 0u32, TY_U32);           // 3
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);           // 4
    let c5 = pr(&t, OP_CONST, 5u32, 0u32, TY_U32);           // 5
    let c6 = pr(&t, OP_CONST, 6u32, 0u32, TY_U32);           // 6
    let cmp = pr(&t, OP_I32_EQ, p0, c0, TY_BOOL);            // 7
    let _ = tcb_push_row(&t, OP_BRANCH, cmp, 9u32, 0u32, 0u32, 0u32, 12u32); // 8
    let _ = pr(&t, OP_BLOCK, 0u32, 0u32, 0u32);              // 9
    let e1 = pr(&t, OP_EDGE, 0u32, 15u32, 0u32);             // 10
    let m1 = tcb_push_row(&t, OP_EDGE_MOVE, c5, 0u32, 0u32, e1, 14u32, 16u32); // 11
    let _ = pr(&t, OP_BLOCK, 0u32, 0u32, 0u32);              // 12
    let e2 = pr(&t, OP_EDGE, 0u32, 15u32, 0u32);             // 13
    let _ = tcb_push_row(&t, OP_EDGE_MOVE, c6, 0u32, 0u32, e2, 0u32, 16u32); // 14
    let bj = pr(&t, OP_BLOCK, 0u32, 0u32, 0u32);             // 15
    let phi = pr(&t, OP_PHI, m1, bj, TY_U32);                // 16
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_lo = mk_fact(&ft, PFACT_UINTERVAL, c0, 0u32, 0u32, 0u32);
    let f_b = mk_fact(&ft, PFACT_UINTERVAL, q60, 0u32, 0u32, U32_MAX);
    let f_fa = mk_fact(&ft, PFACT_QUANT_FORALL, c0, phi, f_b, TY_U32);
    push_step(&pt, PF_CONST, f_lo, c0, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, f_b, U32_MAX, U32_MAX);
    push_step(&pt, PF_FORALL_INTRO, f_fa, f_lo, f_b);
    let err: Array<U32> = [0u32, 0u32];
    chk_ok(proof_check_tape(&pt, &ft, 0u32, &t, &err), &err, last)
}

fn case_valid_exists_elim_with_pob_by_bmc(last: Words) -> U32 {
    let t = InstructionTape::new();
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let ret_r = pr(&t, OP_RETURN, c0, 0u32, TY_U32);
    let pside: Array<U32> = [
        ret_r, 0u32, 1u32, 0u32,
        ret_r, POB_BY_BMC, 0u32, 0u32, 256u32, 0u32, 0u32, 0u32
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_bmc = mk_fact(&ft, PFACT_REL_EQ, ret_r, 256u32, 0u32, 1u32);
    let f_w = mk_fact(&ft, PFACT_UINTERVAL, c0, 0u32, 0u32, 0u32);
    let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f_w, TY_U32);
    let f_sk = mk_fact(&ft, PFACT_UINTERVAL, sk56, 0u32, 0u32, 0u32);
    push_step(&pt, PF_BMC_CERT, f_bmc, U32_MAX, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f_bmc, U32_MAX);
    push_step(&pt, PF_CONST, f_w, c0, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex, f_w, f_w);
    push_step(&pt, PF_EXISTS_ELIM, f_sk, f_ex, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    chk_ok(proof_check_tape_certify(&pt, &ft, 1u32, &t, &pside, &err), &err, last)
}

fn case_valid_exists_elim_after_curried_pob_lemma_call(last: Words) -> U32 {
    let t = InstructionTape::new();
    let c5 = pr(&t, OP_CONST, 5u32, 0u32, TY_U32);
    let c8 = pr(&t, OP_CONST, 8u32, 0u32, TY_U32);
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let ret_r = pr(&t, OP_RETURN, c5, 0u32, TY_U32);
    let pside: Array<U32> = [
        10u32, 0u32, 1u32, 33u32,
        ret_r, POB_LEMMA_CALL, 0u32, 0u32, PSIDE_LOCAL_TAG | 14u32, ret_r, 21u32, 0u32,
        OP_ARG_LINK, c8, 0u32, 0u32, 0u32, 0u32, 0u32,
        OP_ARG_LINK, c5, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, 0u32,
        OP_CALL, 77u32, PSIDE_LOCAL_TAG | 7u32, 0u32, 0u32, 0u32, TY_UNIT,
        77u32, 2u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 20u32, PFACT_SCOPE_LEMMA | (2u32 << 16),
        77u32, 0u32, PFACT_UINTERVAL, 0u32, 0u32, 0u32, 10u32, PFACT_SCOPE_LEMMA_REQ,
        77u32, 1u32, PFACT_UINTERVAL, 1u32, 0u32, 0u32, 10u32, PFACT_SCOPE_LEMMA_REQ
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_c5 = mk_fact(&ft, PFACT_UINTERVAL, c5, 0u32, 5u32, 5u32);
    let f_c8 = mk_fact(&ft, PFACT_UINTERVAL, c8, 0u32, 8u32, 8u32);
    let f_pre = mk_fact(&ft, PFACT_LEMMA_PRE, U32_SIGN_BIT | 0u32, 0u32, 1u32, 0u32);
    let f_res = mk_fact(&ft, PFACT_UINTERVAL, c5, 0u32, 0u32, 20u32);
    let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f_c5, TY_U32);
    let f_sk = mk_fact(&ft, PFACT_UINTERVAL, sk56, 0u32, 5u32, 5u32);
    push_step(&pt, PF_CONST, f_c5, c5, U32_MAX);
    push_step(&pt, PF_CONST, f_c8, c8, U32_MAX);
    push_step(&pt, PF_LEMMA_INST, f_pre, U32_SIGN_BIT | 0u32, 0u32 | (f_c5 << 16));
    push_step(&pt, PF_LEMMA_INST, f_res, f_pre, 0x8000u32 | f_c8);
    push_step(&pt, PF_EXISTS_INTRO, f_ex, f_c5, f_c5);
    push_step(&pt, PF_EXISTS_ELIM, f_sk, f_ex, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f_res, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let r = chk_ok(proof_check_tape_certify(&pt, &ft, 1u32, &t, &pside, &err), &err, last);
    if r != 0u32 { return r; }
    if err[3] != 0u32 || err[4] != 1u32 { return 2u32; }
    0u32
}

fn case_valid_forall_packed_load_not_store(last: Words) -> U32 {
    let t = InstructionTape::new();
    let q60 = pr(&t, OP_PARAM, 60u32, 0u32, TY_U32);
    let p0 = pr(&t, OP_PARAM, 0u32, 0u32, TY_USIZE64);
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let aq = pr(&t, OP_ARG_LINK, q60, 0u32, TY_VOID);
    let _ = pr(&t, OP_PACKED_LOAD_U32, 0u32, aq, TY_U32);
    let ld = pr(&t, OP_MEM_LOAD, p0, 4u32, TY_U32);
    let cf = pr(&t, OP_CONST, 0u32, 0u32, TY_F32);
    let fma = tcb_push_row(&t, OP_F32_FMADD, cf, cf, 0u32, 0u32, 0u32, TY_F32);
    let ri = pr(&t, OP_I32_REINTERPRET_F32, fma, 0u32, TY_U32);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_c0 = mk_fact(&ft, PFACT_UINTERVAL, c0, 0u32, 0u32, 0u32);
    let f_b = mk_fact(&ft, PFACT_UINTERVAL, q60, 0u32, 0u32, U32_MAX);
    let f_fa1 = mk_fact(&ft, PFACT_QUANT_FORALL, c0, ld, f_b, TY_U32);
    let f_fa2 = mk_fact(&ft, PFACT_QUANT_FORALL, c0, ri, f_b, TY_U32);
    push_step(&pt, PF_CONST, f_c0, c0, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, f_b, U32_MAX, U32_MAX);
    push_step(&pt, PF_FORALL_INTRO, f_fa1, f_c0, f_b);
    push_step(&pt, PF_FORALL_INTRO, f_fa2, f_c0, f_b);
    let err: Array<U32> = [0u32, 0u32];
    chk_ok(proof_check_tape(&pt, &ft, 0u32, &t, &err), &err, last)
}

fn case_valid_exists_elim_unrelated_branch_and_obtain(last: Words) -> U32 {
    let t = InstructionTape::new();
    let p0 = pr(&t, OP_PARAM, 0u32, 0u32, TY_U32);           // 2
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);           // 3
    let c10 = pr(&t, OP_CONST, 10u32, 0u32, TY_U32);         // 4
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);        // 5
    let cmp = pr(&t, OP_I32_LT_U, p0, c10, TY_BOOL);         // 6
    let br = tcb_push_row(&t, OP_BRANCH, cmp, 8u32, 0u32, 0u32, 0u32, 10u32); // 7
    let bt = pr(&t, OP_BLOCK, 0u32, 0u32, 0u32);             // 8
    let ret_t = pr(&t, OP_RETURN, c0, 0u32, TY_U32);         // 9
    let _ = pr(&t, OP_BLOCK, 0u32, 0u32, 0u32);              // 10
    let _ = pr(&t, OP_RETURN, c0, 0u32, TY_U32);             // 11
    let pside: Array<U32> = [
        ret_t, 0u32, 3u32, 0u32,
        0u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG, 0u32, 7u32, 0u32,
        OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL,
        ret_t, POB_OBTAIN, 0u32, 0u32, PSIDE_LOCAL_TAG, ret_t, 7u32, 1u32 << PSIDE_LEX_IDX_SHIFT,
        OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL,
        ret_t, POB_RETURNS, 0u32, 0u32, PSIDE_LOCAL_TAG, ret_t, 7u32, 0u32,
        OP_I32_EQ, PSIDE_PARAM_TAG | PSIDE_RET_BINDER_ORD, c0, 0u32, 0u32, 0u32, TY_BOOL
    ];
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_req = mk_fl(&ft, PFACT_REL_EQ, ret_t, 0u32, 0u32, 0u32, PFACT_SCOPE_PARAM);
    let f_obt = mk_fl(&ft, PFACT_REL_EQ, ret_t, 1u32, 0u32, 2u32, PFACT_SCOPE_ROW);
    let f_br = mk_fl(&ft, PFACT_UINTERVAL, p0, bt, 0u32, 9u32, PFACT_SCOPE_ROW);
    let f_tag = mk_fact(&ft, PFACT_TAG_IDX_LT_LEN, 1u32, 0u32, 0u32, 0u32);
    let f_c0 = mk_fact(&ft, PFACT_UINTERVAL, c0, 0u32, 0u32, 0u32);
    let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f_c0, TY_U32);
    let f_sk = mk_fact(&ft, PFACT_UINTERVAL, sk56, 0u32, 0u32, 0u32);
    push_step(&pt, PF_ASSUME_PRE, f_req, U32_MAX, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f_req, U32_MAX);
    push_step(&pt, PF_ARITH_TRANSFER, f_obt, U32_MAX, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 1u32, f_obt, U32_MAX);
    push_step(&pt, PF_BRANCH_REFINE, f_br, U32_MAX, br | U32_SIGN_BIT);
    push_step(&pt, PF_ASSUME_PRE, f_tag, U32_MAX, U32_MAX);
    push_step(&pt, PF_CONST, f_c0, c0, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex, f_c0, f_c0);
    push_step(&pt, PF_EXISTS_ELIM, f_sk, f_ex, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 2u32, f_c0, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    chk_ok(proof_check_tape_certify(&pt, &ft, 3u32, &t, &pside, &err), &err, last)
}

fn run_valid_req_exists_elim(
    t: &InstructionTape,
    pside: Words,
    p0_c0: U64,
    sk_ret: U64,
    lo_hi: U64,
    last: Words
) -> U32 {
    let p0 = u32_low(p0_c0);
    let c0 = u32_high(p0_c0);
    let sk56 = u32_low(sk_ret);
    let ret_r = u32_high(sk_ret);
    let ft: Array<U32> = [];
    let pt: Array<U32> = [];
    let f_req = mk_fl(&ft, PFACT_REL_EQ, ret_r, 0u32, 0u32, 0u32, PFACT_SCOPE_PARAM);
    let f_p0 = mk_fact(&ft, PFACT_UINTERVAL, p0, 0u32, u32_low(lo_hi), u32_high(lo_hi));
    let f_w = mk_fact(&ft, PFACT_UINTERVAL, c0, 0u32, 0u32, 0u32);
    let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f_w, TY_U32);
    let f_sk = mk_fact(&ft, PFACT_UINTERVAL, sk56, 0u32, 0u32, 0u32);
    push_step(&pt, PF_ASSUME_PRE, f_req, U32_MAX, U32_MAX);
    push_step(&pt, PF_DISCHARGE, 0u32, f_req, U32_MAX);
    push_step(&pt, PF_ASSUME_PRE, f_p0, U32_MAX, U32_MAX);
    push_step(&pt, PF_CONST, f_w, c0, U32_MAX);
    push_step(&pt, PF_EXISTS_INTRO, f_ex, f_w, f_w);
    push_step(&pt, PF_EXISTS_ELIM, f_sk, f_ex, U32_MAX);
    let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
    let r = chk_ok(proof_check_tape_certify(&pt, &ft, 1u32, t, pside, &err), &err, last);
    if r != 0u32 { return r; }
    if err[2] != 4u32 {
        last[0] = err[2];
        last[1] = err[3];
        return 2u32;
    }
    0u32
}

fn case_valid_exists_elim_pside_phi_and_metadata(last: Words) -> U32 {
    let t = InstructionTape::new();
    let p0 = pr(&t, OP_PARAM, 0u32, 0u32, TY_U32);           // 2
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);           // 3
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);        // 4
    let ret_r = pr(&t, OP_RETURN, c0, 0u32, TY_U32);         // 5
    // (a) K_CORE 2-arm && OP_PHI POB_REQUIRES (p0 > 0 && p0 < 10) with OP_RANGE_FACT / OP_RANGE_SCOPE.
    let phi_meta: Array<U32> = [OP_RANGE_FACT, OP_RANGE_SCOPE];
    var i = 0u32;
    while i < phi_meta.length {
        let lt = PSIDE_LOCAL_TAG;
        let ps: Array<U32> = [
            ret_r, 0u32, 1u32, 0u32,
            0u32, POB_REQUIRES, 0u32, 0u32, lt | 98u32, 0u32, 105u32, 0u32,
            OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
            OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
            OP_CONST, 0u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL,
            OP_I32_GT_U, PSIDE_PARAM_TAG, lt, 0u32, 0u32, 0u32, TY_BOOL,
            OP_BRANCH, lt | 21u32, lt | 35u32, 0u32, 0u32, 0u32, lt | 70u32,
            OP_BLOCK, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32,
            phi_meta[i], 999u32, sk56, 0u32, 0u32, 0u32, 0u32,
            OP_I32_LT_U, PSIDE_PARAM_TAG, lt | 7u32, 0u32, 0u32, 0u32, TY_BOOL,
            OP_EDGE, 0u32, lt | 91u32, lt | 63u32, 0u32, 0u32, 0u32,
            OP_EDGE_MOVE, lt | 49u32, 0u32, 0u32, lt | 56u32, lt | 84u32, lt | 98u32,
            OP_BLOCK, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32,
            OP_EDGE, 0u32, lt | 91u32, lt | 84u32, 0u32, 0u32, 0u32,
            OP_EDGE_MOVE, lt | 14u32, 0u32, 0u32, lt | 77u32, 0u32, lt | 98u32,
            OP_BLOCK, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32,
            OP_PHI, lt | 63u32, lt | 91u32, 0u32, 0u32, 0u32, TY_BOOL
        ];
        let r = run_valid_req_exists_elim(&t, &ps, u32_pair(p0, c0), u32_pair(sk56, ret_r), u32_pair(1u32, 9u32), last);
        if r != 0u32 { return (i + 1u32) * 10u32 + r; }
        i = i + 1u32;
    }
    // (b) Remaining no-op frontend metadata opcodes (plus frontend-dead OP_SPAN_MAKE) with unencoded words.
    let meta_ops: Array<U32> = [
        OP_TAG_FACT, OP_MUTABLE_SNAPSHOT, OP_LOOP_CONTEXT,
        OP_PATTERN_STATE, OP_PATTERN_BINDING, OP_PATTERN_SLOT,
        OP_PLANNER_BARRIER, OP_GENERIC_BINDINGS, OP_GENERIC_ALIAS,
        OP_BINDING, OP_DEBUG, OP_TOMBSTONE, OP_SPAN_MAKE
    ];
    var j = 0u32;
    while j < meta_ops.length {
        let psm: Array<U32> = [
            ret_r, 0u32, 1u32, 0u32,
            0u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, 0u32, 14u32, 0u32,
            meta_ops[j], 999u32, sk56, 0u32, 0u32, 0u32, 0u32,
            OP_CONST, 1u32, 0u32, 0u32, 0u32, 0u32, TY_BOOL
        ];
        let ft: Array<U32> = [];
        let pt: Array<U32> = [];
        let f_req = mk_fl(&ft, PFACT_REL_EQ, ret_r, 0u32, 0u32, 0u32, PFACT_SCOPE_PARAM);
        let f_w = mk_fact(&ft, PFACT_UINTERVAL, c0, 0u32, 0u32, 0u32);
        let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f_w, TY_U32);
        let f_sk = mk_fact(&ft, PFACT_UINTERVAL, sk56, 0u32, 0u32, 0u32);
        push_step(&pt, PF_ASSUME_PRE, f_req, U32_MAX, U32_MAX);
        push_step(&pt, PF_DISCHARGE, 0u32, f_req, U32_MAX);
        push_step(&pt, PF_CONST, f_w, c0, U32_MAX);
        push_step(&pt, PF_EXISTS_INTRO, f_ex, f_w, f_w);
        push_step(&pt, PF_EXISTS_ELIM, f_sk, f_ex, U32_MAX);
        let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
        let rm = chk_ok(proof_check_tape_certify(&pt, &ft, 1u32, &t, &psm, &err), &err, last);
        if rm != 0u32 { return (j + 3u32) * 10u32 + rm; }
        if err[2] != 3u32 { return (j + 3u32) * 10u32 + 2u32; }
        j = j + 1u32;
    }
    0u32
}

fn case_valid_exists_elim_pside_unencoded_bool_proof(last: Words) -> U32 {
    let t = InstructionTape::new();
    let p0 = pr(&t, OP_PARAM, 0u32, 0u32, TY_U32);           // 2
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);           // 3
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);        // 4
    let ret_r = pr(&t, OP_RETURN, c0, 0u32, TY_U32);         // 5
    if sk56 != 4u32 { return 99u32; }
    let p2s: Array<U32> = [999u32, 4u32, 0u32, 0u32];
    let p3s: Array<U32> = [0u32, 0u32, 999u32, 4u32];
    let p4s: Array<U32> = [0u32, 0u32, 1u32, 1u32];
    var i = 0u32;
    while i < p2s.length {
        let ps: Array<U32> = [
            ret_r, 0u32, 1u32, 0u32,
            0u32, POB_REQUIRES, 0u32, 0u32, PSIDE_LOCAL_TAG | 14u32, 0u32, 21u32, 0u32,
            OP_CONST, 10u32, 0u32, 0u32, 0u32, 0u32, TY_U32,
            OP_I32_LT_U, PSIDE_PARAM_TAG, PSIDE_LOCAL_TAG, 0u32, 0u32, 0u32, TY_BOOL,
            OP_BOOL_PROOF, PSIDE_LOCAL_TAG | 7u32, p2s[i], p3s[i], p4s[i], 0u32, TY_BOOL
        ];
        let r = run_valid_req_exists_elim(&t, &ps, u32_pair(p0, c0), u32_pair(sk56, ret_r), u32_pair(0u32, 9u32), last);
        if r != 0u32 { return (i + 1u32) * 10u32 + r; }
        i = i + 1u32;
    }
    0u32
}

fn case_valid_call_unencoded_pside_and_homed_prop5(last: Words) -> U32 {
    // (a) Unencoded pside OP_CALL prop_5 folded-call hints, plus OP_PROOF_PTR_OK/OBJ_SIZE with unrelated host call.
    let t = InstructionTape::new();
    let p0 = pr(&t, OP_PARAM, 0u32, 0u32, TY_USIZE64);
    let c0 = pr(&t, OP_CONST, 0u32, 0u32, TY_U32);
    let c4 = pr(&t, OP_CONST, 4u32, 0u32, TY_U32);
    let sk56 = pr(&t, OP_PARAM, 56u32, 0u32, TY_U32);
    let a_p0 = pr(&t, OP_ARG_LINK, p0, 0u32, TY_VOID);
    let _ = pr(&t, OP_CALL, 99u32, a_p0, TY_UNIT);
    let ret_r = pr(&t, OP_RETURN, c0, 0u32, TY_U32);
    let hints: Array<U32> = [U32_SIGN_BIT | 999u32, U32_SIGN_BIT | sk56];
    var i = 0u32;
    while i < hints.length {
        let ps: Array<U32> = [
            ret_r, 0u32, 2u32, 0u32,
            ret_r, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, ret_r, 14u32, 0u32,
            OP_CALL, 77u32, 0u32, 0u32, 0u32, hints[i], TY_U32,
            OP_PROOF_PTR_OK, p0, c4, PTR_OK_READ, 0u32, 0u32, TY_BOOL,
            ret_r, POB_PROVE, 0u32, 0u32, PSIDE_LOCAL_TAG | 7u32, ret_r, 14u32, 0u32,
            OP_PROOF_OBJ_SIZE, p0, 0u32, 0u32, 0u32, 0u32, TY_U32,
            OP_I32_EQ, PSIDE_LOCAL_TAG, c0, 0u32, 0u32, 0u32, TY_BOOL
        ];
        let ft: Array<U32> = [];
        let pt: Array<U32> = [];
        let f_w = mk_fact(&ft, PFACT_UINTERVAL, c0, 0u32, 0u32, 0u32);
        let f_ex = mk_fact(&ft, PFACT_QUANT_EXISTS, 0u32, 0u32, f_w, TY_U32);
        let f_sk = mk_fact(&ft, PFACT_UINTERVAL, sk56, 0u32, 0u32, 0u32);
        let f_ph0 = mk_fl(&ft, PFACT_REL_EQ, ret_r, 0u32, 0u32, 0u32, PFACT_SCOPE_ROW);
        let f_ph1 = mk_fl(&ft, PFACT_REL_EQ, ret_r, 1u32, 0u32, 0u32, PFACT_SCOPE_ROW);
        push_step(&pt, PF_CONST, f_w, c0, U32_MAX);
        push_step(&pt, PF_EXISTS_INTRO, f_ex, f_w, f_w);
        push_step(&pt, PF_EXISTS_ELIM, f_sk, f_ex, U32_MAX);
        push_step(&pt, PF_ARITH_TRANSFER, f_ph0, U32_MAX, U32_MAX);
        push_step(&pt, PF_DISCHARGE, 0u32, f_ph0, U32_MAX);
        push_step(&pt, PF_ARITH_TRANSFER, f_ph1, U32_MAX, U32_MAX);
        push_step(&pt, PF_DISCHARGE, 1u32, f_ph1, U32_MAX);
        let err: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32];
        let r = chk_ok(proof_check_tape_certify(&pt, &ft, 2u32, &t, &ps, &err), &err, last);
        if r != 0u32 { return (i + 1u32) * 10u32 + r; }
        i = i + 1u32;
    }
    // (b) Host-tape post-homing float (HOME_CALL_XMM_TAG) and vector (TY_VEC_FIRST) OP_CALL prop_5 tags.
    let th = InstructionTape::new();
    let q60 = pr(&th, OP_PARAM, 60u32, 0u32, TY_U32);
    let ph0 = pr(&th, OP_PARAM, 0u32, 0u32, TY_USIZE64);
    let ch0 = pr(&th, OP_CONST, 0u32, 0u32, TY_U32);
    let _ = tcb_push_row(&th, OP_CALL, 0u32, 0u32, 0u32, 0u32, HOME_CALL_XMM_TAG | q60, TY_F64);
    let _ = tcb_push_row(&th, OP_CALL, 0u32, 0u32, 0u32, 0u32, U32_SIGN_BIT | q60, TY_VEC_FIRST);
    let ld = pr(&th, OP_MEM_LOAD, ph0, 4u32, TY_U32);
    let fth: Array<U32> = [];
    let pth: Array<U32> = [];
    let fh_c0 = mk_fact(&fth, PFACT_UINTERVAL, ch0, 0u32, 0u32, 0u32);
    let fh_b = mk_fact(&fth, PFACT_UINTERVAL, q60, 0u32, 0u32, U32_MAX);
    let fh_fa = mk_fact(&fth, PFACT_QUANT_FORALL, ch0, ld, fh_b, TY_U32);
    push_step(&pth, PF_CONST, fh_c0, ch0, U32_MAX);
    push_step(&pth, PF_ASSUME_PRE, fh_b, U32_MAX, U32_MAX);
    push_step(&pth, PF_FORALL_INTRO, fh_fa, fh_c0, fh_b);
    let errh: Array<U32> = [0u32, 0u32];
    let rh = chk_ok(proof_check_tape(&pth, &fth, 0u32, &th, &errh), &errh, last);
    if rh != 0u32 { return 30u32 + rh; }
    0u32
}

export fn main() -> U32 {
    let w: Array<U64> = [];
    let _ = qt_writer_init(&w, 2u32, 1u32, 4096u32);
    let last: Array<U32> = [0u32, 0u32];
    var fails = 0u32;
""" + dispatch + """
    let _ = qt_writer_flush(&w);
    if fails > 255u32 { return 255u32; }
    fails
}
"""
    harness = tmp / "tcb_forged_quantifier_soundness.dew"
    harness.write_text(_TCB_HARNESS_PREAMBLE + body, encoding="utf-8")
    out_bin = tmp / "tcb_forged_quantifier_soundness"
    res = run(
        [
            str(dew_cli),
            "build",
            "--compiler",
            str(compiler),
            "--no-auto-stdlib",
            "-o",
            str(out_bin),
            *_TCB_PROOF_CHECK_SOURCES,
            str(harness),
        ],
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"Quantifier soundness TCB harness build failed (rc={res.returncode}):\n"
            f"{res.stdout}{res.stderr}"
        )
    ex = run([str(out_bin)], check=False)
    if ex.returncode != 0:
        details = []
        for line in ex.stdout.splitlines():
            parts = line.split()
            if len(parts) == 5 and parts[0] == "F":
                cid = int(parts[1])
                cname = all_cases[cid] if 0 <= cid < len(all_cases) else f"case_{cid}"
                details.append(f"  - {cname}: rc={parts[2]} err=[{parts[3]}, {parts[4]}]")
            else:
                details.append(f"  {line}")
        raise RuntimeError(
            f"Quantifier soundness TCB test failed ({ex.returncode}/{len(all_cases)} failed):\n"
            + "\n".join(details)
            + (f"\nstderr:\n{ex.stderr}" if ex.stderr else "")
        )
    # End-to-end `--prove-strict` and `--prove` positive regressions guarding `pdrv_emit_branch_arm_refine`
    # against `pchk_branch_mentions_pseudo` across Dew `obtain` lemmas and `>= 33`-param C99 functions.
    wide33_params = ", ".join(f"unsigned p{i}" for i in range(33))
    e2e_cases = [
        (
            "obtain_if_before_helper.dew",
            """lemma helper(x: U32) {
    prove x == x
}

lemma obtain_if_before_helper(n: U32, xs: &Array<U32>) {
    requires exists(k: U32 in 1u32..10u32, k < n)
    if xs.length > 0u32 {
        prove n == n
    }
    obtain(w: U32, hw) = exists(k: U32 in 1u32..10u32, k < n)
    helper(w);
    prove w < n
}

export fn main() -> U32 {
    returns(r => r == 0u32)
    0u32
}
""",
        ),
        (
            "obtain_if_after_helper.dew",
            """lemma helper(x: U32) {
    prove x == x
}

lemma obtain_if_after_helper(n: U32, i: U32, xs: &Array<U32>) {
    requires exists(k: U32 in 1u32..10u32, k < n)
    obtain(w: U32, hw) = exists(k: U32 in 1u32..10u32, k < n)
    helper(w);
    if xs.length > 0u32 {
        prove w < n
    }
    if i < xs.length {
        prove w < n
    }
    if xs.length > i {
        prove w < n
    }
    prove w < n
}

export fn main() -> U32 {
    returns(r => r == 0u32)
    0u32
}
""",
        ),
        (
            "obtain_onehop_branch.dew",
            """lemma obtain_onehop_branch(n: U32) {
    requires exists(k: U32 in 1u32..10u32, k < n)
    obtain(w: U32, hw) = exists(k: U32 in 1u32..10u32, k < n)
    let y = w + 1u32;
    if y < 5u32 {
        prove w < n
    }
    prove w < n
}

export fn main() -> U32 {
    returns(r => r == 0u32)
    0u32
}
""",
        ),
        (
            "obtain_direct_branch.dew",
            """lemma obtain_direct_branch(n: U32) {
    requires exists(k: U32 in 1u32..10u32, k < n)
    obtain(w: U32, hw) = exists(k: U32 in 1u32..10u32, k < n)
    if w < 5u32 {
        prove w < n
    }
    prove w < n
}

export fn main() -> U32 {
    returns(r => r == 0u32)
    0u32
}
""",
        ),
        (
            "c_wide33_branch_32.c",
            f"""void __CPROVER_assert(int cond, const char *msg);
unsigned wide33_branch_32({wide33_params}) {{
    __CPROVER_assert(p0 == p0, "ok");
    if (p32 + 1u < 10u) {{
        return p0;
    }}
    return p1;
}}
""",
        ),
        (
            "c_wide33_branch_64.c",
            f"""void __CPROVER_assert(int cond, const char *msg);
unsigned wide33_branch_64({wide33_params}) {{
    __CPROVER_assert(p0 == p0, "ok");
    unsigned long long y64 = (unsigned long long)p32 + 1ULL;
    if (y64 < 10ULL) {{
        return p0;
    }}
    return p1;
}}
""",
        ),
        (
            "c_wide33_mem_call.c",
            f"""void __CPROVER_assert(int cond, const char *msg);
static unsigned g_sink = 0u;
static void sink_u32(unsigned v) {{
    __CPROVER_assert(v == v, "ok");
    g_sink = v;
}}
unsigned wide33_mem_call({wide33_params}) {{
    __CPROVER_assert(p0 == p0, "ok");
    sink_u32(p32);
    if (g_sink > 0u) {{
        return p0;
    }}
    return p1;
}}
""",
        ),
    ]
    e2e_failures = []
    for fname, src in e2e_cases:
        fpath = tmp / f"e2e_qt_{fname}"
        fpath.write_text(src, encoding="utf-8")
        for mode_flags in (["--prove-only", "--prove-strict"], ["--prove"]):
            er = subprocess.run(
                [str(compiler), "--target=x86_64", "--os=linux", *mode_flags, str(fpath)],
                cwd=ROOT,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                check=False,
            )
            if er.returncode != 0:
                err_txt = er.stderr.decode("utf-8", "replace").strip()
                e2e_failures.append(
                    f"  - {fname} ({' '.join(mode_flags)}): rc={er.returncode}\n    {err_txt}"
                )
    if e2e_failures:
        raise RuntimeError(
            f"End-to-end quantifier/pseudo-param branch refinement regressions failed "
            f"({len(e2e_failures)}/{len(e2e_cases) * 2} failed):\n" + "\n".join(e2e_failures)
        )
    print(
        f"  [ok] adversarial quantifier/Skolem TCB tests passed "
        f"({len(all_cases)}/{len(all_cases)}: {len(neg_cases)} negative, {len(pos_cases)} positive; "
        f"{len(e2e_cases)}/{len(e2e_cases)} end-to-end branch-refine regressions x2 modes)"
    )


def check_b07_prove_call_requires_regressions(compiler: Path, dew_cli: Path, tmp: Path) -> None:
    reg_dir = tmp / "b07_prove_call_requires"
    reg_dir.mkdir(exist_ok=True)

    pos_def = (
        "fn positive(x: U32) -> U32 {\n"
        "    requires x > 0u32\n"
        "    returns(v => v > 0u32)\n"
        "    x\n"
        "}\n"
    )
    bounded_def = (
        "fn bounded(x: U32) -> U32 {\n"
        "    requires x >= 2u32 && x <= 10u32\n"
        "    returns(v => v >= 1u32 && v <= 9u32)\n"
        "    x - 1u32\n"
        "}\n"
    )
    spec_def = (
        "spec fn pos_spec(x: U32) -> U32 {\n"
        "    requires x > 0u32\n"
        "    x + 1u32\n"
        "}\n"
    )
    ghost_def = (
        "fn ghost_req(idx: U32, target: U32) -> U32 {\n"
        "    requires idx > target\n"
        "    returns(r => r == idx - 1u32)\n"
        "    idx - 1u32\n"
        "}\n"
    )
    req_zero_def = (
        "fn req_zero(x: U32) -> U32 {\n"
        "    requires x == 0u32\n"
        "    returns(v => v == 0u32)\n"
        "    x\n"
        "}\n"
        "fn id_u32(x: U32) -> U32 {\n"
        "    returns(v => v == x)\n"
        "    x\n"
        "}\n"
        "lemma sink(v: U32) {\n"
        "    prove v == v\n"
        "}\n"
    )
    req_zero_u8_def = (
        "fn req_zero_u8(x: U8) -> U8 {\n"
        "    requires x == 0u8\n"
        "    returns(v => v == 0u8)\n"
        "    x\n"
        "}\n"
    )
    req_zero_u16_def = (
        "fn req_zero_u16(x: U16) -> U16 {\n"
        "    requires x == 0u16\n"
        "    returns(v => v == 0u16)\n"
        "    x\n"
        "}\n"
    )
    arr_defs = (
        "fn get_elem(a: &Array<U32>, i: U32) -> U32 {\n"
        "    requires i < a.length\n"
        "    prove i < a.length\n"
        "    a[i]\n"
        "}\n"
        "fn need_nonempty(a: &Array<U32>) -> U32 {\n"
        "    requires a.length >= 1u32\n"
        "    prove a.length >= 1u32\n"
        "    a.length\n"
        "}\n"
        "fn need_at_most_two(a: &Array<U32>) -> U32 {\n"
        "    requires a.length <= 2u32\n"
        "    prove a.length <= 2u32\n"
        "    a.length\n"
        "}\n"
    )
    math_def = (
        "spec fn pos_math(n: MathInt) -> MathInt {\n"
        "    requires n > MathInt::from(0i32)\n"
        "    n\n"
        "}\n"
    )
    generic_def = (
        "fn gpos<T>(x: U32, t: T) -> U32 {\n"
        "    requires x > 0u32\n"
        "    returns(v => v > 0u32)\n"
        "    let _ = t;\n"
        "    x\n"
        "}\n"
        "spec fn gpos_spec<T>(x: U32, t: T) -> U32 {\n"
        "    requires x > 0u32\n"
        "    let _ = t;\n"
        "    x\n"
        "}\n"
    )
    method_def = (
        "struct BoxU { v: U32; }\n"
        "fn BoxU::add_pos(self: BoxU, d: U32) -> U32 {\n"
        "    requires d > 0u32\n"
        "    prove d > 0u32\n"
        "    self.v + d\n"
        "}\n"
    )
    deep_chain = "".join(
        f"pub fn c{i}() -> U32 {{ prove true; c{i + 1}() }}\n" for i in range(31)
    ) + (
        "pub fn c31() -> U32 {\n"
        "    proof { let _ = positive(0u32); }\n"
        "    prove true\n"
        "    1u32\n"
        "}\n"
    ) + pos_def
    fwd_inner_outer = (
        "fn outer(y: U32) -> U32 {\n"
        "    requires y >= 1u32\n"
        "    returns(v => v >= 1u32)\n"
        "    y\n"
        "}\n"
        "fn inner(x: U32) -> U32 {\n"
        "    returns(v => v >= 1u32)\n"
        "    if x == 0u32 { 1u32 } else { x }\n"
        "}\n"
    )
    fwd_fillers = "".join(
        f"pub fn filler_{i}(z: U32) -> U32 {{ returns(v => v == z); z }}\n" for i in range(10)
    )

    neg_cases: list[tuple[str, str, bool]] = [
        (
            "fn_prove_zero",
            pos_def + "pub fn caller() -> U32 {\n    prove positive(0u32) == 0u32\n    1u32\n}\n",
            True,
        ),
        (
            "fn_prove_zero_nonstrict",
            pos_def + "pub fn caller() -> U32 {\n    prove positive(0u32) == 0u32\n    1u32\n}\n",
            False,
        ),
        (
            "proof_unit_zero",
            pos_def + 'proof "bad_unit" {\n    prove positive(0u32) == 0u32\n}\n',
            True,
        ),
        (
            "proof_block_let_used_zero",
            pos_def + "pub fn caller() -> U32 {\n    proof {\n        let z = positive(0u32);\n        prove z == 0u32\n    }\n    1u32\n}\n",
            True,
        ),
        (
            "proof_block_let_bare_zero",
            pos_def + "pub fn caller() -> U32 {\n    proof {\n        let _ = positive(0u32);\n    }\n    prove true\n    1u32\n}\n",
            True,
        ),
        (
            "tautology_or_true_zero",
            pos_def + "pub fn caller() -> U32 {\n    prove positive(0u32) == 0u32 || true\n    1u32\n}\n",
            True,
        ),
        (
            "contradiction_smuggle_zero",
            pos_def + "pub fn smuggle() -> U32 {\n    prove positive(0u32) > 0u32\n    prove 1u32 == 2u32\n    0u32\n}\n",
            True,
        ),
        (
            "bmc_missing_lower_bound",
            pos_def + "lemma bmc_bad(x: U32) {\n    requires x <= 5u32\n    prove positive(x) == x\n    by bmc(10)\n}\n",
            True,
        ),
        (
            "implication_unguarded_zero",
            pos_def + "lemma imp_bad(x: U32) {\n    requires x <= 5u32\n    prove (x >= 0u32) ==> (positive(x) == x)\n    by bmc(10)\n}\n",
            True,
        ),
        (
            "symbolic_spec_missing_req",
            spec_def + "lemma sym_bad(x: U32) {\n    requires x < 100u32\n    prove pos_spec(x) == x + 1u32\n}\n",
            True,
        ),
        (
            "spec_body_call_missing_req",
            pos_def + "spec fn bad_wrap(x: U32) -> U32 {\n    positive(x)\n}\n",
            True,
        ),
        (
            "requires_bad_order",
            pos_def + "pub fn bad_req(x: U32) -> U32 {\n    requires positive(x) == x && x > 0u32\n    prove true\n    x\n}\n",
            True,
        ),
        (
            "returns_call_zero",
            pos_def + "pub fn bad_ret() -> U32 {\n    returns(v => v == positive(0u32) || true)\n    1u32\n}\n",
            True,
        ),
        (
            "returns_unit_call_zero",
            pos_def + "pub fn bad_unit_ret() -> Unit {\n    returns(_v => positive(0u32) == 0u32 || true)\n}\n",
            True,
        ),
        (
            "invariant_call_zero",
            pos_def + (
                "pub fn bad_inv() -> U32 {\n"
                "    var i = 0u32;\n"
                "    while i < 5u32 {\n"
                "        invariant positive(0u32) == 0u32 || i <= 5u32\n"
                "        decreases 5u32 - i\n"
                "        i = i + 1u32;\n"
                "    }\n"
                "    i\n"
                "}\n"
            ),
            True,
        ),
        (
            "decreases_call_zero",
            pos_def + (
                "pub fn bad_dec() -> U32 {\n"
                "    var i = 0u32;\n"
                "    while i < 5u32 {\n"
                "        invariant i <= 5u32\n"
                "        decreases (5u32 - i) + (positive(0u32) * 0u32)\n"
                "        i = i + 1u32;\n"
                "    }\n"
                "    i\n"
                "}\n"
            ),
            True,
        ),
        (
            "assume_call_zero",
            pos_def + "pub fn bad_assume() -> U32 {\n    assume positive(0u32) == 0u32\n    1u32\n}\n",
            False,
        ),
        (
            "by_cases_call_zero",
            pos_def + "pub fn bad_cases() -> U32 {\n    prove true\n    by cases(positive(0u32) == 0u32)\n    1u32\n}\n",
            True,
        ),
        (
            "calc_call_zero",
            pos_def + 'proof "bad_calc" {\n    calc {\n        positive(0u32)\n        == 0u32\n    }\n}\n',
            True,
        ),
        (
            "witness_call_zero",
            pos_def + 'proof "bad_wit" {\n    witness 0u32\n    witness positive(0u32)\n    prove exists(k: U32, k == 0u32)\n}\n',
            True,
        ),
        (
            "lemma_arg_call_zero",
            pos_def + (
                "lemma use_val(v: U32) {\n"
                "    prove v == v\n"
                "}\n"
                "pub fn bad_lcall() -> U32 {\n"
                "    proof { use_val(positive(0u32)) }\n"
                "    prove true\n"
                "    1u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "forall_call_zero",
            pos_def + 'proof "bad_fa" {\n    prove forall(i: U32 in 0u32..5u32, positive(i) >= 0u32)\n}\n',
            True,
        ),
        (
            "nested_concrete_violates_outer_req",
            bounded_def + 'proof "bad_nested" {\n    prove bounded(bounded(2u32)) == 0u32\n}\n',
            True,
        ),
        (
            "ghost_param_req_violated",
            ghost_def + 'proof "bad_ghost" {\n    prove ghost_req(1u32, 1u32) == 0u32\n}\n',
            True,
        ),
        # Trailing `proof { let ... }` phase-ordering (recursive, mutual, forward, deep-31, generic).
        (
            "let_self_rec_fn",
            "pub recursive fn f(x: U32) -> U32 {\n"
            "    requires x > 0u32\n"
            "    returns(v => v > 0u32)\n"
            "    proof { let _ = f(0u32); }\n"
            "    x\n"
            "}\n",
            True,
        ),
        (
            "let_have_self_rec_fn",
            "pub recursive fn f(x: U32) -> U32 {\n"
            "    requires x > 0u32\n"
            "    returns(v => v > 0u32)\n"
            "    proof { have h: true { let _ = f(0u32); } }\n"
            "    x\n"
            "}\n",
            True,
        ),
        (
            "let_rec_spec_fn",
            "recursive spec fn s(x: U32) -> U32 {\n"
            "    requires x > 0u32\n"
            "    decreases x\n"
            "    proof { let _ = s(0u32); }\n"
            "    x\n"
            "}\n",
            True,
        ),
        (
            "let_fwd_rec_fn",
            "pub fn caller() -> U32 {\n"
            "    proof { let _ = rec_pos(0u32); }\n"
            "    prove true\n"
            "    1u32\n"
            "}\n"
            "pub recursive fn rec_pos(x: U32) -> U32 {\n"
            "    requires x > 0u32\n"
            "    returns(v => v > 0u32)\n"
            "    decreases x\n"
            "    x\n"
            "}\n",
            True,
        ),
        (
            "let_mutual_rec_fn",
            "pub recursive fn ma(x: U32) -> U32 {\n"
            "    requires x > 0u32\n"
            "    returns(v => v >= 0u32)\n"
            "    if x == 1u32 { 1u32 } else { mb(x - 1u32) }\n"
            "}\n"
            "pub recursive fn mb(x: U32) -> U32 {\n"
            "    proof { let _ = ma(0u32); }\n"
            "    prove true\n"
            "    x\n"
            "}\n",
            True,
        ),
        (
            "let_deep_31_fwd_chain",
            deep_chain,
            True,
        ),
        (
            "let_generic_trailing_zero",
            generic_def + "pub fn caller() -> U32 {\n    proof { let _ = gpos(0u32, 1u32); }\n    prove true\n    1u32\n}\n",
            True,
        ),
        # `signed_less` (`OP_I32_LT_S`) on `TY_U32` values with bit 31 set.
        (
            "signed_less_u32_high_range",
            pos_def + (
                "lemma bad_sless(a: U32) {\n"
                "    requires a >= 0x8000_0000u32 && a <= 0x8000_0005u32\n"
                "    prove signed_less(a, 0u32) ==> (positive(0u32) == 0u32)\n"
                "    by bmc(10)\n"
                "}\n"
            ),
            True,
        ),
        (
            "signed_less_u32_max",
            pos_def + (
                "lemma bad_sless_eq(a: U32) {\n"
                "    requires a == 0xFFFF_FFFFu32\n"
                "    prove !signed_less(a, 0u32) || positive(0u32) == 0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "signed_less_u32_host_let",
            pos_def + (
                "pub fn bad_sless_let(a: U32) -> U32 {\n"
                "    requires a == 0xFFFF_FFFFu32\n"
                "    let c = signed_less(a, 0u32);\n"
                "    prove c ==> (positive(0u32) == 0u32)\n"
                "    1u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "signed_less_u32_host_if",
            pos_def + (
                "pub fn bad_sless_if(a: U32) -> U32 {\n"
                "    requires a == 0xFFFF_FFFFu32\n"
                "    if signed_less(a, 0u32) {\n"
                "        prove positive(0u32) == 0u32\n"
                "    }\n"
                "    1u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "signed_less_u32_requires_seed",
            "fn need_small(x: U32) -> U32 {\n"
            "    requires x < 5u32\n"
            "    returns(v => v < 5u32)\n"
            "    x\n"
            "}\n"
            "pub fn bad_sless_seed(a: U32) -> U32 {\n"
            "    requires signed_less(a, 5u32)\n"
            "    prove need_small(a) >= 0u32\n"
            "    1u32\n"
            "}\n",
            True,
        ),
        (
            "signed_less_u32_phi_join",
            "fn need_small(x: U32) -> U32 {\n"
            "    requires x < 5u32\n"
            "    returns(v => v < 5u32)\n"
            "    x\n"
            "}\n"
            "pub fn bad_sless_phi(a: U32) -> U32 {\n"
            "    let y = if signed_less(a, 5u32) { a } else { 0u32 };\n"
            "    prove need_small(y) >= 0u32\n"
            "    y\n"
            "}\n",
            True,
        ),
        # Narrow unsigned integer shifts (shift counts masked by `bits - 1`).
        (
            "u8_shr_8_zero_req",
            req_zero_u8_def + "pub fn caller(x: U8) -> U32 {\n    prove req_zero_u8(x >> 8u8) == x\n    1u32\n}\n",
            True,
        ),
        (
            "u8_shr_9_zero_req",
            req_zero_u8_def + "pub fn caller(x: U8) -> U32 {\n    requires x == 255u8\n    prove req_zero_u8(x >> 9u8) == 127u8\n    1u32\n}\n",
            True,
        ),
        (
            "u8_shl_8_zero_req",
            req_zero_u8_def + "pub fn caller(x: U8) -> U32 {\n    requires x == 1u8\n    prove req_zero_u8(x << 8u8) == 1u8\n    1u32\n}\n",
            True,
        ),
        (
            "u8_shr_8_branch_prune",
            pos_def + (
                "pub fn caller(x: U8) -> U32 {\n"
                "    requires x == 255u8\n"
                "    prove (if (x >> 8u8) != 0u8 { positive(0u32) } else { 1u32 }) == 0u32\n"
                "    1u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "u16_shr_16_zero_req",
            req_zero_u16_def + "pub fn caller(x: U16) -> U32 {\n    requires x == 65535u16\n    prove req_zero_u16(x >> 16u16) == 65535u16\n    1u32\n}\n",
            True,
        ),
        (
            "u8_shr_8_lemma_arg",
            "lemma req_zero_lem(v: U8) {\n    requires v == 0u8\n    prove v == 0u8\n}\n"
            "pub fn caller(x: U8) -> U32 {\n    proof { req_zero_lem(x >> 8u8) }\n    prove true\n    1u32\n}\n",
            True,
        ),
        # `obtain` body and Skolem uses in `POB_LEMMA_CALL`, `POB_WITNESS`, and trailing `proof { let }`.
        (
            "obtain_body_call_zero",
            pos_def + (
                "pub fn bad_obt() -> U32 {\n"
                "    proof {\n"
                "        witness 0u32;\n"
                "        obtain(w: U32, hw) = exists(k: U32 in 0u32..2u32, positive(k) >= 0u32);\n"
                "        let _ = w;\n"
                "    }\n"
                "    prove true\n"
                "    1u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "skolem_lemma_call_singleton",
            req_zero_def + (
                "pub fn bad_sk_lc() -> U32 {\n"
                "    proof {\n"
                "        witness 5u32;\n"
                "        obtain(w: U32, hw) = exists(k: U32 in 5u32..6u32, k == 5u32);\n"
                "        sink(req_zero(w));\n"
                "    }\n"
                "    prove true\n"
                "    1u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "skolem_lemma_call_range",
            req_zero_def + (
                "pub fn bad_sk_lcr() -> U32 {\n"
                "    proof {\n"
                "        witness 5u32;\n"
                "        obtain(w: U32, hw) = exists(k: U32 in 0u32..10u32, k >= 0u32);\n"
                "        sink(req_zero(w));\n"
                "    }\n"
                "    prove true\n"
                "    1u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "skolem_witness_id",
            req_zero_def + (
                "pub fn bad_sk_wit() -> U32 {\n"
                "    proof {\n"
                "        witness 5u32;\n"
                "        obtain(w: U32, hw) = exists(k: U32 in 5u32..6u32, k == 5u32);\n"
                "        witness req_zero(id_u32(w));\n"
                "    }\n"
                "    prove true\n"
                "    1u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "skolem_witness_range",
            req_zero_def + (
                "pub fn bad_sk_witr() -> U32 {\n"
                "    proof {\n"
                "        witness 5u32;\n"
                "        obtain(w: U32, hw) = exists(k: U32 in 0u32..10u32, k >= 0u32);\n"
                "        witness req_zero(w);\n"
                "    }\n"
                "    prove true\n"
                "    1u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "skolem_trailing_let_id",
            req_zero_def + (
                "pub fn bad_sk_let() -> U32 {\n"
                "    proof {\n"
                "        witness 5u32;\n"
                "        obtain(w: U32, hw) = exists(k: U32 in 5u32..6u32, k == 5u32);\n"
                "        let _ = req_zero(id_u32(w));\n"
                "    }\n"
                "    prove true\n"
                "    1u32\n"
                "}\n"
            ),
            True,
        ),
        # Loop-body array-length mutations and inductive backedge phi checks.
        (
            "inv_arr_truncate_idx",
            arr_defs + (
                "pub fn bad_inv_trunc(a: &Array<U32>, idx: U32) -> U32 {\n"
                "    if idx < a.length {\n"
                "        var k = 0u32;\n"
                "        while k < 2u32 {\n"
                "            invariant get_elem(a, idx) >= 0u32\n"
                "            decreases 2u32 - k\n"
                "            let _ = a.truncate(0u32);\n"
                "            k = k + 1u32;\n"
                "        }\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "dec_arr_truncate_idx",
            arr_defs + (
                "pub fn bad_dec_trunc(a: &Array<U32>, idx: U32) -> U32 {\n"
                "    if idx < a.length {\n"
                "        var k = 0u32;\n"
                "        while k < 2u32 {\n"
                "            invariant k <= 2u32\n"
                "            decreases (2u32 - k) + (get_elem(a, idx) * 0u32)\n"
                "            let _ = a.truncate(0u32);\n"
                "            k = k + 1u32;\n"
                "        }\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "inv_arr_truncate_min_len",
            arr_defs + (
                "pub fn bad_inv_min(a: &Array<U32>) -> U32 {\n"
                "    if a.length >= 1u32 {\n"
                "        var k = 0u32;\n"
                "        while k < 2u32 {\n"
                "            invariant need_nonempty(a) >= 0u32\n"
                "            decreases 2u32 - k\n"
                "            let _ = a.truncate(0u32);\n"
                "            k = k + 1u32;\n"
                "        }\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "inv_arr_push_max_len",
            arr_defs + (
                "pub fn bad_inv_max(a: &Array<U32>) -> U32 {\n"
                "    if a.length <= 2u32 {\n"
                "        var k = 0u32;\n"
                "        while k < 2u32 {\n"
                "            invariant need_at_most_two(a) >= 0u32\n"
                "            decreases 2u32 - k\n"
                "            a.push(1u32);\n"
                "            k = k + 1u32;\n"
                "        }\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "inv_outer_loop_truncate",
            arr_defs + (
                "pub fn bad_outer_trunc(a: &Array<U32>, idx: U32) -> U32 {\n"
                "    if idx < a.length {\n"
                "        var o = 0u32;\n"
                "        while o < 2u32 {\n"
                "            invariant o <= 2u32\n"
                "            decreases 2u32 - o\n"
                "            var k = 0u32;\n"
                "            while k < 2u32 {\n"
                "                invariant get_elem(a, idx) >= 0u32\n"
                "                decreases 2u32 - k\n"
                "                k = k + 1u32;\n"
                "            }\n"
                "            let _ = a.truncate(0u32);\n"
                "            o = o + 1u32;\n"
                "        }\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "inv_loop_phi_dec_zero",
            pos_def + (
                "pub fn bad_phi_dec() -> U32 {\n"
                "    var k = 1u32;\n"
                "    while k > 0u32 {\n"
                "        invariant positive(k) >= 0u32\n"
                "        decreases k\n"
                "        k = k - 1u32;\n"
                "    }\n"
                "    k\n"
                "}\n"
            ),
            True,
        ),
        # Short-circuit, `match`, `have`, generics, struct methods, and `MathInt`.
        (
            "short_circuit_lhs_and_false",
            pos_def + "pub fn caller() -> U32 {\n    prove !(positive(0u32) == 0u32 && false)\n    1u32\n}\n",
            True,
        ),
        (
            "short_circuit_true_and_rhs",
            pos_def + "pub fn caller() -> U32 {\n    prove true && positive(0u32) == 0u32\n    1u32\n}\n",
            True,
        ),
        (
            "short_circuit_false_or_rhs",
            pos_def + "pub fn caller() -> U32 {\n    prove false || positive(0u32) == 0u32\n    1u32\n}\n",
            True,
        ),
        (
            "match_arm_call_zero",
            pos_def + (
                "enum Choice { A; B; }\n"
                "pub fn caller(c: Choice) -> U32 {\n"
                "    prove (match c { Choice::A => positive(0u32); Choice::B => 1u32; }) >= 0u32\n"
                "    1u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "have_cond_call_zero",
            pos_def + "pub fn caller() -> U32 {\n    proof {\n        have h: positive(0u32) == 0u32;\n        prove true\n    }\n    1u32\n}\n",
            True,
        ),
        (
            "generic_fn_call_zero",
            generic_def + "pub fn caller() -> U32 {\n    prove gpos(0u32, 7u32) >= 0u32\n    1u32\n}\n",
            True,
        ),
        (
            "generic_spec_call_zero",
            generic_def + "pub fn caller() -> U32 {\n    prove gpos_spec(0u32, 7u32) >= 0u32\n    1u32\n}\n",
            True,
        ),
        (
            "struct_method_call_zero",
            method_def + "pub fn caller() -> U32 {\n    prove (BoxU::{ v: 1u32; }).add_pos(0u32) == 1u32\n    1u32\n}\n",
            True,
        ),
        (
            "math_int_call_zero",
            math_def + 'proof "bad_math" {\n    prove pos_math(MathInt::from(0i32)) == MathInt::from(0i32)\n}\n',
            True,
        ),
        (
            "math_int_lit_zero",
            "spec fn pos_math(n: MathInt) -> MathInt { requires n > 0; n }\n"
            'proof "bad_math_lit" {\n    prove pos_math(0) == 0\n}\n',
            True,
        ),
        (
            "math_int_from_param_neg",
            math_def + (
                "lemma bad_math_p(x: U32) {\n"
                "    requires x < 100u32\n"
                "    proof { let _ = pos_math(MathInt::from(x)); }\n"
                "    prove true\n"
                "}\n"
            ),
            True,
        ),
        (
            "spec_fn_let_unused_total_leaf",
            pos_def + (
                "spec fn bypass_spec_let(x: U32) -> U32 {\n"
                "    let _ = positive(0u32);\n"
                "    x\n"
                "}\n"
                "pub fn caller(x: U32) -> U32 {\n"
                "    prove x == x\n"
                "    x\n"
                "}\n"
            ),
            True,
        ),
        (
            "spec_fn_mul_zero_total_leaf",
            pos_def + (
                "spec fn bypass_spec_mul_zero(x: U32) -> U32 {\n"
                "    (positive(0u32) * 0u32) + x\n"
                "}\n"
                "pub fn caller(x: U32) -> U32 {\n"
                "    prove x == x\n"
                "    x\n"
                "}\n"
            ),
            True,
        ),
        (
            "exec_fn_let_unused_total_leaf",
            pos_def + (
                "pub fn bypass_exec_let() -> U32 {\n"
                "    let _ = positive(0u32);\n"
                "    prove true\n"
                "    1u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "exec_fn_mul_zero_total_leaf",
            pos_def + (
                "pub fn bypass_exec_mul_zero(x: U32) -> U32 {\n"
                "    prove x == x\n"
                "    (positive(0u32) * 0u32) + x\n"
                "}\n"
            ),
            True,
        ),
        (
            "dec_store_leak_arr_lex",
            pos_def + (
                "pub recursive fn bad_dec_store_leak(n: U32, a: &Array<U32>) -> U32 {\n"
                "    requires a.length > 0u32\n"
                "    decreases (n, positive(a[0u32]))\n"
                "    if n > 0u32 && a.length > 0u32 {\n"
                "        return bad_dec_store_leak(n - 1u32, a);\n"
                "    }\n"
                "    a[0u32] = 5u32;\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "dec_store_leak_arr_zero_self",
            pos_def + (
                "pub recursive fn bad_dec_zero_self(a: &Array<U32>) -> U32 {\n"
                "    requires a.length > 0u32\n"
                "    decreases positive(a[0u32])\n"
                "    a[0u32] = 5u32;\n"
                "    1u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "dec_store_leak_struct_field",
            pos_def + (
                "struct BoxV { mut v: U32; }\n"
                "pub recursive fn bad_dec_struct(b: &BoxV) -> U32 {\n"
                "    decreases positive(b.v)\n"
                "    b.v = 5u32;\n"
                "    1u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "hash_i8_prove_req_bypass",
            pos_def + (
                "pub fn bad_hash_i8_guard(z: I8) -> U32 {\n"
                "    requires z == 1i8\n"
                "    prove (if Hash::hash(z * -1i8) == 11043459352990295854u64 { 1u32 } else { positive(0u32) }) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_returns_arr_elem_mut",
            pos_def + (
                "pub fn bad_old_ret(a: &Array<U32>) -> U32 {\n"
                "    requires a.length >= 1u32 && a[0u32] == 0u32\n"
                "    returns(v => v == 0u32 && old(positive(a[0u32])) >= 0u32)\n"
                "    a[0u32] = 5u32;\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_prove_arr_push",
            pos_def + (
                "pub fn bad_old_push(a: &Array<U32>) -> U32 {\n"
                "    requires a.length == 0u32\n"
                "    a.push(1u32);\n"
                "    if a.length >= 1u32 {\n"
                "        prove old(positive(a.length)) >= 0u32\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_prove_branch_prune",
            pos_def + (
                "pub fn bad_old_branch(a: &Array<U32>) -> U32 {\n"
                "    requires a.length == 0u32\n"
                "    a.push(1u32);\n"
                "    if a.length >= 1u32 {\n"
                "        prove old(if a.length == 0u32 { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_prove_proof_unit_branch",
            (
                "lemma helper_u() { prove true }\n"
                "pub fn bad_old_unit_branch(a: &Array<U32>) -> U32 {\n"
                "    requires a.length == 0u32\n"
                "    a.push(1u32);\n"
                "    if a.length >= 1u32 {\n"
                "        prove old(if a.length == 0u32 { helper_u(); 1u32 } else { 1u32 }) >= 0u32\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_prove_mutated_local",
            pos_def + (
                "pub fn bad_old_local() -> U32 {\n"
                "    var x = 0u32;\n"
                "    x = 5u32;\n"
                "    prove old(positive(x)) >= 0u32\n"
                "    x\n"
                "}\n"
            ),
            True,
        ),
        (
            "proof_unit_call_in_prove",
            (
                "lemma helper_u() { prove true }\n"
                "pub fn bad_unit_in_prove() -> U32 {\n"
                "    prove (if true { helper_u(); 1u32 } else { 0u32 }) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "sret_pub_str_neg",
            (
                "pub fn prefix_nonempty(s: String, n: U32) -> String {\n"
                "    requires n > 0u32\n"
                "    prove n > 0u32\n"
                "    s\n"
                "}\n"
                "pub fn bad_prefix(s: String) -> U32 {\n"
                "    prove prefix_nonempty(s, 0u32).len >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "sret_big_struct_returns_neg",
            (
                "struct Big { a: U32; b: U32; c: U32; d: U32; e: U32; }\n"
                "fn mk_big(x: U32) -> Big {\n"
                "    requires x > 0u32\n"
                "    prove x > 0u32\n"
                "    Big::{ a: x; b: x; c: x; d: x; e: x; }\n"
                "}\n"
                "pub fn bad_big_ret(x: U32, y: U32, z: U32) -> U32 {\n"
                "    returns(v => mk_big(v).a >= 0u32)\n"
                "    let _ = x + y + z;\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "sret_big_struct_inv_neg",
            (
                "struct Big { a: U32; b: U32; c: U32; d: U32; e: U32; }\n"
                "fn mk_big(x: U32) -> Big {\n"
                "    requires x > 0u32\n"
                "    prove x > 0u32\n"
                "    Big::{ a: x; b: x; c: x; d: x; e: x; }\n"
                "}\n"
                "pub fn bad_big_inv(x: U32, y: U32, z: U32) -> U32 {\n"
                "    let _ = x + y + z;\n"
                "    var i = 0u32;\n"
                "    while i < 2u32 {\n"
                "        invariant i <= 2u32 && mk_big(i).a >= 0u32\n"
                "        decreases 2u32 - i\n"
                "        i = i + 1u32;\n"
                "    }\n"
                "    i\n"
                "}\n"
            ),
            True,
        ),
        (
            "sret_large_enum_neg",
            (
                "enum BigE { A(U64, U64, U64, U64); B; }\n"
                "fn mk_bige(n: U32) -> BigE {\n"
                "    requires n > 0u32\n"
                "    prove n > 0u32\n"
                "    BigE::B\n"
                "}\n"
                "pub fn bad_bige(n: U32, y: U32, z: U32) -> U32 {\n"
                "    let _ = n + y + z;\n"
                "    prove (match mk_bige(0u32) { BigE::A(_, _, _, _) => 1u32; BigE::B => 2u32; }) >= 1u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "loop_backedge_push_unreach_bypass",
            pos_def + (
                "pub fn bad_loop_push(a: &Array<U32>) -> U32 {\n"
                "    if a.length >= 1u32 { return 0u32; }\n"
                "    a.push(1u32);\n"
                "    if a.length >= 1u32 {\n"
                "        var k = 1u32;\n"
                "        while k > 0u32 {\n"
                "            invariant positive(k) >= 0u32\n"
                "            decreases k\n"
                "            k = k - 1u32;\n"
                "        }\n"
                "        return 42u32;\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "loop_backedge_truncate_unreach_bypass",
            pos_def + (
                "pub fn bad_loop_trunc(a: &Array<U32>) -> U32 {\n"
                "    if a.length == 0u32 { return 0u32; }\n"
                "    let _ = a.truncate(0u32);\n"
                "    if a.length == 0u32 {\n"
                "        var k = 1u32;\n"
                "        while k > 0u32 {\n"
                "            invariant positive(k) >= 0u32\n"
                "            decreases k\n"
                "            k = k - 1u32;\n"
                "        }\n"
                "        return 42u32;\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "loop_backedge_symbolic_n_push_bypass",
            pos_def + (
                "pub fn bad_loop_sym_push(a: &Array<U32>, n: U32) -> U32 {\n"
                "    if a.length >= n { return 0u32; }\n"
                "    a.push(1u32);\n"
                "    if a.length >= n {\n"
                "        var k = 1u32;\n"
                "        while k > 0u32 {\n"
                "            invariant positive(k) >= 0u32\n"
                "            decreases k\n"
                "            k = k - 1u32;\n"
                "        }\n"
                "        return 42u32;\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "loop_backedge_header_cond_push_bypass",
            pos_def + (
                "pub fn bad_loop_hdr_push(a: &Array<U32>) -> U32 {\n"
                "    if a.length >= 1u32 { return 0u32; }\n"
                "    a.push(1u32);\n"
                "    var k = 1u32;\n"
                "    while a.length >= 1u32 && k > 0u32 {\n"
                "        invariant positive(k) >= 0u32\n"
                "        decreases k\n"
                "        k = k - 1u32;\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "loop_backedge_decreases_push_bypass",
            pos_def + (
                "pub fn bad_loop_dec_push(a: &Array<U32>) -> U32 {\n"
                "    if a.length >= 1u32 { return 0u32; }\n"
                "    a.push(1u32);\n"
                "    if a.length >= 1u32 {\n"
                "        var k = 1u32;\n"
                "        while k > 0u32 {\n"
                "            invariant k <= 1u32\n"
                "            decreases k + (positive(k) * 0u32)\n"
                "            k = k - 1u32;\n"
                "        }\n"
                "        return 42u32;\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "loop_backedge_proof_unit_push_bypass",
            (
                "lemma u() { prove true }\n"
                "pub fn bad_loop_unit_push(a: &Array<U32>) -> U32 {\n"
                "    if a.length >= 1u32 { return 0u32; }\n"
                "    a.push(1u32);\n"
                "    if a.length >= 1u32 {\n"
                "        var k = 1u32;\n"
                "        while k > 0u32 {\n"
                "            invariant if k == 0u32 { u(); true } else { true }\n"
                "            decreases k\n"
                "            k = k - 1u32;\n"
                "        }\n"
                "        return 42u32;\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "quant_nonempty_0_2_neg",
            pos_def + (
                "pub fn bad_quant_0_2() -> U32 {\n"
                "    prove forall(i: U32 in 0u32..2u32, positive(i) >= 0u32)\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "quant_exists_nonempty_0_2_neg",
            pos_def + (
                "pub fn bad_exists_0_2() -> U32 {\n"
                "    prove exists(i: U32 in 0u32..2u32, positive(i) >= 0u32)\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "quant_sym_undecided_0_n_neg",
            pos_def + (
                "pub fn bad_quant_0_n(n: U32) -> U32 {\n"
                "    prove forall(i: U32 in 0u32..n, positive(i) >= 0u32)\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "quant_sym_undecided_a_b_neg",
            pos_def + (
                "pub fn bad_quant_a_b(a: U32, b: U32) -> U32 {\n"
                "    requires a <= 1u32\n"
                "    requires b <= 2u32\n"
                "    prove forall(i: U32 in a..b, positive(i) >= 0u32)\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "quant_empty_bad_lo_bound_neg",
            pos_def + (
                "pub fn bad_quant_lo() -> U32 {\n"
                "    prove forall(i: U32 in positive(0u32)..0u32, true)\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "quant_empty_bad_hi_bound_neg",
            pos_def + (
                "pub fn bad_quant_hi() -> U32 {\n"
                "    prove forall(i: U32 in 1u32..positive(0u32), true)\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "quant_exists_bad_lo_bound_neg",
            pos_def + (
                "pub fn bad_exists_lo() -> U32 {\n"
                "    prove !exists(i: U32 in positive(0u32)..0u32, true)\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "quant_seq_empty_then_bad_neg",
            pos_def + (
                "pub fn bad_quant_seq() -> U32 {\n"
                "    prove forall(i: U32 in 1u32..1u32, positive(i) >= 0u32) &&\n"
                "          forall(j: U32 in 0u32..2u32, positive(j) >= 0u32)\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_const_zero_neg",
            pos_def + (
                "pub fn bad_old_zero() -> U32 {\n"
                "    prove old(positive(0u32)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_nested_const_zero_neg",
            pos_def + (
                "pub fn bad_old_nested_zero() -> U32 {\n"
                "    prove old(positive(positive(0u32))) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_add_pos_const_and_param_neg",
            (
                "fn add_pos(a: U32, b: U32) -> U32 {\n"
                "    requires a > 0u32 && b > 0u32\n"
                "    returns(v => v >= 2u32)\n"
                "    if a <= 4294967295u32 - b { a + b } else { 2u32 }\n"
                "}\n"
                "pub fn bad_old_add_pos(x: U32) -> U32 {\n"
                "    requires x > 0u32\n"
                "    prove old(add_pos(1u32, x)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_mut_local_var_neg",
            pos_def + (
                "pub fn bad_old_mut_var() -> U32 {\n"
                "    var x: U32 = 0u32;\n"
                "    x = 1u32;\n"
                "    prove old(positive(x)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_mut_local_guard_neg",
            pos_def + (
                "pub fn bad_old_mut_guard() -> U32 {\n"
                "    var x: U32 = 0u32;\n"
                "    x = 1u32;\n"
                "    if x > 0u32 {\n"
                "        prove old(positive(x)) >= 0u32\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_mut_local_fold_add0_neg",
            pos_def + (
                "pub fn bad_old_mut_fold() -> U32 {\n"
                "    var x: U32 = 0u32;\n"
                "    x = 1u32;\n"
                "    prove old(positive(x + 0u32)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_post_state_param_guard_neg",
            pos_def + (
                "pub fn bad_old_param_guard(x: U32) -> U32 {\n"
                "    if x > 0u32 {\n"
                "        prove old(positive(x)) >= 0u32\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_range_fact_guard_neg",
            pos_def + (
                "pub fn bad_old_range_fact_guard(y: U32) -> U32 {\n"
                "    var x: U32 = 0u32;\n"
                "    x = 1u32;\n"
                "    if y > 0u32 {\n"
                "        prove old(positive(x + 0u32)) >= 0u32\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_range_scope_guard_neg",
            pos_def + (
                "pub fn bad_old_range_scope_guard(s: String) -> U32 {\n"
                "    var x: U32 = 0u32;\n"
                "    x = 1u32;\n"
                "    if s != null {\n"
                "        prove old(positive(x + 0u32)) >= 0u32\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_tag_fact_guard_neg",
            pos_def + (
                "enum E { A; B; }\n"
                "pub fn bad_old_tag_fact_guard(e: E) -> U32 {\n"
                "    var x: U32 = 0u32;\n"
                "    x = 1u32;\n"
                "    if e is E::A {\n"
                "        prove old(positive(x + 0u32)) >= 0u32\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_mut_string_len_neg",
            pos_def + (
                "pub fn bad_old_mut_str_len() -> U32 {\n"
                "    var s: String = \"\";\n"
                "    s = \"abc\";\n"
                "    prove old(positive(s.len)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_mut_string_index_neg",
            pos_def + (
                "pub fn bad_old_mut_str_idx() -> U32 {\n"
                "    var s: String = \"a\";\n"
                "    s = \"b\";\n"
                "    prove old(positive(u32_from_u8(s[0u32]) - 97u32)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_mut_fixed_arr_index_neg",
            pos_def + (
                "const A0: [U32; 1] = [0u32]\n"
                "const A1: [U32; 1] = [1u32]\n"
                "pub fn bad_old_mut_arr_idx() -> U32 {\n"
                "    var a = A0;\n"
                "    a = A1;\n"
                "    prove old(positive(a[0u32])) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_mut_string_ne_null_neg",
            (
                "fn req_true(b: Bool) -> U32 {\n"
                "    requires b\n"
                "    returns(v => v >= 0u32)\n"
                "    0u32\n"
                "}\n"
                "pub fn bad_old_mut_str_ne_null() -> U32 {\n"
                "    var s: String = null;\n"
                "    s = \"abc\";\n"
                "    prove old(req_true(s != null)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_mut_strview_len_add0_neg",
            pos_def + (
                "pub fn bad_old_mut_sv_len(p: String) -> U32 {\n"
                "    requires p != null && p.len >= 3u32\n"
                "    var s: StrView = p.slice(0u32, 0u32);\n"
                "    s = p.slice(0u32, 3u32);\n"
                "    prove old(positive(s.len + 0u32)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_mut_same_ssa_eq_neg",
            (
                "fn req_true(b: Bool) -> U32 {\n"
                "    requires b\n"
                "    returns(v => v >= 0u32)\n"
                "    0u32\n"
                "}\n"
                "pub fn bad_old_same_ssa_eq(y: U32) -> U32 {\n"
                "    var x: U32 = 0u32;\n"
                "    x = y;\n"
                "    prove old(req_true(x == y)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_mut_same_ssa_sub_neg",
            (
                "fn req_zero(x: U32) -> U32 {\n"
                "    requires x == 0u32\n"
                "    returns(v => v == 0u32)\n"
                "    0u32\n"
                "}\n"
                "pub fn bad_old_same_ssa_sub(y: U32) -> U32 {\n"
                "    var x: U32 = 1u32;\n"
                "    x = y;\n"
                "    prove old(req_zero(x - y)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_mut_bit_facts_and1_neg",
            pos_def + (
                "pub fn bad_old_bit_facts(y: U32) -> U32 {\n"
                "    var x: U32 = 0u32;\n"
                "    x = y | 1u32;\n"
                "    prove old(positive(x & 1u32)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_mut_struct_field_add0_neg",
            pos_def + (
                "struct BoxV { mut v: U32; }\n"
                "pub fn bad_old_boxv_field() -> U32 {\n"
                "    let b = BoxV::{ v: 0u32; };\n"
                "    b.v = 1u32;\n"
                "    prove old(positive(b.v + 0u32)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_mut_enum_tag_fact_neg",
            (
                "enum E { A; B; }\n"
                "fn req_true(b: Bool) -> U32 {\n"
                "    requires b\n"
                "    returns(v => v >= 0u32)\n"
                "    0u32\n"
                "}\n"
                "pub fn bad_old_mut_enum_tag(p: E) -> U32 {\n"
                "    var e: E = E::A;\n"
                "    e = p;\n"
                "    if e is E::B {\n"
                "        prove old(req_true(e is E::B)) >= 0u32\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_param_enum_tag_fact_neg",
            (
                "enum E { A; B; }\n"
                "fn req_true(b: Bool) -> U32 {\n"
                "    requires b\n"
                "    returns(v => v >= 0u32)\n"
                "    0u32\n"
                "}\n"
                "pub fn bad_old_param_enum_tag(p: E) -> U32 {\n"
                "    if p is E::B {\n"
                "        prove old(req_true(p is E::B)) >= 0u32\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_in_old_let_alias_neg",
            pos_def + (
                "pub fn bad_old_in_old_let() -> U32 {\n"
                "    var x: U32 = 0u32;\n"
                "    x = 1u32;\n"
                "    prove old(if true { let z = x + 0u32; positive(z + 0u32) } else { 1u32 }) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_in_old_match_arm_neg",
            pos_def + (
                "enum W { W(U32); }\n"
                "pub fn bad_old_in_old_match() -> U32 {\n"
                "    var w: W = W::W(0u32);\n"
                "    w = W::W(1u32);\n"
                "    prove old(match w { W(v) => positive(v + 0u32) }) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "quant_nested_empty_bounds_viol_neg",
            pos_def + (
                "pub fn bad_quant_nested_empty_bounds() -> U32 {\n"
                "    prove forall(i: U32 in 1u32..2u32, forall(j: U32 in positive(0u32)..0u32, true))\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_var_recv_method_neg",
            (
                "fn U32::pos(self: U32) -> U32 {\n"
                "    requires self > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    self\n"
                "}\n"
                "pub fn bad_old_var_recv(x: U32) -> U32 {\n"
                "    requires x > 0u32\n"
                "    prove old(x.pos()) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_mut_recv_add0_method_neg",
            (
                "fn U32::pos(self: U32) -> U32 {\n"
                "    requires self > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    self\n"
                "}\n"
                "pub fn bad_old_mut_recv() -> U32 {\n"
                "    var x: U32 = 0u32;\n"
                "    x = 1u32;\n"
                "    prove old((x + 0u32).pos()) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_generic_var_arg_neg",
            (
                "fn gpos<T>(x: U32, t: T) -> U32 {\n"
                "    requires x > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    let _ = t;\n"
                "    x\n"
                "}\n"
                "pub fn bad_old_gpos_var(x: U32) -> U32 {\n"
                "    requires x > 0u32\n"
                "    prove old(gpos(x, 7u32)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_generic_mut_add0_neg",
            (
                "fn gpos<T>(x: U32, t: T) -> U32 {\n"
                "    requires x > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    let _ = t;\n"
                "    x\n"
                "}\n"
                "pub fn bad_old_gpos_mut() -> U32 {\n"
                "    var x: U32 = 0u32;\n"
                "    x = 1u32;\n"
                "    prove old(gpos(x + 0u32, 7u32)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_generic_method_var_recv_neg",
            (
                "fn U32::gpos_m<T>(self: U32, t: T) -> U32 {\n"
                "    requires self > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    let _ = t;\n"
                "    self\n"
                "}\n"
                "pub fn bad_old_gpos_m_var(x: U32) -> U32 {\n"
                "    requires x > 0u32\n"
                "    prove old(x.gpos_m(1u32)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_branch_mut_x_eq_0_neg",
            pos_def + (
                "pub fn bad_old_br_mut() -> U32 {\n"
                "    var x: U32 = 0u32;\n"
                "    x = 1u32;\n"
                "    prove old(if x == 0u32 { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_branch_post_guard_x_ne_0_neg",
            pos_def + (
                "pub fn bad_old_br_guard(x: U32) -> U32 {\n"
                "    if x != 0u32 {\n"
                "        prove old(if x == 0u32 { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_branch_x_sub_x_ne_0_neg",
            pos_def + (
                "pub fn bad_old_br_sub_self(x: U32) -> U32 {\n"
                "    prove old(if x - x != 0u32 { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_branch_mut_short_circuit_or_neg",
            pos_def + (
                "pub fn bad_old_br_or_mut() -> U32 {\n"
                "    var x: U32 = 0u32;\n"
                "    x = 1u32;\n"
                "    prove old((x == 1u32) || (positive(0u32) > 0u32)) || true\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_branch_post_guard_match_enum_neg",
            pos_def + (
                "enum E { A; B; }\n"
                "pub fn bad_old_br_match_enum(e: E) -> U32 {\n"
                "    if e is E::A {\n"
                "        prove old(match e { E::B => positive(0u32); E::A => 1u32; }) >= 0u32\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_strview_mut_string_neg",
            (
                "fn ns(s: StrView) -> U32 {\n"
                "    requires s.len > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    s.len\n"
                "}\n"
                "pub fn bad_old_sv_mut(z: U32) -> U32 {\n"
                "    var s: String = \"abc\";\n"
                "    s = \"\";\n"
                "    prove old(ns(s)) >= 0u32\n"
                "    z\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_strview_mut_method_neg",
            (
                "fn ns(s: StrView) -> U32 {\n"
                "    requires s.len > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    s.len\n"
                "}\n"
                "pub fn bad_old_sv_method_mut(z: U32) -> U32 {\n"
                "    var s: String = \"abc\";\n"
                "    s = \"\";\n"
                "    prove old(s.ns()) >= 0u32\n"
                "    z\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_strview_mut_generic_neg",
            (
                "fn gns<T>(s: StrView, t: T) -> U32 {\n"
                "    requires s.len > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    let _ = t;\n"
                "    s.len\n"
                "}\n"
                "pub fn bad_old_sv_gen_mut(z: U32) -> U32 {\n"
                "    var s: String = \"abc\";\n"
                "    s = \"\";\n"
                "    prove old(gns(s, 1u32)) >= 0u32\n"
                "    z\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_impl_bitnot_shl_var_neg",
            (
                "enum SV { SV(StrView); }\n"
                "#impl(shl)\n"
                "fn SV::shl(a: SV, n: U32) -> SV {\n"
                "    requires match a { SV(s) => s }.len > 0u32 && n > 0u32 && n < 16u32\n"
                "    prove true\n"
                "    let _ = n;\n"
                "    a\n"
                "}\n"
                "pub fn bad_old_impl_shl_var(x: U32) -> U32 {\n"
                "    requires x > 0u32 && x < 8u32\n"
                "    prove old(match (SV::SV(\"abc\") << x) { SV(s) => s }.len) >= 0u32\n"
                "    x\n"
                "}\n"
            ),
            True,
        ),
        (
            "old_scalar_match_u32_var_neg",
            pos_def + (
                "pub fn bad_old_scalar_match_var(x: U32) -> U32 {\n"
                "    requires x == 2u32\n"
                "    prove old(positive(match x {\n"
                "        0u32 => 0u32; 1u32 => 0u32; 2u32 => 1u32; 3u32 => 0u32;\n"
                "        4u32 => 0u32; 5u32 => 0u32; _ => 0u32;\n"
                "    })) >= 0u32\n"
                "    x\n"
                "}\n"
            ),
            True,
        ),
    ]

    for name, src, strict in neg_cases:
        p = reg_dir / f"neg_{name}.dew"
        p.write_text(src, encoding="utf-8")
        flags = ["--prove-only", "--prove-strict"] if strict else ["--prove-only"]
        r = run([str(compiler), *flags, str(p)], check=False)
        if r.returncode != 4 or "call requires" not in r.stderr:
            raise RuntimeError(
                f"B07 negative `{name}` must fail with rc=4 and 'call requires', got rc={r.returncode}:\n{r.stderr}"
            )

    # Also verify via the `dew prove --prove-strict` CLI frontend on the exact Issue #295 B07 reproducer.
    r_cli = run([str(dew_cli), "prove", "--prove-strict", str(reg_dir / "neg_fn_prove_zero.dew")], check=False)
    if r_cli.returncode != 4 or "call requires" not in r_cli.stderr:
        raise RuntimeError(
            f"B07 `dew prove --prove-strict` must fail with rc=4 and 'call requires', got rc={r_cli.returncode}:\n{r_cli.stderr}"
        )

    # Native x86_64 dead-value pruning regression for unused total_leaf call.
    p_x86_dead = reg_dir / "neg_exec_fn_let_total_leaf_x86.dew"
    p_x86_dead.write_text(
        pos_def + (
            "pub fn bypass_exec_let_x86() -> U32 {\n"
            "    let _ = positive(0u32);\n"
            "    prove true\n"
            "    1u32\n"
            "}\n"
        ),
        encoding="utf-8",
    )
    r_x86_dead = run([str(compiler), "--target", "x86_64", "--os", "linux", "--prove-only", "--prove-strict", str(p_x86_dead)], check=False)
    if r_x86_dead.returncode != 4 or "[REFUTED]: call requires" not in r_x86_dead.stderr:
        raise RuntimeError(
            f"B07 x86_64 dead total_leaf case must fail with rc=4 and '[REFUTED]: call requires', got rc={r_x86_dead.returncode}:\n{r_x86_dead.stderr}"
        )

    # Exact verdict regressions:
    # 1) Trailing-sret Big(0u32) in a 3-param caller must blame callee requires with [REFUTED].
    # 2) Valid old(positive(a.length)) after truncate(0) must fail closed as [UNDECIDED], never [REFUTED].
    # 3) Unconfirmed Tier-1 failure on a non-dominating host branch must downgrade to [UNDECIDED], never [REFUTED].
    verdict_cases: list[tuple[str, str, str]] = [
        (
            "sret_big_struct_refuted",
            (
                "struct Big { a: U32; b: U32; c: U32; d: U32; e: U32; }\n"
                "fn mk_big(x: U32) -> Big {\n"
                "    requires x > 0u32\n"
                "    prove x > 0u32\n"
                "    Big::{ a: x; b: x; c: x; d: x; e: x; }\n"
                "}\n"
                "pub fn bad_big_refuted(x: U32, y: U32, z: U32) -> U32 {\n"
                "    let _ = x + y + z;\n"
                "    prove mk_big(0u32).a >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            "[REFUTED]: call requires",
        ),
        (
            "old_truncate_undecided_not_refuted",
            pos_def + (
                "pub fn old_trunc(a: &Array<U32>) -> U32 {\n"
                "    requires a.length >= 1u32\n"
                "    let _ = a.truncate(0u32);\n"
                "    if a.length == 0u32 {\n"
                "        prove old(positive(a.length)) >= 0u32\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
            "[UNDECIDED]: call requires",
        ),
        (
            "nondom_branch_downgraded_to_undecided",
            pos_def + (
                "pub fn nondom_unconfirmed(x: U32, y: U32, z: U32) -> U32 {\n"
                "    let _ = y + z;\n"
                "    if x * x == 2u32 {\n"
                "        prove positive(0u32) == 0u32\n"
                "    }\n"
                "    x\n"
                "}\n"
            ),
            "[UNDECIDED]: call requires",
        ),
        (
            "old_const_zero_refuted",
            pos_def + (
                "pub fn bad_old_const_zero_v() -> U32 {\n"
                "    prove old(positive(0u32)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            "[REFUTED]: call requires",
        ),
        (
            "old_nested_const_zero_refuted",
            pos_def + (
                "pub fn bad_old_nested_zero_v() -> U32 {\n"
                "    prove old(positive(positive(0u32))) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            "[REFUTED]: call requires",
        ),
        (
            "old_mut_string_len_undecided_not_refuted",
            pos_def + (
                "pub fn bad_old_str_len_undec() -> U32 {\n"
                "    var s: String = \"abc\";\n"
                "    s = \"\";\n"
                "    prove old(positive(s.len)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            "[UNDECIDED]: call requires",
        ),
        (
            "old_mut_fixed_arr_undecided_not_refuted",
            pos_def + (
                "const A0: [U32; 1] = [0u32]\n"
                "const A1: [U32; 1] = [1u32]\n"
                "pub fn bad_old_arr_undec() -> U32 {\n"
                "    var a = A1;\n"
                "    a = A0;\n"
                "    prove old(positive(a[0u32])) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            "[UNDECIDED]: call requires",
        ),
        (
            "old_mut_same_ssa_sub_undecided_not_refuted",
            pos_def + (
                "pub fn bad_old_sub_undec(y: U32) -> U32 {\n"
                "    var x: U32 = 1u32;\n"
                "    x = y;\n"
                "    prove old(positive(x - y)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            "[UNDECIDED]: call requires",
        ),
        (
            "refuted_span_after_undecided_normal",
            (
                "fn f1(x: U32) -> U32 { requires x > 10u32; returns(v => v >= 0u32); x }\n"
                "fn f2(y: U32) -> U32 { requires y > 0u32; returns(v => v >= 0u32); y }\n"
                "pub fn bad_span_normal(x: U32) -> U32 {\n"
                "    prove (f1(x) + f2(0u32)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            "in `requires y > 0u32` [REFUTED]: call requires",
        ),
        (
            "refuted_span_after_undecided_old",
            (
                "fn f1(x: U32) -> U32 { requires x > 10u32; returns(v => v >= 0u32); x }\n"
                "fn f2(y: U32) -> U32 { requires y > 0u32; returns(v => v >= 0u32); y }\n"
                "pub fn bad_span_old(x: U32) -> U32 {\n"
                "    prove old(f1(x) + f2(0u32)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            "in `requires y > 0u32` [REFUTED]: call requires",
        ),
        (
            "quant_inverted_arr_len_exists_refuted",
            (
                "pub fn bad_inv_exists(a: &Array<U32>) -> U32 {\n"
                "    requires a.length >= 5u32 && a.length <= 2u32\n"
                "    prove exists(i: U32 in a.length..3u32, i < 3u32)\n"
                "    0u32\n"
                "}\n"
            ),
            "[REFUTED]: prove",
        ),
        (
            "old_lit_recv_zero_refuted",
            (
                "fn U32::pos(self: U32) -> U32 {\n"
                "    requires self > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    self\n"
                "}\n"
                "pub fn bad_old_lit_recv_zero() -> U32 {\n"
                "    prove old((0u32).pos()) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            "[REFUTED]: call requires",
        ),
        (
            "old_generic_zero_refuted",
            (
                "fn gpos<T>(x: U32, t: T) -> U32 {\n"
                "    requires x > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    let _ = t;\n"
                "    x\n"
                "}\n"
                "pub fn bad_old_generic_zero() -> U32 {\n"
                "    prove old(gpos(0u32, 7u32)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            "[REFUTED]: call requires",
        ),
        (
            "old_generic_method_zero_refuted",
            (
                "fn U32::gpos_m<T>(self: U32, t: T) -> U32 {\n"
                "    requires self > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    let _ = t;\n"
                "    self\n"
                "}\n"
                "pub fn bad_old_generic_m_zero() -> U32 {\n"
                "    prove old((0u32).gpos_m(7u32)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            "[REFUTED]: call requires",
        ),
        (
            "old_branch_if_true_bad_refuted",
            pos_def + (
                "pub fn bad_old_if_true_v() -> U32 {\n"
                "    prove old(if true { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            "[REFUTED]: call requires",
        ),
        (
            "old_branch_if_false_else_bad_refuted",
            pos_def + (
                "pub fn bad_old_if_false_else_v() -> U32 {\n"
                "    prove old(if false { 1u32 } else { positive(0u32) }) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            "[REFUTED]: call requires",
        ),
        (
            "old_branch_outer_var_inner_true_undecided",
            pos_def + (
                "pub fn bad_old_outer_var_inner_true(x: U32) -> U32 {\n"
                "    prove old(if x > 0u32 { if true { positive(0u32) } else { 1u32 } } else { 1u32 }) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
            "[UNDECIDED]: call requires",
        ),
        (
            "old_strview_empty_refuted",
            (
                "fn ns(s: StrView) -> U32 {\n"
                "    requires s.len > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    s.len\n"
                "}\n"
                "pub fn bad_old_sv_empty(z: U32) -> U32 {\n"
                "    prove old(ns(\"\")) >= 0u32\n"
                "    z\n"
                "}\n"
            ),
            "[REFUTED]: call requires",
        ),
        (
            "old_strview_generic_empty_refuted",
            (
                "fn gns<T>(s: StrView, t: T) -> U32 {\n"
                "    requires s.len > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    let _ = t;\n"
                "    s.len\n"
                "}\n"
                "pub fn bad_old_sv_gen_empty(z: U32) -> U32 {\n"
                "    prove old(gns(\"\", 1u32)) >= 0u32\n"
                "    z\n"
                "}\n"
            ),
            "[REFUTED]: call requires",
        ),
        (
            "old_impl_bitnot_empty_refuted",
            (
                "enum SV { SV(StrView); }\n"
                "#impl(bitnot)\n"
                "fn SV::bitnot(a: SV) -> SV {\n"
                "    requires match a { SV(s) => s }.len > 0u32\n"
                "    prove true\n"
                "    a\n"
                "}\n"
                "pub fn bad_old_impl_bitnot_empty(z: U32) -> U32 {\n"
                "    prove old(match ~SV::SV(\"\") { SV(s) => s }.len) >= 0u32\n"
                "    z\n"
                "}\n"
            ),
            "[REFUTED]: call requires",
        ),
        (
            "old_scalar_match_u32_zero_refuted",
            pos_def + (
                "pub fn bad_old_scalar_match_zero(z: U32) -> U32 {\n"
                "    prove old(positive(match 0u32 {\n"
                "        0u32 => 0u32; 1u32 => 0u32; 2u32 => 1u32; 3u32 => 0u32;\n"
                "        4u32 => 0u32; 5u32 => 0u32; _ => 0u32;\n"
                "    })) >= 0u32\n"
                "    z\n"
                "}\n"
            ),
            "[REFUTED]: call requires",
        ),
        (
            "old_outer_nonold_branch_undecided",
            pos_def + (
                "pub fn bad_old_outer_nonold_br(x: U32) -> U32 {\n"
                "    requires x > 0u32\n"
                "    prove ((x > 0u32) && old(positive(0u32)) >= 0u32) || true\n"
                "    x\n"
                "}\n"
            ),
            "[UNDECIDED]: call requires",
        ),
    ]
    for name, src, expected_verdict in verdict_cases:
        p = reg_dir / f"neg_verdict_{name}.dew"
        p.write_text(src, encoding="utf-8")
        r = run([str(compiler), "--prove-only", "--prove-strict", str(p)], check=False)
        if r.returncode != 4 or expected_verdict not in r.stderr:
            raise RuntimeError(
                f"B07 verdict case `{name}` must fail with rc=4 and {expected_verdict!r}, got rc={r.returncode}:\n{r.stderr}"
            )

    # C99 and C+Dew interop regressions: OP_ADDR_FUNC in __CPROVER_assert, function/loop
    # POB_ASSIGNS, __CPROVER_assert under --prove-c-ub alongside synthesized POB_PTR_BOUNDS /
    # POB_NO_OVERFLOW, __CPROVER_old fail-closed checks + valid empty-range control,
    # __CPROVER_is_fresh alias/rebrand/wasm32-widening/unresolved-expr negatives + valid
    # distinct/constant positives, and zero-requires void __CPROVER_ensures cycle control.
    p_dew_pos_c = reg_dir / "b07_dew_pos_helper.dew"
    p_dew_pos_c.write_text(
        "pub fn dew_pos(x: U32) -> U32 {\n"
        "    requires x > 0u32\n"
        "    returns(v => v > 0u32)\n"
        "    x\n"
        "}\n",
        encoding="utf-8",
    )
    c_neg_cases: list[tuple[str, list[str], bool, str, str]] = [
        (
            "c_addr_func_in_assert",
            ["--prove-only"],
            False,
            "call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "static uint32_t c_pos(uint32_t x)\n"
                "__CPROVER_requires(x > 0u)\n"
                "{ return x; }\n"
                "static uint32_t caller(uint32_t y)\n"
                "__CPROVER_requires(y <= 10u)\n"
                "{\n"
                "    __CPROVER_assert(((void *)c_pos == (void *)c_pos) || 1, \"fn ptr\");\n"
                "    return y;\n"
                "}\n"
                "int main(void) { return (int)(c_pos(1u) + caller(1u)); }\n"
            ),
        ),
        (
            "c_fn_assigns_req_neg",
            ["--prove-only"],
            True,
            "call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "uint32_t dew_pos(uint32_t x);\n"
                "static uint32_t bad_assigns(uint32_t *p)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_w_ok(p, 16UL))\n"
                "__CPROVER_assigns(__CPROVER_object_whole(p + (dew_pos(0u) & 0u)))\n"
                "{\n"
                "    p[0] = 1u;\n"
                "    return 0u;\n"
                "}\n"
                "int main(void) { uint32_t a[4] = {0}; return (int)bad_assigns(a); }\n"
            ),
        ),
        (
            "c_loop_assigns_req_neg",
            ["--prove-only"],
            True,
            "call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "uint32_t dew_pos(uint32_t x);\n"
                "static uint32_t bad_loop_assigns(uint32_t *p)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_w_ok(p, 16UL))\n"
                "{\n"
                "    uint32_t i = 0u;\n"
                "    while (i < 2u)\n"
                "    __CPROVER_assigns(__CPROVER_object_whole(p + (dew_pos(0u) & 0u)))\n"
                "    __CPROVER_loop_invariant(i <= 2u)\n"
                "    __CPROVER_decreases(2u - i)\n"
                "    {\n"
                "        p[0] = i;\n"
                "        i = i + 1u;\n"
                "    }\n"
                "    return 0u;\n"
                "}\n"
                "int main(void) { uint32_t a[4] = {0}; return (int)bad_loop_assigns(a); }\n"
            ),
        ),
        (
            # Exercises __CPROVER_assert (POB_PROVE) under --prove-c-ub alongside
            # compiler-synthesized POB_PTR_BOUNDS (p[0]) and POB_NO_OVERFLOW (a + 1).
            "c_ub_ptr_bounds_no_overflow_assert_neg",
            ["--prove-only", "--prove-c-ub"],
            True,
            "call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "typedef int int32_t;\n"
                "uint32_t dew_pos(uint32_t x);\n"
                "static int32_t bad_ub(const uint32_t *p, int32_t a)\n"
                "__CPROVER_requires(p != (const uint32_t *)0 && __CPROVER_r_ok(p, 16UL))\n"
                "__CPROVER_requires(a >= 0 && a <= 100)\n"
                "{\n"
                "    uint32_t v = p[0];\n"
                "    int32_t s = a + 1;\n"
                "    __CPROVER_assert(dew_pos(0u) >= 0u && v >= 0u && s >= 1, \"bad call\");\n"
                "    return s;\n"
                "}\n"
                "int main(void) { uint32_t a[4] = {0}; return (int)bad_ub(a, 1); }\n"
            ),
        ),
        (
            "c_old_call_return_val_bypass",
            ["--prove-only", "--prove-strict"],
            True,
            "[UNDECIDED]: call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "uint32_t dew_pos(uint32_t x);\n"
                "static uint32_t bad_c_old_call(void)\n"
                "__CPROVER_ensures(__CPROVER_old(dew_pos(__CPROVER_return_value)) >= 0u)\n"
                "{ return 5u; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t r = bad_c_old_call(); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_old_branch_return_val_bypass",
            ["--prove-only", "--prove-strict"],
            True,
            "[UNDECIDED]: call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "uint32_t dew_pos(uint32_t x);\n"
                "static uint32_t bad_c_old_br(void)\n"
                "__CPROVER_ensures(__CPROVER_old(__CPROVER_return_value == 0u ? dew_pos(0u) : 1u) >= 0u)\n"
                "{ return 5u; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t r = bad_c_old_br(); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_old_addr_branch_return_val_bypass",
            ["--prove-only", "--prove-strict"],
            True,
            "[UNDECIDED]: call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "uint32_t dew_pos(uint32_t x);\n"
                "static uint32_t bad_c_old_addr(void)\n"
                "__CPROVER_ensures((__CPROVER_old(__CPROVER_return_value == 0u ? ((void *)dew_pos != (void *)0) : 1) >= 0) || 1)\n"
                "{ return 5u; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t r = bad_c_old_addr(); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_fresh_alias_ptr_neg",
            ["--prove-only", "--prove-strict"],
            False,
            "[UNDECIDED]: call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "static uint32_t f_fresh2(uint32_t *p, uint32_t *q);\n"
                "static uint32_t caller(uint32_t *p)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 8UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{\n"
                "    __CPROVER_assert(f_fresh2(p, p) >= 0u, \"alias\");\n"
                "    return *p;\n"
                "}\n"
                "static uint32_t f_fresh2(uint32_t *p, uint32_t *q)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 4UL))\n"
                "__CPROVER_requires(q != (uint32_t *)0 && __CPROVER_is_fresh(q, 4UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{ return *p + *q; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t a[2] = {1u, 2u}; uint32_t r = caller(a); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_fresh_rebrand_uintptr_assert_neg",
            ["--prove-only", "--prove-strict"],
            False,
            "[UNDECIDED]: call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "typedef unsigned long uintptr_t;\n"
                "static uint32_t f_fresh_u(uint32_t *p, uintptr_t q);\n"
                "static uint32_t caller(uint32_t *p)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 8UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{\n"
                "    __CPROVER_assert(f_fresh_u(p, (uintptr_t)p) >= 0u, \"rebrand\");\n"
                "    return *p;\n"
                "}\n"
                "static uint32_t f_fresh_u(uint32_t *p, uintptr_t q)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 4UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{ (void)q; return *p; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t a[2] = {1u, 2u}; uint32_t r = caller(a); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_fresh_rebrand_uintptr_ensures_neg",
            ["--prove-only", "--prove-strict"],
            False,
            "[UNDECIDED]: call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "typedef unsigned long uintptr_t;\n"
                "static uint32_t f_fresh_u(uint32_t *p, uintptr_t q);\n"
                "static uint32_t caller(uint32_t *p)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 8UL))\n"
                "__CPROVER_ensures(f_fresh_u(p, (uintptr_t)p) >= 0u)\n"
                "{ return *p; }\n"
                "static uint32_t f_fresh_u(uint32_t *p, uintptr_t q)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 4UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{ (void)q; return *p; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t a[2] = {1u, 2u}; uint32_t r = caller(a); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_fresh_wasm32_widen_ull_neg",
            ["--target", "wasm32-wasi", "--prove-only", "--prove-strict"],
            False,
            "[UNDECIDED]: call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "static uint32_t f_fresh_ull(uint32_t *p, unsigned long long q);\n"
                "static uint32_t caller(uint32_t *p)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 8UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{\n"
                "    __CPROVER_assert(f_fresh_ull(p, (unsigned long long)p) >= 0u, \"w32\");\n"
                "    return *p;\n"
                "}\n"
                "static uint32_t f_fresh_ull(uint32_t *p, unsigned long long q)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 4UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{ (void)q; return *p; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t a[2] = {1u, 2u}; uint32_t r = caller(a); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_fresh_rebrand_10cast_chain_neg",
            ["--prove-only", "--prove-strict"],
            False,
            "[UNDECIDED]: call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "typedef unsigned long uintptr_t;\n"
                "static uint32_t f_fresh_u(uint32_t *p, uintptr_t q);\n"
                "static uint32_t caller(uint32_t *p)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 8UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{\n"
                "    __CPROVER_assert(f_fresh_u(p, (uintptr_t)(void *)(long)(uintptr_t)(void *)(long)(uintptr_t)(void *)(long)(uintptr_t)p) >= 0u, \"10cast\");\n"
                "    return *p;\n"
                "}\n"
                "static uint32_t f_fresh_u(uint32_t *p, uintptr_t q)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 4UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{ (void)q; return *p; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t a[2] = {1u, 2u}; uint32_t r = caller(a); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_fresh_ternary_id_neg",
            ["--prove-only", "--prove-strict"],
            False,
            "[UNDECIDED]: call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "typedef unsigned long uintptr_t;\n"
                "static uint32_t f_fresh_u(uint32_t *p, uintptr_t q);\n"
                "static uint32_t caller(uint32_t *p)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 8UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{\n"
                "    __CPROVER_assert(f_fresh_u(p, 1 ? (uintptr_t)p : 0UL) >= 0u, \"tern\");\n"
                "    return *p;\n"
                "}\n"
                "static uint32_t f_fresh_u(uint32_t *p, uintptr_t q)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 4UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{ (void)q; return *p; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t a[2] = {1u, 2u}; uint32_t r = caller(a); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_fresh_sub_zero_neg",
            ["--prove-only", "--prove-strict"],
            False,
            "[UNDECIDED]: call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "typedef unsigned long uintptr_t;\n"
                "static uint32_t f_fresh_u(uint32_t *p, uintptr_t q);\n"
                "static uint32_t caller(uint32_t *p)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 8UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{\n"
                "    __CPROVER_assert(f_fresh_u(p, (uintptr_t)(p - 0)) >= 0u, \"sub0\");\n"
                "    return *p;\n"
                "}\n"
                "static uint32_t f_fresh_u(uint32_t *p, uintptr_t q)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 4UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{ (void)q; return *p; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t a[2] = {1u, 2u}; uint32_t r = caller(a); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_fresh_old_uintptr_ensures_neg",
            ["--prove-only", "--prove-strict"],
            False,
            "[UNDECIDED]: call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "typedef unsigned long uintptr_t;\n"
                "static uint32_t f_fresh_u(uint32_t *p, uintptr_t q);\n"
                "static uint32_t caller(uint32_t *p)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 8UL))\n"
                "__CPROVER_ensures(f_fresh_u(p, (uintptr_t)__CPROVER_old(p)) >= 0u)\n"
                "{ return *p; }\n"
                "static uint32_t f_fresh_u(uint32_t *p, uintptr_t q)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 4UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{ (void)q; return *p; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t a[2] = {1u, 2u}; uint32_t r = caller(a); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_old_const_zero_neg",
            ["--prove-only", "--prove-strict"],
            False,
            "[REFUTED]: call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "static uint32_t f_pos(uint32_t x);\n"
                "static uint32_t caller(void)\n"
                "__CPROVER_ensures(__CPROVER_old(f_pos(0u)) >= 0u)\n"
                "{ return 0u; }\n"
                "static uint32_t f_pos(uint32_t x)\n"
                "__CPROVER_requires(x > 0u)\n"
                "__CPROVER_ensures(__CPROVER_return_value > 0u)\n"
                "{ return x; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t r = caller(); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_old_param_sub_self_neg",
            ["--prove-only", "--prove-strict"],
            False,
            "[UNDECIDED]: call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "static uint32_t f_zero(uint32_t x);\n"
                "static uint32_t caller(uint32_t n)\n"
                "__CPROVER_ensures(__CPROVER_old(f_zero(n - n)) == 0u)\n"
                "{ return n; }\n"
                "static uint32_t f_zero(uint32_t x)\n"
                "__CPROVER_requires(x == 0u)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0u)\n"
                "{ return x; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t r = caller(1u); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_old_ternary_one_bad_refuted",
            ["--prove-only", "--prove-strict"],
            False,
            "[REFUTED]: call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "static uint32_t f_pos(uint32_t x);\n"
                "static uint32_t caller(uint32_t n)\n"
                "__CPROVER_ensures(__CPROVER_old(1 ? f_pos(0u) : 1u) >= 0u)\n"
                "{ return n; }\n"
                "static uint32_t f_pos(uint32_t x)\n"
                "__CPROVER_requires(x > 0u)\n"
                "__CPROVER_ensures(__CPROVER_return_value > 0u)\n"
                "{ return x; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t r = caller(1u); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_old_ternary_var_undecided",
            ["--prove-only", "--prove-strict"],
            False,
            "[UNDECIDED]: call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "static uint32_t f_pos(uint32_t x);\n"
                "static uint32_t caller(uint32_t x)\n"
                "__CPROVER_requires(x == 0u)\n"
                "__CPROVER_ensures(__CPROVER_old(x ? f_pos(0u) : 1u) >= 0u)\n"
                "{ return x; }\n"
                "static uint32_t f_pos(uint32_t x)\n"
                "__CPROVER_requires(x > 0u)\n"
                "__CPROVER_ensures(__CPROVER_return_value > 0u)\n"
                "{ return x; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t r = caller(0u); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_old_ternary_sub_self_undecided",
            ["--prove-only", "--prove-strict"],
            False,
            "[UNDECIDED]: call requires",
            (
                "typedef unsigned int uint32_t;\n"
                "static uint32_t f_pos(uint32_t x);\n"
                "static uint32_t caller(uint32_t x)\n"
                "__CPROVER_ensures(__CPROVER_old((x - x) ? f_pos(0u) : 1u) >= 0u)\n"
                "{ return x; }\n"
                "static uint32_t f_pos(uint32_t x)\n"
                "__CPROVER_requires(x > 0u)\n"
                "__CPROVER_ensures(__CPROVER_return_value > 0u)\n"
                "{ return x; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t r = caller(1u); (void)r; return 0; }\n"
            ),
        ),
    ]
    for name, cflags, with_dew, expected_msg, src in c_neg_cases:
        p = reg_dir / f"neg_{name}.c"
        p.write_text(src, encoding="utf-8")
        inputs = [str(p_dew_pos_c), str(p)] if with_dew else [str(p)]
        tflags = [] if "--target" in cflags else ["--target", "x86_64", "--os", "linux"]
        r = run([str(compiler), *tflags, *cflags, *inputs], check=False)
        if r.returncode != 4 or expected_msg not in r.stderr:
            raise RuntimeError(
                f"B07 C99 negative `{name}` must fail with rc=4 and {expected_msg!r}, got rc={r.returncode}:\n{r.stderr}"
            )

    c_pos_cases: list[tuple[str, list[str], bool, str]] = [
        (
            "c_old_empty_param_pos",
            ["--prove-only", "--prove-strict"],
            True,
            (
                "typedef unsigned int uint32_t;\n"
                "uint32_t dew_pos(uint32_t x);\n"
                "static uint32_t good_c_old(uint32_t x)\n"
                "__CPROVER_requires(x > 0u)\n"
                "__CPROVER_ensures(dew_pos(__CPROVER_old(x)) >= 0u)\n"
                "{ return x; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t r = good_c_old(1u); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_fresh_distinct_ptrs_pos",
            ["--prove-only", "--prove-strict"],
            False,
            (
                "typedef unsigned int uint32_t;\n"
                "static uint32_t f_fresh2(uint32_t *p, uint32_t *q);\n"
                "static uint32_t caller(uint32_t *p, uint32_t *q)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 8UL))\n"
                "__CPROVER_requires(q != (uint32_t *)0 && __CPROVER_is_fresh(q, 8UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{\n"
                "    __CPROVER_assert(f_fresh2(p, q) >= 0u, \"distinct\");\n"
                "    return *p + *q;\n"
                "}\n"
                "static uint32_t f_fresh2(uint32_t *p, uint32_t *q)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 4UL))\n"
                "__CPROVER_requires(q != (uint32_t *)0 && __CPROVER_is_fresh(q, 4UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{ return *p + *q; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t a[2] = {1u, 2u}; uint32_t b[2] = {3u, 4u}; uint32_t r = caller(a, b); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_fresh_const_uintptr_pos",
            ["--prove-only", "--prove-strict"],
            False,
            (
                "typedef unsigned int uint32_t;\n"
                "typedef unsigned long uintptr_t;\n"
                "static uint32_t f_fresh_u(uint32_t *p, uintptr_t q);\n"
                "static uint32_t caller(uint32_t *p)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 8UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{\n"
                "    __CPROVER_assert(f_fresh_u(p, 4UL) >= 0u, \"const\");\n"
                "    return *p;\n"
                "}\n"
                "static uint32_t f_fresh_u(uint32_t *p, uintptr_t q)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 4UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{ (void)q; return *p; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t a[2] = {1u, 2u}; uint32_t r = caller(a); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_fresh_wasm32_widen_distinct_pos",
            ["--target", "wasm32-wasi", "--prove-only", "--prove-strict"],
            False,
            (
                "typedef unsigned int uint32_t;\n"
                "static uint32_t f_fresh_ull(uint32_t *p, unsigned long long q);\n"
                "static uint32_t caller(uint32_t *p, uint32_t *q)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 8UL))\n"
                "__CPROVER_requires(q != (uint32_t *)0 && __CPROVER_is_fresh(q, 8UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{\n"
                "    __CPROVER_assert(f_fresh_ull(p, (unsigned long long)q) >= 0u, \"w32ok\");\n"
                "    return *p + *q;\n"
                "}\n"
                "static uint32_t f_fresh_ull(uint32_t *p, unsigned long long q)\n"
                "__CPROVER_requires(p != (uint32_t *)0 && __CPROVER_is_fresh(p, 4UL))\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{ (void)q; return *p; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t a[2] = {1u, 2u}; uint32_t b[2] = {3u, 4u}; uint32_t r = caller(a, b); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_sched_zero_req_void_ensures_cycle_pos",
            ["--prove-only", "--prove-strict"],
            False,
            (
                "typedef unsigned int uint32_t;\n"
                "static uint32_t fc(uint32_t x);\n"
                "static void fb(uint32_t x);\n"
                "static uint32_t fa(uint32_t x)\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 1u)\n"
                "{\n"
                "    if (x == 0u) { return 1u; }\n"
                "    return fc(x - 1u);\n"
                "}\n"
                "static uint32_t fc(uint32_t x)\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 1u)\n"
                "{\n"
                "    fb(x);\n"
                "    return 1u;\n"
                "}\n"
                "static void fb(uint32_t x)\n"
                "__CPROVER_ensures(1)\n"
                "{\n"
                "    if (x > 0u) { uint32_t r = fa(x - 1u); (void)r; }\n"
                "}\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t r = fa(1u); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_old_const_one_pos",
            ["--prove-only", "--prove-strict"],
            False,
            (
                "typedef unsigned int uint32_t;\n"
                "static uint32_t f_pos(uint32_t x);\n"
                "static uint32_t caller(void)\n"
                "__CPROVER_ensures(__CPROVER_old(f_pos(1u)) >= 0u)\n"
                "{ return 0u; }\n"
                "static uint32_t f_pos(uint32_t x)\n"
                "__CPROVER_requires(x > 0u)\n"
                "__CPROVER_ensures(__CPROVER_return_value > 0u)\n"
                "{ return x; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t r = caller(); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_old_variadic_zero_req_pos",
            ["--prove-only", "--prove-strict"],
            False,
            (
                "typedef unsigned int uint32_t;\n"
                "static uint32_t f_pos(uint32_t x);\n"
                "static uint32_t f_var(uint32_t x, ...);\n"
                "static uint32_t caller(uint32_t n)\n"
                "__CPROVER_ensures(f_pos(1u) >= 0u && __CPROVER_old(f_var(1u, 2u)) >= 0u)\n"
                "{ return n; }\n"
                "static uint32_t f_pos(uint32_t x)\n"
                "__CPROVER_requires(x > 0u)\n"
                "__CPROVER_ensures(__CPROVER_return_value > 0u)\n"
                "{ return x; }\n"
                "static uint32_t f_var(uint32_t x, ...)\n"
                "__CPROVER_ensures(__CPROVER_return_value >= 0u)\n"
                "{ return x; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t r = caller(1u); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_old_ternary_zero_dead_pos",
            ["--prove-only", "--prove-strict"],
            False,
            (
                "typedef unsigned int uint32_t;\n"
                "static uint32_t f_pos(uint32_t x);\n"
                "static uint32_t caller(uint32_t n)\n"
                "__CPROVER_ensures(__CPROVER_old(0 ? f_pos(0u) : 1u) >= 0u)\n"
                "{ return n; }\n"
                "static uint32_t f_pos(uint32_t x)\n"
                "__CPROVER_requires(x > 0u)\n"
                "__CPROVER_ensures(__CPROVER_return_value > 0u)\n"
                "{ return x; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t r = caller(1u); (void)r; return 0; }\n"
            ),
        ),
        (
            "c_old_short_circuit_dead_pos",
            ["--prove-only", "--prove-strict"],
            False,
            (
                "typedef unsigned int uint32_t;\n"
                "static uint32_t f_pos(uint32_t x);\n"
                "static uint32_t caller(uint32_t n)\n"
                "__CPROVER_ensures((__CPROVER_old(0 && (f_pos(0u) > 0u)) == 0 || 1) && (__CPROVER_old(1 || (f_pos(0u) > 0u)) != 0 || 1))\n"
                "{ return n; }\n"
                "static uint32_t f_pos(uint32_t x)\n"
                "__CPROVER_requires(x > 0u)\n"
                "__CPROVER_ensures(__CPROVER_return_value > 0u)\n"
                "{ return x; }\n"
                "int main(void)\n"
                "__CPROVER_ensures(__CPROVER_return_value == 0)\n"
                "{ uint32_t r = caller(1u); (void)r; return 0; }\n"
            ),
        ),
    ]
    for name, cflags, with_dew, src in c_pos_cases:
        p = reg_dir / f"pos_{name}.c"
        p.write_text(src, encoding="utf-8")
        inputs = [str(p_dew_pos_c), str(p)] if with_dew else [str(p)]
        tflags = [] if "--target" in cflags else ["--target", "x86_64", "--os", "linux"]
        r = run([str(compiler), *tflags, *cflags, *inputs], check=False)
        if r.returncode != 0:
            raise RuntimeError(
                f"B07 C99 positive `{name}` must pass, got rc={r.returncode}:\n{r.stderr}"
            )

    pos_cases: list[tuple[str, str]] = [
        (
            "fn_prove_one",
            pos_def + "pub fn caller() -> U32 {\n    prove positive(1u32) == 1u32\n    1u32\n}\n",
        ),
        (
            "proof_unit_one",
            pos_def + 'proof "good_unit" {\n    prove positive(1u32) == 1u32\n}\n',
        ),
        (
            "proof_block_let_bare_one",
            pos_def + "pub fn caller() -> U32 {\n    proof {\n        let _ = positive(1u32);\n    }\n    prove true\n    1u32\n}\n",
        ),
        (
            "bmc_sufficient_requires",
            pos_def + "lemma bmc_ok(x: U32) {\n    requires x >= 1u32 && x <= 5u32\n    prove positive(x) == x\n    by bmc(10)\n}\n",
        ),
        (
            "implication_guarded_ok",
            pos_def + "lemma imp_ok(x: U32) {\n    requires x <= 5u32\n    prove (x > 0u32) ==> (positive(x) == x)\n    by bmc(10)\n}\n",
        ),
        (
            "symbolic_spec_with_req",
            spec_def + "lemma sym_ok(x: U32) {\n    requires x > 0u32 && x < 100u32\n    prove pos_spec(x) == x + 1u32\n}\n",
        ),
        (
            "spec_body_call_with_req",
            pos_def + "spec fn good_wrap(x: U32) -> U32 {\n    requires x > 0u32\n    positive(x)\n}\n",
        ),
        (
            "requires_good_order",
            pos_def + "pub fn good_req(x: U32) -> U32 {\n    requires x > 0u32 && positive(x) == x\n    prove true\n    x\n}\n",
        ),
        (
            "calc_call_one",
            pos_def + 'proof "good_calc" {\n    calc {\n        positive(1u32)\n        == 1u32\n    }\n}\n',
        ),
        (
            "lemma_arg_call_one",
            pos_def + (
                "lemma use_val(v: U32) {\n"
                "    prove v == v\n"
                "}\n"
                "pub fn good_lcall() -> U32 {\n"
                "    proof { use_val(positive(1u32)) }\n"
                "    prove true\n"
                "    1u32\n"
                "}\n"
            ),
        ),
        (
            "nested_concrete_satisfies_outer_req",
            bounded_def + 'proof "good_nested" {\n    prove bounded(bounded(5u32)) == 3u32\n}\n',
        ),
        (
            "ghost_param_req_satisfied",
            ghost_def + 'proof "good_ghost" {\n    prove ghost_req(5u32, 2u32) == 4u32\n}\n',
        ),
        (
            "let_fwd_rec_fn_pos",
            "pub fn caller() -> U32 {\n"
            "    proof { let _ = rec_pos(1u32); }\n"
            "    prove true\n"
            "    1u32\n"
            "}\n"
            "pub recursive fn rec_pos(x: U32) -> U32 {\n"
            "    requires x > 0u32\n"
            "    returns(v => v > 0u32)\n"
            "    decreases x\n"
            "    x\n"
            "}\n",
        ),
        (
            "signed_less_u32_nonneg_pruned",
            pos_def + (
                "pub fn good_sless(a: U32) -> U32 {\n"
                "    requires a <= 10u32\n"
                "    prove signed_less(a, 0u32) ==> (positive(0u32) == 0u32)\n"
                "    1u32\n"
                "}\n"
            ),
        ),
        (
            "u8_shr_1_valid",
            req_zero_u8_def + "pub fn caller(x: U8) -> U32 {\n    requires x <= 1u8\n    prove req_zero_u8(x >> 1u8) == 0u8\n    1u32\n}\n",
        ),
        (
            "skolem_lemma_call_pos",
            pos_def + (
                "lemma sink(v: U32) { prove v == v }\n"
                "pub fn good_sk_lc() -> U32 {\n"
                "    proof {\n"
                "        witness 5u32;\n"
                "        obtain(w: U32, hw) = exists(k: U32 in 5u32..6u32, k == 5u32);\n"
                "        sink(positive(w));\n"
                "    }\n"
                "    prove true\n"
                "    1u32\n"
                "}\n"
            ),
        ),
        (
            "by_cases_skolem_pos",
            pos_def + (
                "pub fn good_sk_cases() -> U32 {\n"
                "    proof {\n"
                "        witness 5u32;\n"
                "        obtain(w: U32, hw) = exists(k: U32 in 5u32..6u32, k == 5u32);\n"
                "        prove true;\n"
                "        by cases(positive(w) == 5u32);\n"
                "    }\n"
                "    1u32\n"
                "}\n"
            ),
        ),
        (
            "inv_arr_unmutated_pos",
            arr_defs + (
                "pub fn good_inv_arr(a: &Array<U32>, idx: U32) -> U32 {\n"
                "    if idx < a.length {\n"
                "        var k = 0u32;\n"
                "        while k < 2u32 {\n"
                "            invariant get_elem(a, idx) >= 0u32\n"
                "            decreases 2u32 - k\n"
                "            k = k + 1u32;\n"
                "        }\n"
                "    }\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "inv_loop_phi_inc_pos",
            pos_def + (
                "pub fn good_phi_inc() -> U32 {\n"
                "    var k = 1u32;\n"
                "    while k < 5u32 {\n"
                "        invariant k >= 1u32 && k <= 5u32\n"
                "        invariant positive(k) >= 0u32\n"
                "        decreases 5u32 - k\n"
                "        k = k + 1u32;\n"
                "    }\n"
                "    k\n"
                "}\n"
            ),
        ),
        (
            "host_branch_guarded_nested",
            bounded_def + (
                "pub fn caller(x: U32) -> U32 {\n"
                "    requires x >= 2u32 && x <= 5u32\n"
                "    if x >= 3u32 {\n"
                "        prove bounded(bounded(x)) == x - 2u32\n"
                "    }\n"
                "    1u32\n"
                "}\n"
            ),
        ),
        (
            "host_early_return_nested",
            bounded_def + (
                "pub fn caller(x: U32) -> U32 {\n"
                "    requires x >= 2u32 && x <= 5u32\n"
                "    if x < 3u32 { return 0u32; }\n"
                "    prove bounded(bounded(x)) == x - 2u32\n"
                "    x\n"
                "}\n"
            ),
        ),
        (
            "host_noninterval_guard_nested",
            bounded_def + (
                "pub fn caller(x: U32) -> U32 {\n"
                "    requires x <= 5u32\n"
                "    if x == 3u32 || x == 5u32 {\n"
                "        prove bounded(bounded(x)) == x - 2u32\n"
                "    }\n"
                "    1u32\n"
                "}\n"
            ),
        ),
        (
            "fwd_returns_summary_small",
            "pub fn caller(x: U32) -> U32 {\n"
            "    requires x < 100000u32\n"
            "    prove outer(inner(x)) >= 0u32\n"
            "    x\n"
            "}\n" + fwd_inner_outer,
        ),
        (
            "fwd_returns_summary_parallel",
            "pub fn caller(x: U32) -> U32 {\n"
            "    requires x < 100000u32\n"
            "    prove outer(inner(x)) >= 0u32\n"
            "    x\n"
            "}\n" + fwd_fillers + fwd_inner_outer,
        ),
        (
            "fwd_returns_summary_lemma",
            "lemma caller_lem(x: U32) {\n"
            "    requires x < 100000u32\n"
            "    prove outer(inner(x)) >= 0u32\n"
            "}\n" + fwd_fillers + fwd_inner_outer,
        ),
        (
            "short_circuit_false_and_rhs",
            pos_def + "pub fn caller() -> U32 {\n    prove !(false && positive(0u32) == 0u32)\n    1u32\n}\n",
        ),
        (
            "short_circuit_true_or_rhs",
            pos_def + "pub fn caller() -> U32 {\n    prove true || positive(0u32) == 0u32\n    1u32\n}\n",
        ),
        (
            "short_circuit_guard_or",
            pos_def + "pub fn caller(x: U32) -> U32 {\n    prove x == 0u32 || positive(x) == x || true\n    x\n}\n",
        ),
        (
            "match_arm_call_pos",
            pos_def + (
                "enum Choice { A; B; }\n"
                "pub fn caller(c: Choice) -> U32 {\n"
                "    prove (match c { Choice::A => positive(1u32); Choice::B => positive(2u32); }) >= 0u32\n"
                "    1u32\n"
                "}\n"
            ),
        ),
        (
            "have_cond_call_one",
            pos_def + "pub fn caller() -> U32 {\n    proof {\n        have h: positive(1u32) == 1u32;\n        prove true\n    }\n    1u32\n}\n",
        ),
        (
            "generic_fn_call_one",
            generic_def + "pub fn caller() -> U32 {\n    prove gpos(1u32, 7u32) >= 0u32\n    1u32\n}\n",
        ),
        (
            "generic_spec_call_one",
            generic_def + "pub fn caller() -> U32 {\n    prove gpos_spec(1u32, 7u32) >= 0u32\n    1u32\n}\n",
        ),
        (
            "struct_method_call_one",
            method_def + "pub fn caller() -> U32 {\n    prove (BoxU::{ v: 1u32; }).add_pos(2u32) == 3u32\n    1u32\n}\n",
        ),
        (
            "forall_bounded_pos",
            pos_def + 'proof "good_fa" {\n    prove forall(i: U32 in 1u32..5u32, positive(i) >= 0u32)\n}\n',
        ),
        (
            "forall_guarded_pos",
            pos_def + 'proof "good_fa_g" {\n    prove forall(i: U32 in 0u32..5u32, (i > 0u32) ==> (positive(i) >= 0u32))\n}\n',
        ),
        (
            "math_int_call_pos",
            math_def + 'proof "good_math" {\n    prove pos_math(MathInt::from(5i32)) == MathInt::from(5i32)\n}\n',
        ),
        (
            "math_int_lit_pos",
            "spec fn pos_math(n: MathInt) -> MathInt { requires n > 0; n }\n"
            'proof "good_math_lit" {\n    prove pos_math(5) == 5\n}\n',
        ),
        (
            "math_int_from_param_pos",
            math_def + (
                "lemma good_math_p(x: U32) {\n"
                "    requires x > 0u32 && x < 100u32\n"
                "    proof { let _ = pos_math(MathInt::from(x)); }\n"
                "    prove true\n"
                "}\n"
            ),
        ),
        (
            "returns_unreachable_site_pos",
            pos_def + (
                "pub fn good_unreach_ret(x: U32) -> U32 {\n"
                "    requires x >= 1u32\n"
                "    returns(v => positive(v) >= 0u32)\n"
                "    if x == 0u32 { return 0u32; }\n"
                "    x\n"
                "}\n"
            ),
        ),
        (
            "store_then_returns_and_prove_pos",
            pos_def + (
                "pub fn good_store_fwd(a: &Array<U32>) -> U32 {\n"
                "    requires a.length > 0u32\n"
                "    returns(v => a[0u32] == 5u32)\n"
                "    a[0u32] = 5u32;\n"
                "    prove a[0u32] == 5u32\n"
                "    prove positive(a[0u32]) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "pos_outside_old_len_pos",
            pos_def + (
                "pub fn good_old_len(a: &Array<U32>) -> U32 {\n"
                "    requires a.length >= 1u32\n"
                "    a[0u32] = 5u32;\n"
                "    prove positive(old(a.length)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "sret_pub_str_all_obs_pos",
            (
                "pub fn prefix_nonempty(s: String, n: U32) -> String {\n"
                "    requires n > 0u32\n"
                "    prove n > 0u32\n"
                "    s\n"
                "}\n"
                "pub fn good_prefix_all(s: String, n: U32) -> U32 {\n"
                "    requires n > 0u32 && prefix_nonempty(s, n).len >= 0u32\n"
                "    returns(v => prefix_nonempty(s, v).len >= 0u32)\n"
                "    var i = 0u32;\n"
                "    while i < 2u32 {\n"
                "        invariant i <= 2u32 && prefix_nonempty(s, n).len >= 0u32\n"
                "        decreases 2u32 - i\n"
                "        i = i + 1u32;\n"
                "    }\n"
                "    prove prefix_nonempty(s, n).len >= 0u32\n"
                "    n\n"
                "}\n"
            ),
        ),
        (
            "sret_big_struct_all_obs_pos",
            (
                "struct Big { a: U32; b: U32; c: U32; d: U32; e: U32; }\n"
                "fn mk_big(x: U32) -> Big {\n"
                "    requires x > 0u32\n"
                "    prove x > 0u32\n"
                "    Big::{ a: x; b: x; c: x; d: x; e: x; }\n"
                "}\n"
                "pub fn good_big_all(x: U32, y: U32, z: U32) -> U32 {\n"
                "    requires x > 0u32 && mk_big(x).a >= 0u32\n"
                "    returns(v => mk_big(v).a >= 0u32)\n"
                "    let _ = y + z;\n"
                "    var i = 0u32;\n"
                "    while i < 2u32 {\n"
                "        invariant i <= 2u32 && mk_big(x).a >= 0u32\n"
                "        decreases 2u32 - i\n"
                "        i = i + 1u32;\n"
                "    }\n"
                "    prove mk_big(x).a >= 0u32\n"
                "    x\n"
                "}\n"
            ),
        ),
        (
            "sret_large_enum_pos",
            (
                "enum BigE { A(U64, U64, U64, U64); B; }\n"
                "fn mk_bige(n: U32) -> BigE {\n"
                "    requires n > 0u32\n"
                "    prove n > 0u32\n"
                "    BigE::B\n"
                "}\n"
                "pub fn good_bige(n: U32, y: U32, z: U32) -> U32 {\n"
                "    requires n > 0u32\n"
                "    let _ = y + z;\n"
                "    prove (match mk_bige(n) { BigE::A(_, _, _, _) => 1u32; BigE::B => 2u32; }) >= 1u32\n"
                "    n\n"
                "}\n"
            ),
        ),
        (
            # Host-call check only: Array<U32>-returning calls inside proof expressions are rejected as impure.
            "sret_arr_host_pos",
            (
                "fn mk_arr(n: U32) -> Array<U32> {\n"
                "    requires n > 0u32\n"
                "    prove n > 0u32\n"
                "    let a: Array<U32> = [];\n"
                "    a\n"
                "}\n"
                "pub fn good_arr_host(n: U32) -> U32 {\n"
                "    requires n > 0u32\n"
                "    let a = mk_arr(n);\n"
                "    prove a.length >= 0u32\n"
                "    n\n"
                "}\n"
            ),
        ),
        (
            "unreach_bmc_prove_pos",
            pos_def + (
                "pub fn good_unreach_bmc(x: U32) -> U32 {\n"
                "    requires x <= 5u32\n"
                "    if x * x == 2u32 {\n"
                "        prove positive(0u32) == 0u32\n"
                "    }\n"
                "    x\n"
                "}\n"
            ),
        ),
        (
            "unreach_witness_pos",
            pos_def + (
                "pub fn good_unreach_witness(x: U32) -> U32 {\n"
                "    requires x >= 1u32\n"
                "    if x == 0u32 {\n"
                "        witness positive(0u32)\n"
                "    }\n"
                "    prove x >= 1u32\n"
                "    x\n"
                "}\n"
            ),
        ),
        (
            "unreach_lemma_call_pos",
            pos_def + (
                "lemma sink_u(v: U32) { prove v == v }\n"
                "pub fn good_unreach_lcall(x: U32) -> U32 {\n"
                "    requires x >= 1u32\n"
                "    if x == 0u32 {\n"
                "        proof { sink_u(positive(0u32)); }\n"
                "    }\n"
                "    prove x >= 1u32\n"
                "    x\n"
                "}\n"
            ),
        ),
        (
            "unreach_by_cases_pos",
            pos_def + (
                "pub fn good_unreach_cases(x: U32) -> U32 {\n"
                "    requires x >= 1u32\n"
                "    if x == 0u32 {\n"
                "        proof {\n"
                "            prove true;\n"
                "            by cases(positive(0u32) == 0u32);\n"
                "        }\n"
                "    }\n"
                "    prove x >= 1u32\n"
                "    x\n"
                "}\n"
            ),
        ),
        (
            "unreach_loop_inv_pos",
            pos_def + (
                "pub fn good_unreach_inv(x: U32) -> U32 {\n"
                "    requires x >= 1u32\n"
                "    if x == 0u32 {\n"
                "        var i = 0u32;\n"
                "        while i < 3u32 {\n"
                "            invariant i <= 3u32\n"
                "            invariant positive(0u32) >= 0u32\n"
                "            decreases 3u32 - i\n"
                "            i = i + 1u32;\n"
                "        }\n"
                "    }\n"
                "    prove x >= 1u32\n"
                "    x\n"
                "}\n"
            ),
        ),
        (
            "ground_math_witness_and_lemma_pos",
            (
                "spec fn id_m(n: MathInt) -> MathInt { n }\n"
                "spec fn pos_m(n: MathInt) -> MathInt { requires n > 0; n }\n"
                "lemma sink_m(n: MathInt) { prove n == n }\n"
                'proof "ground_math_witness_lemma" {\n'
                "    proof { let _ = pos_m(id_m(5)); }\n"
                "    proof { sink_m(pos_m(id_m(5))); }\n"
                "    prove pos_m(id_m(5)) == 5\n"
                "}\n"
            ),
        ),
        (
            "spec_fn_enum_agg_match_single_pos",
            (
                "struct Pair { a: U32; b: U32; }\n"
                "enum E { X(Pair); Y; }\n"
                "spec fn get_a(e: E) -> U32 {\n"
                "    match e {\n"
                "        E::X(p) => p.a;\n"
                "        E::Y => 0u32;\n"
                "    }\n"
                "}\n"
                "spec fn mk() -> U32 {\n"
                "    get_a(E::X(Pair::{ a: 7u32; b: 9u32; }))\n"
                "}\n"
                "pub fn f() -> U32 {\n"
                "    prove mk() == 7u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "spec_fn_enum_agg_match_or_pattern_pos",
            (
                "struct Pair { a: U32; b: U32; }\n"
                "enum E2 { X(Pair); Y(Pair); Z; }\n"
                "spec fn get_a2(e: E2) -> U32 {\n"
                "    match e {\n"
                "        E2::X(p), E2::Y(p) => p.a;\n"
                "        E2::Z => 0u32;\n"
                "    }\n"
                "}\n"
                "spec fn mk2() -> U32 {\n"
                "    get_a2(E2::Y(Pair::{ a: 7u32; b: 9u32; }))\n"
                "}\n"
                "pub fn f2() -> U32 {\n"
                "    prove mk2() == 7u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "sched_zero_req_scc_inversion_pos",
            (
                "recursive fn fa(x: U32) -> U32 {\n"
                "    returns(v => v >= 1u32)\n"
                "    decreases x\n"
                "    if x == 0u32 { 1u32 } else { fb(x - 1u32) }\n"
                "}\n"
                "fn fb(x: U32) -> U32 {\n"
                "    returns(v => v >= 1u32)\n"
                "    prove fa(1u32) >= 0u32\n"
                "    1u32\n"
                "}\n"
            ),
        ),
        (
            "sched_zero_req_unit_cycle_pos",
            (
                "recursive fn f(x: U32) -> U32 {\n"
                "    returns(v => v >= 1u32)\n"
                "    decreases x\n"
                "    proof { lem(); }\n"
                "    1u32\n"
                "}\n"
                "lemma lem() {\n"
                "    prove f(0u32) >= 0u32\n"
                "}\n"
            ),
        ),
        (
            "sched_zero_req_unit_returns_cycle_pos",
            (
                "recursive fn fa(x: U32) -> U32 {\n"
                "    returns(v => v >= 1u32)\n"
                "    if x == 0u32 { 1u32 } else { fc(x - 1u32) }\n"
                "}\n"
                "fn fc(x: U32) -> U32 {\n"
                "    returns(v => v >= 1u32)\n"
                "    fb(x);\n"
                "    1u32\n"
                "}\n"
                "fn fb(x: U32) -> Unit {\n"
                "    returns(_ => true)\n"
                "    if x > 0u32 { let _ = fa(x - 1u32); }\n"
                "}\n"
            ),
        ),
        (
            "quant_empty_1_1_pos",
            pos_def + (
                "pub fn ok_quant_1_1() -> U32 {\n"
                "    prove forall(i: U32 in 1u32..1u32, positive(i) >= 0u32)\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "quant_empty_2_1_pos",
            pos_def + (
                "pub fn ok_quant_2_1() -> U32 {\n"
                "    prove forall(i: U32 in 2u32..1u32, positive(i) >= 0u32)\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "quant_exists_empty_1_1_pos",
            pos_def + (
                "pub fn ok_exists_1_1() -> U32 {\n"
                "    prove !exists(i: U32 in 1u32..1u32, positive(i) >= 0u32)\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "quant_signed_empty_pos",
            (
                "fn pos_i32(x: I32) -> I32 {\n"
                "    requires x > 0i32\n"
                "    returns(v => v > 0i32)\n"
                "    x\n"
                "}\n"
                "pub fn ok_quant_signed_empty() -> U32 {\n"
                "    prove forall(i: I32 in -1i32..-2i32, pos_i32(i) >= 0i32)\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "quant_sym_n_n_empty_pos",
            pos_def + (
                "pub fn ok_quant_n_n(n: U32) -> U32 {\n"
                "    prove forall(i: U32 in n..n, positive(i) >= 0u32)\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "quant_sym_a_ge_b_empty_pos",
            pos_def + (
                "pub fn ok_quant_a_ge_b(a: U32, b: U32) -> U32 {\n"
                "    requires a >= b\n"
                "    prove forall(i: U32 in a..b, positive(i) >= 0u32)\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "quant_sym_iv_empty_pos",
            pos_def + (
                "pub fn ok_quant_iv_empty(a: U32, b: U32) -> U32 {\n"
                "    requires a >= 5u32\n"
                "    requires b <= 5u32\n"
                "    prove forall(i: U32 in a..b, positive(i) >= 0u32)\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "quant_nonempty_1_2_pos",
            pos_def + (
                "pub fn ok_quant_1_2() -> U32 {\n"
                "    prove forall(i: U32 in 1u32..2u32, positive(i) >= 0u32)\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "quant_nested_inner_empty_pos",
            pos_def + (
                "pub fn ok_quant_nested_empty() -> U32 {\n"
                "    prove forall(i: U32 in 1u32..2u32,\n"
                "        forall(j: U32 in 3u32..3u32, positive(j) >= 0u32) && positive(i) >= 0u32)\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_const_one_pos",
            pos_def + (
                "pub fn ok_old_const_one() -> U32 {\n"
                "    prove old(positive(1u32)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_const_arith_pos",
            pos_def + (
                "pub fn ok_old_const_arith() -> U32 {\n"
                "    prove old(positive(1u32 + 2u32)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_nested_const_one_pos",
            pos_def + (
                "pub fn ok_old_nested_const_one() -> U32 {\n"
                "    prove old(positive(positive(1u32))) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_const_with_unrelated_mut_pos",
            pos_def + (
                "pub fn ok_old_const_unrelated_mut() -> U32 {\n"
                "    var x: U32 = 0u32;\n"
                "    x = 1u32;\n"
                "    prove old(positive(1u32)) >= 0u32\n"
                "    x\n"
                "}\n"
            ),
        ),
        (
            "quant_empty_unused_binder_pos",
            pos_def + (
                "pub fn ok_quant_unused_binder() -> U32 {\n"
                "    prove forall(_i: U32 in 1u32..1u32, positive(0u32) >= 0u32)\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "quant_inverted_arr_len_not_exists_pos",
            (
                "pub fn ok_inv_not_exists(a: &Array<U32>) -> U32 {\n"
                "    requires a.length >= 5u32 && a.length <= 2u32\n"
                "    prove !exists(i: U32 in a.length..3u32, i < 3u32)\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_forward_nested_const_pos",
            pos_def + (
                "pub fn ok_old_fwd_nested() -> U32 {\n"
                "    prove old(positive(fwd_inner(1u32))) >= 0u32\n"
                "    0u32\n"
                "}\n"
                "fn fwd_inner(k: U32) -> U32 {\n"
                "    requires k > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    k\n"
                "}\n"
            ),
        ),
        (
            "old_mixed_args_first_pos",
            (
                "fn first_pos(a: U32, b: U32) -> U32 {\n"
                "    requires a > 0u32\n"
                "    returns(v => v >= 0u32)\n"
                "    a + (b - b)\n"
                "}\n"
                "pub fn ok_old_mixed_first(x: U32) -> U32 {\n"
                "    prove old(first_pos(1u32, x)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_lit_recv_method_pos",
            (
                "fn U32::pos(self: U32) -> U32 {\n"
                "    requires self > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    self\n"
                "}\n"
                "pub fn ok_old_lit_recv() -> U32 {\n"
                "    prove old((1u32).pos()) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_chained_lit_recv_pos",
            (
                "fn U32::pos(self: U32) -> U32 {\n"
                "    requires self > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    self\n"
                "}\n"
                "pub fn ok_old_chained_lit_recv() -> U32 {\n"
                "    prove old((1u32).pos().pos()) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_generic_call_args_pos",
            (
                "fn gpos<T>(x: U32, t: T) -> U32 {\n"
                "    requires x > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    let _ = t;\n"
                "    x\n"
                "}\n"
                "pub fn ok_old_gpos() -> U32 {\n"
                "    prove old(gpos(1u32, 7u32)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_generic_mixed_const_var_pos",
            (
                "fn gpos<T>(x: U32, t: T) -> U32 {\n"
                "    requires x > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    let _ = t;\n"
                "    x\n"
                "}\n"
                "pub fn ok_old_gpos_mixed(x: U32) -> U32 {\n"
                "    prove old(gpos(1u32, x)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_generic_method_lit_recv_pos",
            (
                "fn U32::gpos_m<T>(self: U32, t: T) -> U32 {\n"
                "    requires self > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    let _ = t;\n"
                "    self\n"
                "}\n"
                "pub fn ok_old_gpos_m() -> U32 {\n"
                "    prove old((1u32).gpos_m(7u32)) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_branch_if_false_dead_pos",
            pos_def + (
                "pub fn ok_old_if_false() -> U32 {\n"
                "    prove old(if false { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_branch_if_1_eq_2_dead_pos",
            pos_def + (
                "pub fn ok_old_if_1_eq_2() -> U32 {\n"
                "    prove old(if 1u32 == 2u32 { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_branch_if_true_else_dead_pos",
            pos_def + (
                "pub fn ok_old_if_true_else_dead() -> U32 {\n"
                "    prove old(if true { 1u32 } else { positive(0u32) }) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_branch_nested_const_if_pos",
            pos_def + (
                "pub fn ok_old_nested_const_if() -> U32 {\n"
                "    prove old(if true { if false { positive(0u32) } else { 1u32 } } else { positive(0u32) }) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_branch_short_circuit_dead_pos",
            pos_def + (
                "pub fn ok_old_short_circuit() -> U32 {\n"
                "    prove (old(false && positive(0u32) > 0u32) || true) && (old(true || positive(0u32) > 0u32) || true)\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_branch_const_match_dead_pos",
            pos_def + (
                "enum E { A; B; }\n"
                "pub fn ok_old_const_match() -> U32 {\n"
                "    prove old(match E::A { E::B => positive(0u32); E::A => 1u32; }) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_strview_direct_pos",
            (
                "fn ns(s: StrView) -> U32 {\n"
                "    requires s.len > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    s.len\n"
                "}\n"
                "pub fn ok_old_sv_direct(z: U32) -> U32 {\n"
                "    prove old(ns(\"abc\")) >= 0u32\n"
                "    z\n"
                "}\n"
            ),
        ),
        (
            "old_strview_method_pos",
            (
                "fn ns(s: StrView) -> U32 {\n"
                "    requires s.len > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    s.len\n"
                "}\n"
                "pub fn ok_old_sv_method(z: U32) -> U32 {\n"
                "    prove old(\"abc\".ns()) >= 0u32\n"
                "    z\n"
                "}\n"
            ),
        ),
        (
            "old_strview_generic_pos",
            (
                "fn gns<T>(s: StrView, t: T) -> U32 {\n"
                "    requires s.len > 0u32\n"
                "    returns(v => v > 0u32)\n"
                "    let _ = t;\n"
                "    s.len\n"
                "}\n"
                "pub fn ok_old_sv_generic(z: U32) -> U32 {\n"
                "    prove old(gns(\"abc\", 1u32)) >= 0u32 && old(\"abc\".gns(1u32)) >= 0u32\n"
                "    z\n"
                "}\n"
            ),
        ),
        (
            "old_impl_ops_326_pos",
            (
                "enum SV { SV(StrView); }\n"
                "#impl(bitnot)\n"
                "fn SV::bitnot(a: SV) -> SV {\n"
                "    requires match a { SV(s) => s }.len > 0u32\n"
                "    prove true\n"
                "    a\n"
                "}\n"
                "#impl(neg)\n"
                "fn SV::neg(a: SV) -> SV {\n"
                "    requires match a { SV(s) => s }.len > 0u32\n"
                "    prove true\n"
                "    a\n"
                "}\n"
                "#impl(add)\n"
                "fn SV::add(a: SV, b: SV) -> SV {\n"
                "    requires match a { SV(s) => s }.len > 0u32 && match b { SV(s) => s }.len > 0u32\n"
                "    prove true\n"
                "    let _ = b;\n"
                "    a\n"
                "}\n"
                "#impl(xor)\n"
                "fn SV::xor(a: SV, b: SV) -> SV {\n"
                "    requires match a { SV(s) => s }.len > 0u32 && match b { SV(s) => s }.len > 0u32\n"
                "    prove true\n"
                "    let _ = b;\n"
                "    a\n"
                "}\n"
                "#impl(shl)\n"
                "fn SV::shl(a: SV, n: U32) -> SV {\n"
                "    requires match a { SV(s) => s }.len > 0u32 && n > 0u32 && n < 16u32\n"
                "    prove true\n"
                "    let _ = n;\n"
                "    a\n"
                "}\n"
                "#impl(shr)\n"
                "fn SV::shr(a: SV, n: U32) -> SV {\n"
                "    requires match a { SV(s) => s }.len > 0u32 && n > 0u32 && n < 16u32\n"
                "    prove true\n"
                "    let _ = n;\n"
                "    a\n"
                "}\n"
                "#impl(eq)\n"
                "fn SV::eq(a: SV, b: SV) -> Bool {\n"
                "    requires match a { SV(s) => s }.len > 0u32 && match b { SV(s) => s }.len > 0u32\n"
                "    prove true\n"
                "    match a { SV(s) => s }.len == match b { SV(s) => s }.len\n"
                "}\n"
                "struct Box1 { v: U32; }\n"
                "#impl(shl)\n"
                "fn Box1::shl(a: Box1, n: U32) -> Box1 {\n"
                "    requires n > 0u32 && n < 16u32\n"
                "    prove true\n"
                "    let _ = n;\n"
                "    a\n"
                "}\n"
                "pub fn ok_old_impl_ops(z: U32) -> U32 {\n"
                "    prove old(match ~SV::SV(\"abc\") { SV(s) => s }.len) >= 0u32\n"
                "    prove old(match -SV::SV(\"abc\") { SV(s) => s }.len) >= 0u32\n"
                "    prove old(match (SV::SV(\"abc\") + SV::SV(\"d\")) { SV(s) => s }.len) >= 0u32\n"
                "    prove old(match (SV::SV(\"abc\") ^ SV::SV(\"d\")) { SV(s) => s }.len) >= 0u32\n"
                "    prove old(match (SV::SV(\"abc\") << 1u32) { SV(s) => s }.len) >= 0u32\n"
                "    prove old(match (SV::SV(\"abc\") >> 1u32) { SV(s) => s }.len) >= 0u32\n"
                "    prove old(SV::SV(\"abc\") == SV::SV(\"d\")) || true\n"
                "    prove old(match BitNot::bitnot(SV::SV(\"abc\")) { SV(s) => s }.len) >= 0u32\n"
                "    prove old(match Xor::xor(SV::SV(\"abc\"), SV::SV(\"d\")) { SV(s) => s }.len) >= 0u32\n"
                "    prove old(match Shl::shl(SV::SV(\"abc\"), 1u32) { SV(s) => s }.len) >= 0u32\n"
                "    prove old((Box1::{ v: 1u32 } << 2u32).v) >= 0u32\n"
                "    z\n"
                "}\n"
            ),
        ),
        (
            "old_scalar_match_u32_pos",
            pos_def + (
                "pub fn ok_old_scalar_match_u32(z: U32) -> U32 {\n"
                "    prove old(positive(match 2u32 {\n"
                "        0u32 => 0u32; 1u32 => 0u32; 2u32 => 1u32; 3u32 => 0u32;\n"
                "        4u32 => 0u32; 5u32 => 0u32; _ => 0u32;\n"
                "    })) >= 0u32\n"
                "    prove old(if 0u32 == match 2u32 {\n"
                "        0u32 => 0u32; 1u32 => 0u32; 2u32 => 1u32; 3u32 => 0u32;\n"
                "        4u32 => 0u32; 5u32 => 0u32; _ => 0u32;\n"
                "    } { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    z\n"
                "}\n"
            ),
        ),
        (
            "old_branch_implies_dead_pos",
            pos_def + (
                "pub fn ok_old_implies_dead(z: U32) -> U32 {\n"
                "    prove old(false ==> (positive(0u32) > 0u32)) || true\n"
                "    z\n"
                "}\n"
            ),
        ),
        (
            "old_branch_if_is_guard_dead_pos",
            pos_def + (
                "enum E { A; B; }\n"
                "pub fn ok_old_if_is_guard_dead(e: E) -> U32 {\n"
                "    prove old(if e is E::A && false { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_branch_match_guard_dead_pos",
            pos_def + (
                "enum E { A; B; }\n"
                "pub fn ok_old_match_guard_dead(e: E) -> U32 {\n"
                "    prove old(match e { E::A if false => positive(0u32); _ => 1u32; }) >= 0u32\n"
                "    0u32\n"
                "}\n"
            ),
        ),
        (
            "old_phi_consumed_in_old_pos",
            pos_def + (
                "pub fn ok_old_phi_consumed(z: U32) -> U32 {\n"
                "    prove old(positive(if true { 1u32 } else { 2u32 })) >= 0u32\n"
                "    z\n"
                "}\n"
            ),
        ),
        (
            "old_math_cmp_dead_pos",
            pos_def + (
                "pub fn ok_old_math_cmp_dead(z: U32) -> U32 {\n"
                "    prove old(if MathInt::from(1i32) < MathInt::from(0i32) { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    z\n"
                "}\n"
            ),
        ),
        (
            "old_select_dag15_linear_pos",
            pos_def + (
                "fn mkb(b: Bool) -> Bool { returns(r => r == b); b }\n"
                "fn sel_b(c: Bool, a: Bool, b: Bool) -> Bool {\n"
                "    guard false return false;\n"
                "    prove true\n"
                "    if c { a } else { b }\n"
                "}\n"
                "fn dag_b(c: Bool, t0: Bool, u0: Bool) -> Bool {\n"
                "    guard false return false;\n"
                "    prove true\n"
                "    let t1 = sel_b(c, t0, u0); let u1 = sel_b(c, u0, t0);\n"
                "    let t2 = sel_b(t1, t1, u1); let u2 = sel_b(u1, t1, u1);\n"
                "    let t3 = sel_b(t2, t2, u2); let u3 = sel_b(u2, t2, u2);\n"
                "    let t4 = sel_b(t3, t3, u3); let u4 = sel_b(u3, t3, u3);\n"
                "    let t5 = sel_b(t4, t4, u4); let u5 = sel_b(u4, t4, u4);\n"
                "    let t6 = sel_b(t5, t5, u5); let u6 = sel_b(u5, t5, u5);\n"
                "    let t7 = sel_b(t6, t6, u6); let u7 = sel_b(u6, t6, u6);\n"
                "    let t8 = sel_b(t7, t7, u7); let u8 = sel_b(u7, t7, u7);\n"
                "    let t9 = sel_b(t8, t8, u8); let u9 = sel_b(u8, t8, u8);\n"
                "    let t10 = sel_b(t9, t9, u9); let u10 = sel_b(u9, t9, u9);\n"
                "    let t11 = sel_b(t10, t10, u10); let u11 = sel_b(u10, t10, u10);\n"
                "    let t12 = sel_b(t11, t11, u11); let u12 = sel_b(u11, t11, u11);\n"
                "    let t13 = sel_b(t12, t12, u12); let u13 = sel_b(u12, t12, u12);\n"
                "    let t14 = sel_b(t13, t13, u13); let u14 = sel_b(u13, t13, u13);\n"
                "    sel_b(t14, t14, u14)\n"
                "}\n"
                "pub fn ok_old_select_dag15(z: U32) -> U32 {\n"
                "    prove old(if dag_b(mkb(true), false, false) { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    prove old(if dag_b(mkb(true), false, false) { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    prove old(if dag_b(mkb(true), false, false) { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    prove old(if dag_b(mkb(true), false, false) { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    prove old(if dag_b(mkb(true), false, false) { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    prove old(if dag_b(mkb(true), false, false) { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    prove old(if dag_b(mkb(true), false, false) { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    prove old(if dag_b(mkb(true), false, false) { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    prove old(if dag_b(mkb(true), false, false) { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    prove old(if dag_b(mkb(true), false, false) { positive(0u32) } else { 1u32 }) >= 0u32\n"
                "    z\n"
                "}\n"
            ),
        ),
    ]

    for name, src in pos_cases:
        p = reg_dir / f"pos_{name}.dew"
        p.write_text(src, encoding="utf-8")
        t_pos0 = time.monotonic()
        r = run([str(compiler), "--prove-only", "--prove-strict", str(p)], check=False)
        t_pos_s = time.monotonic() - t_pos0
        if r.returncode != 0:
            raise RuntimeError(
                f"B07 positive `{name}` must pass --prove-strict, got rc={r.returncode}:\n{r.stderr}"
            )
        if name == "old_select_dag15_linear_pos" and t_pos_s > 0.5:
            raise RuntimeError(
                f"B07 positive `{name}` exceeded linear time budget: {t_pos_s:.3f}s > 0.500s"
            )

    non_strict_pos_cases: list[tuple[str, str]] = [
        (
            "sched_zero_req_assume_taint_pos",
            (
                "fn dirty() -> U32 {\n"
                "    returns(v => v >= 1u32)\n"
                "    assume true\n"
                "    1u32\n"
                "}\n"
                "lemma clean_lem() {\n"
                "    prove dirty() >= 0u32\n"
                "}\n"
                "recursive lemma rec_lem(n: U32) {\n"
                "    decreases n\n"
                "    if n > 0u32 {\n"
                "        proof { clean_lem(); }\n"
                "        proof { rec_lem(n - 1u32); }\n"
                "    }\n"
                "    prove true\n"
                "}\n"
            ),
        ),
    ]
    for name, src in non_strict_pos_cases:
        p = reg_dir / f"pos_nonstrict_{name}.dew"
        p.write_text(src, encoding="utf-8")
        r = run([str(compiler), "--prove-only", str(p)], check=False)
        if r.returncode != 0:
            raise RuntimeError(
                f"B07 non-strict positive `{name}` must pass --prove-only, got rc={r.returncode}:\n{r.stderr}"
            )

    print(
        f"  [ok] B07 proof-expression call precondition regressions passed "
        f"({len(neg_cases)} fail-closed negatives + 1 x86_64 dead-prune + {len(verdict_cases)} exact-verdict + "
        f"{len(c_neg_cases)} C99 neg / {len(c_pos_cases)} C99 pos + dew prove CLI + "
        f"{len(pos_cases)} strict / {len(non_strict_pos_cases)} non-strict valid positives)"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", default=str(ROOT / "build/dewdrop-dew"))
    ap.add_argument("--dew", default=str(ROOT / "build/dew"))
    ap.add_argument("--self-host-only", action="store_true")
    ap.add_argument("--cli-tools-only", action="store_true")
    ap.add_argument("--runtime-only", action="store_true")
    ap.add_argument("--stdlib-only", action="store_true")
    ap.add_argument("--scripts-only", action="store_true")
    args = ap.parse_args()
    compiler = Path(args.compiler).resolve()
    dew_cli = Path(args.dew).resolve()

    print(f"Running formal verification (`--prove`) checks with {compiler}")
    with tempfile.TemporaryDirectory(dir=ROOT / "build", prefix="tmp_fv_") as td:
        tmp = Path(td)
        if args.cli_tools_only:
            check_cli_tools_prove(compiler)
        elif args.self_host_only:
            check_self_host_prove(compiler, tmp)
        elif args.runtime_only:
            check_runtime_prove(compiler, tmp)
        elif args.stdlib_only:
            check_stdlib_prove(compiler, tmp)
        elif args.scripts_only:
            check_scripts_dew_prove(compiler)
        else:
            suites = [
                ("adversarial_tcb", lambda d: check_adversarial_tcb(dew_cli, d)),
                ("adversarial_quantifier_tcb", lambda d: check_adversarial_quantifier_tcb(compiler, dew_cli, d)),
                ("adversarial_lean_kcore_tcb", lambda d: check_adversarial_lean_kcore_tcb(compiler, dew_cli, d)),
                ("adversarial_cbmc_tcb", lambda d: check_adversarial_cbmc_tcb(dew_cli, d)),
                ("cbmc_c_proofs", lambda d: check_cbmc_c_proofs(compiler, dew_cli, d)),
                ("positive_and_optimizer_parity", lambda d: check_positive_and_optimizer_parity(compiler, dew_cli, d)),
                ("flag_off_byte_identity", lambda d: check_flag_off_byte_identity(compiler, d)),
                ("negative_proofs", lambda d: check_negative_proofs(compiler, d)),
                ("prove_strict", lambda d: check_prove_strict(compiler, dew_cli, d)),
                ("phase1_compositional_lemmas", lambda d: check_phase1_compositional_lemmas(dew_cli, d)),
                ("phase2_generics_cases_calc_rw", lambda d: check_phase2_generics_cases_calc_rw(dew_cli, d)),
                ("phase3_inductive_lemmas", lambda d: check_phase3_inductive_lemmas(dew_cli, d)),
                ("phase4_quantifiers_and_old", lambda d: check_phase4_quantifiers_and_old(dew_cli, d)),
                ("phase5_math_types_and_tactics", lambda d: check_phase5_math_types_and_tactics(dew_cli, d)),
                ("phase6_lean_parity", lambda d: check_phase6_lean_parity(dew_cli, d)),
                ("prover_regressions", lambda d: check_prover_regressions(compiler, dew_cli, d)),
                ("wave3_prover_ergonomics", lambda d: check_wave3_prover_ergonomics(compiler, dew_cli, d)),
                ("wave4_scratch_and_checked_math", lambda d: check_wave4_scratch_and_checked_math(compiler, dew_cli, d)),
                ("prove_length_and_bitcount", lambda d: check_prove_length_and_bitcount_regressions(compiler, d)),
                ("prove_inlining_and_codegen_parity", lambda d: check_prove_inlining_and_codegen_parity(compiler, d)),
                ("warn_unused_diagnostics", lambda d: check_warn_unused_diagnostics(compiler, d)),
                ("wishlist_item2_64bit_report_and_fuel", lambda d: check_wishlist_item2_64bit_report_and_fuel(compiler, d)),
                ("dewos1_early_return_conjunction", lambda d: check_dewos1_early_return_conjunction(compiler, d)),
                ("c2w2a_prover_soundness", lambda d: check_c2w2a_prover_soundness_regressions(compiler, dew_cli, d)),
                ("prover_scratch_reclamation", lambda d: check_prover_scratch_reclamation_regressions(compiler, d)),
                ("callee_returns_binding_collision", lambda d: check_callee_returns_binding_collision_regressions(compiler, d)),
                ("window_sub_bound", lambda d: check_window_sub_bound_regressions(compiler, d)),
                ("dewos2_inliner_const_prover", lambda d: check_dewos2_inliner_const_prover_regressions(compiler, d)),
                ("dewos3_crypto_spectre_cpu", lambda d: check_dewos3_crypto_spectre_cpu_regressions(compiler, dew_cli, d)),
                ("b07_prove_call_requires", lambda d: check_b07_prove_call_requires_regressions(compiler, dew_cli, d)),
                ("cli_tools_prove", lambda _d: check_cli_tools_prove(compiler)),
                ("runtime_prove", lambda d: check_runtime_prove(compiler, d)),
                ("stdlib_prove", lambda d: check_stdlib_prove(compiler, d)),
                ("scripts_dew_prove", lambda _d: check_scripts_dew_prove(compiler)),
            ]
            workers = min(4, os.cpu_count() or 2)
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futs = []
                for idx, (name, fn) in enumerate(suites):
                    sub = tmp / f"suite_{idx:02d}_{name}"
                    sub.mkdir(parents=True, exist_ok=True)
                    futs.append((name, pool.submit(fn, sub)))
                for name, fut in futs:
                    fut.result()
            sh_dir = tmp / "self_host_prove"
            sh_dir.mkdir(parents=True, exist_ok=True)
            check_self_host_prove(compiler, sh_dir)
    print("All formal verification (`--prove`) checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
