# Mid-End Vector Loop Plan IR (`VEC_PLAN`)

> **Status:** Normative internal specification (introduced in **PR-26**, Wave 4 foundation; **PR-27** x86-64 AVX2/FMA/SSE2, **PR-28** AArch64 NEON, **PR-29** RV64 RVV 1.0, and **PR-37** Wasm32 SIMD128 cutovers all landed).
> **Implementation:** `self_host/20_midend/vec_loop_plan.dew` (generic DAG recognizer + validator), `self_host/20_midend/vec_idioms.dew` (opt-in bounded domain idioms), `self_host/20_midend/native_ssa_opt.dew` (`TargetProfile` vector capabilities & cost model), and `self_host/00_schema/ir_opcodes.dew` (shared schema constants).
> **Consumers:** Thin per-ISA emitters: **PR-27** (`self_host/30_backends/x86_vec_emit.dew`, x86-64 AVX2/FMA + SSE2 — **landed**), **PR-28** (`self_host/30_backends/aarch64_vec_emit.dew`, AArch64 NEON — **landed**), **PR-29** (`self_host/30_backends/rv64_vec_emit.dew`, RV64 RVV 1.0 — **landed**), and **PR-37** (`self_host/30_backends/wasm_vec_emit.dew`, Wasm32 SIMD128 — **landed**).

---

## 1. Motivation & Pre-PR-26 Duplication Audit

Before PR-26, auto-vectorization lived entirely inside target-specific machine-code emitters. Each backend independently scanned loop headers, parsed induction variables, parsed affine array indices, matched body DAGs, checked aliasing, and immediately emitted target bytes—resulting in **~29,161 lines (~1.38 MB)** of tightly coupled recognition + emission code and cross-backend allowlist leakage in `scripts/check_backend_isolation.py`:

| File | Lines | Size | Recognizers | Role |
| --- | ---: | ---: | ---: | --- |
| `self_host/native_vec_loops.dew` | 18,830 | 878 KB | 33 | x86-64-v3 AVX2/FMA/BMI loop recognizers & emitters |
| `self_host/native_vec_loops_ext.dew` | 4,026 | 194 KB | 9 | Extended x86-64-v3 passes (Passes 7–15) |
| `self_host/aarch64_vec_loops.dew` | 3,244 | 159 KB | 8 | AArch64 128-bit NEON recognizers & emitters |
| `self_host/rv64_vec_loops.dew` | 934 | 51 KB | 1 | RV64 `--rvv` RVV 1.0 recognizer & emitter |
| `self_host/30_backends/native_map.dew` | 2,127 | 100 KB | 2 | x86-64 integer map & find-element prefixes |
| `self_host/10_frontend/loop_vector_reduction.dew` | 398 | 20 KB | 2 | Early SSA tape rewrite for fixed U64x4 reductions & matching-index sums |
| **Total** | **29,559** | **1,402 KB** | **55** | **Duplicated recognition + interleaved emission** |

### Cross-Backend Leakage Eliminated by the Mid-End Split

Because there was no target-neutral loop recognizer, the former `aarch64_vec_loops.dew` imported 14 `x86_*` helpers from the former `native_vec_loops.dew` and the former `rv64_vec_loops.dew` imported 2 `x86_*` and 4 `arm_*` helpers (tracked in `LEGACY_CROSS_BACKEND_ALLOWLIST` in `scripts/check_backend_isolation.py`). Both `self_host/20_midend/vec_loop_plan.dew` and `self_host/20_midend/vec_idioms.dew`—as well as all four thin emitters (`self_host/30_backends/x86_vec_emit.dew`, `self_host/30_backends/aarch64_vec_emit.dew`, `self_host/30_backends/rv64_vec_emit.dew`, and `self_host/30_backends/wasm_vec_emit.dew`)—are **strictly backend-isolated**: zero cross-backend symbol references, enforced by `just check-backend-isolation` (all legacy vector-loop allowlist entries were removed once PR-27, PR-28, and PR-29 landed).

### Complete Inventory of Existing Loop Recognizers & Classification

Every existing recognizer across all four backend files and `native_map.dew` is mapped below to either a **generic composable `VEC_PLAN` family** (in `self_host/20_midend/vec_loop_plan.dew`) or an **explicitly bounded opt-in idiom** (in `self_host/20_midend/vec_idioms.dew`):

