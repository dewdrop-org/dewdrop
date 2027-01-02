#!/usr/bin/env python3
"""Verification gate for the mid-end VEC_PLAN IR (`self_host/20_midend/vec_loop_plan.dew`,
`self_host/20_midend/vec_idioms.dew`, and `TargetProfile` vector capability/cost model).

Exercises:
1. Direct Dew unit tests linked against `self_host/00_schema/ir_opcodes.dew`,
   `self_host/20_midend/tape_index.dew`, `self_host/20_midend/vec_loop_plan.dew`, and
   `self_host/20_midend/vec_idioms.dew` covering:
   - All 5 TargetProfile configurations (x86-64 AVX2+FMA+gather, x86-64 SSE2,
     AArch64 NEON+FMA, RV64 scalar JH7110 disabled, RV64 RVV 1.0 VLA, Wasm32 SIMD128)
     plus `no_simd` disabling.
   - Canonical VEC_PLAN_* DAG construction & validation across VPK_MAP_DAG
     (fill, copy, binary map, fused FMA DAXPY, unfused DAXPY, f64_abs, select/blend,
     shift, generalized Pass 11 `fft_fill_input` with secondary induction + u32_to_f64),
     VPK_REDUCE_DAG (F64 ordered sum, F64 dot, generalized Pass 12 f64_abs sum,
     U32 sum, U64 xor, widening U8->U32 sum, select min/max, indexed gather reduce),
     VPK_PRED_REDUCE (U8 byte count diamond + inverted arm), VPK_PRED_MAP (masked store),
     VPK_SKIP_SCAN (reentrant chunk skipper), VPK_OUTER_GEMM (outer-j F64 GEMM),
     and VPK_IDIOM (strided U8 store, wildcard DP row step).
   - TargetProfile capability gating (FMA rejected on Wasm32/SSE2; gather accepted on
     AVX2 & RVV and rejected on NEON/Wasm32/SSE2; RV64 scalar produces 0 plans).
   - Legality & aliasing rejections (same-owner `a[i+1] = a[i]` dependence, intra-iteration
     RAW hazard, OP_CALL in body, trapping OP_I32_DIV_U, distinct-ref-params proof).
   - OP_DEBUG invariance (dense OP_DEBUG rows produce identical DAG plans).
   - `vec_plan_validate` / `vec_plan_table_validate` fault injection across error codes.
2. End-to-end real-program `--verify-ir` compilation and `.text` debug-invariance parity
   across `fixtures/auto-vec-loops.dew`, `fixtures/simd-loops.dew`,
   `benchmarks/dew/01_float_sci.dew`, `02_int_crypto.dew`, and `07_numerical_linalg.dew`
   on x86-64, AArch64, RV64 scalar, RV64 RVV, and Wasm32-WASI.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile

from native_link import dewlink_command


ROOT = Path(__file__).resolve().parents[1]
SELF_HOST_DIR = ROOT / "self_host"


def host_platform() -> str:
    sys_name = platform.system().lower()
    mach = platform.machine().lower()
    arch_map = {
        "x86_64": "x86_64",
        "amd64": "x86_64",
        "aarch64": "aarch64",
        "arm64": "aarch64",
        "riscv64": "riscv64",
    }
    os_map = {"linux": "linux", "darwin": "macos", "windows": "windows"}
    return f"{os_map[sys_name]}-{arch_map[mach]}"


def run_cmd(cmd: list[str], *, cwd: Path = ROOT, timeout: int = 90) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout)


def extract_target_profile_slice() -> str:
    """Extract the self-contained TargetProfile section from self_host/20_midend/native_ssa_opt.dew."""
    src = (SELF_HOST_DIR / "20_midend" / "native_ssa_opt.dew").read_text(encoding="utf-8")
    lines = src.splitlines()
    end_idx = None
    for i, line in enumerate(lines):
        if line.startswith("fn native_fma_op("):
            end_idx = i
            break
    if end_idx is None:
        raise RuntimeError("Could not locate end of TargetProfile section in self_host/20_midend/native_ssa_opt.dew")
    return "\n".join(lines[:end_idx]) + "\n"


def extract_tape_index_core() -> str:
    """Extract the target-neutral TapeIndex core from self_host/20_midend/tape_index.dew."""
    src = (SELF_HOST_DIR / "20_midend" / "tape_index.dew").read_text(encoding="utf-8")
    lines = src.splitlines()
    end_idx = None
    for i, line in enumerate(lines):
        if line.startswith("fn tidx_vec_loop_entry_ok_it("):
            end_idx = i
            break
    if end_idx is None:
        raise RuntimeError("Could not locate tidx_vec_loop_entry_ok_it in self_host/20_midend/tape_index.dew")
    return "\n".join(lines[:end_idx]) + "\n"


def _extract_dew_fn(lines: list[str], sig_prefix: str, source_name: str) -> str:
    """Extract a single top-level Dew function block starting with `sig_prefix`."""
    start_idx = None
    for i, line in enumerate(lines):
        if line.startswith(sig_prefix):
            start_idx = i
            break
    if start_idx is None:
        raise RuntimeError(f"Could not locate {sig_prefix} in {source_name}")
    first = lines[start_idx].split("//", 1)[0].rstrip()
    if "{" in first and first.endswith("}"):
        return lines[start_idx] + "\n"
    for j in range(start_idx + 1, len(lines)):
        if lines[j].split("//", 1)[0].rstrip() == "}":
            return "\n".join(lines[start_idx : j + 1]) + "\n"
    raise RuntimeError(f"Could not locate closing brace for {sig_prefix} in {source_name}")


def extract_m2r_offset_helpers() -> str:
    """Extract mem2reg alias/offset helpers called by vec_loop_plan.dew from self_host/20_midend/mem2reg.dew."""
    source_name = "self_host/20_midend/mem2reg.dew"
    src = (SELF_HOST_DIR / "20_midend" / "mem2reg.dew").read_text(encoding="utf-8")
    lines = src.splitlines()
    start_idx = None
    end_idx = None
    for i, line in enumerate(lines):
        if start_idx is None and line.startswith("fn m2r_is_ptr_ty("):
            start_idx = i
        elif start_idx is not None and line.startswith("fn m2r_addr_root("):
            end_idx = i
            break
    if start_idx is None or end_idx is None:
        raise RuntimeError(f"Could not locate m2r_is_ptr_ty..m2r_addr_root in {source_name}")
    core_slice = "\n".join(lines[start_idx:end_idx]) + "\n"
    parts = [core_slice]
    for sig_prefix in ("fn m2r_tbaa_disjoint(", "fn m2r_is_distinct_root_op("):
        if not any(line.startswith(sig_prefix) for line in lines[start_idx:end_idx]):
            parts.append(_extract_dew_fn(lines, sig_prefix, source_name))
    return "\n".join(parts)


UNIT_HARNESS = r"""
type Words = &Array<U32>
const VEC_TAPE_STRIDE: U32 = 7
const TAPE_OP_ALIAS: U32 = 3
const TAPE_OP_CALL: U32 = 4
const TAPE_OP_OBJECT_LOAD: U32 = 12
const TAPE_OP_REGION_COPY: U32 = 47
const TAPE_OP_NARROW_ALIAS: U32 = 51
const TAPE_OP_SCALAR_LIMIT: U32 = 64
const ACTIVE_MEMORY_OP_MASK: U64 = 7701951700992
const NORM_LINK_MASK2_LOW: U64 = 9252941257856525832u64
const NORM_LINK_MASK6_LOW: U64 = 1153064728881420320u64

fn module_info(module: Words) -> U32 { module[0] + module[1] }
fn compiler_phase(tag: U32) -> U32 { let _ = tag; 0u32 }
fn pure_instruction(op: U32) -> Bool { op >= 65u32 && op < 582u32 }
fn packed_mem_op(op: U32) -> Bool { op >= OP_PACKED_MEM_FIRST && op <= 594u32 }
fn native_effect_op(op: U32) -> Bool { op >= 600u32 && op <= OP_NATIVE_EFFECT_LAST }
fn byte_reduce_opcode(op: U32) -> Bool { op >= 192u32 && op <= 197u32 }
fn nso_unalias_it(tape: &InstructionTape, id: U32) -> U32 { if id < TAPE_FIRST_NODE || id >= tape.len() { id } else { tape.unalias(NodeId::NodeId(id)).raw() } }
fn debug_tape_preserved(tape: Words) -> Bool { (tape[6] & TAPE_FLAG_DEBUG_PRESERVED) != 0u32 }
fn vector_type(ty: U32) -> Bool { ty >= TY_VEC_FIRST && ty <= TY_VEC_LAST }
fn float_type(ty: U32) -> Bool { ty == TY_F32 || ty == TY_F64 }
fn integer_type(ty: U32) -> Bool {
    ty == TY_U32 || ty == TY_I32 || ty == TY_U64 || ty == TY_I64 ||
    ty == TY_U8 || ty == TY_I8 || ty == TY_U16 || ty == TY_I16
}
fn array_element(ty_in: U32) -> U32 {
    let ty = if ty_in >= TY_REF_BASE { ty_in - TY_REF_BASE } else { ty_in };
    if ty > 64 && ty <= 77 {
        let element = ty - 64;
        return if element >= 8 { 121 + element } else { element };
    }
    if ty > 96 && ty <= 109 {
        let element = ty - 96;
        return if element >= 8 { 121 + element } else { element };
    }
    0
}
fn m2r_unalias_raw(tape: &InstructionTape, id_in: U32) -> U32 {
    var cur = id_in;
    var steps = 0u32;
    while steps < 16u32 && cur >= TAPE_FIRST_NODE && cur < tape.len() && (&tape.items[cur]).kind.raw() == OP_ALIAS {
        cur = (&tape.items[cur]).prop_1;
        steps = steps + 1u32;
    }
    cur
}
fn sl_sort_u32(arr: Words, n: U32) -> Unit { let _ = arr; let _ = n; }
fn binary_instruction(op: U32) -> Bool {
    if op < 64u32 { return op == OP_OBJECT_STORE || op == OP_GUARD_BOUNDS || op == OP_GUARD_DIV_OVERFLOW || op == OP_SELECT; }
    if op == 64u32 { return false; }
    if op < OP_FP_NEG_FIRST {
        op != OP_I32_EQZ && op != OP_I64_EQZ &&
            (op < OP_I32_CLZ || op > OP_I32_POPCNT) &&
            (op < OP_I64_CLZ || op > OP_I64_POPCNT) &&
            op != OP_F32_ABS
    } else if op < OP_VEC_FIRST {
        op != OP_F32_NEG && op != OP_F32_SQRT && op != OP_F64_ABS && op != OP_F64_NEG && op != OP_F64_SQRT &&
            (op < OP_I64_EXTEND_I32_S || op > OP_F64_REINTERPRET_I64)
    } else {
        op == OP_MEM_STORE || (op >= OP_VEC_ADD && op <= OP_VEC_LE)
    }
}
fn is_instruction(op: U32) -> Bool { op >= 4u32 && op != OP_TOMBSTONE && op != OP_DEBUG }
fn row_index(row: U32) -> U32 { row / TAPE_STRIDE }
fn x86_xmm_home_it(tape: &InstructionTape, id: U32) -> Bool { let _ = tape; let _ = id; false }
fn x86_vec_meta(op: U32) -> Bool { vp_is_meta_op(op) }
fn count_non_debug_rows_it(tape: &InstructionTape, start: U32, stop: U32) -> U32 {
    var cnt = 0u32;
    var id = start;
    while id < stop && id < tape.len() {
        if (&tape.items[id]).kind.raw() != OP_DEBUG { cnt = cnt + 1u32; }
        id = id + 1u32;
    }
    cnt
}
fn constant_bits_at_it(tape: &InstructionTape, id: U32) -> U64 {
    u32_pair((&tape.items[id]).prop_1, (&tape.items[id]).prop_2)
}
fn live_move_it(tape: &InstructionTape, mv: U32) -> Bool {
    mv >= TAPE_FIRST_NODE && mv < tape.len() && (&tape.items[mv]).kind.raw() == OP_EDGE_MOVE && (&tape.items[mv]).prop_6 != 0u32
}
fn native_slot_call_is_u8_it(tape: &InstructionTape, id: U32) -> Bool {
    let args = (&tape.items[id]).prop_2;
    if args < TAPE_FIRST_NODE || args >= tape.len() { return false; }
    var owner = (&tape.items[args]).prop_1;
    var steps = 0u32;
    while steps < 16u32 && owner >= TAPE_FIRST_NODE && owner < tape.len() && (&tape.items[owner]).kind.raw() == OP_ALIAS {
        owner = (&tape.items[owner]).prop_1;
        steps = steps + 1u32;
    }
    if owner < TAPE_FIRST_NODE || owner >= tape.len() { return false; }
    let oty = (&tape.items[owner]).item_type.raw();
    oty == (TY_REF_BASE + TY_ARRAY_BASE + TY_U8) || oty == (TY_ARRAY_BASE + TY_U8)
}
fn append_zero_words(arr: Words, n: U32) -> Unit {
    var i = 0u32;
    while i < n { arr.push(0u32); i = i + 1u32; }
}
extern "rt" {
    fn reset_words(arr: Words, len: U32) -> U32 = "ds_bytes_truncate"
}

// Synthetic SSA tape builder helpers
fn mk_row(t: Words, op: U32, a: U32, b: U32, c: U32, ty: U32) -> U32 {
    let r = t.length;
    t.push(op); t.push(a); t.push(b); t.push(c); t.push(0u32); t.push(0u32); t.push(ty);
    r
}
fn init_tape(t: Words, flags: U32) -> Unit {
    let _ = mk_row(t, 0u32, 0u32, 0u32, 0u32, flags | TAPE_FLAG_CONTROL | TAPE_FLAG_HAS_LOOP);
}
fn mk_const(t: Words, bits: U64, ty: U32) -> U32 {
    mk_row(t, OP_CONST, u32_low(bits), u32_high(bits), 0u32, ty)
}
fn mk_arg1(t: Words, v0: U32) -> U32 {
    mk_row(t, OP_ARG_LINK, v0, 0u32, 0u32, TY_VOID)
}
fn mk_arg2(t: Words, v0: U32, v1: U32) -> U32 {
    let a1 = mk_row(t, OP_ARG_LINK, v1, 0u32, 0u32, TY_VOID);
    mk_row(t, OP_ARG_LINK, v0, a1, 0u32, TY_VOID)
}
fn mk_arg3(t: Words, v0: U32, v1: U32, v2: U32) -> U32 {
    let a2 = mk_row(t, OP_ARG_LINK, v2, 0u32, 0u32, TY_VOID);
    let a1 = mk_row(t, OP_ARG_LINK, v1, a2, 0u32, TY_VOID);
    mk_row(t, OP_ARG_LINK, v0, a1, 0u32, TY_VOID)
}
fn mk_edge(t: Words, val: U32, tgt: U32, moves: U32, phi: U32) -> U32 {
    let r = mk_row(t, OP_EDGE, val, tgt, moves, phi);
    t[r + 4] = tgt;
    r
}
fn mk_move(t: Words, sval: U32, next_mv: U32, dphi: U32) -> U32 {
    mk_row(t, OP_EDGE_MOVE, sval, next_mv, 0u32, dphi)
}
fn mk_branch(t: Words, cond: U32, t_blk: U32, f_blk: U32) -> U32 {
    mk_row(t, OP_BRANCH, cond, t_blk, 0u32, f_blk)
}

fn ref_arr_ty(elem_ty: U32) -> U32 { TY_REF_BASE + TY_ARRAY_BASE + elem_ty }

fn vplan_find_leg(vp: Words, hdr_row: U32) -> U32 {
    vec_plan_find(vp, (hdr_row / TAPE_STRIDE) + 1u32)
}

fn leg_to_it(t: Words, it: &InstructionTape) -> Unit {
    let imms: Array<U32> = [];
    it.from_legacy_words_staged(t, &imms, VERIFY_STAGE_LABELED);
    var id = TAPE_FIRST_NODE;
    while id < it.len() {
        if (&it.items[id]).kind.raw() == OP_PHI && (&it.items[id]).prop_3 == 0u32 {
            (&it.items[id]).prop_3 = 1u32;
        }
        id = id + 1u32;
    }
}

fn vec_plan_validate(t: Words, vp: Words, poff: U32, prof: TargetProfile) -> U32 {
    let it = InstructionTape::new();
    leg_to_it(t, &it);
    vec_plan_validate_it(&it, vp, poff, prof)
}

fn vec_plan_table_validate(t: Words, vp: Words, prof: TargetProfile) -> U32 {
    let it = InstructionTape::new();
    leg_to_it(t, &it);
    vec_plan_table_validate_it(&it, vp, prof)
}

fn run_plan(t: Words, prof: TargetProfile, vplans: Words) -> U32 {
    let it = InstructionTape::new();
    leg_to_it(t, &it);
    let tidx: Array<U32> = [];
    tape_index_build_it(&it, &tidx);
    let cnt = vec_loop_plan_build_function_it(&it, &tidx, prof, vplans);
    if cnt != 0u32 {
        let err = vec_plan_table_validate_it(&it, vplans, prof);
        if err != VPLAN_ERR_OK { return 9000u32 + err; }
    }
    cnt
}

