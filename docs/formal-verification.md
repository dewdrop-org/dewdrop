# Dewdrop Formal Verification Specification

This document specifies Dew's first-class formal verification syntax, the `--prove` compilation contract, the pre-emission **Proof Tape + Verification Schedule**, the **trusted linear proof-tape checker**, and **verified compiler-fact promotion** into Dewdrop's optimizer.

## 1. Core Principles

1. **Single execution trigger (`--prove`):** Formal proofs execute at compile time **only** when `--prove` is passed (`dew check --prove`, `dew build --prove`, `dewdrop-dew --prove`). When `--prove` is omitted, proof statements are lex-validated and skipped with zero compile-time/RSS overhead and zero codegen impact.
2. **First-class in-function statements (no `#` decorators, no `result` keyword):**
   - Function header (alongside `guard`):
     - `requires <pure Bool>`
     - `returns(<ident> => <pure Bool>)`
     - `decreases <pure Int>`
   - Loop header (top of `while` / `for` body):
     - `invariant <pure Bool>`
     - `decreases <pure Int>`
   - Inline function/proof body statements:
     - `prove <pure Bool>`
     - `assume <pure Bool>`
     - `proof { ... }`
   - Top-level proof units:
     - `spec fn name<T>(...) -> Ret { ... }`
     - `lemma name(...) { ... }`
     - `proof "description" { ... }`
   - Proof expressions: `forall(i: T in lo..hi, cond)`, `old(expr)`, `by bmc(N)` (and parser-recognized `by split(...)` hint, which currently emits a default `POB_BY_BMC` budget of `256`).