| Existing Recognizer(s) | ISA(s) Today | PR-26 Target Home | Plan Family / Idiom | Notes |
| --- | --- | --- | --- | --- |
| `x86_try_vec_f64_dag_map`, `arm_try_vec_loop` (B1–B4), `rv_try_vec_loop` (B1–B4), `arm_try_vec_u32_dag_map`, `x86_map_prefix` | x86, AArch64, RV64 | `vec_loop_plan.dew` | `VPK_MAP_DAG` | Unified fill, copy, DAXPY/SAXPY, multi-load/multi-store F64/F32/I32/U32/I64/U64/U8 DAG + pure select diamonds |
| `x86_try_vec_u32_mask_affine_f64_store` (Pass 11: `fft_fill_input` in `benchmarks/dew/02_int_crypto.dew`) | x86 | `vec_loop_plan.dew` | `VPK_MAP_DAG` | **Generalized!** Decomposes into `VEC_PLAN_IOTA` (secondary additive phi or affine `i*c+b`) + `VEC_PLAN_BIN(AND)` + `VEC_PLAN_CAST(U32_TO_F64)` + `VEC_PLAN_BIN(SUB/ADD, MUL)` + `VEC_PLAN_STORE` |
| `x86_try_vec_f64_reduce`, `x86_try_vec_int_reduce`, `arm_try_vec_loop` (C), `rv_try_vec_loop` (C) | x86, AArch64, RV64 | `vec_loop_plan.dew` | `VPK_REDUCE_DAG` | Single/multi-accumulator FP (bit-exact left-to-right ordered flag) & integer sum/xor/and/or/min/max/dot/widening `u8->u32`, `u32->u64` |
| `x86_try_vec_f64_abs_sum_reduce` (Pass 12) | x86 | `vec_loop_plan.dew` | `VPK_REDUCE_DAG` | **Generalized!** `VEC_PLAN_LOAD` -> `VEC_PLAN_UNARY(ABS)` -> `VEC_PLAN_REDUCE(ORDERED_FSUM)` |
| `x86_try_vec_f64_idx_reduce`, `x86_try_vec_u32_to_u64x4_weighted_reduce` | x86 | `vec_loop_plan.dew` | `VPK_REDUCE_DAG` | **Generalized!** `VEC_PLAN_IOTA` + `VEC_PLAN_CAST`/`VEC_PLAN_MULUDQ` + `VEC_PLAN_REDUCE` |
| `x86_try_vec_f64_gather_reduce` | x86 | `vec_loop_plan.dew` | `VPK_REDUCE_DAG` | **Generalized!** `VEC_PLAN_LOAD` (idx) -> `VEC_PLAN_GATHER` -> `VEC_PLAN_REDUCE` (gated on `TPROF_VEC_GATHER`) |
| `arm_vl_try_byte_count_diamond`, `rv_vl_try_byte_count_diamond`, `x86_try_vec_u8_pred_reduce` | x86, AArch64, RV64 | `vec_loop_plan.dew` | `VPK_PRED_REDUCE` | Predicated byte/int match count & reduction diamonds (`==`, `!=`, `& mask == k`, `<`, `<=`) |
| `x86_try_vec_u8_skip`, `arm_try_vec_u8_skip`, `x86_try_vec_u32_filter_skip`, `arm_try_u32_filter4_prefilter`, `x86_try_vec_f64_pred_any_skip`, `x86_find_elem_prefix` | x86, AArch64 | `vec_loop_plan.dew` | `VPK_SKIP_SCAN` | Backedge-reentrant chunk skipper / multi-predicate prefilter (1..6 array-vs-invariant predicates) |
| `x86_try_vec_i32_pred_map`, `x86_try_vec_i32x8_affine_pred_rmw`, `arm_try_tri_raster_vec` | x86, AArch64 | `vec_loop_plan.dew` | `VPK_PRED_MAP` | Predicated store / masked RMW guarded by straight-line I32/U32 DAG & sign-bit/compare predicate |
| `x86_try_vec_f64_pred_argmin`, `x86_try_vec_u64_sumdiff_extremes` (Pass 8) | x86 | `vec_loop_plan.dew` | `VPK_REDUCE_DAG` | Predicated argmin and multi-accumulator sum/diff min/max reductions |
| `x86_try_vec_u32_to_u64x4_prefix_sum` | x86 | `vec_loop_plan.dew` | `VPK_PREFIX_SCAN` | Widening inclusive/exclusive running prefix sum |
| `x86_try_vec_f64_outer_gemm` | x86 | `vec_loop_plan.dew` | `VPK_OUTER_GEMM` | Outer-`j` vectorization over strided-B F64 inner dot-product (`c[j] = sum_k a[k]*b[k*stride+j]`) |
| `x86_try_vec_u64x4_stencil`, `x86_try_vec_u8_stencil_map`, `arm_try_vec_u32_sep_blur` | x86, AArch64 | `vec_loop_plan.dew` | `VPK_MAP_DAG` | Fixed-offset neighbor stencils with `VEC_PLAN_LOAD(sid, disp)` & `VEC_PLAN_SHUFFLE` |
| `x86_try_u32_dp_row_step`, `arm_try_u32_dp_row_step`, `arm_try_edit_dist_row` | x86, AArch64 | `vec_idioms.dew` | `VEC_IDIOM_DP_ROW_STEP`, `VEC_IDIOM_EDIT_DIST_ROW` | Bounded wildcard-DP & Levenshtein row recurrences (shared by x86 & AArch64!) |
| `x86_try_vec_u64_b64_enc12_lut`, `x86_try_vec_u64_b64_dec4_lut`, `x86_try_vec_u8_pack3to4_lut`, `x86_try_vec_u8_unpack4to3_lut` | x86 | `vec_idioms.dew` | `VEC_IDIOM_BASE64_*` | Domain-specific Base64 LUT codecs (Passes 14, 15, pack3to4, unpack4to3) |
| `x86_try_vec_u8_nibble_lut`, `x86_try_vec_u8_pair_decode`, `x86_try_vec_u64_byte_lut_expand`, `x86_try_vec_u64_byte_pair_lut_decode` | x86 | `vec_idioms.dew` | `VEC_IDIOM_BYTE_LUT_*` | Hex/nibble lookup-table byte expansion & pair-decode codecs |
| `x86_try_vec_u32x4_slp` | x86 | `vec_idioms.dew` | `VEC_IDIOM_MATRIX_SLP` | 4x4 ChaCha-style quarter-round matrix SLP schedule |
| `x86_try_u32_4byte_radix_hist`, `x86_try_u64_hi2byte_radix_hist` | x86 | `vec_idioms.dew` | `VEC_IDIOM_RADIX_HIST_*` | Multi-bank scalar-unrolled radix histogram passes (Passes 9, 13) |
| `x86_try_vec_u64x4_toroidal_life`, `x86_try_vec_u64x4_bitset_query`, `x86_try_vec_u64x4_slp_bitset_query`, `x86_try_vec_u64x4_fused_loops` | x86 | `vec_idioms.dew` | `VEC_IDIOM_BITBOARD_*` | Bitboard Life (Pass 10), Bloom/bitset multi-probe queries, adjacent loop fusion |
| `x86_try_bitscan_prefix`, `x86_try_u32_mac_carry_prefix`, `x86_try_u32_mac4_carry_prefix`, `x86_try_u8_strided_store_prefix`, `x86_try_vec_u64_affine_filter`, `x86_try_vec_f64_outer_escape` | x86 | `vec_idioms.dew` | `VEC_IDIOM_BITSCAN`, `VEC_IDIOM_MAC_CARRY`, `VEC_IDIOM_STRIDED_STORE`, `VEC_IDIOM_AFFINE_FILTER`, `VEC_IDIOM_OUTER_ESCAPE` | Scalar-accelerated / variable-cursor / divergent-iteration bespoke kernels |

---

## 2. `TargetProfile` Parameterization & Cost Model

All legality and profitability decisions are parameterized by a single zero-allocation scalar `TargetProfile` (`type TargetProfile = U64`, defined in `self_host/20_midend/native_ssa_opt.dew`):

### Bit Layout (`U64`)

```text
High 32 bits:
  bits  0..7  : arch (0=Wasm32, 1=x86_64, 2=AArch64, 3=RISC-V 64)
  bits  8..15 : callee-saved GP register budget
  bits 16..23 : FP/vector register count
  bits 24..31 : vec_width_bits / 16 (0 => vectorization disabled; 8 => 128-bit; 16 => 256-bit; 32 => 512-bit)

Low 32 bits (`TPROF_*` capability & mid-end flags):
  bits  0..9  : existing scalar mid-end flags (TPROF_BITSET_SHL_KEEP .. TPROF_DEAD_SIMD_LANES)
  bit  10     : TPROF_VEC_AVX2         (256-bit AVX2 SIMD)
  bit  11     : TPROF_VEC_FMA          (hardware FMA3 / NEON FMLA / RVV vfmacc)
  bit  12     : TPROF_VEC_GATHER       (hardware indexed gather: AVX2 vgather / RVV vluxei)
  bit  13     : TPROF_VEC_NEON         (AArch64 128-bit NEON)
  bit  14     : TPROF_VEC_RVV          (RISC-V V 1.0)
  bit  15     : TPROF_VEC_WASM_SIMD128 (WebAssembly 128-bit v128 SIMD)
  bit  16     : TPROF_VEC_VLA          (vector-length agnostic `vsetvli` loop control)
  bit  17     : TPROF_VEC_FP16         (native FP16 lane arithmetic)
  bit  18     : TPROF_VEC_SSE2         (baseline 128-bit SSE2 on x86-64-v1/v2)
```