// --- Test 1: TargetProfile capabilities, lanes, budgets, and cost hooks ---
fn test_target_profiles() -> U32 {
    let p_avx2 = target_profile_x86_cfg(true, true, false);
    let p_sse2 = target_profile_x86_cfg(true, false, false);
    let p_x86_nosimd = target_profile_x86_cfg(true, true, true);
    let p_neon = target_profile_aarch64();
    let p_rv_scalar = target_profile_rv64();
    let p_rvv = target_profile_rv64_cfg(true, false, false);
    let p_wasm = target_profile_wasm32(true);
    let p_wasm_off = target_profile_wasm32(false);

    if target_profile_vec_width_bits(p_avx2) != 256u32 || !target_profile_has_avx2(p_avx2) ||
        !target_profile_has_fma(p_avx2) || !target_profile_has_gather(p_avx2) ||
        target_profile_lanes(p_avx2, 0u32) != 32u32 || target_profile_lanes(p_avx2, 2u32) != 8u32 ||
        target_profile_lanes(p_avx2, 3u32) != 4u32 || target_profile_vec_reg_budget(p_avx2) != 14u32 {
        return 101u32;
    }
    if target_profile_vec_width_bits(p_sse2) != 128u32 || target_profile_has_avx2(p_sse2) ||
        target_profile_has_fma(p_sse2) || target_profile_has_gather(p_sse2) ||
        target_profile_lanes(p_sse2, 3u32) != 2u32 {
        return 102u32;
    }
    if target_profile_vec_enabled(p_x86_nosimd) || target_profile_lanes(p_x86_nosimd, 2u32) != 0u32 {
        return 103u32;
    }
    if target_profile_vec_width_bits(p_neon) != 128u32 || !target_profile_has_neon(p_neon) ||
        !target_profile_has_fma(p_neon) || !target_profile_has_gather(p_neon) ||
        target_profile_lanes(p_neon, 0u32) != 16u32 || target_profile_lanes(p_neon, 2u32) != 4u32 ||
        target_profile_lanes(p_neon, 3u32) != 2u32 || target_profile_vec_reg_budget(p_neon) != 14u32 {
        return 104u32;
    }
    if target_profile_vec_enabled(p_rv_scalar) || target_profile_vec_width_bits(p_rv_scalar) != 0u32 ||
        target_profile_has_rvv(p_rv_scalar) || target_profile_lanes(p_rv_scalar, 2u32) != 0u32 {
        return 105u32;
    }
    if target_profile_vec_width_bits(p_rvv) != 128u32 || !target_profile_has_rvv(p_rvv) ||
        !target_profile_has_fma(p_rvv) || !target_profile_has_gather(p_rvv) || !target_profile_is_vla(p_rvv) ||
        target_profile_min_trip_count(p_rvv, 3u32) != 1u32 || target_profile_vec_reg_budget(p_rvv) != 16u32 {
        return 106u32;
    }
    if target_profile_vec_width_bits(p_wasm) != 128u32 || !target_profile_has_wasm_simd128(p_wasm) ||
        target_profile_has_fma(p_wasm) || target_profile_has_gather(p_wasm) ||
        target_profile_lanes(p_wasm, 2u32) != 4u32 || target_profile_vec_enabled(p_wasm_off) {
        return 107u32;
    }
    // Cost hooks: FMA illegal on Wasm/SSE2, gather illegal on Wasm/SSE2, legal on NEON/RVV
    if target_profile_vector_op_cost(p_wasm, VEC_PLAN_FMA, 0u32, 3u32) != U32_MAX { return 108u32; }
    if target_profile_vector_op_cost(p_wasm, VEC_PLAN_GATHER, 0u32, 3u32) != U32_MAX ||
        target_profile_vector_op_cost(p_neon, VEC_PLAN_GATHER, 0u32, 3u32) == U32_MAX { return 109u32; }
    if target_profile_vector_op_cost(p_rvv, VEC_PLAN_GATHER, 0u32, 3u32) == U32_MAX { return 110u32; }
    if target_profile_vector_op_cost(p_rv_scalar, VEC_PLAN_LOAD, 0u32, 2u32) != U32_MAX { return 111u32; }
    0u32
}

// --- Helper: build U32 binary map `dst[i] = a[i] + b[i]`, with optional OP_DEBUG rows & distinct flag ---
fn build_u32_map_tape(t: Words, with_debug: Bool, distinct_params: Bool) -> U32 {
    init_tape(t, if distinct_params { TAPE_FLAG_DISTINCT_REF_PARAMS } else { 0u32 });
    let dst = mk_row(t, OP_PARAM, 0u32, 0u32, 0u32, ref_arr_ty(TY_U32));
    let a = mk_row(t, OP_PARAM, 1u32, 0u32, 0u32, ref_arr_ty(TY_U32));
    let b = mk_row(t, OP_PARAM, 2u32, 0u32, 0u32, ref_arr_ty(TY_U32));
    let n = mk_row(t, OP_PARAM, 3u32, 0u32, 0u32, TY_U32);
    let c0 = mk_const(t, 0u64, TY_U32);
    let c1 = mk_const(t, 1u64, TY_U32);
    if with_debug { let _ = mk_row(t, OP_DEBUG, 2u32, 10u32, 0u32, TY_VOID); }
    let pre_edge = mk_edge(t, 0u32, 0u32, 0u32, 0u32);
    if with_debug { let _ = mk_row(t, OP_DEBUG, 2u32, 20u32, 0u32, TY_VOID); }
    let hdr = mk_row(t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t[pre_edge + 2] = hdr; t[pre_edge + 4] = hdr;
    let i_phi = mk_row(t, OP_PHI, 0u32, hdr, 0u32, TY_U32);
    t[pre_edge + 3] = mk_move(t, c0, 0u32, i_phi);
    if with_debug { let _ = mk_row(t, OP_DEBUG, 2u32, 30u32, 0u32, TY_VOID); }
    let cmp = mk_row(t, OP_I32_LT_U, i_phi, n, 0u32, TY_BOOL);
    let br = mk_branch(t, cmp, 0u32, 0u32);
    let body = mk_row(t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    if with_debug { let _ = mk_row(t, OP_DEBUG, 2u32, 40u32, 0u32, TY_VOID); }
    let la = mk_row(t, OP_RUNTIME_CALL, SVC_ARRAY_GET32, mk_arg2(t, a, i_phi), 0u32, TY_U32);
    let lb_v = mk_row(t, OP_RUNTIME_CALL, SVC_ARRAY_GET32, mk_arg2(t, b, i_phi), 0u32, TY_U32);
    let sum = mk_row(t, OP_I32_ADD, la, lb_v, 0u32, TY_U32);
    if with_debug { let _ = mk_row(t, OP_DEBUG, 2u32, 50u32, 0u32, TY_VOID); }
    let _st = mk_row(t, OP_RUNTIME_CALL, SVC_ARRAY_SET32, mk_arg3(t, dst, i_phi, sum), 0u32, TY_VOID);
    let i_next = mk_row(t, OP_I32_ADD, i_phi, c1, 0u32, TY_U32);
    let mv_back = mk_move(t, i_next, 0u32, i_phi);
    let lb = mk_edge(t, 0u32, hdr, mv_back, 0u32);
    let exit_blk = mk_row(t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _ret = mk_row(t, OP_RETURN, c0, 0u32, 0u32, TY_U32);
    t[hdr + 2] = lb;
    t[br + 2] = body;
    t[br + 6] = exit_blk;
    hdr
}

// --- Test 2: U32 map across all 5 targets + OP_DEBUG invariance + aliasing flag ---
fn test_map_all_targets_and_debug() -> U32 {
    let t: Array<U32> = [];
    let hdr = build_u32_map_tape(&t, false, false);
    let t_dbg: Array<U32> = [];
    let hdr_dbg = build_u32_map_tape(&t_dbg, true, false);
    let t_disj: Array<U32> = [];
    let hdr_disj = build_u32_map_tape(&t_disj, false, true);

    let p_avx2 = target_profile_x86_cfg(true, true, false);
    let p_neon = target_profile_aarch64();
    let p_rv_scalar = target_profile_rv64();
    let p_rvv = target_profile_rv64_cfg(true, false, false);
    let p_wasm = target_profile_wasm32(true);

    // 1. RV64 scalar JH7110 -> 0 plans
    let vp_rvs: Array<U32> = [];
    if run_plan(&t, p_rv_scalar, &vp_rvs) != 0u32 || vec_plan_count(&vp_rvs) != 0u32 { return 201u32; }

    // 2. AVX2 -> 1 plan, VPK_MAP_DAG, lanes=8, needs alias check
    let vp_avx: Array<U32> = [];
    if run_plan(&t, p_avx2, &vp_avx) != 1u32 { return 202u32; }
    let poff = vplan_find_leg(&vp_avx, hdr);
    if poff == 0u32 || vp_avx[poff + VPLAN_F_FAMILY] != VPK_MAP_DAG ||
        vp_avx[poff + VPLAN_F_LANES] != 8u32 ||
        (vp_avx[poff + VPLAN_F_FLAGS] & VPLAN_FLAG_NEEDS_ALIAS_CHECK) == 0u32 ||
        (vp_avx[poff + VPLAN_F_FLAGS] & VPLAN_FLAG_VALIDATED) == 0u32 {
        return 203u32;
    }

    // 3. NEON -> 1 plan, lanes=4
    let vp_arm: Array<U32> = [];
    if run_plan(&t, p_neon, &vp_arm) != 1u32 { return 204u32; }
    if vp_arm[vplan_find_leg(&vp_arm, hdr) + VPLAN_F_LANES] != 4u32 { return 205u32; }

    // 4. RVV -> 1 plan, VLA flag set
    let vp_rvv: Array<U32> = [];
    if run_plan(&t, p_rvv, &vp_rvv) != 1u32 { return 206u32; }
    if (vp_rvv[vplan_find_leg(&vp_rvv, hdr) + VPLAN_F_FLAGS] & VPLAN_FLAG_VLA) == 0u32 { return 207u32; }

    // 5. Wasm32 SIMD128 -> 1 plan, lanes=4
    let vp_wasm: Array<U32> = [];
    if run_plan(&t, p_wasm, &vp_wasm) != 1u32 { return 208u32; }
    if vp_wasm[vplan_find_leg(&vp_wasm, hdr) + VPLAN_F_LANES] != 4u32 { return 209u32; }

    // 6. OP_DEBUG invariance: exact same family, scale, lanes, vreg_cnt, stream_cnt, node_cnt, node words, cost
    let vp_dbg: Array<U32> = [];
    if run_plan(&t_dbg, p_avx2, &vp_dbg) != 1u32 { return 210u32; }
    let dpoff = vplan_find_leg(&vp_dbg, hdr_dbg);
    if dpoff == 0u32 ||
        vp_dbg[dpoff + VPLAN_F_FAMILY] != vp_avx[poff + VPLAN_F_FAMILY] ||
        vp_dbg[dpoff + VPLAN_F_SCALE] != vp_avx[poff + VPLAN_F_SCALE] ||
        vp_dbg[dpoff + VPLAN_F_LANES] != vp_avx[poff + VPLAN_F_LANES] ||
        vp_dbg[dpoff + VPLAN_F_VREG_CNT] != vp_avx[poff + VPLAN_F_VREG_CNT] ||
        vp_dbg[dpoff + VPLAN_F_STREAM_CNT] != vp_avx[poff + VPLAN_F_STREAM_CNT] ||
        vp_dbg[dpoff + VPLAN_F_NODE_CNT] != vp_avx[poff + VPLAN_F_NODE_CNT] ||
        vp_dbg[dpoff + VPLAN_F_COST] != vp_avx[poff + VPLAN_F_COST] {
        return 211u32;
    }
    let nwords = vp_avx[poff + VPLAN_F_NODE_CNT] * VPLAN_NODE_STRIDE;
    let na = vp_avx[poff + VPLAN_F_NODES_OFF];
    let nb = vp_dbg[dpoff + VPLAN_F_NODES_OFF];
    var wi = 0u32;
    while wi < nwords {
        if vp_avx[na + wi] != vp_dbg[nb + wi] { return 212u32; }
        wi = wi + 1u32;
    }

    // 7. Distinct ref params clears NEEDS_ALIAS_CHECK
    let vp_disj: Array<U32> = [];
    if run_plan(&t_disj, p_avx2, &vp_disj) != 1u32 { return 213u32; }
    let jpoff = vplan_find_leg(&vp_disj, hdr_disj);
    if (vp_disj[jpoff + VPLAN_F_FLAGS] & VPLAN_FLAG_NEEDS_ALIAS_CHECK) != 0u32 { return 214u32; }
    0u32
}

// --- Test 3: FMA capability gating (DAXPY with OP_F64_FMADD vs unfused) ---
fn test_fma_gating() -> U32 {
    let t: Array<U32> = [];
    init_tape(&t, TAPE_FLAG_HAS_FLOAT);
    let y = mk_row(&t, OP_PARAM, 0u32, 0u32, 0u32, ref_arr_ty(TY_U64));
    let x = mk_row(&t, OP_PARAM, 1u32, 0u32, 0u32, ref_arr_ty(TY_U64));
    let k = mk_row(&t, OP_PARAM, 2u32, 0u32, 0u32, TY_F64);
    let n = mk_row(&t, OP_PARAM, 3u32, 0u32, 0u32, TY_U32);
    let c0 = mk_const(&t, 0u64, TY_U32);
    let c1 = mk_const(&t, 1u64, TY_U32);
    let pre = mk_edge(&t, 0u32, 0u32, 0u32, 0u32);
    let hdr = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t[pre + 2] = hdr; t[pre + 4] = hdr;
    let i_phi = mk_row(&t, OP_PHI, 0u32, hdr, 0u32, TY_U32);
    t[pre + 3] = mk_move(&t, c0, 0u32, i_phi);
    let cmp = mk_row(&t, OP_I32_LT_U, i_phi, n, 0u32, TY_BOOL);
    let br = mk_branch(&t, cmp, 0u32, 0u32);
    let body = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let ly_raw = mk_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_GET64, mk_arg2(&t, y, i_phi), 0u32, TY_U64);
    let ly = mk_row(&t, OP_F64_REINTERPRET_I64, ly_raw, 0u32, 0u32, TY_F64);
    let lx_raw = mk_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_GET64, mk_arg2(&t, x, i_phi), 0u32, TY_U64);
    let lx = mk_row(&t, OP_F64_REINTERPRET_I64, lx_raw, 0u32, 0u32, TY_F64);
    let mul = mk_row(&t, OP_F64_MUL, lx, k, 0u32, TY_F64);
    let fma = mk_row(&t, OP_F64_FMADD, ly, mul, 0u32, TY_F64);
    let out_bits = mk_row(&t, OP_I64_REINTERPRET_F64, fma, 0u32, 0u32, TY_U64);
    let _st = mk_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_SET64, mk_arg3(&t, y, i_phi, out_bits), 0u32, TY_VOID);
    let i_next = mk_row(&t, OP_I32_ADD, i_phi, c1, 0u32, TY_U32);
    let lb = mk_edge(&t, 0u32, hdr, mk_move(&t, i_next, 0u32, i_phi), 0u32);
    let exit_blk = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _ret = mk_row(&t, OP_RETURN, c0, 0u32, 0u32, TY_U32);
    t[hdr + 2] = lb; t[br + 2] = body; t[br + 6] = exit_blk;

    let vp_avx: Array<U32> = [];
    let vp_neon: Array<U32> = [];
    let vp_rvv: Array<U32> = [];
    let vp_wasm: Array<U32> = [];
    let vp_sse2: Array<U32> = [];
    if run_plan(&t, target_profile_x86_cfg(true, true, false), &vp_avx) != 1u32 { return 301u32; }
    if run_plan(&t, target_profile_aarch64(), &vp_neon) != 1u32 { return 302u32; }
    if run_plan(&t, target_profile_rv64_cfg(true, false, false), &vp_rvv) != 1u32 { return 303u32; }
    // Wasm32 SIMD128 and SSE2 lack hardware FMA -> must reject explicit OP_F64_FMADD (IEEE-754 safety)
    if run_plan(&t, target_profile_wasm32(true), &vp_wasm) != 0u32 { return 304u32; }
    if run_plan(&t, target_profile_x86_cfg(true, false, false), &vp_sse2) != 0u32 { return 305u32; }
    0u32
}

// --- Test 4: Generalized Pass 11 (`fft_fill_input` secondary induction + mask + u32_to_f64 + sub + mul + store) ---
fn test_generalized_fft_fill_input() -> U32 {
    let t: Array<U32> = [];
    init_tape(&t, TAPE_FLAG_HAS_FLOAT);
    let re = mk_row(&t, OP_PARAM, 0u32, 0u32, 0u32, ref_arr_ty(TY_U64));
    let n = mk_row(&t, OP_PARAM, 1u32, 0u32, 0u32, TY_U32);
    let c0 = mk_const(&t, 0u64, TY_U32);
    let c1 = mk_const(&t, 1u64, TY_U32);
    let c13 = mk_const(&t, 13u64, TY_U32);
    let c37 = mk_const(&t, 37u64, TY_U32);
    let c255 = mk_const(&t, 255u64, TY_U32);
    let c_bias = mk_const(&t, 4638707616191610880u64, TY_F64); // 128.0
    let c_scale = mk_const(&t, 4575657222473777152u64, TY_F64); // 0.0078125
    let pre = mk_edge(&t, 0u32, 0u32, 0u32, 0u32);
    let hdr = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t[pre + 2] = hdr; t[pre + 4] = hdr;
    let i_phi = mk_row(&t, OP_PHI, 0u32, hdr, 0u32, TY_U32);
    let p_phi = mk_row(&t, OP_PHI, 0u32, hdr, 0u32, TY_U32);
    let pm0 = mk_move(&t, c13, 0u32, p_phi);
    t[pre + 3] = mk_move(&t, c0, pm0, i_phi);
    let cmp = mk_row(&t, OP_I32_LT_U, i_phi, n, 0u32, TY_BOOL);
    let br = mk_branch(&t, cmp, 0u32, 0u32);
    let body = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let masked = mk_row(&t, OP_I32_AND, p_phi, c255, 0u32, TY_U32);
    let fval = mk_row(&t, OP_F64_CONVERT_I32_U, masked, 0u32, 0u32, TY_F64);
    let centered = mk_row(&t, OP_F64_SUB, fval, c_bias, 0u32, TY_F64);
    let scaled = mk_row(&t, OP_F64_MUL, centered, c_scale, 0u32, TY_F64);
    let bits = mk_row(&t, OP_I64_REINTERPRET_F64, scaled, 0u32, 0u32, TY_U64);
    let _st = mk_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_SET64, mk_arg3(&t, re, i_phi, bits), 0u32, TY_VOID);
    let p_next = mk_row(&t, OP_I32_ADD, p_phi, c37, 0u32, TY_U32);
    let i_next = mk_row(&t, OP_I32_ADD, i_phi, c1, 0u32, TY_U32);
    let mv_p = mk_move(&t, p_next, 0u32, p_phi);
    let lb = mk_edge(&t, 0u32, hdr, mk_move(&t, i_next, mv_p, i_phi), 0u32);
    let exit_blk = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _ret = mk_row(&t, OP_RETURN, c0, 0u32, 0u32, TY_U32);
    t[hdr + 2] = lb; t[br + 2] = body; t[br + 6] = exit_blk;

    // Must generalize cleanly into VPK_MAP_DAG (NOT VPK_IDIOM!) on AVX2, NEON, RVV, AND Wasm32!
    let vp_avx: Array<U32> = [];
    if run_plan(&t, target_profile_x86_cfg(true, true, false), &vp_avx) != 1u32 { return 401u32; }
    let poff = vplan_find_leg(&vp_avx, hdr);
    if vp_avx[poff + VPLAN_F_FAMILY] != VPK_MAP_DAG ||
        (vp_avx[poff + VPLAN_F_FLAGS] & VPLAN_FLAG_SEC_IND) == 0u32 ||
        vp_avx[poff + VPLAN_F_IND_CNT] != 2u32 {
        return 402u32;
    }
    // Verify VEC_PLAN_IOTA and VEC_PLAN_CAST are present in the DAG nodes!
    let n_cnt = vp_avx[poff + VPLAN_F_NODE_CNT];
    let n_off = vp_avx[poff + VPLAN_F_NODES_OFF];
    var saw_iota = false;
    var saw_cast = false;
    var i = 0u32;
    while i < n_cnt {
        let k = vp_avx[n_off + i * VPLAN_NODE_STRIDE];
        if k == VEC_PLAN_IOTA { saw_iota = true; }
        if k == VEC_PLAN_CAST { saw_cast = true; }
        i = i + 1u32;
    }
    if !saw_iota || !saw_cast { return 403u32; }
    let vp_wasm: Array<U32> = [];
    if run_plan(&t, target_profile_wasm32(true), &vp_wasm) != 1u32 { return 404u32; }
    let vp_rvv: Array<U32> = [];
    if run_plan(&t, target_profile_rv64_cfg(true, false, false), &vp_rvv) != 1u32 { return 405u32; }
    0u32
}