3. **Zero AST & side-table extraction:** Under `--prove`, `lower_proof_statement` (`self_host/10_frontend/proof_lower.dew`) lowers each proof predicate directly onto a temporary tail slice of the SSA tape (using `OP_PROOF_FORALL` / `OP_PROOF_BEGIN` for `forall`/`old`), snapshots that slice via `proof_snapshot_mini` into a parallel per-function `proof_side` side-table (`self_host/00_schema/proof_tape.dew`), and immediately rolls the executable SSA tape back so the executable tape stays `OP_DEBUG`-invariant and backend-agnostic.
4. **Trusted linear kernel (`proof_check.dew`):** Verification splits untrusted proof synthesis and execution (`proof_driver.dew`, `proof_abstract.dew`, `proof_induct.dew`, `proof_eval.dew`, shared `eval_semantics.dew`, and sandboxed W^X native `proof_jit.dew`) from a small, non-recursive, $O(\text{steps})$ linear checker (`proof_check.dew`) that replays flat 4-word `PROOF_TAPE` rows `[pf_op, dst_fact, a1, a2]`. Any unclosed obligation aborts compilation before emission with exit code `4`.
5. **Verified facts flow downstream to the optimizer (`proof_opt_bridge.dew`):** After `proof_check` passes, verified facts are saved into `proof_facts` (`proof_facts_save`) and consumed by `proof_abstract.dew` + `proof_opt_bridge.dew` whenever optimization is enabled (`(debug_profile & 4) == 0`):
   - Hoisted `requires` flow **out** to call sites as obligations and **in** to callee bodies as parameter facts.
   - `pabs_harvest_facts` & `pbridge_harvest_enum_return_facts` save verified callee `PFACT_UINTERVAL` (`<= U32_MAX`, `PFACT_SCOPE_RETURN` on returns / `PFACT_SCOPE_PARAM` on params), `PFACT_NO_WRAP` (`ADD`/`SUB`, `PFACT_SCOPE_ROW`), `PFACT_ARR_MIN_LEN`/`PFACT_ARR_MAX_LEN` (`PFACT_SCOPE_PARAM`), `PFACT_IDX_LT_LEN` (`PFACT_SCOPE_ROW`), and conditional enum payload facts (`PFACT_TAG_IDX_LT_LEN`, `PFACT_SCOPE_RETURN`, tags `0..7`) into `proof_facts` (strictly excluding user `assume` facts), with `PFACT_SCOPE_RETURN` facts imported onto callers' `OP_CALL` SSA nodes.
   - `proof_opt_bridge.dew` uses verified `requires`, flow-sensitive entry `assume`, and loop-header `invariant` facts for in-place `OP_GUARD_ZERO`, `OP_GUARD_DIV_OVERFLOW`, `OP_GUARD_TRUE`, `OP_GUARD_BOUNDS`, array-bounds (`RUNTIME_SVC_PROVEN_BOUNDS_BIT`), and constant-comparison elision (invalidating array-bounds elision via `pabs_collect_len_mutated_mod` whenever `SVC_ARRAY_TRUNCATE`, `OP_ARRAY_PUSH*`, or a mutating callee/view can alter the array's length).

## 2. Example

```dew
fn clamp_u32(x: U32, lo: U32, hi: U32) -> U32 {
    requires lo <= hi;
    returns(res => res >= lo && res <= hi);
    if x < lo {
        lo
    } else if x > hi {
        hi
    } else {
        x
    }
}

proof "clamp bounds hold" {
    let v = clamp_u32(100u32, 10u32, 50u32);
    prove v >= 10u32 && v <= 50u32;
}
```

Run verification standalone (`dew prove` / `--prove-only`, skipping all backend codegen and emitting zero bytes) or alongside a build (see `fixtures/formal/verified_suite.dew`, `benchmarks/formal/`, and `just check-formal-verify`):

```sh
dew prove main.dew
dewdrop-dew --prove-only main.dew
dew check --prove main.dew
dew build --opt=release --prove -o app main.dew
```

## 3. Self-Hosted Compiler Verification (`just check-self-host-prove`)

Dewdrop formally verifies its own self-hosted compiler (`self_host/`, all 99 modules across `00_schema/` through `40_driver/`) using `--prove` with **zero `assume` statements**:

- **`00_schema/`**: IR stride/tag/FMA invariants (`ir_opcodes.dew`), exhaustive `by bmc(N)` opcode/effect disjointness and row-index exactness (`tape_core.dew`), width/int-float/signedness/mask semantics, `eval_pow_mod` termination, and **T1 Core Language Type Soundness** (`eval_semantics.dew`), proof side-table loop invariants (`proof_tape.dew`), and IR verifier lane/type-class lemmas (`verify_ir.dew`).
- **`10_frontend/`**: Exhaustive ASCII lexer character-class disjointness and case-folding lemmas (`lexer.dew`), Wasm width/signature/span offset contracts and lemmas (`scalar_types.dew`), `local` visibility isolation and collision-only symbol disambiguation contracts/lemmas (`module_eval.dew`), and proof-lowering statement classification and non-local shift preservation (`proof_lower.dew`).
- **`20_midend/`**: Self-verification and **T2 per-rule soundness** of the trusted linear proof-tape kernel (`proof_check.dew`), abstract domain min/max postconditions and bitmask-cover soundness (`proof_abstract.dew`), bounded edge-move/call-arg extraction invariants (`proof_induct.dew`), bounds-service bridge range lemmas (`proof_opt_bridge.dew`), and the overarching **T1-bridge / T2 end-to-end / T3 lowering refinement** proof module (`language_soundness.dew` — proof-only `spec fn`/`lemma`/`proof`, emitting zero bytes when `--prove` is off).
- **`30_backends/`**: System V x86-64 ABI argument register bounds and non-stack-aliasing (`x86.dew`), register-clobber phi-walk termination (`native_clobber.dew`), AArch64 logical bitmask encoder termination and exact encodings (`aarch64.dew`), RISC-V 64 signed12/signed32 range subset and immediate loop invariants (`riscv64.dew`), Wasm ULEB128 termination (`wasm_encode.dew`), and JIT scalar eligibility (`proof_jit.dew`).
- **`40_driver/`**: Proof-driver worklist, parameter-bound collection, and map-lookup loop invariants and termination (`proof_driver.dew`).

Run the self-hosted compiler proof gate directly or via Tier 0:

```sh
just check-self-host-prove
just check-formal-verify
```

## 4. Overarching Language Soundness Theorems (T1, T2, T3)

All three overarching soundness theorems are written directly in Dew, stated against the **single shared executable semantics** in `self_host/00_schema/eval_semantics.dew`, and checked by `--prove` as part of `just check-self-host-prove` and `just check-formal-verify`. No second independent interpreter or semantics exists.

### T1. Core Language Type Soundness (Progress + Preservation)

**Exact statement:**
For every concrete scalar type `k` satisfying `core_is_concrete_kind(k)` (`Bool, U8, I8, U16, I16, U32, I32, U64, I64, F16, F32, F64`) and well-typed canonical values `v1, v2` (`core_val_has_type(v, k)` — i.e., `v.err == 0 && v.kind == k && core_bits_canonical(k, v.bits)`):

1. **Outcome & Type Partition (`t1_outcome_partition`, `t1_kind_partition`, `t1_sample_bits_canonical`, `t1_mask_u8_universal`, `t1_mask_u16_universal`, `t1_mask_u32_universal`):** Every `EvalValue` outcome (`err <= 31` via `bmc(32)`) partitions pairwise-disjointly and exhaustively into normal value (`err == 0`), defined runtime trap (`core_is_runtime_trap(err)` iff `err == 10` div/rem-by-zero, `err == 11` signed `MIN / -1` overflow, or `err == 12` signed `**` negative exponent), or stuck type/encoding error (`core_is_stuck_error(err)` iff `err != 0 && !core_is_runtime_trap(err)`). All `U8`/`U16`/`U32` integer masking (`eval_mask_u8`, `eval_mask_u16`, `eval_mask_u32`, delegated to by `eval_mask_int`) produces canonical bit widths **universally** over all `U64`.
2. **Binary Operator Progress, Preservation, and Exact Trap Laws (`t1_binop_progress_and_preservation_{regular,min_edge,max_edge,extra_edge}`, `t1_binop_ill_typed_rejected`, `t1_binop_kind_mismatch_rejected`):** If `core_binop_well_typed(sym, lhs_k, rhs_k)` holds, then `r = eval_apply_binary(sym, v1, v2)` **never gets stuck** (`!core_is_stuck_error(r.err)`). Moreover:
   - `r` traps (`core_is_runtime_trap(r.err)`) **if and only if** `core_binop_must_trap(sym, k, v1.bits, v2.bits) != 0` (returning `10` for integer `/` or `%` with `v2.bits == 0`; `11` for signed integer `/` with `v1 == MIN && v2 == -1`; `12` for signed integer `**` with `v2 < 0`; `0` for signed integer `MIN % -1`, which evaluates to `0`, and for all floats).
   - Otherwise `r` produces a normal value preserving the static result type (`core_val_has_type(r, core_binop_result_kind(sym, k))`).
   - Conversely, ill-typed operator/kind pairs (`t1_binop_ill_typed_rejected` on `(0, 0)`), mismatched operand kinds (`t1_binop_kind_mismatch_rejected` on `+`), and spot-checked incoming operand errors (`t1_err_propagation_ok`) are rejected (`r.err != 0`).
3. **Unary Negation Progress & Preservation (`t1_unop_neg_progress_and_preservation`, `t1_i8_neg_and_cast_exhaustive`):** If `core_unop_neg_well_typed(k)` holds, then `r = eval_negate_value(k, v.bits)` never traps and never gets stuck, and satisfies `core_val_has_type(r, k)`. Non-numeric concrete kinds (`Bool`) and spot-checked `Unit`/`Handle` kinds are rejected with `err == 9`.
4. **Scalar Cast Progress & Preservation (`t1_cast_progress_and_preservation`, `t1_i8_neg_and_cast_exhaustive`):** If `core_cast_well_typed(src_k, dst_k)` holds, then `r = eval_cast_value(v, dst_k)` never traps and never gets stuck, and satisfies `core_val_has_type(r, dst_k)` across 5 boundary samples per valid `(src_k, dst_k)` pair (including single-rounded `U64`/`I64 -> F32` via `eval_f32_bits_from_u64`, with `U64_MAX -> 0x5F80_0000` checked in the T1 proof block). Invalid cast targets (`Bool`, `Float -> Int`, and spot-checked `Unit`/`Handle`) and incoming errors are rejected. Both `U8` and `I8` are verified exhaustively over all 256 values (`0..255`) for negation and widening casts to 32/64-bit integers.
5. **Compiler-to-Semantics Type Bridge (`t1_compiler_to_semantics_type_bridge` in `language_soundness.dew`):** Across `ty <= 19`, every compiler scalar type (`TY_BOOL`, `TY_U8..TY_I64`, `TY_USIZE32`, `TY_ISIZE32`, `TY_USIZE64`, `TY_ISIZE64`, `TY_F32`, `TY_F64`) maps via `eval_kind_from_ty(ty)` into `core_is_concrete_kind` preserving `integer_type`, `float_type`, exact `F32`/`F64` identity, `is_signed`, `Bool`, and exact bit width, while non-scalar/invalid type IDs map to `0u32`. (`F16` is compile-time const-eval only and has no standalone `TY_F16` scalar ID in `self_host/00_schema/ir_opcodes.dew`.)

- **Covered fragment:** All 12 concrete scalar kinds (`Bool, U8, I8, U16, I16, U32, I32, U64, I64, F16, F32, F64`), all 17 binary operators (`eval_semantics` symbols `12..28`: `|`, `^`, `&`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `<<`, `>>`, `+`, `-`, `*`, `/`, `%`, `**`), unary negation (`-`), and all valid scalar casts (`Int -> Int` across all 8 integer types, `Int -> Float`, and `Float -> Float` across `F16/F32/F64`).
- **Excluded fragment (explicitly outside T1 / `UNDECIDED`):** `Unit`, unsuffixed `Literal`/`NegLit` before type resolution, `Float -> Int` casts (not represented in `eval_cast_value`), compound types (`struct`, `enum`, `Array<T>`, `&T` checked handles, scratch/arena lifetimes), function calls/recursion, SIMD lanes, scoped `spawn`/`join` concurrency, and `unsafe`/`freestanding` memory operations.
- **Proof locations:** `self_host/00_schema/eval_semantics.dew` (15 T1 lemmas + 1 T1 `proof` block, alongside 4 base lemmas + 1 base `proof` block; 19 lemmas, 2 proof blocks, 31 `spec fn`s total) and `self_host/20_midend/language_soundness.dew` (`t1_compiler_to_semantics_type_bridge`).

### T2. Kernel Verdict Soundness

**Exact statement:**
Let `proof_check_tape(pt, ft, n_obligations, tape, err_out)` and `proof_check_tape_bound(pt, ft, n_obligations, tape, pside, err_out)` be the trusted linear, non-recursive $O(\text{steps})$ kernel in `self_host/20_midend/proof_check.dew`.

1. **Per-Rule Semantic Soundness (`proof_check.dew`, 39 T2 lemmas + 1 base lemma + 1 proof block; 40 lemmas, 1 proof block, 15 `spec fn`s total):** Every `K_CORE` kernel inference rule accepted by `proof_check_tape` / `proof_check_tape_bound` preserves semantic truth in the shared `eval_semantics.dew` semantics:
   - `PF_CONST` (`pchk_valid_const`, verified by `t2_const_singleton_universal` and `t2_const_weaken_join_impl_sound`): verifies `pchk_row_valid` (wrap-safe bounds + stride alignment), `tape[row] == OP_CONST`, `tape[row + 2] == 0` (32-bit immediate high word zero), `aux_row == 0`, `flags == 0`, `a2 == U32_MAX`, integer/bool scalar types only (rejecting floats, unknowns, `TY_BOOL > 1`, non-canonical narrow-int payloads such as `0x105` on `TY_U8`, signed/unsigned mismatch, and 64-bit `TY_I64`/`TY_ISIZE64` as 32-bit `PFACT_SINTERVAL`; accepting `TY_U64`/`TY_USIZE64` with high word `0` as `PFACT_UINTERVAL`), and exact singleton equality against canonical masked/sign-extended immediate bits (`I8`, `I16`, `I32`).
   - `PF_ASSUME_PRE` (`pchk_valid_kcore_param_pre` inside `proof_check_tape_bound`): in `K_CORE` mode, every parameter precondition fact (`PFACT_UINTERVAL` / `PFACT_SINTERVAL` / `PFACT_REL_*`) MUST be backed by an explicit `POB_REQUIRES` record in `pside`; unverified `PF_ASSUME_PRE` records downgrade the proof to `K_EXT` (`err_out[4] = 0`).
   - `PF_WEAKEN`: **universally** over all `U32` for unsigned intervals (`t2_weaken_uinterval_sound`), biased signed intervals (`t2_weaken_sinterval_biased_universal`), and relational weakening (`t2_rel_weaken_{lt_le,lt_ne,eq_le}`), plus `by bmc(256)` over 16 signed samples (`t2_sinterval_bias_matches_eval_signed_lt`) and direct `pchk_valid_interval_weaken` checks (`t2_const_weaken_join_impl_sound`). Preserves `flags`, enforces `aux_row == 0` on intervals, preserves `lo_word`/`hi_word` on relational facts, and requires `a2 == U32_MAX`.
   - `PF_JOIN`: supports same-row hulls, canonical `OP_SELECT(cond, yes, no)` joins (strictly slots word 2 & word 3), and acyclic 2-predecessor `OP_PHI` joins (rejecting loop backedges `edge >= owner_blk`, >2-predecessor phis, or edges without a unique phi move via `pchk_edge_has_unique_phi_move`); **universally** over all `U32` for unsigned intervals (`t2_join_uinterval_{left,right}_sound`), plus direct `pchk_valid_join` hull/tightening/cross-row-rejection checks (`t2_const_weaken_join_impl_sound`).
   - `PF_REL_INTRO` & `PF_REL_TRANS`: **universally** over all `U32`, interval-to-relation introduction (`t2_rel_intro_{lt,le,eq}_universal`) and all 7 relational transitivity rules (`t2_rel_trans_{lt_lt,lt_le,lt_eq,le_lt,eq_lt,le_le,eq_eq}`) preserve concrete order/equality (with matching `flags`, `lo_word`, and `hi_word`), and irreflexive `x < x` / `x != x` is rejected by `pchk_fact_well_formed`.
   - `PF_ARITH_TRANSFER`: **universally** over `U32` for unsigned `+`, `-`, `/`, `%`, `&`, `|` (`t2_arith_{add_wide,sub_wide,div_u_wide,rem_u,and,or_lo}_universal`), plus direct `pchk_valid_arith_transfer` verification across all 18 unsigned/comparison ops (`t2_arith_transfer_all_18_ops_impl_sound`, `t2_arith_transfer_{add_sub_mul,bit,div_rem}_sound`), signed 32-bit arithmetic (`t2_sarith_transfer_impl_sound`), and `t2_bitmask_cover32_sound`. Enforces SSA acyclicity (`a < row && b < row`), exact operand-row binding and type matching (`TY_BOOL` only on `EQ`/`NE`/`AND`/`OR`/`XOR` with `TY_BOOL` result), `aux_row == 0` and `flags == 0`, and rejects sentinel fact IDs `U32_MAX` on interval facts.
   - `PF_LOOP_INDUCT` & `PF_MEASURE_DEC`: `PF_LOOP_INDUCT` restricts all three facts to `PFACT_REL_EQ` with matching `flags`, distinct phase tags `0 / 1 / 2` in `lo_word` (`hi_word == 0`), and matching `target_row`/`aux_row`; `PF_MEASURE_DEC` requires `target_row != aux_row`, matching `flags`, distinct phase tags `0 / 1 / 2` in `lo_word` (`hi_word == 0`) so `f_lb` cannot be forged from `f_dec` via `PF_WEAKEN`, and `PFACT_REL_LE` + `PFACT_REL_LT` -> `PFACT_REL_LT`.
   - `PF_DISCHARGE`, Obligation Entailment (`pchk_witness_entails_ob`), & DAG integrity: enforces single-assignment on `dst`, rejects witness-less `a1 == U32_MAX`, garbage `a2 != U32_MAX`, out-of-range or double discharge (`PCHK_ERR_BAD_OB`), and budget overflows (`PCHK_MAX_STEPS`). In `proof_check_tape_bound`, every `K_CORE` discharge semantically checks that witness fact `a1` entails the obligation's `pside` mini-tape predicate (`t2_discharge_{lt_u,gt_u,le_u,ge_u,eq}_universal`, `t2_kcore_arith_select_bound_sound`, `t2_kcore_rel_trans_bound_sound`), rejecting mini-tapes containing traps/calls, multi-return ambiguity (early `OP_RETURN` + tail fallthrough), and `pside` length wraparound.
2. **End-to-End Verdict Soundness (`language_soundness.dew`):**
   - `t2_kernel_verdict_implies_semantic_truth`: executes `proof_check_tape` on a multi-step `K_CORE` derivation (`PF_CONST -> PF_ARITH_TRANSFER(ADD) -> PF_ARITH_TRANSFER(MUL) -> PF_WEAKEN -> PF_DISCHARGE` x2) across `[0..15]^2` (`by bmc(256)`), proving both discharged obligations hold under `t2_eval_straight_tape_u32` (backed by `eval_semantics.dew`).
   - `t2_param_arith_join_verdict_sound`: executes `proof_check_tape` on a parametric derivation (`PF_ASSUME_PRE -> PF_ARITH_TRANSFER(REM_U/DIV_U/ADD) -> PF_WEAKEN -> non-trivial PF_JOIN([0,30], [1,40]) -> PF_DISCHARGE` x3) across `[0..15] x [1..15]` (`by bmc(256)`), proving preconditions and all 3 discharged obligations hold in `eval_semantics.dew`.
   - `t2_kcore_arith_select_bound_sound` & `t2_kcore_rel_trans_bound_sound` (`proof_check.dew`): execute `proof_check_tape_bound` end-to-end with real `pside` `POB_REQUIRES`/`POB_PROVE`/`POB_RETURNS` mini-tapes, `PF_ASSUME_PRE`, `PF_ARITH_TRANSFER`, `PF_JOIN` on `OP_SELECT`/`OP_PHI`, `PF_REL_INTRO`, and `PF_REL_TRANS`.
3. **Adversarial Forged-Tape Rejection:**
   - In-Dew proof block `proof "T2 kernel verdict soundness rejects forged proof tapes"` (`language_soundness.dew`, **12** forged-tape rejections verified under `--prove`).
   - Standalone adversarial test suite in `scripts/check_formal_verification.py` (`check_adversarial_tcb`, **60/60** valid and forged `PROOF_TAPE` cases exercising **all 15** non-OK `PCHK_ERR_*` codes `1..15` plus `PCHK_OK = 0`: malformed tape/fact shapes, bad `pf_op`, undefined/forward references, garbage unary `a2`, out-of-bounds & double-defined `dst`, bad `PF_CONST` on wrong value/non-const/float/`I64`/`Bool(2)`/`I8(255)`/non-canonical `U8(0x105)`/misaligned/`0xFFFF_FFFC` wraparound/scoped flags, tightened `PF_WEAKEN`, relational target swap & phase-tag forgery, non-covering & cross-row `PF_JOIN`, wrong-slot `OP_SELECT`, backedge & 3-predecessor `OP_PHI`, `U32_MAX`/tight/overflow/swapped/div-by-0/premise-flags/`TY_BOOL`-rty/`TY_BOOL`-arith/cyclic/signed-overflow `PF_ARITH_TRANSFER`, overlapping `PF_REL_INTRO`, irreflexive `x < x`, invalid `PF_REL_TRANS`, `PF_LOOP_INDUCT` & `PF_MEASURE_DEC` phase/kind forgery, witness-less/out-of-range/double `PF_DISCHARGE`, unverified `PF_ASSUME_PRE`, bound discharge mismatch, early-return + tail-fallthrough `POB_RETURNS`, `pside` length wraparound, witness mini-tape `OP_TRAP`, unclosed obligation, budget overflow, non-zero interval `aux_row` / bad flag bits, contradictory `PFACT_KNOWN_BITS`, and inverted intervals).

- **Covered fragment (`K_CORE`):** Self-contained linear proof derivations checked by `proof_check_tape_bound` (`err_out[4] == 1`) built from `PF_CONST`, `POB_REQUIRES`-verified `PF_ASSUME_PRE`, interval `PF_ARITH_TRANSFER` against `tape`, `PF_REL_INTRO`, `PF_WEAKEN`, `PF_JOIN` (same-row, `OP_SELECT`, acyclic 2-pred `OP_PHI`), `PF_REL_TRANS`, and `pchk_witness_entails_ob`-verified `PF_DISCHARGE`.
- **Excluded / conditioned fragment (`K_EXT` — see Assumption A1 below):** Producer-emitted certificate markers (`PF_IMPORT_CALL_FACT`, `PF_BRANCH_REFINE`, `PF_BMC_CERT`, `PF_POST_JOIN`, `PF_CASE_SPLIT`, `PF_LEMMA_INST`, `PF_ASSUME_USER`, `PF_LOOP_INDUCT`/`PF_MEASURE_DEC` base/step/bound premises, non-interval `PF_ARITH_TRANSFER` on `PFACT_REL_*`, and non-`K_CORE` `PF_ASSUME_PRE`/`PF_DISCHARGE`), which `proof_check_tape_bound` flags as `K_EXT` (`err_out[4] == 0`). Production `proof_driver.dew` synthesizes `K_CORE` derivations whenever a function falls inside the `K_CORE` scalar/interval/select/acyclic-phi/relational fragment (covering generic specializations and `guard`-split `unchecked` helpers via `MOD_INFO_GEN_FN_HEAD` + `pdrv_seed_guard_wrapper_facts`) and falls back to `K_EXT` for loops, BMC, calls, and array/enum predicates.

### T3. Lowering Refinement (Source Evaluation <-> SSA Tape Evaluation Simulation)

**Exact statement:**
Define the representation relation `t3_rep_rel(ty, src_bits, tape_bits)` (`language_soundness.dew`):
- For `Bool, U8, U16, U32, I32, U64, I64, F32, F64`: `tape_bits == src_bits` (exact bit identity).
- For narrow signed `I8, I16`: `tape_bits == eval_sign_extend_64(kind, src_bits) & U64_LOW32_MASK` (the 32-bit sign-extended representation produced by `wrap_int_value` in `scalar_types.dew`).

Then for the covered fragment, source-level evaluation in `eval_semantics.dew` (`eval_apply_binary`, `eval_negate_value`, `eval_cast_value`) and SSA tape-level evaluation (`wasm_operator`, `fold_typed`, `fp_fold`, `guard_failure`, `eval_is_div_overflow`, `eval_apply_ssa_binop`, `peval_apply_binop_typed`, and test-local SSA CFG stepper `t3_step_ssa_cfg_tape`) satisfy a simulation:

1. **Word & Full 8-Width Integer Binary Op Refinement (`t3_binop_lowering_refinement_word_ints`, `t3_peval_typed_binop_refinement_all_ints_{a,b}`):** For all 16 frontend integer/comparison operators (`+`, `-`, `*`, `/`, `%`, `&`, `|`, `^`, `<<`, `>>`, `==`, `!=`, `<`, `<=`, `>`, `>=`), across all 4 word integer types (`U32, I32, U64, I64`) via `eval_apply_ssa_binop(wasm_operator(op, ty), a, b)` AND across all 8 integer types (`U8, I8, U16, I16, U32, I32, U64, I64`) via `peval_apply_binop_typed(wasm_operator(op, ty), res_ty, ta, tb)` under `t3_rep_rel`, source and tape evaluation agree identically on both result bits and error/trap codes across 6 boundary pairs per `(op, ty)` (including shift counts `>= width`, `0`, `MIN`, and `-1/MAX`).
2. **Float & Bool Binary Op Refinement (`t3_binop_lowering_refinement_floats`, `t3_bool_eq_ne_refinement` in the T3 proof block):** For all 10 `F32`/`F64` arithmetic and comparison operators (`+`, `-`, `*`, `/`, `==`, `!=`, `<`, `<=`, `>`, `>=`) across 7 IEEE-754 sample pairs (including `+0.0`, `-0.0`, `1.0`, `-2.0`, subnormal, `+Inf`, `qNaN`, plus real frontend `fp_fold` parity with `.err == 0` on 3 sample pairs for all 6 comparisons) and `Bool` `==`/`!=` via real `wasm_operator`, source and SSA-tape evaluation agree identically.
3. **Exact Trap-Guard Refinement (`t3_div_rem_trap_guard_refinement` + `proof "T3 lowering refinement: ..."`):** Across all 12 integer types (`U8, I8, U16, I16, U32, I32, U64, I64, USize32, ISize32, USize64, ISize64`) and both `/` and `%`:
   - `OP_GUARD_ZERO` (`guard_failure`) traps **if and only if** `eval_apply_binary` returns `err == 10` (division/remainder by zero).
   - `OP_GUARD_DIV_OVERFLOW` (`guard_failure` on signed `/` and `eval_is_div_overflow`) traps **if and only if** the operation is signed `/` and `eval_apply_binary` returns `err == 11` (`MIN / -1`); when neither guard traps, `eval_apply_binary` returns `err == 0`.
   - Signed `MIN % -1` never triggers `OP_GUARD_DIV_OVERFLOW` and evaluates to `0` on both sides.
   - Non-overflowing 64-bit cases (`0x8000_0000i64 / 0xFFFF_FFFFi64`) match exactly, and `--opt=release --prove` preserves `OP_GUARD_DIV_OVERFLOW` (exit 70) for unconstrained `I8`, `I16`, `I32`, `I64`, `ISize`, and `i32_from_i8` `MIN / -1` (verified end-to-end in `scripts/check_formal_verification.py`).
4. **Constant-Folding & Algebraic Identity Refinement (`t3_fold_typed_refinement_all_ints`, `t3_algebraic_identities_refinement`):** Across all 16 integer/comparison ops and all 8 integer types (`U8..I64`), including shift-wrapping counts (`0`, `width - 1`, `width`), frontend constant folding `fold_typed(op, ty, ta, tb)` preserves `t3_rep_rel` with `eval_apply_binary` (accepting only defined traps `err == 10 || err == 11` on non-zero `err`), and frontend algebraic rewrites (`x & x`, `x | x`, `x - x`, `x ^ x`, reflexive comparisons, and neutral elements) preserve `eval_apply_binary`.
5. **Unary & Scalar Cast Refinement (`t3_unary_and_cast_lowering_refinement`):** Lowering unary `-x` to `0 - x` (`OP_I32_SUB`/`OP_I64_SUB`) and lowering scalar integer casts (`U8->U32`, `U32->U64`, `I32->I64`, `U64->U32`, `I64->I32`) agree bit-for-bit with `eval_negate_value` and `eval_cast_value` (`err == 0`).
6. **Multi-Step SSA CFG, Trap, & Guard-Elision Simulation (`t3_multistep_branch_simulation`, `t3_multistep_loop_simulation`, `t3_run_div_i32_ssa_tape`, `t3_guard_zero_elision_{universal,simulation}`, `t3_guard_bounds_elision_universal`, `t3_guard_div_ovf_elision_simulation`):** Executing `verify_ir`-shaped 32-bit int/bool SSA CFG tapes (`OP_PARAM`, `OP_CONST`, `OP_BLOCK` with pred counts, `OP_BRANCH`, `OP_EDGE`, `OP_EDGE_MOVE`, `OP_PHI`, `OP_GUARD_ZERO`, `OP_GUARD_DIV_OVERFLOW`, `OP_RETURN`, `OP_TOMBSTONE`) through the test-local minimal stepper `t3_step_ssa_cfg_tape` (strictly allowlisting `TY_VOID, TY_BOOL, TY_U32, TY_I32, TY_USIZE32, TY_ISIZE32`) agrees with source-level `eval_semantics.dew` stepping (with `.err == 0` checks) on branches (`x <= 63`), a parallel-phi-swap Fibonacci loop (`while a < n { (a, b) = (b, a + b) }`, `n <= 3`, 0–3 trips, with `mv_b1` ordered before `mv_a1` so non-parallel phi updates fail), 3 div/overflow trap cases (`(42, 0)` -> `10`, `(I32_MIN, -1)` -> `11`, `(42, 6)` -> `7`), and hand-constructed guarded-vs-elided Pass D simulation models certified by `proof_check_tape_bound` (`t3_guard_zero_elision_simulation`, `t3_guard_div_ovf_elision_simulation`). Evaluation exceeding the fuel budget (`PEVAL_DEFAULT_FUEL = 8192`, status `PEVAL_FUEL = 2`) fails closed as `[UNDECIDED]` rather than producing a spurious verdict.

- **Covered fragment:** All 16 frontend integer/comparison operators across all 8 integer types (`U8..I64` via `fold_typed` and `peval_apply_binop_typed`, plus word ints directly via `eval_apply_ssa_binop`), all 10 `F32`/`F64` arithmetic/comparison operators (and `fp_fold` on float comparisons), `Bool` `==`/`!=`, unary `-`, scalar integer casts, algebraic identities, exact `/` and `%` trap guards across all 12 integer types (`U8..I64`, `USize*`, `ISize*`), bounded multi-step 32-bit SSA CFG branches, parallel-phi loops, trap sequences, and guard-elision models.
- **Excluded fragment (explicitly outside T3 / `UNDECIDED`):** Direct standalone narrow-int opcodes in `eval_apply_ssa_binop` (narrow ops lower to 32-bit `OP_I32_*` plus masking/sign-extension, covered via `peval_apply_binop_typed`), `F16` SSA tape lowering, `**` lowering (expanded to loop/runtime helper), full frontend parser/lowering pass (`expr_emit.dew`/`control.dew`) or live `pbridge_optimize_function` symbolic simulation on arbitrary source text, heap/array/struct mutation and aliasing, SIMD/vectorized `VEC_PLAN` lowering, scoped `spawn`/`join` concurrency, `unsafe`/`freestanding` code, unbounded non-termination bisimulation (fuel-bounded only), and backend ISA emission past the SSA tape (SSA tape -> x86-64/AArch64/RV64/Wasm32 machine code).
- **Proof locations:** `self_host/20_midend/language_soundness.dew` (14 T3 lemmas + 1 T3 `proof` block, alongside 1 T1 bridge lemma + 2 T2 e2e lemmas + 1 T2 forgery `proof` block; 17 lemmas, 2 proof blocks, 45 `spec fn`s total) and `scripts/check_formal_verification.py` (unconstrained `I8`/`I16`/`I32`/`I64`/`ISize`/`i32_from_i8` div-overflow, `array.truncate`/alias, and R4 soundness regressions).

## 5. ASSUMPTIONS

### Code-Level `assume` Statements: **0 (none)**

There are **zero** `assume` statements anywhere in `self_host/` (all 99 modules, verified by `just check-self-host-prove` and `just check-formal-verify`), the verified CLI tools (all 90 files, verified by `just check-cli-prove` and `just check-formal-verify`), or `fixtures/formal/verified_suite.dew`. This invariant is enforced automatically by a Dew-lexer-faithful (non-nested `/* */`, `\n`/`\r`-terminated `//` and string/char literals) comment- and literal-stripping `\bassume\b` scanner.

### Explicit Proof-Scope & Trust-Boundary Assumptions

Although zero Dew `assume` statements are used, the overarching soundness argument relies on four explicitly bounded trust assumptions. Nothing below is hidden or claimed as proven without qualification:

- **A1. `K_EXT` Producer Certificates & Pass D Optimizer Binding (T2 boundary — `UNDECIDED` for full `K_CORE` coverage):**
  `proof_check_tape_bound` independently verifies every `K_CORE` inference step (`PF_CONST`, `POB_REQUIRES`-verified `PF_ASSUME_PRE`, interval `PF_ARITH_TRANSFER` against `tape`, `PF_REL_INTRO`, `PF_WEAKEN`, `PF_JOIN` on same-row/`OP_SELECT`/acyclic 2-pred `OP_PHI`, `PF_REL_TRANS`, and `pchk_witness_entails_ob`-verified `PF_DISCHARGE`) directly against the SSA tape, `pside`, and `eval_semantics.dew` with zero trust in the prover engine (`err_out[4] == 1`). However:
  1. For `K_EXT` steps (`PF_IMPORT_CALL_FACT`, `PF_BRANCH_REFINE`, `PF_BMC_CERT`, `PF_POST_JOIN`, `PF_CASE_SPLIT`, `PF_LEMMA_INST`, `PF_ASSUME_USER`, `PF_LOOP_INDUCT`/`PF_MEASURE_DEC` base/step/bound premises, non-interval `PF_ARITH_TRANSFER` on `PFACT_REL_*`, and non-`K_CORE` `PF_ASSUME_PRE`/`PF_DISCHARGE`), `proof_check_tape_bound` enforces structural well-formedness, `defined_buf` checks, and phase/anchor/flag matching while trusting the untrusted prover passes (`proof_abstract.dew`, `proof_induct.dew`, `proof_eval.dew`, `proof_jit.dew`) that generated those certificates (`err_out[4] == 0`).
  2. Pass D (`proof_opt_bridge.dew`) currently harvests/re-runs `proof_abstract.dew` for optimizer guard/bounds elision rather than consuming `proof_check_tape_bound`'s verified `fact_table` directly, and T3.9's guard-elision simulation models Pass D on hand-constructed tapes rather than symbolically simulating `pbridge_optimize_function`.
  Extending `K_CORE` replay to loops, calls, arrays/enums, and driving Pass D strictly from `proof_check_tape_bound`'s output are currently `UNDECIDED`.
- **A2. Bounded BMC Domain vs Unbounded Bit-Vector Quantification (T1, T2, T3):**
  Universal unbounded proofs hold for `t1_mask_{u8,u16,u32}_universal` (all `U64`), `t3_guard_{zero,bounds}_elision_universal` (all `U32`), and all 30 universal T2 unsigned/signed-interval and relational lemmas in `proof_check.dew` (all `U32`), and exhaustive finite BMC covers all 12 scalar kinds, all 17 binary ops, all 144 `(src_k, dst_k)` cast pairs (on 5 valid / 2 invalid sample values each), all 256 `U8` & `I8` values (for negation and widening casts), all 18 unsigned + signed `PF_ARITH_TRANSFER` opcodes, and all 16 frontend ops x 8 integer widths. However, for 16/32/64-bit/float nonlinear, bitwise, division, and constant-folding lemmas, Dew's current abstract domain (`proof_abstract.dew`) cannot discharge unbounded symbolic quantification over $2^{32}$ or $2^{64}$ bit-vectors; those lemmas are verified by `by bmc(N)` over representative boundary bit-vectors (`0, 1, 3, 7, MIN, -1/MAX, 42, max_pos` and IEEE-754 `+0.0, 1.0, -2.0, subnormal, +Inf, -0.0, qNaN`). Unbounded symbolic proofs over all $2^{64}$ inputs for nonlinear/float/bitwise ops are `UNDECIDED`.
- **A3. Self-Verification, Proof JIT, & Backend Lowering Boundary:**
  `--prove` executes lemmas and `proof` blocks via the compiled Dewdrop binary's `peval_run_fn_objs` (the authoritative judge backed by `eval_semantics.dew`) with differential cross-checking against gas-metered native `proof_jit.dew` (failing closed on any bit discrepancy; fast-sweep counterexamples are always confirmed by `peval` before reporting `[REFUTED]`), fixed-point verified across 3 bootstrap stages via `just self-host`. Consequently, `proof_check.dew`'s T2 lemmas are verified by Dewdrop itself rather than an external proof assistant (Lean/Coq/Rocq); `proof_check_tape` / `proof_check_tape_bound` always runs as AOT-compiled native code inside the compiler binary during Pass C (never dynamically JIT-compiled by `proof_jit.dew`). T3 proves source-to-SSA-tape refinement for the covered fragment only; SSA-tape-to-machine-code lowering across x86-64, AArch64, RV64, and Wasm32 is outside T3 (`UNDECIDED` formally) and checked empirically by `--verify-ir`, `--verify-clobber`, and 4-target differential fuzzing.
- **A4. Fuel-Bounded Multi-Step Simulation (T3):**
  Multi-step SSA CFG branch/loop simulation (`t3_multistep_branch_simulation`, `t3_multistep_loop_simulation`) is verified over bounded inputs (`x <= 63` for clamp; `n <= 3`, i.e. 0–3 parallel-phi Fibonacci loop trips) under fuel-bounded evaluation (`PEVAL_DEFAULT_FUEL = 8192`; `PEVAL_FUEL = 2` fails closed as `[UNDECIDED]`). Unbounded divergence bisimulation for arbitrary non-terminating loops is `UNDECIDED`.