### Canonical 5 Target Profiles

| Profile Constructor | `arch` | `vec_width_bits` | Vector Capability Flags | Behavior |
| --- | --- | ---: | --- | --- |
| `target_profile_x86_cfg(heavy, is_v3=true, no_simd=false)` | `TARGET_ARCH_X86_64` (1) | **256** | `AVX2 \| FMA \| GATHER \| SSE2` | Full 256-bit AVX2+FMA+gather vectorization (4x F64/U64, 8x F32/U32, 32x U8) |
| `target_profile_x86_cfg(heavy, is_v3=false, no_simd=false)` | `TARGET_ARCH_X86_64` (1) | **128** | `SSE2` | Baseline 128-bit SIMD; no FMA, no gather |
| `target_profile_aarch64_cfg(fp16, no_simd=false)` | `TARGET_ARCH_AARCH64` (2) | **128** | `NEON \| FMA` (`\| FP16`) | 128-bit NEON+FMA (2x F64/U64, 4x F32/U32, 16x U8); no gather |
| `target_profile_rv64()` / `target_profile_rv64_cfg(has_rvv=false, ...)` | `TARGET_ARCH_RISCV64` (3) | **0** | `0` | **Scalar JH7110 default:** `target_profile_vec_enabled(prof) == false`; mid-end returns immediately in $O(1)$ with zero plans |
| `target_profile_rv64_cfg(has_rvv=true, fp16, no_simd=false)` | `TARGET_ARCH_RISCV64` (3) | **128** (min VLEN) | `RVV \| FMA \| GATHER \| VLA` (`\| FP16`) | VLEN-agnostic RVV 1.0 (`vsetvli` handles arbitrary tail lengths) |
| `target_profile_wasm32(simd128=true)` | `TARGET_ARCH_WASM32` (0) | **128** | `WASM_SIMD128` | 128-bit `v128` (2x F64/U64, 4x F32/U32, 16x U8); no FMA, no gather |
| Any profile with `no_simd=true` or `simd128=false` | any | **0** | `0` | Cleanly disables all vectorization |

### Cost Model Hooks

The mid-end queries `TargetProfile` to gate every candidate plan before committing it:

1. `target_profile_lanes(prof, elem_scale) -> U32`: returns `(vec_width_bits >> 3) >> elem_scale` (or `0` when disabled). A plan is rejected if `lanes < 2`.
2. `target_profile_vec_reg_budget(prof) -> U32`: max virtual vector registers live simultaneously (x86 AVX2: 14; x86 SSE2: 12; AArch64 NEON: 8 caller-saved Q regs in pre-loop fast paths; RV64 RVV: 16; Wasm32 SIMD128: 16).
3. `target_profile_scalar_op_cost(prof, node_kind, sub_op, elem_scale) -> U32` and `target_profile_vector_op_cost(prof, node_kind, sub_op, elem_scale) -> U32`: per-node throughput cost units (scaled by `10` for fixed-point integer precision, e.g. `10 = 1.0` cycle/op).
   - `VEC_PLAN_FMA`: requires `TPROF_VEC_FMA` (cost `10` vector vs `20` scalar unfused); rejected or lowered as `MUL + ADD` when `!has_fma` (respecting IEEE-754 rounding: an explicit `OP_F64_FMADD` tape row is NOT split into unfused `MUL + ADD` because that would change rounding!).
   - `VEC_PLAN_GATHER`: requires `TPROF_VEC_GATHER`; rejected on NEON / SSE2 / Wasm32 SIMD128.
   - `VEC_PLAN_REDUCE` with `VEC_RED_FLAG_ORDERED` (bit-exact IEEE-754 F64/F32 sum): accounts for horizontal ordered lane fold cost; profitable for `lanes >= 2` when memory/compute amortizes the fold (e.g., dot product or 256-bit AVX2 / VLA RVV).
4. `target_profile_plan_profitable(prof, scalar_cost, vec_cost, overhead, elem_scale) -> Bool`:
   Requires `target_profile_vec_enabled(prof)`, `lanes >= 2`, and `scalar_cost * lanes > vec_cost + (overhead / 4)` (amortized over a minimum profitable vector body), preventing negative-speedup vectorization on high-overhead tiny/emulated ops.

---

## 3. Canonical `VEC_PLAN` DAG Node Kinds & Encoding

Every recognized vector loop plan is stored in a flat, packed `Words` (`&Array<U32>`) table—zero AST, zero heap objects, linear memory footprint.

### Canonical `VEC_PLAN_*` Node Kinds

Node kinds `1..11` intentionally preserve exact numerical compatibility with the legacy x86-64 `VEC_PLAN_*` constants (formerly in `native_vec_loops.dew`, now canonically owned by `self_host/00_schema/ir_opcodes.dew`), while `12..21` complete the ISA-neutral mid-end vocabulary. Nodes marked **(reserved)** are defined in the schema and accepted by `vec_plan_validate`, while all other nodes are actively emitted by `self_host/20_midend/vec_loop_plan.dew` and consumed by the 4-ISA emitters:

| ID | Constant | Semantics | Node Layout `[kind, dst_vreg, a1, a2]` |
| ---: | --- | --- | --- |
| `1` | `VEC_PLAN_LOAD` | Contiguous/affine vector load from stream `sid` at biased element displacement `disp` (`bias = 65536`) | `dst = vreg`, `a1 = sid \| (elem_scale << 8)`, `a2 = disp_biased` |
| `2` | `VEC_PLAN_STORE` | Contiguous/affine vector store of `src_vreg` to stream `sid` at biased displacement `disp` | `dst = src_vreg`, `a1 = sid \| (elem_scale << 8)`, `a2 = disp_biased` |
| `3` | `VEC_PLAN_BIN` | Elementwise binary op (`OP_VEC_ADD`, `OP_VEC_SUB`, `OP_VEC_MUL`, `OP_VEC_DIV`, `OP_VEC_AND`, `OP_VEC_OR`, `OP_VEC_XOR`, `OP_VEC_ANDNOT`, `OP_VEC_SMIN`, `OP_VEC_SMAX`, `OP_VEC_UMIN`, `OP_VEC_UMAX`) | `dst = vreg`, `a1 = op \| (elem_scale << 16) \| (is_fp << 20)`, `a2 = lhs_vreg \| (rhs_vreg << 8)` |
| `4` | `VEC_PLAN_UNARY` | Elementwise unary op (`VEC_UNARY_ABS=1`, `VEC_UNARY_NEG=2`, `VEC_UNARY_SQRT=3`, `VEC_UNARY_BITNOT=4`) | `dst = vreg`, `a1 = unary_op \| (elem_scale << 16) \| (is_fp << 20)`, `a2 = src_vreg` |
| `5` | `VEC_PLAN_FMA` | Fused multiply-add/sub (`VEC_FMA_ADD=0`, `VEC_FMA_FNMADD=1`, `VEC_FMA_FMSUB=2`) | `dst = vreg`, `a1 = fma_kind \| (elem_scale << 8)`, `a2 = acc_vreg \| (x_vreg << 8) \| (y_vreg << 16)` |
| `6` | `VEC_PLAN_SHIFT` | Vector lane shift (`VEC_SHIFT_SHL=0`, `VEC_SHIFT_SHR_U=1`, `VEC_SHIFT_SHR_S=2`, `VEC_SHIFT_ROTL=3`) | `dst = vreg`, `a1 = src_vreg \| (shift_op << 8) \| (elem_scale << 12) \| (is_imm << 16)`, `a2 = imm_or_vreg` |
| `7` | `VEC_PLAN_LOAD_ZEXT32` | *(reserved)* Widening zero-extending contiguous load (`U8 -> U32` or `U32 -> U64`; PR-26 emits `VEC_PLAN_LOAD + VEC_PLAN_CAST`) | `dst = vreg`, `a1 = sid \| (src_scale << 8) \| (dst_scale << 12)`, `a2 = disp_biased` |
| `8` | `VEC_PLAN_MULUDQ` | *(reserved)* Widening 32x32->64 unsigned lane multiply | `dst = vreg`, `a1 = flags`, `a2 = lhs_vreg \| (rhs_vreg << 8)` |
| `9` | `VEC_PLAN_CMP_PD` | *(reserved)* F64 vector compare legacy alias (PR-26 emits typed `VEC_PLAN_CMP`) | `dst = mask_vreg`, `a1 = cmp_pred`, `a2 = lhs_vreg \| (rhs_vreg << 8)` |
| `10` | `VEC_PLAN_BLEND_PD` | *(reserved)* F64 lane select legacy alias (PR-26 emits typed `VEC_PLAN_BLEND`) | `dst = vreg`, `a1 = mask_vreg`, `a2 = false_vreg \| (true_vreg << 8)` |
| `11` | `VEC_PLAN_BITWISE_PD` | *(reserved)* Bitwise op on F64 lanes legacy alias (PR-26 emits typed `VEC_PLAN_BIN`) | `dst = vreg`, `a1 = bw_op`, `a2 = lhs_vreg \| (rhs_vreg << 8)` |
| `12` | `VEC_PLAN_SPLAT` | Broadcast loop-invariant scalar SSA row (from `invs[inv_idx]`) across all lanes | `dst = vreg`, `a1 = inv_idx \| (elem_scale << 16) \| (is_fp << 20)`, `a2 = 0` |
| `13` | `VEC_PLAN_REDUCE` | Update loop accumulator `accs[acc_idx]` and specify epilogue horizontal fold (for fused FMA `VEC_RED_DOT`, `a2 = x_vreg \| (y_vreg << 8)`) | `dst = acc_idx`, `a1 = red_kind \| (red_flags << 8) \| (elem_scale << 16) \| (is_fp << 20)`, `a2 = val_vreg \| (aux_vreg << 8)` |
| `14` | `VEC_PLAN_BLEND` | General typed lane select (`mask ? true_v : false_v`; `mask` must be produced by `VEC_PLAN_CMP` at matching element scale) | `dst = vreg`, `a1 = mask_vreg \| (elem_scale << 16) \| (is_fp << 20)`, `a2 = false_vreg \| (true_vreg << 8)` |
| `15` | `VEC_PLAN_SHUFFLE` | *(reserved)* Fixed-pattern lane permutation / unpack / interleave / rotate | `dst = vreg`, `a1 = shuf_kind \| (imm << 8) \| (elem_scale << 16)`, `a2 = lhs_vreg \| (rhs_vreg << 8)` |
| `16` | `VEC_PLAN_CAST` | Lane conversion (`VEC_CAST_U32_TO_F64=1`, `I32_TO_F64=2`, `F32_TO_F64=3`, `F64_TO_F32=4`, `ZEXT_U8_U32=5`, `ZEXT_U32_U64=6`, `SEXT_I32_I64=7`, `TRUNC_64_32=8`, `BITCAST=9`, `F64_TO_I32_SAT=10` for AArch64 `fcvtzs v.2d + xtn v.2s`) | `dst = vreg`, `a1 = cast_kind`, `a2 = src_vreg` |
| `17` | `VEC_PLAN_IOTA` | Induction lane vector `[ind, ind+step, ind+2*step, ...]` bumped by `lanes * step` per vector iteration | `dst = vreg`, `a1 = ind_idx \| (elem_scale << 16)`, `a2 = step` |
| `18` | `VEC_PLAN_CMP` | General typed vector comparison producing lane mask (`VEC_CMP_EQ=0`, `NE=1`, `LT_S=2`, `LT_U=3`, `LE_S=4`, `LE_U=5`, `GT_S=6`, `GT_U=7`, `GE_S=8`, `GE_U=9`) | `dst = mask_vreg`, `a1 = cmp_pred \| (elem_scale << 8) \| (is_fp << 12)`, `a2 = lhs_vreg \| (rhs_vreg << 8)` |
| `19` | `VEC_PLAN_GATHER` | Indexed gather load `stream[idx_vreg]` (only legal when `target_profile_has_gather(prof)`) | `dst = vreg`, `a1 = sid \| (elem_scale << 8)`, `a2 = idx_vreg \| (idx_scale << 8)` |
| `20` | `VEC_PLAN_PRED_COUNT` | Predicated match count update (`acc += popcount(mask)`) | `dst = acc_idx`, `a1 = pred_kind \| (elem_scale << 8)`, `a2 = mask_vreg` |
| `21` | `VEC_PLAN_IDIOM` | Bounded opt-in domain idiom from `self_host/20_midend/vec_idioms.dew` | `dst = 0`, `a1 = idiom_kind`, `a2 = aux_count` |

### Canonical Reduction Kinds (`VEC_RED_*`) and Flags