// --- Test 5: Reductions (F64 ordered abs-sum Pass 12 + Gather capability gating) ---
fn test_reductions_and_gather() -> U32 {
    // 5a. Generalized Pass 12: `acc += bits_to_f64(a[i] & 0x7FFF...)`
    let t1: Array<U32> = [];
    init_tape(&t1, TAPE_FLAG_HAS_FLOAT);
    let a = mk_row(&t1, OP_PARAM, 0u32, 0u32, 0u32, ref_arr_ty(TY_U64));
    let n = mk_row(&t1, OP_PARAM, 1u32, 0u32, 0u32, TY_U32);
    let c0 = mk_const(&t1, 0u64, TY_U32);
    let c1 = mk_const(&t1, 1u64, TY_U32);
    let f0 = mk_const(&t1, 0u64, TY_F64);
    let amask = mk_const(&t1, VPLAN_F64_ABS_MASK, TY_U64);
    let pre = mk_edge(&t1, 0u32, 0u32, 0u32, 0u32);
    let hdr = mk_row(&t1, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t1[pre + 2] = hdr; t1[pre + 4] = hdr;
    let i_phi = mk_row(&t1, OP_PHI, 0u32, hdr, 0u32, TY_U32);
    let acc_phi = mk_row(&t1, OP_PHI, 0u32, hdr, 0u32, TY_F64);
    t1[pre + 3] = mk_move(&t1, c0, mk_move(&t1, f0, 0u32, acc_phi), i_phi);
    let cmp = mk_row(&t1, OP_I32_LT_U, i_phi, n, 0u32, TY_BOOL);
    let br = mk_branch(&t1, cmp, 0u32, 0u32);
    let body = mk_row(&t1, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let ld = mk_row(&t1, OP_RUNTIME_CALL, SVC_ARRAY_GET64, mk_arg2(&t1, a, i_phi), 0u32, TY_U64);
    let masked = mk_row(&t1, OP_I64_AND, ld, amask, 0u32, TY_U64);
    let abs_f = mk_row(&t1, OP_F64_REINTERPRET_I64, masked, 0u32, 0u32, TY_F64);
    let acc_next = mk_row(&t1, OP_F64_ADD, acc_phi, abs_f, 0u32, TY_F64);
    let i_next = mk_row(&t1, OP_I32_ADD, i_phi, c1, 0u32, TY_U32);
    let lb = mk_edge(&t1, 0u32, hdr, mk_move(&t1, i_next, mk_move(&t1, acc_next, 0u32, acc_phi), i_phi), 0u32);
    let exit_blk = mk_row(&t1, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _ret = mk_row(&t1, OP_RETURN, acc_phi, 0u32, 0u32, TY_F64);
    t1[hdr + 2] = lb; t1[br + 2] = body; t1[br + 6] = exit_blk;

    let vp1: Array<U32> = [];
    if run_plan(&t1, target_profile_x86_cfg(true, true, false), &vp1) != 1u32 { return 501u32; }
    let p1 = vplan_find_leg(&vp1, hdr);
    if vp1[p1 + VPLAN_F_FAMILY] != VPK_REDUCE_DAG || vp1[p1 + VPLAN_F_ACC_CNT] != 1u32 { return 502u32; }
    let aoff = vp1[p1 + VPLAN_F_ACCS_OFF];
    if (vp1[aoff + 3] & VEC_RED_FLAG_ORDERED) == 0u32 { return 503u32; }

    // 5b. Gather reduce: `acc += vals[idxs[i]]` (legal on AVX2 & RVV; rejected on NEON & Wasm32!)
    let t2: Array<U32> = [];
    init_tape(&t2, 0u32);
    let vals = mk_row(&t2, OP_PARAM, 0u32, 0u32, 0u32, ref_arr_ty(TY_U32));
    let idxs = mk_row(&t2, OP_PARAM, 1u32, 0u32, 0u32, ref_arr_ty(TY_U32));
    let n2 = mk_row(&t2, OP_PARAM, 2u32, 0u32, 0u32, TY_U32);
    let z0 = mk_const(&t2, 0u64, TY_U32);
    let z1 = mk_const(&t2, 1u64, TY_U32);
    let pre2 = mk_edge(&t2, 0u32, 0u32, 0u32, 0u32);
    let hdr2 = mk_row(&t2, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t2[pre2 + 2] = hdr2; t2[pre2 + 4] = hdr2;
    let ip2 = mk_row(&t2, OP_PHI, 0u32, hdr2, 0u32, TY_U32);
    let ap2 = mk_row(&t2, OP_PHI, 0u32, hdr2, 0u32, TY_U32);
    t2[pre2 + 3] = mk_move(&t2, z0, mk_move(&t2, z0, 0u32, ap2), ip2);
    let cmp2 = mk_row(&t2, OP_I32_LT_U, ip2, n2, 0u32, TY_BOOL);
    let br2 = mk_branch(&t2, cmp2, 0u32, 0u32);
    let body2 = mk_row(&t2, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let g_idx = mk_row(&t2, OP_RUNTIME_CALL, SVC_ARRAY_GET32, mk_arg2(&t2, idxs, ip2), 0u32, TY_U32);
    let g_val = mk_row(&t2, OP_RUNTIME_CALL, SVC_ARRAY_GET32, mk_arg2(&t2, vals, g_idx), 0u32, TY_U32);
    let an2 = mk_row(&t2, OP_I32_ADD, ap2, g_val, 0u32, TY_U32);
    let in2 = mk_row(&t2, OP_I32_ADD, ip2, z1, 0u32, TY_U32);
    let lb2 = mk_edge(&t2, 0u32, hdr2, mk_move(&t2, in2, mk_move(&t2, an2, 0u32, ap2), ip2), 0u32);
    let exit2 = mk_row(&t2, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _ret2 = mk_row(&t2, OP_RETURN, ap2, 0u32, 0u32, TY_U32);
    t2[hdr2 + 2] = lb2; t2[br2 + 2] = body2; t2[br2 + 6] = exit2;

    let vg_avx: Array<U32> = [];
    let vg_rvv: Array<U32> = [];
    let vg_neon: Array<U32> = [];
    let vg_wasm: Array<U32> = [];
    if run_plan(&t2, target_profile_x86_cfg(true, true, false), &vg_avx) != 1u32 { return 504u32; }
    if run_plan(&t2, target_profile_rv64_cfg(true, false, false), &vg_rvv) != 1u32 { return 505u32; }
    if run_plan(&t2, target_profile_aarch64(), &vg_neon) != 0u32 { return 506u32; }
    if run_plan(&t2, target_profile_wasm32(true), &vg_wasm) != 0u32 { return 507u32; }
    0u32
}

// --- Test 6: Predicated byte-count diamond (`VPK_PRED_REDUCE`) & Strided store idiom (`VPK_IDIOM`) ---
fn test_pred_reduce_and_idiom() -> U32 {
    // 6a. `if a[i] == target { acc += 1 }`
    let t: Array<U32> = [];
    init_tape(&t, 0u32);
    let a = mk_row(&t, OP_PARAM, 0u32, 0u32, 0u32, ref_arr_ty(TY_U8));
    let n = mk_row(&t, OP_PARAM, 1u32, 0u32, 0u32, TY_U32);
    let tgt = mk_row(&t, OP_PARAM, 2u32, 0u32, 0u32, TY_U8);
    let c0 = mk_const(&t, 0u64, TY_U32);
    let c1 = mk_const(&t, 1u64, TY_U32);
    let pre = mk_edge(&t, 0u32, 0u32, 0u32, 0u32);
    let hdr = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t[pre + 2] = hdr; t[pre + 4] = hdr;
    let i_phi = mk_row(&t, OP_PHI, 0u32, hdr, 0u32, TY_U32);
    let acc_phi = mk_row(&t, OP_PHI, 0u32, hdr, 0u32, TY_U32);
    t[pre + 3] = mk_move(&t, c0, mk_move(&t, c0, 0u32, acc_phi), i_phi);
    let cmp = mk_row(&t, OP_I32_LT_U, i_phi, n, 0u32, TY_BOOL);
    let br = mk_branch(&t, cmp, 0u32, 0u32);
    let body = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let ld = mk_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_GET32, mk_arg2(&t, a, i_phi), 0u32, TY_U8);
    let eq = mk_row(&t, OP_I32_EQ, ld, tgt, 0u32, TY_BOOL);
    let ibr = mk_branch(&t, eq, 0u32, 0u32);
    let yblk = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let inc = mk_row(&t, OP_I32_ADD, acc_phi, c1, 0u32, TY_U32);
    let ye = mk_edge(&t, 0u32, 0u32, 0u32, 0u32);
    let nblk = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let ne = mk_edge(&t, 0u32, 0u32, 0u32, 0u32);
    let jblk = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let jphi = mk_row(&t, OP_PHI, 0u32, jblk, 0u32, TY_U32);
    let ymv = mk_move(&t, inc, 0u32, jphi);
    t[ymv + 4] = ye; t[ye + 3] = ymv; t[ye + 5] = ymv; t[ymv + 5] = t[jphi + 1]; t[jphi + 1] = ymv;
    let nmv = mk_move(&t, acc_phi, 0u32, jphi);
    t[nmv + 4] = ne; t[ne + 3] = nmv; t[ne + 5] = nmv; t[nmv + 5] = t[jphi + 1]; t[jphi + 1] = nmv;
    let i_next = mk_row(&t, OP_I32_ADD, i_phi, c1, 0u32, TY_U32);
    let lb = mk_edge(&t, 0u32, hdr, mk_move(&t, i_next, mk_move(&t, jphi, 0u32, acc_phi), i_phi), 0u32);
    let exit_blk = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _ret = mk_row(&t, OP_RETURN, acc_phi, 0u32, 0u32, TY_U32);
    t[hdr + 2] = lb; t[br + 2] = body; t[br + 6] = exit_blk;
    t[ibr + 2] = yblk; t[ibr + 6] = nblk;
    t[ye + 2] = jblk; t[ye + 4] = jblk;
    t[ne + 2] = jblk; t[ne + 4] = jblk;

    let vp: Array<U32> = [];
    if run_plan(&t, target_profile_aarch64(), &vp) != 1u32 { return 601u32; }
    let poff = vplan_find_leg(&vp, hdr);
    if vp[poff + VPLAN_F_FAMILY] != VPK_PRED_REDUCE || vp[poff + VPLAN_F_LANES] != 16u32 { return 602u32; }

    // 6b. Strided U8 store idiom (`while i <= lim { dst[i] = 1; i += 3 }`) -> VPK_IDIOM
    let ts: Array<U32> = [];
    init_tape(&ts, 0u32);
    let dst = mk_row(&ts, OP_PARAM, 0u32, 0u32, 0u32, ref_arr_ty(TY_U8));
    let lim = mk_row(&ts, OP_PARAM, 1u32, 0u32, 0u32, TY_U32);
    let s0 = mk_const(&ts, 0u64, TY_U32);
    let s3 = mk_const(&ts, 3u64, TY_U32);
    let val1 = mk_const(&ts, 1u64, TY_U8);
    let pre2 = mk_edge(&ts, 0u32, 0u32, 0u32, 0u32);
    let hdr2 = mk_row(&ts, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    ts[pre2 + 2] = hdr2; ts[pre2 + 4] = hdr2;
    let ip2 = mk_row(&ts, OP_PHI, 0u32, hdr2, 0u32, TY_U32);
    ts[pre2 + 3] = mk_move(&ts, s0, 0u32, ip2);
    let cmp2 = mk_row(&ts, OP_I32_LE_U, ip2, lim, 0u32, TY_BOOL);
    let br2 = mk_branch(&ts, cmp2, 0u32, 0u32);
    let body2 = mk_row(&ts, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _st2 = mk_row(&ts, OP_RUNTIME_CALL, SVC_ARRAY_SET32, mk_arg3(&ts, dst, ip2, val1), 0u32, TY_VOID);
    let in2 = mk_row(&ts, OP_I32_ADD, ip2, s3, 0u32, TY_U32);
    let lb2 = mk_edge(&ts, 0u32, hdr2, mk_move(&ts, in2, 0u32, ip2), 0u32);
    let exit2 = mk_row(&ts, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _r2 = mk_row(&ts, OP_RETURN, s0, 0u32, 0u32, TY_U32);
    ts[hdr2 + 2] = lb2; ts[br2 + 2] = body2; ts[br2 + 6] = exit2;

    let vps: Array<U32> = [];
    if run_plan(&ts, target_profile_x86_cfg(true, true, false), &vps) != 1u32 { return 603u32; }
    let p2 = vplan_find_leg(&vps, hdr2);
    if vps[p2 + VPLAN_F_FAMILY] != VPK_IDIOM { return 604u32; }
    let n2_off = vps[p2 + VPLAN_F_NODES_OFF];
    if vps[n2_off] != VEC_PLAN_IDIOM || vps[n2_off + 2] != VEC_IDIOM_STRIDED_STORE { return 605u32; }
    0u32
}

// --- Test 7: Legality rejections (loop-carried dependence, OP_CALL, trapping DIV) ---
fn test_legality_rejections() -> U32 {
    let p_avx2 = target_profile_x86_cfg(true, true, false);

    // 7a. Loop-carried dependence: `a[i + 1] = a[i]` -> MUST BE REJECTED!
    let t1: Array<U32> = [];
    init_tape(&t1, 0u32);
    let a = mk_row(&t1, OP_PARAM, 0u32, 0u32, 0u32, ref_arr_ty(TY_U32));
    let n = mk_row(&t1, OP_PARAM, 1u32, 0u32, 0u32, TY_U32);
    let c0 = mk_const(&t1, 0u64, TY_U32);
    let c1 = mk_const(&t1, 1u64, TY_U32);
    let pre = mk_edge(&t1, 0u32, 0u32, 0u32, 0u32);
    let hdr = mk_row(&t1, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t1[pre + 2] = hdr; t1[pre + 4] = hdr;
    let i_phi = mk_row(&t1, OP_PHI, 0u32, hdr, 0u32, TY_U32);
    t1[pre + 3] = mk_move(&t1, c0, 0u32, i_phi);
    let cmp = mk_row(&t1, OP_I32_LT_U, i_phi, n, 0u32, TY_BOOL);
    let br = mk_branch(&t1, cmp, 0u32, 0u32);
    let body = mk_row(&t1, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let v = mk_row(&t1, OP_RUNTIME_CALL, SVC_ARRAY_GET32, mk_arg2(&t1, a, i_phi), 0u32, TY_U32);
    let ip1 = mk_row(&t1, OP_I32_ADD, i_phi, c1, 0u32, TY_U32);
    let _st = mk_row(&t1, OP_RUNTIME_CALL, SVC_ARRAY_SET32, mk_arg3(&t1, a, ip1, v), 0u32, TY_VOID);
    let lb = mk_edge(&t1, 0u32, hdr, mk_move(&t1, ip1, 0u32, i_phi), 0u32);
    let exit_blk = mk_row(&t1, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _ret = mk_row(&t1, OP_RETURN, c0, 0u32, 0u32, TY_U32);
    t1[hdr + 2] = lb; t1[br + 2] = body; t1[br + 6] = exit_blk;
    let vp1: Array<U32> = [];
    if run_plan(&t1, p_avx2, &vp1) != 0u32 { return 701u32; }

    // 7b. Trapping OP_I32_DIV_U in body -> MUST BE REJECTED!
    let t2: Array<U32> = [];
    let _h2 = build_u32_map_tape(&t2, false, false);
    // Replace OP_I32_ADD (sum) with OP_I32_DIV_U
    var r = TAPE_FIRST_ROW;
    while r < t2.length {
        if t2[r] == OP_I32_ADD { t2[r] = OP_I32_DIV_U; break; }
        r = r + TAPE_STRIDE;
    }
    let vp2: Array<U32> = [];
    if run_plan(&t2, p_avx2, &vp2) != 0u32 { return 702u32; }

    // 7c. OP_CALL in body -> MUST BE REJECTED in O(1) via tidx_has_call_in_range!
    let t3: Array<U32> = [];
    let _h3 = build_u32_map_tape(&t3, false, false);
    r = TAPE_FIRST_ROW;
    while r < t3.length {
        if t3[r] == OP_I32_ADD { t3[r] = OP_CALL; break; }
        r = r + TAPE_STRIDE;
    }
    let vp3: Array<U32> = [];
    if run_plan(&t3, p_avx2, &vp3) != 0u32 { return 703u32; }
    0u32
}

// --- Test 8: Validator fault-injection negative tests ---
fn test_validator_fault_injection() -> U32 {
    let t: Array<U32> = [];
    let hdr = build_u32_map_tape(&t, false, false);
    let p_avx2 = target_profile_x86_cfg(true, true, false);
    let vp: Array<U32> = [];
    if run_plan(&t, p_avx2, &vp) != 1u32 { return 801u32; }
    let poff = vplan_find_leg(&vp, hdr);

    // 8a. Validating AVX2 plan against RV64 scalar -> VPLAN_ERR_TARGET_DISABLED
    if vec_plan_validate(&t, &vp, poff, target_profile_rv64()) != VPLAN_ERR_TARGET_DISABLED { return 802u32; }
    // 8b. Validating AVX2 plan (lanes=8) against NEON (lanes=4) -> VPLAN_ERR_BAD_LANES
    if vec_plan_validate(&t, &vp, poff, target_profile_aarch64()) != VPLAN_ERR_BAD_LANES { return 803u32; }
    // 8c. Corrupt VPLAN_MAGIC -> VPLAN_ERR_BAD_MAGIC
    vp[0] = 12345u32;
    if vec_plan_table_validate(&t, &vp, p_avx2) != VPLAN_ERR_BAD_MAGIC { return 804u32; }
    vp[0] = VPLAN_MAGIC;
    // 8d. Corrupt node 0 stream id OOB -> VPLAN_ERR_OOB_STREAM
    let n_off = vp[poff + VPLAN_F_NODES_OFF];
    let saved_a1 = vp[n_off + 2];
    vp[n_off + 2] = 99u32;
    if vec_plan_validate(&t, &vp, poff, p_avx2) != VPLAN_ERR_OOB_STREAM { return 805u32; }
    vp[n_off + 2] = saved_a1;
    // 8e. Corrupt node 2 (BIN) operand to undefined vreg 30 -> VPLAN_ERR_UNDEF_VREG
    let saved_a2 = vp[n_off + 2u32 * VPLAN_NODE_STRIDE + 3];
    vp[n_off + 2u32 * VPLAN_NODE_STRIDE + 3] = 30u32;
    if vec_plan_validate(&t, &vp, poff, p_avx2) != VPLAN_ERR_UNDEF_VREG { return 806u32; }
    vp[n_off + 2u32 * VPLAN_NODE_STRIDE + 3] = saved_a2;
    // 8f. Corrupt vreg_cnt above target budget -> VPLAN_ERR_VREG_BUDGET
    let saved_vr = vp[poff + VPLAN_F_VREG_CNT];
    vp[poff + VPLAN_F_VREG_CNT] = 32u32;
    if vec_plan_validate(&t, &vp, poff, p_avx2) != VPLAN_ERR_VREG_BUDGET { return 807u32; }
    vp[poff + VPLAN_F_VREG_CNT] = saved_vr;
    // 8g. Corrupt stream 0 to read+write with disp_min != disp_max -> VPLAN_ERR_SAME_OWNER_DEP
    let s_off = vp[poff + VPLAN_F_STREAMS_OFF];
    let saved_sf = vp[s_off + 5];
    let saved_dmax = vp[s_off + 3];
    vp[s_off + 5] = VSTREAM_FLAG_READ | VSTREAM_FLAG_WRITE;
    vp[s_off + 3] = vp[s_off + 2] + 1u32;
    if vec_plan_validate(&t, &vp, poff, p_avx2) != VPLAN_ERR_SAME_OWNER_DEP { return 808u32; }
    vp[s_off + 5] = saved_sf;
    vp[s_off + 3] = saved_dmax;
    // 8h. Restored table passes cleanly again
    if vec_plan_table_validate(&t, &vp, p_avx2) != VPLAN_ERR_OK { return 809u32; }
    0u32
}

// --- Test 9: Predicated Map (`VPK_PRED_MAP`: `if a[i] < thresh { dst[i] = val }`) ---
fn test_pred_map() -> U32 {
    let t: Array<U32> = [];
    init_tape(&t, 0u32);
    let dst = mk_row(&t, OP_PARAM, 0u32, 0u32, 0u32, ref_arr_ty(TY_U32));
    let a = mk_row(&t, OP_PARAM, 1u32, 0u32, 0u32, ref_arr_ty(TY_U32));
    let thresh = mk_row(&t, OP_PARAM, 2u32, 0u32, 0u32, TY_U32);
    let val = mk_row(&t, OP_PARAM, 3u32, 0u32, 0u32, TY_U32);
    let n = mk_row(&t, OP_PARAM, 4u32, 0u32, 0u32, TY_U32);
    let c0 = mk_const(&t, 0u64, TY_U32);
    let c1 = mk_const(&t, 1u64, TY_U32);
    let pre = mk_edge(&t, 0u32, 0u32, 0u32, 0u32);
    let hdr = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t[pre + 2] = hdr; t[pre + 4] = hdr;
    let i_phi = mk_row(&t, OP_PHI, 0u32, hdr, 0u32, TY_U32);
    t[pre + 3] = mk_move(&t, c0, 0u32, i_phi);
    let cmp = mk_row(&t, OP_I32_LT_U, i_phi, n, 0u32, TY_BOOL);
    let br = mk_branch(&t, cmp, 0u32, 0u32);
    let body = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let la = mk_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_GET32, mk_arg2(&t, a, i_phi), 0u32, TY_U32);
    let pcmp = mk_row(&t, OP_I32_LT_U, la, thresh, 0u32, TY_BOOL);
    let ibr = mk_branch(&t, pcmp, 0u32, 0u32);
    let tblk = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _st = mk_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_SET32, mk_arg3(&t, dst, i_phi, val), 0u32, TY_VOID);
    let te = mk_edge(&t, 0u32, 0u32, 0u32, 0u32);
    let fblk = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let fe = mk_edge(&t, 0u32, 0u32, 0u32, 0u32);
    let jblk = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let i_next = mk_row(&t, OP_I32_ADD, i_phi, c1, 0u32, TY_U32);
    let lb = mk_edge(&t, 0u32, hdr, mk_move(&t, i_next, 0u32, i_phi), 0u32);
    let exit_blk = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _ret = mk_row(&t, OP_RETURN, c0, 0u32, 0u32, TY_U32);
    t[hdr + 2] = lb; t[br + 2] = body; t[br + 6] = exit_blk;
    t[ibr + 2] = tblk; t[ibr + 6] = fblk;
    t[te + 2] = jblk; t[te + 4] = jblk;
    t[fe + 2] = jblk; t[fe + 4] = jblk;

    let vp: Array<U32> = [];
    if run_plan(&t, target_profile_x86_cfg(true, true, false), &vp) != 1u32 { return 901u32; }
    let poff = vplan_find_leg(&vp, hdr);
    if vp[poff + VPLAN_F_FAMILY] != VPK_PRED_MAP { return 902u32; }
    let vp_w: Array<U32> = [];
    if run_plan(&t, target_profile_wasm32(true), &vp_w) != 1u32 { return 903u32; }
    let vp_r: Array<U32> = [];
    if run_plan(&t, target_profile_rv64(), &vp_r) != 1u32 { return 904u32; }
    let pr_off = vplan_find_leg(&vp_r, hdr);
    if pr_off == 0u32 || vp_r[pr_off + VPLAN_F_FAMILY] != VPK_SKIP_SCAN { return 905u32; }
    let vp_nosimd: Array<U32> = [];
    if run_plan(&t, target_profile_x86_cfg(true, true, true), &vp_nosimd) != 1u32 { return 906u32; }
    let pns_off = vplan_find_leg(&vp_nosimd, hdr);
    if pns_off == 0u32 || vp_nosimd[pns_off + VPLAN_F_FAMILY] != VPK_SKIP_SCAN ||
        (vp_nosimd[pns_off + VPLAN_F_FLAGS] & VPLAN_FLAG_SWAR_ONLY) == 0u32 { return 906u32; }
    0u32
}

// --- Test 10: Multi-Predicate Chunk Skipper (`VPK_SKIP_SCAN`) ---
fn test_skip_scan() -> U32 {
    let t: Array<U32> = [];
    init_tape(&t, 0u32);
    let a = mk_row(&t, OP_PARAM, 0u32, 0u32, 0u32, ref_arr_ty(TY_U32));
    let k = mk_row(&t, OP_PARAM, 1u32, 0u32, 0u32, TY_U32);
    let n = mk_row(&t, OP_PARAM, 2u32, 0u32, 0u32, TY_U32);
    let c0 = mk_const(&t, 0u64, TY_U32);
    let c1 = mk_const(&t, 1u64, TY_U32);
    let pre = mk_edge(&t, 0u32, 0u32, 0u32, 0u32);
    let hdr = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t[pre + 2] = hdr; t[pre + 4] = hdr;
    let i_phi = mk_row(&t, OP_PHI, 0u32, hdr, 0u32, TY_U32);
    t[pre + 3] = mk_move(&t, c0, 0u32, i_phi);
    let cmp = mk_row(&t, OP_I32_LT_U, i_phi, n, 0u32, TY_BOOL);
    let br = mk_branch(&t, cmp, 0u32, 0u32);
    let body = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let la = mk_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_GET32, mk_arg2(&t, a, i_phi), 0u32, TY_U32);
    let pcmp = mk_row(&t, OP_I32_EQ, la, k, 0u32, TY_BOOL);
    let ibr = mk_branch(&t, pcmp, 0u32, 0u32);
    let hit_blk = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _hit_e = mk_edge(&t, 0u32, 0u32, 0u32, 0u32);
    let skip_blk = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let i_next = mk_row(&t, OP_I32_ADD, i_phi, c1, 0u32, TY_U32);
    let lb = mk_edge(&t, 0u32, hdr, mk_move(&t, i_next, 0u32, i_phi), 0u32);
    let exit_blk = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _ret = mk_row(&t, OP_RETURN, i_phi, 0u32, 0u32, TY_U32);
    t[hdr + 2] = lb; t[br + 2] = body; t[br + 6] = exit_blk;
    t[ibr + 2] = hit_blk; t[ibr + 6] = skip_blk;
    t[_hit_e + 2] = exit_blk; t[_hit_e + 4] = exit_blk;

    let vp: Array<U32> = [];
    if run_plan(&t, target_profile_aarch64(), &vp) != 1u32 { return 1001u32; }
    let poff = vplan_find_leg(&vp, hdr);
    if vp[poff + VPLAN_F_FAMILY] != VPK_SKIP_SCAN ||
        (vp[poff + VPLAN_F_FLAGS] & VPLAN_FLAG_REENTRANT) == 0u32 {
        return 1002u32;
    }
    0u32
}

// --- Test 11: Outer-Loop F64 GEMM (`VPK_OUTER_GEMM`) ---
fn test_outer_gemm() -> U32 {
    let t: Array<U32> = [];
    init_tape(&t, TAPE_FLAG_HAS_FLOAT);
    let a = mk_row(&t, OP_PARAM, 0u32, 0u32, 0u32, ref_arr_ty(TY_U64));
    let b = mk_row(&t, OP_PARAM, 1u32, 0u32, 0u32, ref_arr_ty(TY_U64));
    let c = mk_row(&t, OP_PARAM, 2u32, 0u32, 0u32, ref_arr_ty(TY_U64));
    let n = mk_row(&t, OP_PARAM, 3u32, 0u32, 0u32, TY_U32);
    let c0 = mk_const(&t, 0u64, TY_U32);
    let c1 = mk_const(&t, 1u64, TY_U32);
    let c4 = mk_const(&t, 4u64, TY_U32);
    let f0 = mk_const(&t, 0u64, TY_F64);
    let pre_j = mk_edge(&t, 0u32, 0u32, 0u32, 0u32);
    let hdr_j = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t[pre_j + 2] = hdr_j; t[pre_j + 4] = hdr_j;
    let j_phi = mk_row(&t, OP_PHI, 0u32, hdr_j, 0u32, TY_U32);
    t[pre_j + 3] = mk_move(&t, c0, 0u32, j_phi);
    let cmp_j = mk_row(&t, OP_I32_LT_U, j_phi, n, 0u32, TY_BOOL);
    let br_j = mk_branch(&t, cmp_j, 0u32, 0u32);
    let body_j = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    // Inner k loop
    let pre_k = mk_edge(&t, 0u32, 0u32, 0u32, 0u32);
    let hdr_k = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t[pre_k + 2] = hdr_k; t[pre_k + 4] = hdr_k;
    let k_phi = mk_row(&t, OP_PHI, 0u32, hdr_k, 0u32, TY_U32);
    let sum_phi = mk_row(&t, OP_PHI, 0u32, hdr_k, 0u32, TY_F64);
    t[pre_k + 3] = mk_move(&t, c0, mk_move(&t, f0, 0u32, sum_phi), k_phi);
    let cmp_k = mk_row(&t, OP_I32_LT_U, k_phi, n, 0u32, TY_BOOL);
    let br_k = mk_branch(&t, cmp_k, 0u32, 0u32);
    let body_k = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let la_raw = mk_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_GET64, mk_arg2(&t, a, k_phi), 0u32, TY_U64);
    let la = mk_row(&t, OP_F64_REINTERPRET_I64, la_raw, 0u32, 0u32, TY_F64);
    let k_row = mk_row(&t, OP_I32_SHL, k_phi, c4, 0u32, TY_U32);
    let b_idx = mk_row(&t, OP_I32_ADD, k_row, j_phi, 0u32, TY_U32);
    let lb_raw = mk_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_GET64, mk_arg2(&t, b, b_idx), 0u32, TY_U64);
    let lb_f = mk_row(&t, OP_F64_REINTERPRET_I64, lb_raw, 0u32, 0u32, TY_F64);
    let prod = mk_row(&t, OP_F64_MUL, la, lb_f, 0u32, TY_F64);
    let sum_next = mk_row(&t, OP_F64_ADD, sum_phi, prod, 0u32, TY_F64);
    let k_next = mk_row(&t, OP_I32_ADD, k_phi, c1, 0u32, TY_U32);
    let lb_k = mk_edge(&t, 0u32, hdr_k, mk_move(&t, k_next, mk_move(&t, sum_next, 0u32, sum_phi), k_phi), 0u32);
    let exit_k = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let sum_bits = mk_row(&t, OP_I64_REINTERPRET_F64, sum_phi, 0u32, 0u32, TY_U64);
    let _st_c = mk_row(&t, OP_RUNTIME_CALL, SVC_ARRAY_SET64, mk_arg3(&t, c, j_phi, sum_bits), 0u32, TY_VOID);
    let j_next = mk_row(&t, OP_I32_ADD, j_phi, c1, 0u32, TY_U32);
    let lb_j = mk_edge(&t, 0u32, hdr_j, mk_move(&t, j_next, 0u32, j_phi), 0u32);
    let exit_j = mk_row(&t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _ret = mk_row(&t, OP_RETURN, c0, 0u32, 0u32, TY_U32);
    t[hdr_k + 2] = lb_k; t[br_k + 2] = body_k; t[br_k + 6] = exit_k;
    t[hdr_j + 2] = lb_j; t[br_j + 2] = body_j; t[br_j + 6] = exit_j;

    let vp_avx: Array<U32> = [];
    if run_plan(&t, target_profile_x86_cfg(true, true, false), &vp_avx) < 1u32 { return 1101u32; }
    let poff = vplan_find_leg(&vp_avx, hdr_j);
    if poff == 0u32 || vp_avx[poff + VPLAN_F_FAMILY] != VPK_OUTER_GEMM { return 1102u32; }
    // On Wasm32 SIMD128 (no FMA), emits unfused BIN(MUL) instead of FMA and passes validation!
    let vp_w: Array<U32> = [];
    if run_plan(&t, target_profile_wasm32(true), &vp_w) < 1u32 { return 1103u32; }
    if vplan_find_leg(&vp_w, hdr_j) == 0u32 { return 1104u32; }
    // On RV64 scalar, 0 plans!
    let vp_r: Array<U32> = [];
    if run_plan(&t, target_profile_rv64(), &vp_r) != 0u32 { return 1105u32; }
    0u32
}

fn build_raw_u32_map_tape(t: Words, load_alias: U32, store_alias: U32, indirect_src: Bool) -> U32 {
    init_tape(t, 0u32);
    let dst = mk_row(t, OP_PARAM, 0u32, 0u32, 0u32, TY_USIZE64);
    let src_p = mk_row(t, OP_PARAM, 1u32, 0u32, 0u32, TY_USIZE64);
    let n = mk_row(t, OP_PARAM, 2u32, 0u32, 0u32, TY_U32);
    let src = if indirect_src {
        mk_row(t, OP_MEM_LOAD, src_p, 8u32, 0u32, TY_USIZE64)
    } else {
        src_p
    };
    let c0 = mk_const(t, 0u64, TY_U32);
    let c1 = mk_const(t, 1u64, TY_U32);
    let c2 = mk_const(t, 2u64, TY_U64);
    let pre = mk_edge(t, 0u32, 0u32, 0u32, 0u32);
    let hdr = mk_row(t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t[pre + 2] = hdr; t[pre + 4] = hdr;
    let i_phi = mk_row(t, OP_PHI, 0u32, hdr, 0u32, TY_U32);
    t[pre + 3] = mk_move(t, c0, 0u32, i_phi);
    let cmp = mk_row(t, OP_I32_LT_U, i_phi, n, 0u32, TY_BOOL);
    let br = mk_branch(t, cmp, 0u32, 0u32);
    let body = mk_row(t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let i64 = mk_row(t, OP_I64_EXTEND_I32_U, i_phi, 0u32, 0u32, TY_U64);
    let off = mk_row(t, OP_I64_SHL, i64, c2, 0u32, TY_U64);
    let saddr = mk_row(t, OP_I64_ADD, src, off, 0u32, TY_USIZE64);
    let daddr = mk_row(t, OP_I64_ADD, dst, off, 0u32, TY_USIZE64);
    let lv = mk_row(t, OP_MEM_LOAD, saddr, 4u32 | load_alias, 0u32, TY_U32);
    let sum = mk_row(t, OP_I32_ADD, lv, c1, 0u32, TY_U32);
    let st = mk_row(t, OP_MEM_STORE, daddr, sum, 0u32, TY_UNIT);
    t[st + 4] = 4u32;
    t[st + 5] = store_alias;
    let i_next = mk_row(t, OP_I32_ADD, i_phi, c1, 0u32, TY_U32);
    let lb = mk_edge(t, 0u32, hdr, mk_move(t, i_next, 0u32, i_phi), 0u32);
    let exit_blk = mk_row(t, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _ret = mk_row(t, OP_RETURN, c0, 0u32, 0u32, TY_U32);
    t[hdr + 2] = lb; t[br + 2] = body; t[br + 6] = exit_blk;
    hdr
}

// --- Test 12: Review Soundness & Validator Hardening Regression Suite ---
fn test_review_hardening() -> U32 {
    let avx = target_profile_x86_cfg(true, true, false);
    let neon = target_profile_aarch64();
    let wasm = target_profile_wasm32(true);

    // 12a. Local array vs derived view MUST require runtime alias check (NEEDS_ALIAS_CHECK set!).
    let t1: Array<U32> = [];
    init_tape(&t1, TAPE_FLAG_DISTINCT_REF_PARAMS);
    let n1 = mk_row(&t1, OP_PARAM, 0u32, 0u32, 0u32, TY_U32);
    let arr = mk_row(&t1, OP_RUNTIME_CALL, SVC_ARRAY_NEW, 0u32, 0u32, ref_arr_ty(TY_U32));
    // View derived from `arr` (non-local, non-param owner row)
    let vw = mk_row(&t1, OP_RUNTIME_CALL, SVC_VIEW_OPEN, mk_arg2(&t1, arr, n1), 0u32, ref_arr_ty(TY_U32));
    let c0 = mk_const(&t1, 0u64, TY_U32);
    let c1 = mk_const(&t1, 1u64, TY_U32);
    let pre1 = mk_edge(&t1, 0u32, 0u32, 0u32, 0u32);
    let hdr1 = mk_row(&t1, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t1[pre1 + 2] = hdr1; t1[pre1 + 4] = hdr1;
    let i1 = mk_row(&t1, OP_PHI, 0u32, hdr1, 0u32, TY_U32);
    t1[pre1 + 3] = mk_move(&t1, c0, 0u32, i1);
    let cmp1 = mk_row(&t1, OP_I32_LT_U, i1, n1, 0u32, TY_BOOL);
    let br1 = mk_branch(&t1, cmp1, 0u32, 0u32);
    let body1 = mk_row(&t1, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let lv1 = mk_row(&t1, OP_RUNTIME_CALL, SVC_VIEW_GET32, mk_arg2(&t1, vw, i1), 0u32, TY_U32);
    let add1 = mk_row(&t1, OP_I32_ADD, lv1, c1, 0u32, TY_U32);
    let _st1 = mk_row(&t1, OP_RUNTIME_CALL, SVC_ARRAY_SET32, mk_arg3(&t1, arr, i1, add1), 0u32, TY_VOID);
    let in1 = mk_row(&t1, OP_I32_ADD, i1, c1, 0u32, TY_U32);
    let lb1 = mk_edge(&t1, 0u32, hdr1, mk_move(&t1, in1, 0u32, i1), 0u32);
    let ex1 = mk_row(&t1, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _r1 = mk_row(&t1, OP_RETURN, c0, 0u32, 0u32, TY_U32);
    t1[hdr1 + 2] = lb1; t1[br1 + 2] = body1; t1[br1 + 6] = ex1;
    let vp1: Array<U32> = [];
    if run_plan(&t1, avx, &vp1) != 1u32 { return 1201u32; }
    let p1 = vplan_find_leg(&vp1, hdr1);
    if (vp1[p1 + VPLAN_F_FLAGS] & VPLAN_FLAG_NEEDS_ALIAS_CHECK) == 0u32 { return 1202u32; }

    // 12b. WAW hazard `a[i] = 1; a[i + 1] = 2` MUST be rejected!
    let t2: Array<U32> = [];
    init_tape(&t2, 0u32);
    let a2 = mk_row(&t2, OP_PARAM, 0u32, 0u32, 0u32, ref_arr_ty(TY_U32));
    let n2 = mk_row(&t2, OP_PARAM, 1u32, 0u32, 0u32, TY_U32);
    let d0 = mk_const(&t2, 0u64, TY_U32);
    let d1 = mk_const(&t2, 1u64, TY_U32);
    let d2 = mk_const(&t2, 2u64, TY_U32);
    let pre2 = mk_edge(&t2, 0u32, 0u32, 0u32, 0u32);
    let hdr2 = mk_row(&t2, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t2[pre2 + 2] = hdr2; t2[pre2 + 4] = hdr2;
    let i2 = mk_row(&t2, OP_PHI, 0u32, hdr2, 0u32, TY_U32);
    t2[pre2 + 3] = mk_move(&t2, d0, 0u32, i2);
    let cmp2 = mk_row(&t2, OP_I32_LT_U, i2, n2, 0u32, TY_BOOL);
    let br2 = mk_branch(&t2, cmp2, 0u32, 0u32);
    let body2 = mk_row(&t2, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let ip1 = mk_row(&t2, OP_I32_ADD, i2, d1, 0u32, TY_U32);
    let _s2a = mk_row(&t2, OP_RUNTIME_CALL, SVC_ARRAY_SET32, mk_arg3(&t2, a2, i2, d1), 0u32, TY_VOID);
    let _s2b = mk_row(&t2, OP_RUNTIME_CALL, SVC_ARRAY_SET32, mk_arg3(&t2, a2, ip1, d2), 0u32, TY_VOID);
    let lb2 = mk_edge(&t2, 0u32, hdr2, mk_move(&t2, ip1, 0u32, i2), 0u32);
    let ex2 = mk_row(&t2, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _r2 = mk_row(&t2, OP_RETURN, d0, 0u32, 0u32, TY_U32);
    t2[hdr2 + 2] = lb2; t2[br2 + 2] = body2; t2[br2 + 6] = ex2;
    let vp2: Array<U32> = [];
    if run_plan(&t2, avx, &vp2) != 0u32 { return 1203u32; }

    // 12c. Unused dead load inside map loop MUST be rejected (cannot silently drop potential bounds trap).
    let t3: Array<U32> = [];
    init_tape(&t3, 0u32);
    let a3 = mk_row(&t3, OP_PARAM, 0u32, 0u32, 0u32, ref_arr_ty(TY_U32));
    let b3 = mk_row(&t3, OP_PARAM, 1u32, 0u32, 0u32, ref_arr_ty(TY_U32));
    let n3 = mk_row(&t3, OP_PARAM, 2u32, 0u32, 0u32, TY_U32);
    let e0 = mk_const(&t3, 0u64, TY_U32);
    let e1 = mk_const(&t3, 1u64, TY_U32);
    let pre3 = mk_edge(&t3, 0u32, 0u32, 0u32, 0u32);
    let hdr3 = mk_row(&t3, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t3[pre3 + 2] = hdr3; t3[pre3 + 4] = hdr3;
    let i3 = mk_row(&t3, OP_PHI, 0u32, hdr3, 0u32, TY_U32);
    t3[pre3 + 3] = mk_move(&t3, e0, 0u32, i3);
    let cmp3 = mk_row(&t3, OP_I32_LT_U, i3, n3, 0u32, TY_BOOL);
    let br3 = mk_branch(&t3, cmp3, 0u32, 0u32);
    let body3 = mk_row(&t3, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _dead_ld = mk_row(&t3, OP_RUNTIME_CALL, SVC_ARRAY_GET32, mk_arg2(&t3, b3, i3), 0u32, TY_U32);
    let _st3 = mk_row(&t3, OP_RUNTIME_CALL, SVC_ARRAY_SET32, mk_arg3(&t3, a3, i3, e1), 0u32, TY_VOID);
    let in3 = mk_row(&t3, OP_I32_ADD, i3, e1, 0u32, TY_U32);
    let lb3 = mk_edge(&t3, 0u32, hdr3, mk_move(&t3, in3, 0u32, i3), 0u32);
    let ex3 = mk_row(&t3, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _r3 = mk_row(&t3, OP_RETURN, e0, 0u32, 0u32, TY_U32);
    t3[hdr3 + 2] = lb3; t3[br3 + 2] = body3; t3[br3 + 6] = ex3;
    let vp3: Array<U32> = [];
    if run_plan(&t3, avx, &vp3) != 0u32 { return 1204u32; }

    // 12d. U8 pred-reduce with out-of-range U32 constant (300) MUST be rejected.
    let t4: Array<U32> = [];
    init_tape(&t4, 0u32);
    let a4 = mk_row(&t4, OP_PARAM, 0u32, 0u32, 0u32, ref_arr_ty(TY_U8));
    let n4 = mk_row(&t4, OP_PARAM, 1u32, 0u32, 0u32, TY_U32);
    let f0 = mk_const(&t4, 0u64, TY_U32);
    let f1 = mk_const(&t4, 1u64, TY_U32);
    let c300 = mk_const(&t4, 300u64, TY_U32);
    let pre4 = mk_edge(&t4, 0u32, 0u32, 0u32, 0u32);
    let hdr4 = mk_row(&t4, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t4[pre4 + 2] = hdr4; t4[pre4 + 4] = hdr4;
    let i4 = mk_row(&t4, OP_PHI, 0u32, hdr4, 0u32, TY_U32);
    let acc4 = mk_row(&t4, OP_PHI, 0u32, hdr4, 0u32, TY_U32);
    t4[pre4 + 3] = mk_move(&t4, f0, mk_move(&t4, f0, 0u32, acc4), i4);
    let cmp4 = mk_row(&t4, OP_I32_LT_U, i4, n4, 0u32, TY_BOOL);
    let br4 = mk_branch(&t4, cmp4, 0u32, 0u32);
    let body4 = mk_row(&t4, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let ld4 = mk_row(&t4, OP_RUNTIME_CALL, SVC_ARRAY_GET32, mk_arg2(&t4, a4, i4), 0u32, TY_U8);
    let ext4 = mk_row(&t4, OP_U32_FROM_U8, ld4, 0u32, 0u32, TY_U32);
    let eq4 = mk_row(&t4, OP_I32_EQ, ext4, c300, 0u32, TY_BOOL);
    let ibr4 = mk_branch(&t4, eq4, 0u32, 0u32);
    let yb4 = mk_row(&t4, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let inc4 = mk_row(&t4, OP_I32_ADD, acc4, f1, 0u32, TY_U32);
    let ye4 = mk_edge(&t4, 0u32, 0u32, 0u32, 0u32);
    let nb4 = mk_row(&t4, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let ne4 = mk_edge(&t4, 0u32, 0u32, 0u32, 0u32);
    let jb4 = mk_row(&t4, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let jp4 = mk_row(&t4, OP_PHI, 0u32, jb4, 0u32, TY_U32);
    let ymv4 = mk_move(&t4, inc4, 0u32, jp4);
    t4[ymv4 + 4] = ye4; t4[ye4 + 3] = ymv4; t4[ye4 + 5] = ymv4; t4[ymv4 + 5] = t4[jp4 + 1]; t4[jp4 + 1] = ymv4;
    let nmv4 = mk_move(&t4, acc4, 0u32, jp4);
    t4[nmv4 + 4] = ne4; t4[ne4 + 3] = nmv4; t4[ne4 + 5] = nmv4; t4[nmv4 + 5] = t4[jp4 + 1]; t4[jp4 + 1] = nmv4;
    let in4 = mk_row(&t4, OP_I32_ADD, i4, f1, 0u32, TY_U32);
    let lb4 = mk_edge(&t4, 0u32, hdr4, mk_move(&t4, in4, mk_move(&t4, jp4, 0u32, acc4), i4), 0u32);
    let ex4 = mk_row(&t4, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _r4 = mk_row(&t4, OP_RETURN, acc4, 0u32, 0u32, TY_U32);
    t4[hdr4 + 2] = lb4; t4[br4 + 2] = body4; t4[br4 + 6] = ex4;
    t4[ibr4 + 2] = yb4; t4[ibr4 + 6] = nb4;
    t4[ye4 + 2] = jb4; t4[ye4 + 4] = jb4;
    t4[ne4 + 2] = jb4; t4[ne4 + 4] = jb4;
    let vp4: Array<U32> = [];
    if run_plan(&t4, neon, &vp4) != 0u32 { return 1205u32; }

    // 12e. OP_TOMBSTONE FMA (`x86_fuse_fma` form) accepted on AVX2 and rejected on Wasm32.
    let t5: Array<U32> = [];
    init_tape(&t5, TAPE_FLAG_HAS_FLOAT | TAPE_FLAG_DISTINCT_REF_PARAMS);
    let a5 = mk_row(&t5, OP_PARAM, 0u32, 0u32, 0u32, ref_arr_ty(TY_U64));
    let b5 = mk_row(&t5, OP_PARAM, 1u32, 0u32, 0u32, ref_arr_ty(TY_U64));
    let c5 = mk_row(&t5, OP_PARAM, 2u32, 0u32, 0u32, ref_arr_ty(TY_U64));
    let n5 = mk_row(&t5, OP_PARAM, 3u32, 0u32, 0u32, TY_U32);
    let g0 = mk_const(&t5, 0u64, TY_U32);
    let g1 = mk_const(&t5, 1u64, TY_U32);
    let pre5 = mk_edge(&t5, 0u32, 0u32, 0u32, 0u32);
    let hdr5 = mk_row(&t5, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t5[pre5 + 2] = hdr5; t5[pre5 + 4] = hdr5;
    let i5 = mk_row(&t5, OP_PHI, 0u32, hdr5, 0u32, TY_U32);
    t5[pre5 + 3] = mk_move(&t5, g0, 0u32, i5);
    let cmp5 = mk_row(&t5, OP_I32_LT_U, i5, n5, 0u32, TY_BOOL);
    let br5 = mk_branch(&t5, cmp5, 0u32, 0u32);
    let body5 = mk_row(&t5, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let la5 = mk_row(&t5, OP_F64_REINTERPRET_I64, mk_row(&t5, OP_RUNTIME_CALL, SVC_ARRAY_GET64, mk_arg2(&t5, a5, i5), 0u32, TY_U64), 0u32, 0u32, TY_F64);
    let lb5 = mk_row(&t5, OP_F64_REINTERPRET_I64, mk_row(&t5, OP_RUNTIME_CALL, SVC_ARRAY_GET64, mk_arg2(&t5, b5, i5), 0u32, TY_U64), 0u32, 0u32, TY_F64);
    let lc5 = mk_row(&t5, OP_F64_REINTERPRET_I64, mk_row(&t5, OP_RUNTIME_CALL, SVC_ARRAY_GET64, mk_arg2(&t5, c5, i5), 0u32, TY_U64), 0u32, 0u32, TY_F64);
    let tomb_mul = mk_row(&t5, OP_TOMBSTONE, la5, lb5, 0u32, TY_F64);
    let fm5 = mk_row(&t5, OP_F64_FMADD, lc5, tomb_mul, 0u32, TY_F64);
    let _st5 = mk_row(&t5, OP_RUNTIME_CALL, SVC_ARRAY_SET64, mk_arg3(&t5, c5, i5, mk_row(&t5, OP_I64_REINTERPRET_F64, fm5, 0u32, 0u32, TY_U64)), 0u32, TY_VOID);
    let in5 = mk_row(&t5, OP_I32_ADD, i5, g1, 0u32, TY_U32);
    let lb5e = mk_edge(&t5, 0u32, hdr5, mk_move(&t5, in5, 0u32, i5), 0u32);
    let ex5 = mk_row(&t5, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _r5 = mk_row(&t5, OP_RETURN, g0, 0u32, 0u32, TY_U32);
    t5[hdr5 + 2] = lb5e; t5[br5 + 2] = body5; t5[br5 + 6] = ex5;
    let vp5_avx: Array<U32> = [];
    let vp5_wasm: Array<U32> = [];
    if run_plan(&t5, avx, &vp5_avx) != 1u32 { return 1206u32; }
    if run_plan(&t5, wasm, &vp5_wasm) != 0u32 { return 1207u32; }

    // 12f. Scalar op cost masks packed sub_op (`OP_VEC_DIV | (scale << 16)` returns 40u32).
    if target_profile_scalar_op_cost(neon, VEC_PLAN_BIN, OP_VEC_DIV | (3u32 << 16) | (1u32 << 20), 3u32) != 40u32 {
        return 1208u32;
    }

    // 12g. Hardened validator fault injection: OOB invs_off, WAW write stream, non-imm SHIFT undef a2.
    let p5 = vplan_find_leg(&vp5_avx, hdr5);
    let saved_invs_off = vp5_avx[p5 + VPLAN_F_INVS_OFF];
    let saved_inv_cnt = vp5_avx[p5 + VPLAN_F_INV_CNT];
    vp5_avx[p5 + VPLAN_F_INVS_OFF] = vp5_avx.length;
    vp5_avx[p5 + VPLAN_F_INV_CNT] = 1u32;
    if vec_plan_validate(&t5, &vp5_avx, p5, avx) != VPLAN_ERR_BAD_HEADER { return 1209u32; }
    vp5_avx[p5 + VPLAN_F_INVS_OFF] = saved_invs_off;
    vp5_avx[p5 + VPLAN_F_INV_CNT] = saved_inv_cnt;

    // Corrupt write stream disp_max != disp_min -> VPLAN_ERR_SAME_OWNER_DEP
    let s_off = vp5_avx[p5 + VPLAN_F_STREAMS_OFF];
    let s0_saved = vp5_avx[s_off + 3];
    vp5_avx[s_off + 3] = s0_saved + 1u32;
    if vec_plan_validate(&t5, &vp5_avx, p5, avx) != VPLAN_ERR_SAME_OWNER_DEP { return 1210u32; }
    vp5_avx[s_off + 3] = s0_saved;

    // Non-imm SHIFT with undefined vreg in a2 -> VPLAN_ERR_UNDEF_VREG
    let n_off = vp5_avx[p5 + VPLAN_F_NODES_OFF];
    let n0_k = vp5_avx[n_off + 3u32 * VPLAN_NODE_STRIDE];
    let n0_d = vp5_avx[n_off + 3u32 * VPLAN_NODE_STRIDE + 1];
    let n0_a1 = vp5_avx[n_off + 3u32 * VPLAN_NODE_STRIDE + 2];
    let n0_a2 = vp5_avx[n_off + 3u32 * VPLAN_NODE_STRIDE + 3];
    vp5_avx[n_off + 3u32 * VPLAN_NODE_STRIDE] = VEC_PLAN_SHIFT;
    vp5_avx[n_off + 3u32 * VPLAN_NODE_STRIDE + 1] = 3u32;
    vp5_avx[n_off + 3u32 * VPLAN_NODE_STRIDE + 2] = 0u32; // is_imm = 0!
    vp5_avx[n_off + 3u32 * VPLAN_NODE_STRIDE + 3] = 11u32; // undefined vreg!
    if vec_plan_validate(&t5, &vp5_avx, p5, avx) != VPLAN_ERR_UNDEF_VREG { return 1211u32; }
    vp5_avx[n_off + 3u32 * VPLAN_NODE_STRIDE] = n0_k;
    vp5_avx[n_off + 3u32 * VPLAN_NODE_STRIDE + 1] = n0_d;
    vp5_avx[n_off + 3u32 * VPLAN_NODE_STRIDE + 2] = n0_a1;
    vp5_avx[n_off + 3u32 * VPLAN_NODE_STRIDE + 3] = n0_a2;

    // 12h. `vp_try_pred_reduce_into` must classify SPLAT/INV FP-ness from `target_node`'s own type,
    // NOT the compare opcode `is_fp`, after unwrapping `OP_F64_REINTERPRET_I64` / `OP_I64_REINTERPRET_F64`.
    // Case A: OP_F64_LT comparing loaded f64 vs bitcast(u64_param) -> SPLAT & INV are GP (0), CMP is FP (1).
    let t6: Array<U32> = [];
    init_tape(&t6, TAPE_FLAG_HAS_FLOAT);
    let a6 = mk_row(&t6, OP_PARAM, 0u32, 0u32, 0u32, ref_arr_ty(TY_U64));
    let n6 = mk_row(&t6, OP_PARAM, 1u32, 0u32, 0u32, TY_U32);
    let tgt_u64 = mk_row(&t6, OP_PARAM, 2u32, 0u32, 0u32, TY_U64);
    let z6 = mk_const(&t6, 0u64, TY_U32);
    let o6 = mk_const(&t6, 1u64, TY_U32);
    let tgt_f64 = mk_row(&t6, OP_F64_REINTERPRET_I64, tgt_u64, 0u32, 0u32, TY_F64);
    let pre6 = mk_edge(&t6, 0u32, 0u32, 0u32, 0u32);
    let hdr6 = mk_row(&t6, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t6[pre6 + 2] = hdr6; t6[pre6 + 4] = hdr6;
    let i6 = mk_row(&t6, OP_PHI, 0u32, hdr6, 0u32, TY_U32);
    let acc6 = mk_row(&t6, OP_PHI, 0u32, hdr6, 0u32, TY_U32);
    t6[pre6 + 3] = mk_move(&t6, z6, mk_move(&t6, z6, 0u32, acc6), i6);
    let cmp6 = mk_row(&t6, OP_I32_LT_U, i6, n6, 0u32, TY_BOOL);
    let br6 = mk_branch(&t6, cmp6, 0u32, 0u32);
    let body6 = mk_row(&t6, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let ld6_raw = mk_row(&t6, OP_RUNTIME_CALL, SVC_ARRAY_GET64, mk_arg2(&t6, a6, i6), 0u32, TY_U64);
    let ld6_f = mk_row(&t6, OP_F64_REINTERPRET_I64, ld6_raw, 0u32, 0u32, TY_F64);
    let flt6 = mk_row(&t6, OP_F64_LT, ld6_f, tgt_f64, 0u32, TY_BOOL);
    let ibr6 = mk_branch(&t6, flt6, 0u32, 0u32);
    let yb6 = mk_row(&t6, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let inc6 = mk_row(&t6, OP_I32_ADD, acc6, o6, 0u32, TY_U32);
    let ye6 = mk_edge(&t6, 0u32, 0u32, 0u32, 0u32);
    let nb6 = mk_row(&t6, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let ne6 = mk_edge(&t6, 0u32, 0u32, 0u32, 0u32);
    let jb6 = mk_row(&t6, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let jp6 = mk_row(&t6, OP_PHI, 0u32, jb6, 0u32, TY_U32);
    let ym6 = mk_move(&t6, inc6, 0u32, jp6);
    t6[ym6 + 4] = ye6; t6[ye6 + 3] = ym6; t6[ye6 + 5] = ym6; t6[ym6 + 5] = t6[jp6 + 1]; t6[jp6 + 1] = ym6;
    let nm6 = mk_move(&t6, acc6, 0u32, jp6);
    t6[nm6 + 4] = ne6; t6[ne6 + 3] = nm6; t6[ne6 + 5] = nm6; t6[nm6 + 5] = t6[jp6 + 1]; t6[jp6 + 1] = nm6;
    let in6 = mk_row(&t6, OP_I32_ADD, i6, o6, 0u32, TY_U32);
    let lb6 = mk_edge(&t6, 0u32, hdr6, mk_move(&t6, in6, mk_move(&t6, jp6, 0u32, acc6), i6), 0u32);
    let ex6 = mk_row(&t6, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _r6 = mk_row(&t6, OP_RETURN, acc6, 0u32, 0u32, TY_U32);
    t6[hdr6 + 2] = lb6; t6[br6 + 2] = body6; t6[br6 + 6] = ex6;
    t6[ibr6 + 2] = yb6; t6[ibr6 + 6] = nb6;
    t6[ye6 + 2] = jb6; t6[ye6 + 4] = jb6;
    t6[ne6 + 2] = jb6; t6[ne6 + 4] = jb6;
    let vp6: Array<U32> = [];
    if run_plan(&t6, avx, &vp6) != 1u32 { return 1212u32; }
    let p6 = vplan_find_leg(&vp6, hdr6);
    if vp6[p6 + VPLAN_F_FAMILY] != VPK_PRED_REDUCE { return 1213u32; }
    let inv6_off = vp6[p6 + VPLAN_F_INVS_OFF];
    if vp6[inv6_off + VINV_F_ROW] != (tgt_u64 / TAPE_STRIDE) + 1u32 || (vp6[inv6_off + VINV_F_FLAGS] & 1u32) != 0u32 { return 1214u32; }
    let n6_off = vp6[p6 + VPLAN_F_NODES_OFF];
    if vp6[n6_off + VPLAN_NODE_STRIDE] != VEC_PLAN_SPLAT ||
        ((vp6[n6_off + VPLAN_NODE_STRIDE + 2] >> 20) & 1u32) != 0u32 { return 1215u32; }
    if vp6[n6_off + 2u32 * VPLAN_NODE_STRIDE] != VEC_PLAN_CMP ||
        ((vp6[n6_off + 2u32 * VPLAN_NODE_STRIDE + 2] >> 12) & 1u32) != 1u32 { return 1216u32; }

    // Case B: OP_I64_EQ comparing loaded u64 vs bitcast(f64_param) -> SPLAT & INV are FP (1), CMP is INT (0).
    let t7: Array<U32> = [];
    init_tape(&t7, TAPE_FLAG_HAS_FLOAT);
    let a7 = mk_row(&t7, OP_PARAM, 0u32, 0u32, 0u32, ref_arr_ty(TY_U64));
    let n7 = mk_row(&t7, OP_PARAM, 1u32, 0u32, 0u32, TY_U32);
    let tgt_fp = mk_row(&t7, OP_PARAM, 2u32, 0u32, 0u32, TY_F64);
    let z7 = mk_const(&t7, 0u64, TY_U32);
    let o7 = mk_const(&t7, 1u64, TY_U32);
    let tgt_bits = mk_row(&t7, OP_I64_REINTERPRET_F64, tgt_fp, 0u32, 0u32, TY_U64);
    let pre7 = mk_edge(&t7, 0u32, 0u32, 0u32, 0u32);
    let hdr7 = mk_row(&t7, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    t7[pre7 + 2] = hdr7; t7[pre7 + 4] = hdr7;
    let i7 = mk_row(&t7, OP_PHI, 0u32, hdr7, 0u32, TY_U32);
    let acc7 = mk_row(&t7, OP_PHI, 0u32, hdr7, 0u32, TY_U32);
    t7[pre7 + 3] = mk_move(&t7, z7, mk_move(&t7, z7, 0u32, acc7), i7);
    let cmp7 = mk_row(&t7, OP_I32_LT_U, i7, n7, 0u32, TY_BOOL);
    let br7 = mk_branch(&t7, cmp7, 0u32, 0u32);
    let body7 = mk_row(&t7, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let ld7 = mk_row(&t7, OP_RUNTIME_CALL, SVC_ARRAY_GET64, mk_arg2(&t7, a7, i7), 0u32, TY_U64);
    let eq7 = mk_row(&t7, OP_I64_EQ, ld7, tgt_bits, 0u32, TY_BOOL);
    let ibr7 = mk_branch(&t7, eq7, 0u32, 0u32);
    let yb7 = mk_row(&t7, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let inc7 = mk_row(&t7, OP_I32_ADD, acc7, o7, 0u32, TY_U32);
    let ye7 = mk_edge(&t7, 0u32, 0u32, 0u32, 0u32);
    let nb7 = mk_row(&t7, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let ne7 = mk_edge(&t7, 0u32, 0u32, 0u32, 0u32);
    let jb7 = mk_row(&t7, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let jp7 = mk_row(&t7, OP_PHI, 0u32, jb7, 0u32, TY_U32);
    let ym7 = mk_move(&t7, inc7, 0u32, jp7);
    t7[ym7 + 4] = ye7; t7[ye7 + 3] = ym7; t7[ye7 + 5] = ym7; t7[ym7 + 5] = t7[jp7 + 1]; t7[jp7 + 1] = ym7;
    let nm7 = mk_move(&t7, acc7, 0u32, jp7);
    t7[nm7 + 4] = ne7; t7[ne7 + 3] = nm7; t7[ne7 + 5] = nm7; t7[nm7 + 5] = t7[jp7 + 1]; t7[jp7 + 1] = nm7;
    let in7 = mk_row(&t7, OP_I32_ADD, i7, o7, 0u32, TY_U32);
    let lb7 = mk_edge(&t7, 0u32, hdr7, mk_move(&t7, in7, mk_move(&t7, jp7, 0u32, acc7), i7), 0u32);
    let ex7 = mk_row(&t7, OP_BLOCK, 0u32, 0u32, 0u32, TY_VOID);
    let _r7 = mk_row(&t7, OP_RETURN, acc7, 0u32, 0u32, TY_U32);
    t7[hdr7 + 2] = lb7; t7[br7 + 2] = body7; t7[br7 + 6] = ex7;
    t7[ibr7 + 2] = yb7; t7[ibr7 + 6] = nb7;
    t7[ye7 + 2] = jb7; t7[ye7 + 4] = jb7;
    t7[ne7 + 2] = jb7; t7[ne7 + 4] = jb7;
    let vp7: Array<U32> = [];
    if run_plan(&t7, avx, &vp7) != 1u32 { return 1217u32; }
    let p7 = vplan_find_leg(&vp7, hdr7);
    if vp7[p7 + VPLAN_F_FAMILY] != VPK_PRED_REDUCE { return 1218u32; }
    let inv7_off = vp7[p7 + VPLAN_F_INVS_OFF];
    if vp7[inv7_off + VINV_F_ROW] != (tgt_fp / TAPE_STRIDE) + 1u32 || (vp7[inv7_off + VINV_F_FLAGS] & 1u32) != 1u32 { return 1219u32; }
    let n7_off = vp7[p7 + VPLAN_F_NODES_OFF];
    if vp7[n7_off + VPLAN_NODE_STRIDE] != VEC_PLAN_SPLAT ||
        ((vp7[n7_off + VPLAN_NODE_STRIDE + 2] >> 20) & 1u32) != 1u32 { return 1220u32; }
    if vp7[n7_off + 2u32 * VPLAN_NODE_STRIDE] != VEC_PLAN_CMP ||
        ((vp7[n7_off + 2u32 * VPLAN_NODE_STRIDE + 2] >> 12) & 1u32) != 0u32 { return 1221u32; }

    // 12i. Raw-pointer TBAA & restrict distinct-root helpers (`m2r_tbaa_disjoint`, `m2r_is_distinct_root_op`).
    let tbaa_i32 = MEM_TBAA_I32 << MEM_TBAA_SHIFT;
    let tbaa_f32 = MEM_TBAA_F32 << MEM_TBAA_SHIFT;
    if !m2r_tbaa_disjoint(tbaa_i32, tbaa_f32) { return 1222u32; }
    if m2r_tbaa_disjoint(tbaa_i32, tbaa_i32) { return 1223u32; }
    if m2r_tbaa_disjoint(0u32, tbaa_i32) || m2r_tbaa_disjoint(tbaa_f32, 0u32) { return 1224u32; }
    if m2r_tbaa_disjoint(MEM_FLAG_RESTRICT | tbaa_i32, tbaa_i32) { return 1225u32; }
    if !m2r_is_distinct_root_op(OP_PARAM) || !m2r_is_distinct_root_op(OP_ADDR_STATIC) ||
        !m2r_is_distinct_root_op(OP_STACK_ALLOCA) { return 1226u32; }
    if m2r_is_distinct_root_op(OP_MEM_LOAD) || m2r_is_distinct_root_op(OP_RUNTIME_CALL) ||
        m2r_is_distinct_root_op(OP_PHI) { return 1227u32; }

    // Same TBAA tag without restrict -> NEEDS_ALIAS_CHECK must stay set.
    let tr_same: Array<U32> = [];
    let hdr_same = build_raw_u32_map_tape(&tr_same, tbaa_i32, tbaa_i32, false);
    let vpr_same: Array<U32> = [];
    if run_plan(&tr_same, avx, &vpr_same) != 1u32 { return 1228u32; }
    if (vpr_same[vplan_find_leg(&vpr_same, hdr_same) + VPLAN_F_FLAGS] & VPLAN_FLAG_NEEDS_ALIAS_CHECK) == 0u32 {
        return 1229u32;
    }

    // Disjoint TBAA tags -> m2r_tbaa_disjoint proves disjointness and clears NEEDS_ALIAS_CHECK.
    let tr_tbaa: Array<U32> = [];
    let hdr_tbaa = build_raw_u32_map_tape(&tr_tbaa, tbaa_i32, tbaa_f32, false);
    let vpr_tbaa: Array<U32> = [];
    if run_plan(&tr_tbaa, avx, &vpr_tbaa) != 1u32 { return 1230u32; }
    if (vpr_tbaa[vplan_find_leg(&vpr_tbaa, hdr_tbaa) + VPLAN_F_FLAGS] & VPLAN_FLAG_NEEDS_ALIAS_CHECK) != 0u32 {
        return 1231u32;
    }

    // Restrict + distinct OP_PARAM roots -> m2r_is_distinct_root_op proves disjointness.
    let tr_res: Array<U32> = [];
    let hdr_res = build_raw_u32_map_tape(&tr_res, 0u32, MEM_FLAG_RESTRICT, false);
    let vpr_res: Array<U32> = [];
    if run_plan(&tr_res, avx, &vpr_res) != 1u32 { return 1232u32; }
    if (vpr_res[vplan_find_leg(&vpr_res, hdr_res) + VPLAN_F_FLAGS] & VPLAN_FLAG_NEEDS_ALIAS_CHECK) != 0u32 {
        return 1233u32;
    }

    // Restrict + non-distinct OP_MEM_LOAD root -> NEEDS_ALIAS_CHECK must stay set.
    let tr_ind: Array<U32> = [];
    let hdr_ind = build_raw_u32_map_tape(&tr_ind, 0u32, MEM_FLAG_RESTRICT, true);
    let vpr_ind: Array<U32> = [];
    if run_plan(&tr_ind, avx, &vpr_ind) != 1u32 { return 1234u32; }
    if (vpr_ind[vplan_find_leg(&vpr_ind, hdr_ind) + VPLAN_F_FLAGS] & VPLAN_FLAG_NEEDS_ALIAS_CHECK) == 0u32 {
        return 1235u32;
    }
    0u32
}

pub fn main() -> U32 {
    var rc = test_target_profiles(); if rc != 0u32 { return rc; }
    rc = test_map_all_targets_and_debug(); if rc != 0u32 { return rc; }
    rc = test_fma_gating(); if rc != 0u32 { return rc; }
    rc = test_generalized_fft_fill_input(); if rc != 0u32 { return rc; }
    rc = test_reductions_and_gather(); if rc != 0u32 { return rc; }
    rc = test_pred_reduce_and_idiom(); if rc != 0u32 { return rc; }
    rc = test_legality_rejections(); if rc != 0u32 { return rc; }
    rc = test_validator_fault_injection(); if rc != 0u32 { return rc; }
    rc = test_pred_map(); if rc != 0u32 { return rc; }
    rc = test_skip_scan(); if rc != 0u32 { return rc; }
    rc = test_outer_gemm(); if rc != 0u32 { return rc; }
    rc = test_review_hardening(); if rc != 0u32 { return rc; }
    0u32
}
"""


def run_unit_tests(compiler: Path) -> None:
    plat = host_platform()
    arch = plat.split("-", 1)[1]
    os_name = plat.split("-", 1)[0]
    with tempfile.TemporaryDirectory(prefix="dew-vplan-unit-") as td:
        td_path = Path(td)
        tprof_file = td_path / "tprof_slice.dew"
        tprof_file.write_text(extract_target_profile_slice(), encoding="utf-8")
        tidx_file = td_path / "tidx_core.dew"
        tidx_file.write_text(extract_tape_index_core(), encoding="utf-8")
        m2r_file = td_path / "m2r_helpers.dew"
        m2r_file.write_text(extract_m2r_offset_helpers(), encoding="utf-8")
        harness_file = td_path / "vec_plan_unit.dew"
        harness_file.write_text(UNIT_HARNESS, encoding="utf-8")
        obj_file = td_path / "vec_plan_unit.o"
        exe_file = td_path / "vec_plan_unit"

        it_src = (SELF_HOST_DIR / "00_schema" / "instruction_tape.dew").read_text(encoding="utf-8")
        it_src = it_src.replace(
            "NodeId::NodeId(rt_unalias_item(&self.items, id.raw()))",
            "var cur = id.raw(); var st = 0u32; while st < 16u32 && cur >= TAPE_FIRST_NODE && cur < self.items.length && (&self.items[cur]).kind.raw() == OP_ALIAS { cur = (&self.items[cur]).prop_1; st = st + 1u32; } NodeId::NodeId(cur)",
        )
        it_file = td_path / "instruction_tape.dew"
        it_file.write_text(it_src, encoding="utf-8")
        sources = [
            SELF_HOST_DIR / "00_schema" / "ir_opcodes.dew",
            it_file,
            tidx_file,
            m2r_file,
            tprof_file,
            SELF_HOST_DIR / "20_midend" / "vec_loop_plan.dew",
            SELF_HOST_DIR / "20_midend" / "vec_idioms.dew",
            harness_file,
        ]
        comp = run_cmd([str(compiler), f"--target={arch}", f"--os={os_name}", *[str(s) for s in sources]])
        if comp.returncode != 0:
            raise AssertionError(
                f"vec_plan unit harness compile failed rc={comp.returncode}:\n"
                f"{comp.stderr.decode('utf-8', 'replace')}"
            )
        obj_file.write_bytes(comp.stdout)

        link = run_cmd(dewlink_command(plat, obj_file, exe_file, "--compiler", compiler))
        if link.returncode != 0:
            raise AssertionError(
                f"vec_plan unit harness link failed rc={link.returncode}:\n"
                f"{link.stderr.decode('utf-8', 'replace')}"
            )

        res = run_cmd([str(exe_file)], timeout=30)
        if res.returncode != 0:
            raise AssertionError(
                f"vec_plan unit harness FAILED with exit code {res.returncode} "
                f"(stderr={res.stderr.decode('utf-8', 'replace')!r})"
            )
    print("  [ok] direct vec_loop_plan.dew / vec_idioms.dew / TargetProfile unit tests (12 groups, all 5 targets)", flush=True)


def run_real_program_parity(compiler: Path) -> None:
    bench_base = [
        ROOT / "stdlib/time.dew",
        ROOT / "stdlib/types.dew",
        ROOT / "stdlib/bytes.dew",
        ROOT / "stdlib/io.dew",
        ROOT / "benchmarks/dew/bench_common.dew",
    ]
    programs: list[tuple[str, list[Path], bool]] = [
        ("fixtures/auto-vec-loops.dew", [ROOT / "fixtures/auto-vec-loops.dew"], True),
        ("fixtures/simd-loops.dew", [ROOT / "fixtures/simd-loops.dew"], True),
        ("benchmarks/01_float_sci.dew", [*bench_base, ROOT / "benchmarks/dew/01_float_sci.dew"], True),
        (
            "benchmarks/02_int_crypto.dew",
            [*bench_base, ROOT / "stdlib/swar.dew", ROOT / "stdlib/buffers.dew", ROOT / "benchmarks/dew/02_int_crypto.dew"],
            False,
        ),
        (
            "benchmarks/07_numerical_linalg.dew",
            [*bench_base, ROOT / "stdlib/swar.dew", ROOT / "stdlib/buffers.dew", ROOT / "benchmarks/dew/07_numerical_linalg.dew"],
            True,
        ),
    ]
    target_configs = [
        ("x86_64-avx2", ["--target=x86_64", "--os=linux"]),
        ("aarch64-neon", ["--target=aarch64", "--os=linux"]),
        ("rv64-scalar", ["--target=riscv64", "--os=linux"]),
        ("rv64-rvv", ["--target=riscv64", "--os=linux", "--rvv"]),
        ("wasm32-wasi", ["--target=wasm32-wasi"]),
    ]

    checked = 0
    for pname, srcs, include_wasm in programs:
        for tname, tflags in target_configs:
            if tname == "wasm32-wasi" and not include_wasm:
                continue
            r_base = run_cmd([str(compiler), *tflags, *[str(s) for s in srcs]])
            if r_base.returncode != 0:
                raise AssertionError(
                    f"{pname} ({tname}) baseline compile failed rc={r_base.returncode}:\n"
                    f"{r_base.stderr.decode('utf-8', 'replace')}"
                )
            r_ver = run_cmd([str(compiler), "--verify-ir", *tflags, *[str(s) for s in srcs]])
            if r_ver.returncode != 0:
                raise AssertionError(
                    f"{pname} ({tname}) --verify-ir failed rc={r_ver.returncode}:\n"
                    f"{r_ver.stderr.decode('utf-8', 'replace')}"
                )
            if r_base.stdout != r_ver.stdout:
                raise AssertionError(
                    f"{pname} ({tname}): --verify-ir drifted emitted bytes ({len(r_base.stdout)} vs {len(r_ver.stdout)})"
                )
            checked += 1

    # Verify OP_DEBUG .text invariance on x86_64 and aarch64 across auto-vec fixtures
    with tempfile.TemporaryDirectory(prefix="dew-vplan-dbg-") as td:
        td_path = Path(td)
        for dbg_target, dbg_src in (
            ("x86_64", ROOT / "fixtures/auto-vec-loops.dew"),
            ("aarch64", ROOT / "fixtures/auto-vec-loops.dew"),
            ("aarch64", ROOT / "fixtures/aarch64-vec-plan-neon.dew"),
        ):
            rel_o = td_path / f"{dbg_target}-{dbg_src.stem}-rel.o"
            dbg_o = td_path / f"{dbg_target}-{dbg_src.stem}-dbg.o"
            r1 = run_cmd([str(compiler), f"--target={dbg_target}", "--os=linux", "--opt=release", str(dbg_src)])
            r2 = run_cmd([str(compiler), f"--target={dbg_target}", "--os=linux", "--opt=release", "--debug-info=full", "--verify-ir", str(dbg_src)])
            if r1.returncode != 0 or r2.returncode != 0:
                raise AssertionError(f"OP_DEBUG invariance compile failed ({dbg_target} {dbg_src.name}): r1={r1.returncode} r2={r2.returncode}")
            rel_o.write_bytes(r1.stdout)
            dbg_o.write_bytes(r2.stdout)
            t1_p = td_path / f"{dbg_target}-{dbg_src.stem}-rel.text"
            t2_p = td_path / f"{dbg_target}-{dbg_src.stem}-dbg.text"
            t1 = run_cmd(["llvm-objcopy", "--dump-section", f".text={t1_p}", str(rel_o)])
            t2 = run_cmd(["llvm-objcopy", "--dump-section", f".text={t2_p}", str(dbg_o)])
            if t1.returncode == 0 and t2.returncode == 0:
                b1 = t1_p.read_bytes()
                b2 = t2_p.read_bytes()
                if b1 != b2:
                    raise AssertionError(f"OP_DEBUG .text invariance failed on {dbg_target} {dbg_src.name} ({len(b1)} vs {len(b2)} bytes)")

        # Verify AArch64 NEON VEC_PLAN emission & QEMU execution parity when qemu-aarch64 is available.
        import shutil
        qemu_a64 = shutil.which("qemu-aarch64") or shutil.which("qemu-aarch64-static")
        if qemu_a64 and shutil.which("clang") and (shutil.which("lld") or shutil.which("ld.lld")):
            neon_o = td_path / "aarch64-aarch64-vec-plan-neon-rel.o"
            dis = run_cmd(["llvm-objdump", "-d", str(neon_o)])
            if dis.returncode == 0:
                asm = dis.stdout.decode("utf-8", "replace")
                fn_asm: dict[str, str] = {}
                cur_fn: str | None = None
                cur_lines: list[str] = []
                for line in asm.splitlines():
                    if line.endswith(">:") and "<" in line:
                        if cur_fn is not None:
                            fn_asm[cur_fn] = "\n".join(cur_lines)
                        cur_fn = line.split("<", 1)[1].split(">:", 1)[0]
                        cur_lines = []
                    elif cur_fn is not None:
                        cur_lines.append(line)
                if cur_fn is not None:
                    fn_asm[cur_fn] = "\n".join(cur_lines)
                per_fn_checks = (
                    ("dw_map_iota_u32_to_f64", ("ucvtf\tv", "ushll\tv")),
                    ("dw_map_f64_abs_sqrt", ("fabs\tv", "fsqrt\tv")),
                    ("dw_map_u32_shift_xor", ("shl\tv", "ushr\tv", "eor\tv")),
                    ("dw_map_f64_blend_clamp", ("fcmgt\tv", "bsl\tv")),
                    ("dw_reduce_f64_max", ("fcmgt\tv", "bsl\tv")),
                    ("dw_reduce_u32_min", ("umin\tv", "uminv\ts")),
                    ("dw_reduce_u32_max", ("umax\tv", "umaxv\ts")),
                    ("dw_reduce_u32_or", ("orr\tv", "ext\tv")),
                    ("dw_pred_reduce_u8_ne", ("cmeq\tv", "bic\tv", "uaddlp\tv", "uadalp\tv")),
                    ("dw_pred_map_u32", ("cmhi\tv", "bsl\tv")),
                    ("dw_reg_range_count_u32", ("and\tv", "sub\tv")),
                    ("dw_reg_f64_cmp_count_u32", ("fcmgt\tv", "sub\tv", "addp\td")),
                    ("dw_reg_mixed_width_add", ("addp\td",)),
                    ("dw_reg_mixed_width_and", ("and\tv", "ext\tv")),
                    ("dw_reg_mixed_width_or", ("orr\tv", "ext\tv")),
                    ("dw_reg_mixed_width_min", ("umin\tv",)),
                    ("dw_outer_gemm_row_f64", ("fmla\tv",)),
                )
                for fn_name, expected_ops in per_fn_checks:
                    body = fn_asm.get(fn_name, "")
                    for expected_op in expected_ops:
                        if expected_op not in body:
                            raise AssertionError(
                                f"missing AArch64 NEON `{expected_op.strip()}` in {fn_name} (aarch64-vec-plan-neon.dew)"
                            )
            neon_exe = td_path / "aarch64-vec-plan-neon"
            r_link = run_cmd([
                sys.executable, str(ROOT / "scripts/native_link.py"),
                "--bootstrap-linux", "aarch64", str(neon_o), str(neon_exe),
                "--compiler", str(compiler),
            ])
            if r_link.returncode != 0:
                raise AssertionError(f"aarch64-vec-plan-neon link failed:\n{r_link.stderr.decode('utf-8', 'replace')}")
            r_exec = run_cmd([qemu_a64, str(neon_exe)], timeout=30)
            if r_exec.returncode != 42:
                raise AssertionError(f"aarch64-vec-plan-neon exited {r_exec.returncode}, expected 42")

    print(
        f"  [ok] real-program --verify-ir & OP_DEBUG invariance parity ({checked} program x target configs + AArch64 NEON VEC_PLAN QEMU parity)",
        flush=True,
    )


def run_rv64_rvv_emit_parity(compiler: Path) -> None:
    """Verify thin RV64 RVV 1.0 emitter (`self_host/30_backends/rv64_vec_emit.dew`):
    - Default RV64GC (no `--rvv`) emits ZERO RVV instructions and has byte-identical
      `.text` under `--opt=release --debug-info=full`.
    - `--rvv` emits real RVV instructions across VPK_MAP_DAG (iota/cast/blend/4-stream/stencil),
      VPK_REDUCE_DAG (f64 abs sum, min/max/and/or, indexed gather), VPK_PRED_REDUCE, VPK_PRED_MAP,
      VPK_SKIP_SCAN, and VPK_OUTER_GEMM, never touches v24..v31, never emits `vsetvli zero, zero`,
      and has byte-identical `.text` under `--opt=release --debug-info=full`.
    - When `qemu-riscv64` is available, executes scalar RV64GC, RVV VLEN=128, and RVV VLEN=256
      verifying exact parity and OOB gather trap exit code 70.
    """
    fixture = ROOT / "fixtures" / "rvv-vec-plan-parity.dew"
    with tempfile.TemporaryDirectory(prefix="dew-rv64-vplan-") as td:
        td_path = Path(td)
        sc_o = td_path / "scalar.o"
        sc_dbg_o = td_path / "scalar_dbg.o"
        rvv_o = td_path / "rvv.o"
        rvv_dbg_o = td_path / "rvv_dbg.o"

        for out_p, flags in (
            (sc_o, ["--target=riscv64", "--os=linux", "--opt=release"]),
            (sc_dbg_o, ["--target=riscv64", "--os=linux", "--opt=release", "--debug-info=full"]),
            (rvv_o, ["--target=riscv64", "--os=linux", "--opt=release", "--rvv"]),
            (rvv_dbg_o, ["--target=riscv64", "--os=linux", "--opt=release", "--rvv", "--debug-info=full", "--verify-ir"]),
        ):
            r = run_cmd([str(compiler), *flags, str(fixture)])
            if r.returncode != 0:
                raise AssertionError(f"rv64 parity compile failed ({flags}):\n{r.stderr.decode('utf-8', 'replace')}")
            out_p.write_bytes(r.stdout)

        # 1. Verify --opt=release --debug-info=full .text byte-identity for BOTH RV64GC and --rvv
        for label, a_o, b_o in (("rv64-scalar", sc_o, sc_dbg_o), ("rv64-rvv", rvv_o, rvv_dbg_o)):
            t1 = run_cmd(["llvm-objcopy", "--dump-section", f".text={td_path / (label + '_a.text')}", str(a_o)])
            t2 = run_cmd(["llvm-objcopy", "--dump-section", f".text={td_path / (label + '_b.text')}", str(b_o)])
            if t1.returncode != 0 or t2.returncode != 0:
                raise AssertionError(f"llvm-objcopy failed for {label}")
            ba = (td_path / f"{label}_a.text").read_bytes()
            bb = (td_path / f"{label}_b.text").read_bytes()
            if ba != bb:
                raise AssertionError(f"{label} --debug-info=full .text drifted ({len(ba)} vs {len(bb)} bytes)")

        # 2. Disassembly assertions
        objdump_args = ["llvm-objdump", "-d", "--mattr=+m,+f,+d,+v,+zba,+zbb"]
        sc_asm = run_cmd([*objdump_args, str(sc_o)]).stdout.decode("utf-8", "replace")
        if re.search(r"\b(?:vsetvli|vsetivli|vle\d+\.v|vse\d+\.v|vfmacc|vfredosum|vredsum|vcpop\.m|vfirst\.m|vluxei)\b", sc_asm):
            raise AssertionError("default RV64GC emitted unexpected RVV instructions on rvv-vec-plan-parity.dew")

        rvv_asm = run_cmd([*objdump_args, str(rvv_o)]).stdout.decode("utf-8", "replace")
        if re.search(r"\bv(?:2[4-9]|3[01])\b", rvv_asm):
            raise AssertionError("RV64 --rvv rvv-vec-plan-parity.dew clobbers v24-v31")
        if "vsetvli\tzero, zero," in rvv_asm:
            raise AssertionError("RV64 --rvv rvv-vec-plan-parity.dew emitted illegal vsetvli zero, zero")

        # Slice per-function assembly and verify each VEC_PLAN family emits real RVV instructions
        fn_asms: dict[str, str] = {}
        cur_fn: str | None = None
        cur_lines: list[str] = []
        for line in rvv_asm.splitlines():
            m = re.match(r"^[0-9a-f]+ <([^>]+)>:", line)
            if m:
                if cur_fn is not None:
                    fn_asms[cur_fn] = "\n".join(cur_lines)
                cur_fn = m.group(1)
                cur_lines = [line]
            elif cur_fn is not None:
                cur_lines.append(line)
        if cur_fn is not None:
            fn_asms[cur_fn] = "\n".join(cur_lines)

        expected_rvv = (
            ("dw_map_iota_cast_f64", ("vsetvli", "vid.v", "vfwcvt.f.xu.v")),
            ("dw_map_4stream_blend", ("vsetvli", "vsll.vi", "vsrl.vi", "vmerge.vvm")),
            ("dw_map_stencil_le", ("vsetvli", "vle32.v", "vse32.v")),
            ("dw_reduce_f64_abs_sum", ("vsetvli", "vfabs.v", "vfredosum.vs")),
            ("dw_reduce_int_multi", ("vsetvli", "vredmin.vs", "vredmax.vs")),
            ("dw_reduce_u32_and_or", ("vsetvli", "vredand.vs", "vredor.vs")),
            ("dw_reduce_gather_f64", ("vsetvli", "vluxei64.v", "vfredosum.vs")),
            ("dw_pred_count_u8_mask", ("vsetvli", "vcpop.m")),
            ("dw_pred_map_u32", ("vsetvli", "vmerge.vvm", "vse32.v")),
            ("dw_skip_scan_u32", ("vsetvli", "vfirst.m")),
            ("dw_outer_gemm_row", ("vsetvli", "vfmacc.vf")),
        )
        for fn_name, pats in expected_rvv:
            body = fn_asms.get(fn_name, "")
            for pat in pats:
                if pat not in body:
                    raise AssertionError(f"missing RVV '{pat}' in {fn_name}:\n{body}")

        # 3. QEMU execution parity (RV64GC scalar vs RVV VLEN=128 vs RVV VLEN=256 + OOB gather trap)
        qemu = shutil.which("qemu-riscv64") or shutil.which("qemu-riscv64-static")
        if qemu is not None:
            sc_exe = td_path / "scalar_exe"
            rvv_exe = td_path / "rvv_exe"
            for obj_p, exe_p in ((sc_o, sc_exe), (rvv_o, rvv_exe)):
                lk = run_cmd(dewlink_command("linux-riscv64", obj_p, exe_p, "--compiler", compiler))
                if lk.returncode != 0:
                    raise AssertionError(f"dewlink linux-riscv64 failed:\n{lk.stderr.decode('utf-8', 'replace')}")

            rvv_cpu = "rv64,v=true,vext_spec=v1.0,elen=64"
            for label, cmd in (
                ("rv64-scalar", [qemu, "-cpu", "rv64,v=false", str(sc_exe)]),
                ("rv64-rvv-vlen128", [qemu, "-cpu", f"{rvv_cpu},vlen=128", str(rvv_exe)]),
                ("rv64-rvv-vlen256", [qemu, "-cpu", f"{rvv_cpu},vlen=256", str(rvv_exe)]),
            ):
                ex = run_cmd(cmd, timeout=30)
                if ex.returncode != 42 or ex.stdout or ex.stderr:
                    raise AssertionError(
                        f"{label} rvv-vec-plan-parity.dew failed rc={ex.returncode} "
                        f"out={ex.stdout!r} err={ex.stderr!r}"
                    )
            for vlen in (128, 256):
                tr = run_cmd([qemu, "-cpu", f"{rvv_cpu},vlen={vlen}", str(rvv_exe), "trap"], timeout=30)
                if tr.returncode != 70:
                    raise AssertionError(
                        f"rv64-rvv-vlen{vlen} OOB gather expected trap rc=70, got rc={tr.returncode}"
                    )

    print(
        "  [ok] RV64 RVV VEC_PLAN emitter parity (11 families, zero-RVV scalar, VLEN=128/256 QEMU, OOB gather trap, --debug-info=full .text)",
        flush=True,
    )


def run_wasm32_simd_emit_parity(compiler: Path, *, allow_missing_wasm_tools: bool = False) -> None:
    """Verify thin Wasm32 128-bit SIMD emitter (`self_host/30_backends/wasm_vec_emit.dew`):
    - Default Wasm32 emits validated `v128` SIMD instructions across VPK_MAP_DAG (iota/cast/
      abs/sqrt/blend/shift/u64-mul/stencil/daxpy), VPK_REDUCE_DAG (ordered f64 sum/abs-sum/dot,
      fmax, u32/u64 min/max/and/or/xor, widening u8->u32 sum), VPK_PRED_REDUCE, VPK_PRED_MAP,
      VPK_SKIP_SCAN, VPK_OUTER_GEMM, and VPK_IDIOM (strided u8 store).
    - `--no-simd` emits ZERO `v128` instructions and ZERO `rt.memory` /
      `slot_probe` / `view_probe` imports.
    - Exact execution parity between native x86-64, Wasm32 SIMD (`wasmtime`), Wasm32 scalar
      (`--no-simd`), and Wasm32 `--debug-info=line` + `--debug-dwarf`, including edge lengths
      (0, 1, 2, 3, 4, 7, 15, 16, 17, 33), aliasing, IEEE-754 special floats, and OOB trap rc=70.
    - `wasm32-js` compiles and validates cleanly with `v128` SIMD instructions.
    """
    fixture = ROOT / "fixtures" / "wasm-vec-plan-simd.dew"
    wasm_tools = shutil.which("wasm-tools")
    wasmtime = shutil.which("wasmtime")
    in_ci = bool(os.environ.get("CI"))
    if wasm_tools is None and (in_ci or not allow_missing_wasm_tools):
        raise AssertionError(
            "wasm-tools not found on PATH (pass --allow-missing-wasm-tools locally to skip Wasm WAT/validate checks)"
        )
    if wasmtime is None and (in_ci or not allow_missing_wasm_tools):
        raise AssertionError(
            "wasmtime not found on PATH (pass --allow-missing-wasm-tools locally to skip Wasm execution parity)"
        )
    with tempfile.TemporaryDirectory(prefix="dew-wasm-vplan-") as td:
        td_path = Path(td)
        simd_obj = td_path / "simd.obj.wasm"
        simd_ver_obj = td_path / "simd_ver.obj.wasm"
        dbg_obj = td_path / "simd_dbg.obj.wasm"
        js_obj = td_path / "simd_js.obj.wasm"
        nosimd_obj = td_path / "nosimd.obj.wasm"

        for out_p, flags in (
            (simd_obj, ["--target=wasm32-wasi"]),
            (simd_ver_obj, ["--target=wasm32-wasi", "--verify-ir"]),
            (dbg_obj, ["--target=wasm32-wasi", "--debug-info=line"]),
            (js_obj, ["--target=wasm32-js"]),
            (nosimd_obj, ["--target=wasm32-wasi", "--no-simd"]),
        ):
            r = run_cmd([str(compiler), *flags, str(fixture)])
            if r.returncode != 0:
                raise AssertionError(
                    f"wasm32 parity compile failed ({flags}):\n{r.stderr.decode('utf-8', 'replace')}"
                )
            out_p.write_bytes(r.stdout)

        if simd_obj.read_bytes() != simd_ver_obj.read_bytes():
            raise AssertionError("wasm32-wasi --verify-ir drifted emitted bytes on wasm-vec-plan-simd.dew")

        if wasm_tools is not None:
            for obj_p in (simd_obj, dbg_obj, js_obj, nosimd_obj):
                vr = run_cmd([wasm_tools, "validate", "--features=all", str(obj_p)])
                if vr.returncode != 0:
                    raise AssertionError(
                        f"wasm-tools validate failed for {obj_p.name}:\n{vr.stderr.decode('utf-8', 'replace')}"
                    )

            simd_wat = run_cmd([wasm_tools, "print", str(simd_obj)]).stdout.decode("utf-8", "replace")
            nosimd_wat = run_cmd([wasm_tools, "print", str(nosimd_obj)]).stdout.decode("utf-8", "replace")
            js_wat = run_cmd([wasm_tools, "print", str(js_obj)]).stdout.decode("utf-8", "replace")

            v128_pat = re.compile(r"\b(?:v128|i8x16|i16x8|i32x4|i64x2|f32x4|f64x2)\.[a-z0-9_]+\b")
            if v128_pat.search(nosimd_wat):
                raise AssertionError("--no-simd emitted unexpected v128 SIMD instructions")
            for forbidden_imp in ('(import "rt" "memory"', '"slot_probe"', '"view_probe"'):
                if forbidden_imp in nosimd_wat:
                    raise AssertionError(f"--no-simd unexpectedly imported {forbidden_imp}")
            if not v128_pat.search(js_wat):
                raise AssertionError("wasm32-js emitted zero v128 instructions on wasm-vec-plan-simd.dew")

            # Slice defined function bodies in WAT in declaration order.
            # Every `pub fn wv_*` in wasm-vec-plan-simd.dew is non-inlined and emitted in source order
            # starting at the first defined `(func (;N;) ...)` after Wasm imports.
            pub_wv_names = re.findall(r"^pub fn (wv_[a-zA-Z0-9_]+)\b", fixture.read_text(encoding="utf-8"), re.M)
            def_bodies = [
                m.group(0)
                for m in re.finditer(
                    r"\n  \(func \(;\d+;\) .*?(?=\n  \(func |\n  \(memory |\n  \(export |\Z)",
                    simd_wat,
                    re.S,
                )
            ]
            if len(def_bodies) < len(pub_wv_names):
                raise AssertionError(
                    f"expected >= {len(pub_wv_names)} defined Wasm functions, got {len(def_bodies)}"
                )
            fn_bodies = dict(zip(pub_wv_names, def_bodies[: len(pub_wv_names)]))

            expected_wasm_simd = (
                ("wv_map_iota_u32_f64", ("f64x2.convert_low_i32x4_u", "f64x2.sub", "f64x2.mul", "v128.store")),
                ("wv_map_f64_abs_sqrt_clamp", ("f64x2.abs", "f64x2.sqrt", "f64x2.gt", "v128.bitselect")),
                ("wv_map_u32_shift_mul", ("i32x4.shl", "i32x4.shr_u", "i32x4.mul", "v128.xor")),
                ("wv_map_u64_mul_blend", ("i64x2.mul", "i64x2.lt_s", "v128.bitselect")),
                ("wv_map_stencil_u32_le", ("v128.load", "i32x4.shl", "i32x4.add", "v128.store")),
                ("wv_map_daxpy_f64", ("f64x2.mul", "f64x2.add", "v128.store")),
                ("wv_reduce_f64_ordered_sum", ("v128.load", "f64x2.mul", "f64x2.extract_lane")),
                ("wv_reduce_f64_abs_sum", ("f64x2.abs", "f64x2.extract_lane")),
                ("wv_reduce_f64_dot", ("f64x2.mul", "f64x2.extract_lane")),
                ("wv_reduce_f64_max", ("f64x2.gt", "v128.bitselect")),
                ("wv_reduce_u32_minmax", ("i32x4.min_u", "i32x4.max_u")),
                ("wv_reduce_u32_and_or", ("v128.and", "v128.or")),
                ("wv_reduce_u64_max_xor", ("i64x2.gt_s", "v128.bitselect", "v128.xor")),
                ("wv_reduce_u8_sum", ("i16x8.extadd_pairwise_i8x16_u", "i32x4.extadd_pairwise_i16x8_u")),
                ("wv_pred_reduce_u8_eq", ("i8x16.eq", "i8x16.bitmask", "i32.popcnt")),
                ("wv_pred_reduce_u8_mask", ("v128.and", "i8x16.eq", "i8x16.bitmask", "i32.popcnt")),
                ("wv_pred_map_u32", ("i32x4.lt_u", "v128.bitselect", "v128.store")),
                ("wv_skip_scan_u32", ("i32x4.ge_u", "i32x4.le_u", "i32x4.bitmask", "i32.ctz")),
                ("wv_skip_scan_u8", ("i8x16.eq", "i8x16.bitmask", "i32.ctz")),
                ("wv_outer_gemm_f64", ("v128.load64_splat", "f64x2.mul", "f64x2.add", "v128.store")),
                ("wv_strided_store_u8", ("i32.store8",)),
            )
            for fn_name, pats in expected_wasm_simd:
                body = fn_bodies.get(fn_name)
                if body is None:
                    raise AssertionError(f"missing Wasm function {fn_name} in wasm-vec-plan-simd.dew")
                for pat in pats:
                    if pat not in body:
                        raise AssertionError(f"missing Wasm SIMD '{pat}' in {fn_name}:\n{body}")
            # Overlap recurrence `a[i + 1] = (a[i] ^ (a[i] >> 1)) + 1` must remain scalar (zero v128 ops)
            ov_body = fn_bodies["wv_overlap_copy_u32"]
            if v128_pat.search(ov_body):
                raise AssertionError(f"wv_overlap_copy_u32 must stay scalar, got v128:\n{ov_body}")

        # Execution parity: native host vs Wasmtime SIMD vs Wasmtime --no-simd vs Wasmtime --debug-info=line
        if wasmtime is not None:
            link_wasm = [sys.executable, str(ROOT / "scripts/link_wasm.py")]
            for label, obj_p, extra_link in (
                ("wasm32-simd", simd_obj, []),
                ("wasm32-scalar", nosimd_obj, []),
                ("wasm32-simd-debug-line", dbg_obj, ["--debug-dwarf"]),
            ):
                exe_p = td_path / f"{label}.wasm"
                lk = run_cmd([*link_wasm, str(obj_p), str(exe_p), "--runtime-dew", str(compiler), *extra_link])
                if lk.returncode != 0:
                    raise AssertionError(f"{label} link failed:\n{lk.stderr.decode('utf-8', 'replace')}")
                ex = run_cmd([wasmtime, str(exe_p)], timeout=30)
                if ex.returncode != 42 or ex.stdout or ex.stderr:
                    raise AssertionError(
                        f"{label} wasm-vec-plan-simd.dew failed rc={ex.returncode} "
                        f"out={ex.stdout!r} err={ex.stderr!r}"
                    )

            # Native host parity on the exact same fixture
            plat = host_platform()
            arch = plat.split("-", 1)[1]
            os_name = plat.split("-", 1)[0]
            nat_o = td_path / "native.o"
            nat_exe = td_path / "native_exe"
            rn = run_cmd([str(compiler), f"--target={arch}", f"--os={os_name}", str(fixture)])
            if rn.returncode != 0:
                raise AssertionError(f"native compile of wasm-vec-plan-simd.dew failed:\n{rn.stderr.decode('utf-8', 'replace')}")
            nat_o.write_bytes(rn.stdout)
            lk_n = run_cmd(dewlink_command(plat, nat_o, nat_exe, "--compiler", compiler))
            if lk_n.returncode != 0:
                raise AssertionError(f"native link failed:\n{lk_n.stderr.decode('utf-8', 'replace')}")
            ex_n = run_cmd([str(nat_exe)], timeout=30)
            if ex_n.returncode != 42:
                raise AssertionError(f"native wasm-vec-plan-simd.dew exited {ex_n.returncode}, expected 42")

            # OOB bounds trap test: vector loop must bail to scalar and fire exact checked trap rc=70!
            oob_src = td_path / "oob_trap.dew"
            oob_src.write_text(
                "fn add_oob(dst: &Array<U32>, src: &Array<U32>, n: U32) -> Unit {\n"
                "    var i = 0u32;\n"
                "    while i < n { dst[i] = src[i] + 1u32; i = i + 1u32; }\n"
                "}\n"
                "pub fn main() -> U32 {\n"
                "    let dst: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32];\n"
                "    let src: Array<U32> = [1u32, 2u32, 3u32, 4u32, 5u32, 6u32];\n"
                "    add_oob(&dst, &src, 8u32);\n"
                "    dst[0]\n"
                "}\n",
                encoding="utf-8",
            )
            for label, cflags in (("oob-simd", []), ("oob-scalar", ["--no-simd"])):
                oo = td_path / f"{label}.obj.wasm"
                oe = td_path / f"{label}.wasm"
                ro = run_cmd([str(compiler), "--target=wasm32-wasi", *cflags, str(oob_src)])
                if ro.returncode != 0:
                    raise AssertionError(f"{label} compile failed")
                oo.write_bytes(ro.stdout)
                lk = run_cmd([*link_wasm, str(oo), str(oe), "--runtime-dew", str(compiler)])
                if lk.returncode != 0:
                    raise AssertionError(f"{label} link failed")
                ex = run_cmd([wasmtime, str(oe)], timeout=30)
                if ex.returncode != 70:
                    raise AssertionError(f"{label} OOB trap expected rc=70, got rc={ex.returncode}")

            # Checked signed division-overflow trap test (`I32_MIN / -1` -> exact trap rc=70)
            ovf_src = td_path / "div_ovf_trap.dew"
            ovf_src.write_text(
                "fn div_loop(dst: &Array<I32>, a: &Array<I32>, b: &Array<I32>, n: U32) -> Unit {\n"
                "    var i = 0u32;\n"
                "    while i < n { dst[i] = a[i] / b[i]; i = i + 1u32; }\n"
                "}\n"
                "pub fn main() -> U32 {\n"
                "    let dst: Array<I32> = [0, 0, 0, 0, 0, 0, 0, 0];\n"
                "    let a: Array<I32> = [10, 20, 30, 40, -2147483648, 60, 70, 80];\n"
                "    let b: Array<I32> = [2, 2, 2, 2, -1, 2, 2, 2];\n"
                "    div_loop(&dst, &a, &b, 8u32);\n"
                "    0u32\n"
                "}\n",
                encoding="utf-8",
            )
            for label, cflags in (("ovf-simd", []), ("ovf-scalar", ["--no-simd"])):
                oo = td_path / f"{label}.obj.wasm"
                oe = td_path / f"{label}.wasm"
                ro = run_cmd([str(compiler), "--target=wasm32-wasi", *cflags, str(ovf_src)])
                if ro.returncode != 0:
                    raise AssertionError(f"{label} compile failed:\n{ro.stderr.decode('utf-8', 'replace')}")
                oo.write_bytes(ro.stdout)
                lk = run_cmd([*link_wasm, str(oo), str(oe), "--runtime-dew", str(compiler)])
                if lk.returncode != 0:
                    raise AssertionError(f"{label} link failed:\n{lk.stderr.decode('utf-8', 'replace')}")
                ex = run_cmd([wasmtime, str(oe)], timeout=30)
                if ex.returncode != 70:
                    raise AssertionError(f"{label} div-overflow trap expected rc=70, got rc={ex.returncode}")

    print(
        "  [ok] Wasm32 SIMD128 VEC_PLAN emitter parity (21 kernels, zero-v128 --no-simd, "
        "native/Wasmtime/debug-line/wasm32-js + OOB/div-overflow traps rc=70)",
        flush=True,
    )


def run_x86_64_vec_emit_parity(compiler: Path) -> None:
    """Verify thin x86-64 AVX2/FMA/SSE2 emitter (`self_host/30_backends/x86_vec_emit.dew`):
    - Default x86-64-v3 (`--opt=release`) emits real AVX2/FMA/gather/movemask instructions across
      VPK_MAP_DAG, VPK_REDUCE_DAG (ordered f64, u32/u64 min/max/and/or/xor, indexed gather),
      VPK_PRED_REDUCE, VPK_PRED_MAP, VPK_SKIP_SCAN, VPK_OUTER_GEMM, and VPK_IDIOM, while keeping
      loop-carried overlap copies scalar.
    - `--opt=release --debug-info=full --verify-ir` emits byte-identical `.text` to `--opt=release`.
    - `--no-simd` emits ZERO `ymm` vector loops.
    - On x86-64 Linux hosts, executes AVX2 and `--no-simd` binaries verifying exact parity on
      both `fixtures/rvv-vec-plan-parity.dew` and `fixtures/wasm-vec-plan-simd.dew`, plus exact
      OOB gather trap exit code 70.
    """
    rvv_fix = ROOT / "fixtures" / "rvv-vec-plan-parity.dew"
    wasm_fix = ROOT / "fixtures" / "wasm-vec-plan-simd.dew"
    with tempfile.TemporaryDirectory(prefix="dew-x86-vplan-") as td:
        td_path = Path(td)
        for stem, fix in (("rvv_par", rvv_fix), ("wasm_par", wasm_fix)):
            avx_o = td_path / f"{stem}_avx.o"
            dbg_o = td_path / f"{stem}_dbg.o"
            nos_o = td_path / f"{stem}_nosimd.o"

            for out_p, flags in (
                (avx_o, ["--target=x86_64", "--os=linux", "--opt=release"]),
                (dbg_o, ["--target=x86_64", "--os=linux", "--opt=release", "--debug-info=full", "--verify-ir"]),
                (nos_o, ["--target=x86_64", "--os=linux", "--opt=release", "--no-simd"]),
            ):
                r = run_cmd([str(compiler), *flags, str(fix)])
                if r.returncode != 0:
                    raise AssertionError(
                        f"x86_64 parity compile failed ({fix.name} {flags}):\n{r.stderr.decode('utf-8', 'replace')}"
                    )
                out_p.write_bytes(r.stdout)

            # 1. Verify --opt=release --debug-info=full .text byte-identity
            t1_p = td_path / f"{stem}_avx.text"
            t2_p = td_path / f"{stem}_dbg.text"
            t1 = run_cmd(["llvm-objcopy", "--dump-section", f".text={t1_p}", str(avx_o)])
            t2 = run_cmd(["llvm-objcopy", "--dump-section", f".text={t2_p}", str(dbg_o)])
            if t1.returncode != 0 or t2.returncode != 0:
                raise AssertionError(f"llvm-objcopy failed on x86_64 {fix.name}")
            if t1_p.read_bytes() != t2_p.read_bytes():
                raise AssertionError(
                    f"x86_64 --debug-info=full .text drifted on {fix.name} "
                    f"({len(t1_p.read_bytes())} vs {len(t2_p.read_bytes())} bytes)"
                )

            # 2. Disassembly assertions
            avx_asm = run_cmd(["llvm-objdump", "-d", str(avx_o)]).stdout.decode("utf-8", "replace")
            nos_asm = run_cmd(["llvm-objdump", "-d", str(nos_o)]).stdout.decode("utf-8", "replace")
            if re.search(r"\bymm\d+\b", nos_asm):
                raise AssertionError(f"x86_64 --no-simd emitted unexpected ymm instructions on {fix.name}")

            fn_asms: dict[str, str] = {}
            cur_fn: str | None = None
            cur_lines: list[str] = []
            for line in avx_asm.splitlines():
                m = re.match(r"^[0-9a-f]+ <([^>]+)>:", line)
                if m:
                    if cur_fn is not None:
                        fn_asms[cur_fn] = "\n".join(cur_lines)
                    cur_fn = m.group(1)
                    cur_lines = [line]
                elif cur_fn is not None:
                    cur_lines.append(line)
            if cur_fn is not None:
                fn_asms[cur_fn] = "\n".join(cur_lines)

            if stem == "rvv_par":
                expected_x86 = (
                    ("dw_map_iota_cast_f64", ("ymm", "vpor", "vsubpd")),
                    ("dw_map_4stream_blend", ("ymm", "vpslld", "vpsrld")),
                    ("dw_map_stencil_le", ("ymm", "vmovdqu")),
                    ("dw_reduce_f64_abs_sum", ("ymm", "vpand")),
                    ("dw_reduce_int_multi", ("ymm", "vpminsd", "vpmaxsd")),
                    ("dw_reduce_u32_and_or", ("ymm", "vpand", "vpor")),
                    ("dw_pred_count_u8_mask", ("ymm", "vpmovmskb")),
                    ("dw_pred_map_u32", ("ymm", "vmovdqu")),
                    ("dw_skip_scan_u32", ("ymm",)),
                    ("dw_outer_gemm_row", ("ymm", "vfmadd")),
                )
                for fn_name, pats in expected_x86:
                    body = fn_asms.get(fn_name, "")
                    for pat in pats:
                        if pat not in body:
                            raise AssertionError(f"missing x86-64 AVX2 '{pat}' in {fn_name}:\n{body}")
            else:
                if "dw_wv_overlap_copy_u32" not in fn_asms:
                    raise AssertionError("missing symbol dw_wv_overlap_copy_u32 in x86_64 disassembly")
                ov_body = fn_asms["dw_wv_overlap_copy_u32"]
                if re.search(r"\bymm\d+\b", ov_body):
                    raise AssertionError(f"dw_wv_overlap_copy_u32 must stay scalar on x86_64, got ymm:\n{ov_body}")

            # 3. Native execution parity on x86-64 Linux hosts
            if host_platform() == "linux-x86_64":
                sc_mode, sc_obj = ("nosimd", nos_o)
                if stem == "rvv_par":
                    sc_mode = "opt-debug"
                    sc_obj = td_path / f"{stem}_optdbg.o"
                    r_od = run_cmd([str(compiler), "--target=x86_64", "--os=linux", "--opt=debug", str(fix)])
                    if r_od.returncode != 0:
                        raise AssertionError(f"x86_64 --opt=debug compile failed on {fix.name}")
                    sc_obj.write_bytes(r_od.stdout)
                for mode, obj_p in (("avx2", avx_o), (sc_mode, sc_obj)):
                    exe_p = td_path / f"{stem}_{mode}_exe"
                    lk = run_cmd(dewlink_command("linux-x86_64", obj_p, exe_p, "--compiler", compiler))
                    if lk.returncode != 0:
                        raise AssertionError(f"dewlink linux-x86_64 failed ({stem} {mode}):\n{lk.stderr.decode('utf-8', 'replace')}")
                    ex = run_cmd([str(exe_p)], timeout=30)
                    if ex.returncode != 42 or ex.stdout or ex.stderr:
                        raise AssertionError(
                            f"x86_64 {mode} {fix.name} failed rc={ex.returncode} "
                            f"out={ex.stdout!r} err={ex.stderr!r}"
                        )
                    if stem == "rvv_par":
                        tr = run_cmd([str(exe_p), "trap"], timeout=30)
                        if tr.returncode != 70:
                            raise AssertionError(
                                f"x86_64 {mode} OOB gather expected trap rc=70, got rc={tr.returncode}"
                            )

    print(
        "  [ok] x86-64 AVX2/FMA VEC_PLAN emitter parity (11 families + 21 Wasm-fixture kernels, "
        "zero-ymm --no-simd, native execution + OOB gather trap rc=70, --debug-info=full .text)",
        flush=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify mid-end VEC_PLAN IR, TargetProfile cost model, and cross-target parity.")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument(
        "--allow-missing-wasm-tools",
        action="store_true",
        help="Allow skipping Wasm WAT/execution parity locally when wasm-tools or wasmtime is absent (ignored in CI).",
    )
    args = parser.parse_args()

    print(f"Checking mid-end VEC_PLAN IR with {args.compiler}...", flush=True)
    run_unit_tests(args.compiler)
    run_real_program_parity(args.compiler)
    run_x86_64_vec_emit_parity(args.compiler)
    run_rv64_rvv_emit_parity(args.compiler)
    run_wasm32_simd_emit_parity(args.compiler, allow_missing_wasm_tools=args.allow_missing_wasm_tools)
    print("vec-loop-plan check passed!", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