- `VEC_RED_ADD = 1`, `VEC_RED_XOR = 2`, `VEC_RED_AND = 3`, `VEC_RED_OR = 4`, `VEC_RED_MIN_S = 5`, `VEC_RED_MIN_U = 6`, `VEC_RED_MAX_S = 7`, `VEC_RED_MAX_U = 8`, `VEC_RED_FMIN = 9`, `VEC_RED_FMAX = 10`, `VEC_RED_COUNT = 11`, `VEC_RED_DOT = 12`, `VEC_RED_IDX_SUM = 13`, `VEC_RED_SUB = 14`, `VEC_RED_DOT_SUB = 15`.
- `VEC_RED_FLAG_ORDERED = 1`: **Required for IEEE-754 `F32`/`F64` additions** unless explicit fast-math is ever introduced (Dewdrop enforces bit-exact IEEE-754 left-to-right addition semantics!). Backends must preserve lane-order accumulation (`acc = (((acc + v[0]) + v[1]) + v[2]) + v[3]`) rather than reassociating across iterations.
- `VEC_RED_FLAG_WIDEN = 2`: Accumulation width exceeds element load width (e.g., `U8 -> U32` byte sum or `U32 -> U64` weighted sum).

---

## 4. Per-Function Plan Table Layout (`vplans: Words`)

`vec_loop_plan_build_function(tape, tidx, prof, vplans)` appends zero words when no loop in the function is vectorizable. When one or more loops are planned, `vplans` is laid out as:

```text
Table Header (4 words):
  vplans[0] = VPLAN_MAGIC        (0x5650_4C4E = "VPLN")
  vplans[1] = plan_count         (number of plans, sorted strictly ascending by hdr_row!)
  vplans[2] = index_off          (word offset of [hdr_row, plan_off] lookup pairs; 2 * plan_count words)
  vplans[3] = target_profile_lo  (low 32 bits of TargetProfile used to build table)

Per-Plan Record at `plan_off` (24-word fixed header + 5 flat sub-tables):
  +0  : hdr_row          (loop header OP_BLOCK tape row)
  +1  : backedge_row     (loop backedge OP_EDGE tape row `lb`)
  +2  : body_row         (loop body OP_BLOCK tape row)
  +3  : exit_row         (loop exit OP_BLOCK tape row)
  +4  : plan_family      (VPK_MAP_DAG=1, VPK_REDUCE_DAG=2, VPK_PRED_REDUCE=3,
                          VPK_SKIP_SCAN=4, VPK_PRED_MAP=5, VPK_PREFIX_SCAN=6 [reserved],
                          VPK_OUTER_GEMM=7, VPK_IDIOM=8)
  +5  : flags            (bit 0: signed_cmp, bit 1: inclusive_le, bit 2: is_fp,
                          bit 3: reentrant_dispatch, bit 4: has_secondary_ind,
                          bit 5: has_pred_diamond, bit 6: needs_alias_check,
                          bit 7: vla_target, bit 8: validated,
                          bit 9 (512): VPLAN_FLAG_FP_PARALLEL_DAG,
                          bit 10 (1024): VPLAN_FLAG_LIM_SUB)
  +6  : idx_phi          (primary induction OP_PHI row)
  +7  : idx_upd          (primary induction update row `idx + step`)
  +8  : lim_row          (loop-invariant trip limit SSA row)
  +9  : step             (positive constant induction step, usually 1)
  +10 : elem_scale       (canonical vector element scale: 0=U8, 1=U16, 2=32-bit, 3=64-bit)
  +11 : lanes            (target lane count = (vec_width_bits/8) >> elem_scale)
  +12 : vreg_count       (virtual vector register IDs allocated: 0 .. vreg_count - 1)
  +13 : stream_count     (number of memory stream descriptors; stride 8 words)
  +14 : inv_count        (number of loop-invariant scalar SSA rows; stride 2 words)
  +15 : ind_count        (number of induction variables [primary + secondary]; stride 4 words)
  +16 : acc_count        (number of reduction accumulators; stride 6 words)
  +17 : node_count       (number of VEC_PLAN_* DAG steps; stride 4 words)
  +18 : streams_off      (absolute word offset in `vplans`)
  +19 : invs_off         (absolute word offset in `vplans`)
  +20 : inds_off         (absolute word offset in `vplans`)
  +21 : accs_off         (absolute word offset in `vplans`)
  +22 : nodes_off        (absolute word offset in `vplans`)
  +23 : cost_packed      (scalar_cost_per_iter[0..15] | (vec_cost_per_iter[16..31] << 16))
```

### Sub-Table Layouts

1. **Streams** (`stride = 8` words per stream `sid`):
   - `+0`: `owner_row` (SSA row of the backing `Array<T>` / `&Array<T>` / view handle)
   - `+1`: `base_row` (loop-invariant base index SSA row, or `0` if direct `a[i + disp]`)
   - `+2`: `disp_min` (minimum biased displacement across all accesses on this stream; `bias = 65536`)
   - `+3`: `disp_max` (maximum biased displacement across all accesses on this stream)
   - `+4`: `elem_scale` (`0`=U8, `1`=U16, `2`=32-bit, `3`=64-bit)
   - `+5`: `stream_flags` (`bit 0` = read, `bit 1` = write, `bit 2` = view, `bit 3` = proven_disjoint, `bit 4` = gather_indexed, `bit 5 (32)` = `VSTREAM_FLAG_RAW_PTR` for non-volatile raw-pointer `OP_MEM_LOAD`/`OP_MEM_STORE` streams)
   - `+6`: `first_call_row` (representative `OP_RUNTIME_CALL` row so native emitters can look up hoisted probe `pi` via `actions` in $O(1)$)
   - `+7`: `stride_elems` (element stride per primary step, usually `1`; `0` for indexed gather)

2. **Invariants** (`stride = 2` words per invariant `inv_idx`):
   - `+0`: `ssa_row` (dominating constant, param, pre-loop value, or invariant `OP_PHI`)
   - `+1`: `inv_flags` (`bit 0` = is_fp, `bit 1` = is_const, `bits 8..11` = elem_scale)

3. **Inductions** (`stride = 4` words per induction `ind_idx`, `ind_idx == 0` is always the primary loop index):
   - `+0`: `phi_row` (`OP_PHI` row at `hdr_row`)
   - `+1`: `upd_row` (body `OP_I32_ADD` update row)
   - `+2`: `step` (constant additive step per scalar iteration)
   - `+3`: `ind_flags` (`bit 0` = primary, `bit 1` = derived_affine_from_primary, `bits 8..15` = elem_scale)

4. **Accumulators** (`stride = 6` words per accumulator `acc_idx`):
   - `+0`: `phi_row` (`OP_PHI` row at `hdr_row`)
   - `+1`: `upd_row` (loop-body reduction update row)
   - `+2`: `red_kind` (`VEC_RED_*`)
   - `+3`: `red_flags` (`VEC_RED_FLAG_ORDERED`, `VEC_RED_FLAG_WIDEN`)
   - `+4`: `elem_scale`
   - `+5`: `is_fp` (`0` or `1`)

5. **DAG Nodes** (`stride = 4` words per step):
   - `[kind, dst_vreg, a1, a2]` in strict topological order (every virtual register `vreg` operand in step `k` must be defined by some step `< k`, verified by `vec_plan_validate`).

### $O(\log L)$ Per-Header Lookup

Because `tidx` stores loop headers sorted ascending by `hdr_row`, `vplans` builds its index `[hdr_row, plan_off]` in sorted order. Any backend emitter queries `vec_plan_find(vplans, hdr_row) -> U32` in $O(\log L)$ binary search (returns `plan_off` or `0` if not vectorized).

---

## 5. Stride, Alignment, Aliasing, Legality & Epilogue Contracts

### 5.1 Loop Structure & Legality Rules

A loop `[hdr, lb]` is legal for mid-end `VEC_PLAN` generation if and only if **all** of the following hold:

1. **Target enabled:** `target_profile_vec_enabled(prof) == true` and `!debug_tape_preserved(tape)`.
2. **Single-entry, single-backedge structured loop:**
   - `tidx_pred_count(tidx, hdr) == 2` (one fallthrough preheader `OP_EDGE` immediately preceding `hdr`, skipping metadata/`OP_DEBUG`, and one backedge `OP_EDGE` at `lb`).
   - `tidx_has_call_in_range(tidx, hdr + 7, lb) == false` (zero `OP_CALL` rows inside the loop).
   - For inner-loop families (`VPK_MAP_DAG`, `VPK_REDUCE_DAG`, `VPK_PRED_REDUCE`, `VPK_SKIP_SCAN`, `VPK_PRED_MAP`, `VPK_PREFIX_SCAN`): `tidx_loop_has_inner(tidx, lidx) == false`.
   - Body non-debug row count `<= VPLAN_MAX_BODY_ROWS` (`160` for generic DAGs, bounded per family).
3. **Header condition:**
   - Single header `OP_BRANCH` whose true edge enters `body` (`body < lb`) and false edge jumps to `exit_row > lb`.
   - Condition is `idx_phi < lim` or `idx_phi <= lim` (`OP_I32_LT_U/S`, `OP_I32_LE_U/S`, plus 64-bit `OP_I64_LT_U/S`, `OP_I64_LE_U/S` for `TY_U64`/`I64`/`USIZE64`/`ISIZE64` inductions on AArch64 NEON) where `lim` is loop-invariant (constant, param, pre-`hdr` SSA row, or invariant header phi).
   - Primary induction `idx_phi` is updated exclusively by `idx_phi + step` (constant `step > 0`, unit step `1` for generic maps/reductions).
4. **Effect purity & trap safety:**
   - No `OP_CALL` (except cold-path hit calls in `VPK_SKIP_SCAN` on x86-64/AArch64), `OP_RETURN`, `OP_TRAP`, `OP_UNREACHABLE`, explicit `OP_GUARD_*`, integer `DIV`/`REM` (which can trap on zero/overflow), volatile/atomic `OP_NATIVE_EFFECT_*`, `OP_OBJECT_ALLOC`, `OP_SCRATCH_*`, or `OP_MATCH_TABLE` inside the loop body.
   - Memory accesses are either checked `OP_RUNTIME_CALL` array/view `GET`/`SET` operations or non-volatile raw-pointer `OP_MEM_LOAD`/`OP_MEM_STORE` operations (`VSTREAM_FLAG_RAW_PTR`, supported in `MAP_DAG`, `REDUCE_DAG`, `PRED_REDUCE`, `PRED_MAP`, `OUTER_GEMM`, and `SKIP_SCAN` with `OP_ADDR_STATIC`/`OP_STACK_ALLOCA` disjointness or runtime overlap guards), whose index expressions are affine functions `base_row + idx_phi + disp` (with `|disp| <= 65535`) or (for `VEC_PLAN_GATHER`) a loaded index vector.
   - **Pre-loop bounds check contract (contiguous streams):** Every non-gather stream `(owner, base, disp_min, disp_max)` must be bounds-checked in the vector preheader for the full range `[base + i_start + disp_min, base + i_vec_end - 1 + disp_max] < owner.len` (with overflow checks on `base + i + disp`) before entering the vector loop. If any preheader check fails, control branches straight to the original scalar loop so checked bounds traps fire at the **exact** first out-of-bounds scalar iteration!
   - **Per-iteration gather bounds check contract (`VEC_PLAN_GATHER`):** Because gathered indices come from `idx_vreg` and are data-dependent, backends MUST emit an in-loop vector bounds check `all_lanes(idx_vreg <_u stream.len)` BEFORE executing the hardware gather instruction (`vpgatherdd`/`vpgatherdq` on AVX2, `vluxei*.v` on RVV). If any lane fails the check, control immediately bails out to the scalar loop at the current `idx_phi` (having performed zero stores for this chunk) so checked bounds traps fire at the exact first out-of-bounds scalar lane.
   - **No unused trapping loads:** Every `OP_RUNTIME_CALL` load in the body must be consumed by the lowered DAG (enforced by `vp_all_loads_lowered`); dead loads that could trap on out-of-bounds indices are never silently dropped.
   - **Family-specific DAG contracts:**
     - `VPK_SKIP_SCAN`: Multi-predicate chunks explicitly chain per-predicate `VEC_PLAN_CMP` masks via `VEC_PLAN_BIN(OP_VEC_AND)` so the final node's `dst_vreg` is the single combined hit mask.
     - `VPK_OUTER_GEMM`: `invs[0]` is `sum_init` (outer-invariant F64 initial accumulator, loaded into `v0 = VEC_PLAN_SPLAT(0)`), `invs[1]` is `k_lim`, `invs[2]` is `k_init`, `invs[3]` is the B-matrix row-stride expression (`k << sh`, `k * stride`, or post-IVSR `row_k` phi). `inds[0]` is outer `j`, `inds[1]` is inner `k` (and optional `inds[2]` is inner `row_k`). The DAG encodes `v0 = SPLAT(sum_init)`, `v1 = LOAD(B_vec)`, `v2 = LOAD(A_broadcast)`, `FMA(v0, v1, v2)` (or `MUL(v1, v2) + ADD(v0, prod)` when `!has_fma`), and `STORE(C, res)`.
5. **No live-out intermediate values:**
   - Every non-phi instruction inside `[body, lb)` must have `last_use <= lb` (post-liveness) or zero external uses outside `[hdr, lb]`, except the committed induction phis and reduction accumulators.
6. **`OP_DEBUG` invariance:**
   - Every scanner, row counter, and pattern matcher skips `OP_DEBUG` rows identically. Compiling with `--opt=release --debug-info=full` produces the **exact same** `VEC_PLAN` decisions (same families, streams, DAG steps, and costs) as `--opt=release`.

### 5.2 Aliasing & Dependence Invariants

- **Same-owner dependence check (static):**
  - If a stream `S` is written (`VSTREAM_FLAG_WRITE`), its displacement range MUST satisfy `disp_min == disp_max` (this simultaneously rejects write-after-write hazards such as `a[i] = x; a[i+1] = y` AND read-write cross-iteration dependencies such as `a[i+1] = a[i]` or `a[i] = a[i+1]`).
  - Exact same displacement (`disp_read == disp_write`, e.g., `y[i] = y[i] + k * x[i]`) is **LEGAL** (no loop-carried dependence).
  - Reading a stream after it has already been written earlier in the same iteration (`written_owners`) is statically rejected unless exact-same-element forwarding is explicitly resolved.
  - Two distinct streams sharing the same `owner_row` when either is a write stream are statically rejected (`VPLAN_ERR_SAME_OWNER_DEP`).
- **Cross-owner aliasing check (static + runtime guard):**
  - If write stream `W` and read/write stream `R` have distinct `owner_row`s:
    - Statically proven disjoint ONLY when: (a) both are distinct fresh local allocations (`OP_OBJECT_ALLOC` / `SVC_ARRAY_NEW` / `SVC_ARRAY_NEW_U8`), OR (b) one is a fresh local allocation and the other is a function `OP_PARAM`, OR (c) both are distinct `OP_PARAM` rows and `(tape[6] & TAPE_FLAG_DISTINCT_REF_PARAMS) != 0`. Local views/borrows/phis derived from a local allocation are **never** treated as statically disjoint from it!
    - Otherwise, `VPLAN_FLAG_NEEDS_ALIAS_CHECK` is set on the plan and `VSTREAM_FLAG_PROVEN_DISJOINT` is left clear on `W`/`R`.
    - **Backend contract:** For every `(W, R)` pair where `W` is a write stream, `W != R`, and neither is statically disjoint, the backend preheader MUST emit a pointer/range non-overlap check:
      `(W_end_ptr <= R_start_ptr) || (R_end_ptr <= W_start_ptr)`
      and bail out to the scalar loop if the byte ranges overlap!

### 5.3 Alignment Contract

- Unaligned vector loads/stores are the universal default across all targets (`vmovdqu` / `vmovupd` on x86-64 AVX2, `ldr q` / `str q` on AArch64 NEON, `vle*.v` / `vse*.v` on RV64 RVV, `v128.load` / `v128.store` on Wasm32 SIMD128).
- No alignment peeling is required for correctness; backends may optionally align hot vector loop headers (e.g., 32-byte alignment on x86-64).

### 5.4 Epilogue & Scalar Tail Contract

Every `VEC_PLAN` executes as a **guarded pre-loop fast path** immediately before the original scalar loop header `hdr_row` (unless `VPLAN_FLAG_REENTRANT_DISPATCH` is set for `VPK_SKIP_SCAN`, where the scalar backedge re-enters the chunk-skipper dispatch point):

1. **Preheader guards (zero observable side effects on bailout):**
   - **Inclusive-`<=` & `step > 1` overflow bailout:** When `VPLAN_FLAG_INCLUSIVE_LE` is set or `step > 1`, the preheader MUST check `lim >= (is_signed ? I32_MAX : U32_MAX) - (step - 1)` (or compute trip count in 64-bit arithmetic and bail if `idx + step` could wrap `I32`/`U32` during the vector fast path), falling back to the exact scalar loop on boundary wraparound.
   - **Trip-count check:** Compute `rem = lim - idx` (or `rem = lim - idx + 1` in 64-bit after the inclusive overflow check). Bail to scalar `hdr` if `rem < min_trips` (`lanes` for fixed-width targets, `1` for VLA RVV).
   - Stream length & index-overflow checks for every stream `[0 .. stream_count - 1]`.
   - Runtime pointer-range non-overlap checks for every non-disjoint `(write_stream, other_stream)` pair.
2. **Vector body:**
   - Fixed-width targets (`!TPROF_VEC_VLA`): process `floor(rem / lanes)` full vector chunks, advancing `idx` by `lanes * step` each iteration and advancing all stream pointers by `lanes * step * (1 << elem_scale)` bytes.
   - VLA targets (`TPROF_VEC_VLA`, RV64 RVV): execute `vsetvli vl, rem, e{8,16,32,64}, m1, ta, ma` each iteration and advance pointers/counters by `vl`, consuming the entire trip count (including the tail `< VLEN`!).
3. **Epilogue commit:**
   - For reductions: fold vector accumulator(s) horizontally into the scalar accumulator home(s) (in strict lane order `0, 1, ..., lanes-1` when `VEC_RED_FLAG_ORDERED` is set!).
   - Commit updated `idx_phi` (and any secondary induction phis `ind_1..ind_k`) back to their scalar homes.
   - Fall through directly to the unchanged scalar loop header `hdr_row`, which handles the remaining `rem % lanes` tail iterations (0 iterations on VLA RVV) and all normal exit phis with **zero changes to scalar CFG or checked-trap semantics**.

---

## 6. How Backends Consume `VEC_PLAN` (`PR-27`, `PR-28`, `PR-29`, `PR-37`)

```text
  SSA Tape + TapeIndex (`tidx`) + TargetProfile (`prof`)
                         |
                         v
       vec_loop_plan_build_function(tape, tidx, prof, vplans)
         |-- Generic DAG recognizer (`self_host/20_midend/vec_loop_plan.dew`)
         |-- Optional bounded idioms (`self_host/20_midend/vec_idioms.dew`)
         +-- Self-validator (`vec_plan_table_validate`, active under `--verify-ir`)
                         |
                         v
              Flat `vplans: Words` table
        (O(log L) lookup by `hdr_row` via `vec_plan_find`)
          /          |           |            \
         v           v           v             v
      PR-27       PR-28       PR-29         PR-37
    x86-64 AVX2  AArch64    RV64 RVV 1.0  Wasm32 SIMD128
    (256/128b)  NEON(128b)   (VLA vsetvli)  (v128)
```

In **PR-29** (landed), `self_host/rv64_vec_loops.dew` was deleted and replaced with `self_host/30_backends/rv64_vec_emit.dew`, which lowers validated `VPK_MAP_DAG`, `VPK_REDUCE_DAG`, `VPK_PRED_REDUCE`, `VPK_PRED_MAP`, `VPK_SKIP_SCAN`, and `VPK_OUTER_GEMM` plans to VLEN-agnostic RVV 1.0 instructions (`vsetvli` with consistent `SEW/LMUL` ratios across mixed-width DAGs, `vle*`/`vse*`, `vfmacc.vf`/`vfnmsac.vf`, bit-exact ordered `vfredosum.vs`, widening `vwredsumu.vs`, `vred*`, `vluxei*.v` with per-iteration bounds guard + mid-loop scalar bailout, `vmerge.vvm`, `vcpop.m`, `vfirst.m`) using only caller-saved `v0..v23` (never touching `v24..v31` or emitting `vsetvli zero, zero`). On default non-RVV RV64GC (`-Drvv` unset, e.g., StarFive JH7110 / VisionFive 2), `target_profile_vec_enabled(prof)` is `false`, `vplans` stays empty in $O(1)$, and zero RVV instructions are emitted.

In **PR-27** (landed), `self_host/native_vec_loops.dew` and `self_host/native_vec_loops_ext.dew` (~1.09 MB / 22,793 lines combined) were deleted and replaced with the thin, strictly backend-isolated `self_host/30_backends/x86_vec_emit.dew` (~210 KB), which queries `vec_plan_find(vplans, hdr)` and lowers validated `VPK_MAP_DAG`, `VPK_REDUCE_DAG`, `VPK_PRED_REDUCE`, `VPK_PRED_MAP`, `VPK_SKIP_SCAN`, `VPK_PREFIX_SCAN`, `VPK_OUTER_GEMM`, and `VPK_IDIOM` plans directly to x86-64 AVX2/FMA (with SSE2 fallback and full 256-bit YMM preservation when a function uses explicit SIMD vectors). Passing `--no-simd` (or `--no-simd`) cleanly disables x86-64 `VEC_PLAN` emission with zero `ymm` instructions.

In **PR-28** (landed), `self_host/aarch64_vec_loops.dew` was similarly replaced with `self_host/30_backends/aarch64_vec_emit.dew` lowering `VEC_PLAN` directly to 128-bit AArch64 NEON with zero legacy cross-backend allowlist entries.

In **PR-37** (landed), the Wasm32 backend runs `vec_loop_plan_build_function` with `target_profile_wasm32(true)` immediately after `plan_scalar_with_debug` (post-`label_control` and post-liveness) and lowers validated `VPK_MAP_DAG`, `VPK_REDUCE_DAG`, `VPK_PRED_REDUCE`, `VPK_PRED_MAP`, `VPK_SKIP_SCAN`, `VPK_OUTER_GEMM`, and `VEC_IDIOM_STRIDED_STORE` plans in `self_host/30_backends/wasm_vec_emit.dew` directly to 128-bit WebAssembly `v128` instructions over imported `"rt" "memory"` (memory index `0`) with preheader `slot_probe`/`view_probe` bounds and byte-range aliasing guards, bit-exact ordered FP reductions, and unchanged scalar epilogues/traps. Passing `--no-simd` (or `--no-simd`), `--opt=debug`, or compiling `freestanding;` cleanly disables Wasm `VEC_PLAN` emission (zero `v128` ops and zero `"rt" "memory"`/`slot_probe`/`view_probe` imports).

---

## 7. Bounded Domain Idioms (`self_host/20_midend/vec_idioms.dew`)

Benchmark-specific or non-elementwise domain kernels that cannot be expressed as a compact generic `VEC_PLAN` DAG are strictly isolated in `self_host/20_midend/vec_idioms.dew` behind `vec_idiom_try_recognize(...)`:

- **Opt-in boundary:** Generic DAG recognition (`VPK_MAP_DAG`, `VPK_REDUCE_DAG`, `VPK_PRED_REDUCE`, `VPK_SKIP_SCAN`, `VPK_PRED_MAP`, `VPK_PREFIX_SCAN`, `VPK_OUTER_GEMM`) ALWAYS runs first. `vec_idiom_try_recognize` is invoked ONLY if no generic plan matched AND `target_profile_vec_enabled(prof)` is true.
- **Zero leakage:** `vec_idioms.dew` is checked by `scripts/check_backend_isolation.py` alongside `vec_loop_plan.dew` and contains zero ISA-specific instructions or register encodings.
- **Explicit idiom catalog (`VEC_IDIOM_*`):**
  1. `VEC_IDIOM_DP_ROW_STEP = 1`: Wildcard/glob DP recurrence (`if pat[j-1] == '*' { dst[j] = src[j] | dst[j-1] } else if ...`). Shared by x86-64 and AArch64.
  2. `VEC_IDIOM_EDIT_DIST_ROW = 2`: Levenshtein edit-distance DP row recurrence (`curr[j+1] = min(prev[j+1]+1, curr[j]+1, prev[j]+cost)`). Shared by AArch64 and x86-64.
  3. `VEC_IDIOM_RADIX_HIST_U32 = 3` / `VEC_IDIOM_RADIX_HIST_U64_HI2 = 4`: Multi-bank histogram accumulation (Passes 9 & 13).
  4. `VEC_IDIOM_BASE64_ENC12 = 5` / `VEC_IDIOM_BASE64_DEC4 = 6` / `VEC_IDIOM_U8_PACK3TO4 = 7` / `VEC_IDIOM_U8_UNPACK4TO3 = 8`: Base64 LUT codecs (Passes 14 & 15, 3<->4 byte packing).
  5. `VEC_IDIOM_BYTE_LUT = 9`: Nibble / byte-pair lookup-table expansion & decoding.
  6. `VEC_IDIOM_MATRIX_SLP = 10`: 4x4 in-place U32 quarter-round matrix SLP schedule.
  7. `VEC_IDIOM_BITBOARD_LIFE = 11`: Row-carried toroidal 2D bitboard Game of Life (Pass 10).
  8. `VEC_IDIOM_BITSET_QUERY = 12`: Multi-probe bitset/Bloom query loop.
  9. `VEC_IDIOM_BITSCAN = 13`: Scalar trailing-zero bit-scan loop (`while m != 0 { ... }`).
  10. `VEC_IDIOM_MAC_CARRY = 14`: Widening U32->U64 carry-propagating multiply-accumulate loop.
  11. `VEC_IDIOM_STRIDED_STORE = 15`: Constant-strided byte fill (sieve marking).
  12. `VEC_IDIOM_AFFINE_FILTER = 16`: Variable-cursor packed-U64 filter compaction (Pass 7).
  13. `VEC_IDIOM_OUTER_ESCAPE = 17`: Bounded divergent-iteration F64 escape-time outer loop (Mandelbrot).
  14. `VEC_IDIOM_FUSED_LOOPS = 18`: Adjacent counted loop fusion (`VPK_IDIOM` fused multi-stage loop lowering, including if-converted `OP_SELECT` accumulators).
  15. `VEC_IDIOM_SUMDIFF_EXTREMES = 19`: Multi-accumulator packed sum/difference min/max reduction (Pass 8).

Note that **Pass 11 (`fft_fill_input`)** and **Pass 12 (`f64_abs_sum_reduce`)** are **NOT** in `vec_idioms.dew`—both were generalized into standard composable `VPK_MAP_DAG` and `VPK_REDUCE_DAG` plans in `self_host/20_midend/vec_loop_plan.dew`!
