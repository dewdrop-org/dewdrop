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
5. **Kernel-certified facts flow downstream to the optimizer (`proof_opt_bridge.dew`):** After `proof_check_tape_certify` passes 100%, strictly kernel-verified real SSA facts (`out_err[6..]`, excluding synthetic obligation placeholders and user `assume` facts) are saved into `proof_facts` (`proof_facts_save`) and consumed directly by Pass D (`pbridge_apply_kfacts_to_tape` in `proof_opt_bridge.dew`, with zero re-execution of untrusted `proof_abstract.dew`) whenever optimization is enabled (`(debug_profile & 4) == 0`):
   - Hoisted `requires` flow **out** to call sites as obligations and **in** to callee bodies as kernel-verified `PF_ASSUME_PRE` parameter facts (`PFACT_UINTERVAL`, `PFACT_SINTERVAL`, `PFACT_IDX_LT_LEN`, `PFACT_ARR_MIN_LEN`).
   - Verified callee return summaries (`PFACT_SCOPE_RETURN`: scalar intervals and conditional enum payload facts `PFACT_TAG_IDX_LT_LEN` for tags `0..7`) are appended into the caller's `pside` contract table (`pside[3]`) and imported onto callers' `OP_CALL` / payload `OP_OBJECT_LOAD` rows via kernel-checked `K_CORE` `PF_IMPORT_CALL_FACT`.
   - Pass D (`pbridge_apply_kfacts_to_tape`) drives in-place `OP_GUARD_ZERO`, `OP_GUARD_DIV_OVERFLOW`, `OP_GUARD_TRUE`, `OP_GUARD_BOUNDS`, array-bounds (`RUNTIME_SVC_PROVEN_BOUNDS_BIT`), and non-loop constant-comparison elision strictly from kernel-certified `kfacts` (invalidating array-bounds elision via `pchk_arr_shrunk_in_range` + `pabs_collect_len_mutated_mod` whenever `SVC_ARRAY_TRUNCATE`, `OP_ARRAY_PUSH*`, or a mutating callee/view can shrink the array's length, and keeping `OP_DEBUG` rows untouched in-place).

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

Run the self-hosted compiler proof gate directly, verify the independent Lean 4 universal proof suite, or run both via Tier 0:

```sh
just check-self-host-prove
just check-lean-proofs
just check-formal-verify
```

## 4. Overarching Language Soundness Theorems (T1, T2, T3)

All three overarching soundness theorems are verified at **two independent layers**:
1. **In-Dew executable proofs (`--prove`):** Written directly in Dew against the **single shared executable semantics** in `self_host/00_schema/eval_semantics.dew` (**134 lemmas**: **72 universal symbolic** + **62 finite/exhaustive BMC**, **8 `proof` blocks**, zero `assume` statements), checked automatically by `just check-self-host-prove` and `just check-formal-verify`. No second independent Dew interpreter exists.
2. **Independent External Lean 4.37.1 Universal Proof Suite (`proofs/lean/`, `just check-lean-proofs`):** **57 machine-checked universal theorems** (**26 pure-kernel** + **31 LRAT-verified `bv_decide`**) across `EvalSemantics.lean`, `ProofCheck.lean`, `LoweringRefinement.lean`, and `AxiomCheck.lean`, verified with **0 `sorry`**, **0 custom axioms**, and Lean's independent kernel checker **`leanchecker`**, closing universal $2^{64}$ bit-vector quantification (A2), breaking circular self-trust of `proof_check.dew` (A3), and proving unbounded loop & divergence bisimulation (A4).

### T1. Core Language Type Soundness (Progress + Preservation)

**Exact statement:**
For every concrete scalar type `k` satisfying `core_is_concrete_kind(k)` (`Bool, U8, I8, U16, I16, U32, I32, U64, I64, F16, F32, F64`) and well-typed canonical values `v1, v2` (`core_val_has_type(v, k)` — i.e., `v.err == 0 && v.kind == k && core_bits_canonical(k, v.bits)`):

1. **Outcome & Type Partition + Universal Mask/Cast Bounds (`t1_outcome_partition`, `t1_kind_partition`, `t1_sample_bits_canonical`, `t1_mask_{u8,u16,u32}_universal`, `t1_cast_{u8_to_u32,u8_to_u64,u16_to_u32,u16_to_u64,u32_to_u64,u32_narrow_u8,u32_narrow_u16,u64_narrow_u32,i8_to_i32,i16_to_i32}_universal`; Lean 4 `t1_outcome_partition_universal`, `t1_maskInt_canonical`, `t1_cast_{i8,i16}_to_i32_bounds`):** Every scalar `EvalValue` outcome partitions pairwise-disjointly and exhaustively into normal value (`err == 0`), defined runtime trap (`core_is_runtime_trap(err)` iff `err == 10` div/rem-by-zero, `err == 11` signed `MIN / -1` overflow, or `err == 12` signed `**` negative exponent), or stuck type/encoding error (`core_is_stuck_error(err)` iff `err != 0 && !core_is_runtime_trap(err)`). All masking and integer widening/narrowing casts preserve canonical bit-widths **universally** over all $2^{64}$ inputs.
2. **Binary Operator Progress, Preservation, and Exact Trap Laws (`t1_binop_progress_and_preservation_{regular,min_edge,max_edge,extra_edge}`, `t1_binop_ill_typed_rejected`, `t1_binop_kind_mismatch_rejected`; Lean 4 `t1_evalBinOp_never_stuck`, `t1_evalBinOp_preserves_canonical`, `t1_div_exact_trap_law`, `t1_signed_rem_min_neg1_ok`):** If `core_binop_well_typed(sym, lhs_k, rhs_k)` holds, then `r = eval_apply_binary(sym, v1, v2)` **never gets stuck** (`!core_is_stuck_error(r.err)`). Moreover:
   - `r` traps (`core_is_runtime_trap(r.err)`) **if and only if** `core_binop_must_trap(sym, k, v1.bits, v2.bits) != 0` (returning `10` for integer `/` or `%` with `v2.bits == 0`; `11` for signed integer `/` with `v1 == MIN && v2 == -1`; `12` for signed integer `**` with `v2 < 0`; `0` for signed integer `MIN % -1`, which evaluates to `0`, and for all floats).
   - Otherwise `r` produces a normal value preserving the static result type (`core_val_has_type(r, core_binop_result_kind(sym, k))`), proven both in Dew and universally over all $2^{64} \times 2^{64}$ inputs across all 8 integer widths × 16 ops in Lean 4.
   - Conversely, ill-typed operator/kind pairs, mismatched operand kinds, and incoming operand errors are rejected (`r.err != 0`).
3. **Unary Negation Progress & Preservation (`t1_unop_neg_progress_and_preservation`, `t1_i8_neg_and_cast_exhaustive`; Lean 4 `t1_evalNeg_preserves_canonical`):** If `core_unop_neg_well_typed(k)` holds, `r = eval_negate_value(k, v.bits)` never traps and never gets stuck, preserving canonical typing.
4. **Scalar Cast Progress & Preservation (`t1_cast_progress_and_preservation`, `t1_i8_neg_and_cast_exhaustive`; Lean 4 `t1_evalCast_preserves_canonical`):** Valid integer/float casts never trap and never get stuck, preserving canonical typing across all 64 integer width pairs universally in Lean 4 and all 12×12 scalar pairs + single-rounded `U64`/`I64 -> F32` in Dew.
5. **Compiler-to-Semantics Type Bridge (`t1_compiler_to_semantics_type_bridge` in `language_soundness.dew`):** Across `ty <= 19`, every compiler scalar type maps via `eval_kind_from_ty(ty)` into `core_is_concrete_kind` preserving signedness, int/float class, exact `F32`/`F64` identity, `Bool`, and exact bit width.
6. **Extended Memory-Safety & Language-Primitive Soundness (`T1.M` & `T1.X` in `eval_semantics.dew`, proof-only `spec fn`/`lemma`/`proof` with zero bytes emitted when `--prove` is off; plus universal Lean 4 proofs in `Dewdrop/EvalSemantics.lean`):** Extends the single shared `eval_semantics.dew` model with deterministic runtime traps `13..17` (`13` stale/invalid handle, `14` array/arena bounds, `15` struct field / enum tag mismatch, `16` recursion depth / scratch or arena exhaustion, `17` invalid float-to-int cast):
   - **M1 Checked Handles `&T` / `&Array<T>` (`t1_handle_reclaim_gen_distinct_universal`, `t1_handle_liveness_and_lifo_reclaim_sound`; Lean 4 `t1_m1_{nextGen_distinct_and_nonzero,alloc_deref_ok,reclaim_sound,aba_non_aliasing}`):** Generational handle `(slot, gen)` allocation in a bounded LIFO scratch region, live deref/store preservation, deterministic trap `13` on reclaimed, ABA-reused, out-of-bounds, or generation-0 handles (proven universally for arbitrary `maxSlots` and all $2^{32}-1$ non-zero generations in Lean 4!), and trap `16` on slot exhaustion.
   - **M2 Bounds-Checked `Array<T>` & Length Mutation (`t1_array_truncate_invalidates_tail_universal`, `t1_array_bounds_and_mutation_sound`; Lean 4 `t1_m2_arr_{get_exact_bounds,truncate_sound}`):** Checked `&Array<T>` `reserve`, `push`, `get`, `set`, and `truncate` preserving `len <= cap <= max_cap`, trapping `14` iff out of bounds, invalidating tail indices after `truncate`, and trapping `13` after scratch reclaim.
   - **M3 `struct` & `enum` Tag/Payload `match` Soundness (`t1_struct_and_enum_match_sound`, `t1_mem_edge_traps_ok`; Lean 4 `t1_m3_enum_match_sound`):** Struct field-offset non-interference, tagged-union construction (`tag < n_variants`), exact `match` dispatch preserving payload types, and trap `15` on out-of-range fields/tags or mismatched arm loads.
   - **M4 Call Frames & Bounded Recursion Depth (`t1_recursion_depth_guard_universal`, `t1_call_frame_and_recursion_depth_sound`; Lean 4 `t1_m4_recursion_depth_guard`):** Call entry/exit with saved scratch marks, LIFO callee-frame handle reclamation preserving caller handles, and trap `16` when `cur_depth >= max_depth`.
   - **M5 Checked & Saturating `Float -> Int` (`F64 -> I32`) Casts (`t1_f64_to_i32_cast_sound`, `t1_ext_edge_cases_ok`; Lean 4 `t1_f64_to_i32_{checked,sat}_sound`):** Bit-level IEEE-754 F64 extraction trapping `17` on NaN/±Inf/out-of-range and producing canonical 32-bit `I32` on all in-range floats (proven universally over all $2^{64}$ F64 bit patterns in Lean 4!), with total saturating cast agreement.
   - **M6 Recursive Immutable 256-Node Arena (`t1_arena_acyclic_child_strictly_smaller_universal`, `t1_recursive_arena_immutability_and_bounds_sound`; Lean 4 `t1_m6_arena_immutability`):** Bounded append-only arena trapping `16` on exhaustion and `14` on invalid handles, preserving strict immutability of prior nodes and DAG acyclicity (`child < id`).
   - **M7 128-Bit SIMD Lane-Wise Operations (`t1_simd_u32x4_lane_sound`, `t1_ext_edge_cases_ok`):** 4-lane `U32x4`/`I32x4` elementwise execution preserving lane independence, canonical lane widths, and deterministic trap propagation (`10` on lane div-by-zero).
   - **M8 Scoped `spawn` / `join` Task Isolation (`t1_spawn_disjoint_ranges_universal`, `t1_scoped_spawn_join_isolation_sound`; Lean 4 `t1_m8_spawn_disjoint_ranges`):** Disjoint child scratch sub-regions guarantee non-aliasing between parent and spawned tasks, and scoped `join` reclaims child handles (trap `13`) while keeping parent handles live.

- **Covered fragment:** All 12 concrete scalar kinds (`Bool, U8..I64, F16, F32, F64`), all 17 binary operators, unary `-`, all valid scalar casts + bit-level checked/saturating `F64 -> I32`, and operational models M1–M8 (checked handles, bounds-checked arrays, `struct`/`enum` `match`, call frames/recursion depth, immutable recursive arena, 128-bit SIMD lanes, and scoped `spawn`/`join`).
- **Excluded fragment (explicitly outside T1 / `UNDECIDED`):** `Unit`, unsuffixed `Literal`/`NegLit` before type resolution, IEEE-754 transcendental library routines, OS/FFI `extern` runtime calls, and `unsafe`/`freestanding` raw pointer arithmetic.
- **Proof locations:** `self_host/00_schema/eval_semantics.dew` (**43 lemmas**: 18 universal symbolic + 25 BMC, 4 `proof` blocks), `self_host/20_midend/language_soundness.dew` (`t1_compiler_to_semantics_type_bridge`), and `proofs/lean/Dewdrop/EvalSemantics.lean` (**22 audited universal Lean 4 theorems**, `leanchecker` verified).

### T2. Kernel Verdict Soundness

**Exact statement:**
Let `proof_check_tape(pt, ft, n_obligations, tape, err_out)`, `proof_check_tape_bound(pt, ft, n_obligations, tape, pside, err_out)`, and `proof_check_tape_certify(pt, ft, n_obligations, tape, pside, out_err)` be the trusted linear, non-recursive $O(\text{steps})$ kernel in `self_host/20_midend/proof_check.dew`.

1. **Per-Rule Semantic Soundness (`proof_check.dew`, 59 lemmas: 47 universal symbolic + 12 BMC, 1 proof block; plus independent Lean 4 proof in `proofs/lean/Dewdrop/ProofCheck.lean`, 23 audited universal theorems):** Every `K_CORE` kernel inference rule preserves semantic truth in `eval_semantics.dew`:
   - `PF_CONST` (`pchk_valid_const`): verifies wrap-safe bounds/alignment, `OP_CONST`, canonical integer/bool scalar types, and exact singleton equality.
   - `PF_ASSUME_PRE` (`pchk_valid_kcore_param_pre` + `pchk_valid_kcore_arr_param_pre`): verifies `POB_REQUIRES`-backed scalar and array (`PFACT_IDX_LT_LEN`, `PFACT_ARR_MIN_LEN`) preconditions against `pside` and shrink checks.
   - `PF_BRANCH_REFINE` (`pchk_valid_branch_refine`, `PCHK_ERR_BAD_BRANCH = 16`): independently verifies `a2 = br_row | (br_truth << 31)` against `OP_BRANCH`, single-predecessor forward target blocks, and block-scoped Bool, interval, relational, and array-bounds refinements (with `pchk_arr_shrunk_in_range` shrink invalidation).
   - `PF_LOOP_INDUCT` & `PF_MEASURE_DEC` (`pchk_valid_kcore_loop_induct`, `pchk_valid_kcore_measure_dec`): independently verifies **both 32-bit AND 64-bit** (`TY_U32`/`TY_USIZE32`/`TY_U64`/`TY_USIZE64`) unsigned inductive upper bounds and strictly decreasing countdown/difference measures directly against `tape` (`OP_PHI`, preheader/backedge `OP_EDGE_MOVE`, header guard) and `pside` (`POB_INVARIANT`/`POB_DECREASES`), hard-rejecting forged claims with `PCHK_ERR_BAD_INDUCT` / `PCHK_ERR_BAD_MEASURE`.
   - `PF_IMPORT_CALL_FACT` (`pchk_valid_import_call_fact`, `PCHK_ERR_BAD_CALL = 17`): verifies scalar return intervals AND conditional enum payload `PFACT_IDX_LT_LEN` facts directly against `OP_CALL` arguments, tag-branch guards, shrink checks, and verified trailing `PFACT_SCOPE_RETURN` contracts at `pside[3]`.
   - `PF_WEAKEN`, `PF_JOIN`, `PF_CASE_SPLIT`, & `PF_POST_JOIN`: universally verified interval/known-bits/relational weakening and hulls, including `K_CORE` `OP_SELECT`/2-pred `OP_PHI` joins, `PF_CASE_SPLIT` (merging complementary `yes_blk`/`no_blk` facts of a dominating `OP_BRANCH` into a global hull), and `PF_POST_JOIN` (merging exhaustive 2-return function intervals into `PFACT_SCOPE_RETURN`).
   - `PF_REL_INTRO` & `PF_REL_TRANS`: universally verified in Dew and Lean 4 across all 9 transitive combinations of `<`, `<=`, `=`.
   - `PF_ARITH_TRANSFER`: universally verified over all $2^{32}$ / $2^{64}$ inputs in Lean 4 (`t2_bitmaskCover32_ge`, `t2_arith_*_sound`, `t2_rel_arith{32,64}_sound`) and in Dew for all 18 unsigned + signed 32-bit interval ops PLUS `K_CORE` **relational `PF_ARITH_TRANSFER`** (`&`, `|`, `>>`, `/`, `%`, `-` producing `PFACT_REL_LE`/`PFACT_REL_LT` for 32-bit and 64-bit unsigned rows).
   - `PF_DISCHARGE`, `pchk_witness_entails_ob`, & `proof_check_tape_certify`: verifies single-assignment, obligation bounds, semantic witness entailment, and exports strictly kernel-certified facts into `out_err[6..]` ONLY after replay passes 100%.
2. **Independent Arbitrary-Length Replay Soundness (Lean 4 `t2_kcore_replay_sound`):** Proven in `proofs/lean/Dewdrop/ProofCheck.lean` by structural induction over arbitrary-length proof tapes (`List KStep`) and checked by `leanchecker`, proving that no forged `K_CORE` tape of any length can derive a false fact.
3. **End-to-End Verdict Soundness & Adversarial Forged-Tape Rejection:**
   - In-Dew `t2_kernel_verdict_implies_semantic_truth`, `t2_param_arith_join_verdict_sound`, `t2_kcore_{arith_select,rel_trans,branch_refine_clamp}_bound_sound`, and 12 in-Dew forged-tape proofs.
   - Standalone adversarial TCB test suite in `scripts/check_formal_verification.py` (`check_adversarial_tcb`): **101/101** valid and forged `PROOF_TAPE` cases exercising **all 17** non-OK `PCHK_ERR_*` codes `1..17` plus `PCHK_OK = 0` (including relational `PF_ARITH_TRANSFER`, 64-bit `PF_LOOP_INDUCT`/`PF_MEASURE_DEC`, `PF_CASE_SPLIT`, `PF_POST_JOIN`, `PF_BRANCH_REFINE`, `PF_IMPORT_CALL_FACT`, and array-shrink forgery tests).

- **Covered fragment (`K_CORE`):** Self-contained linear proof derivations checked by `proof_check_tape_bound` / `proof_check_tape_certify` (`err_out[4] == 1`) built from `PF_CONST`, `POB_REQUIRES`-verified `PF_ASSUME_PRE`, `PF_BRANCH_REFINE`, 32/64-bit `PF_LOOP_INDUCT` & `PF_MEASURE_DEC`, `PF_IMPORT_CALL_FACT`, interval & relational `PF_ARITH_TRANSFER`, `PF_REL_INTRO`, `PF_WEAKEN`, `PF_JOIN`, `PF_CASE_SPLIT`, `PF_POST_JOIN`, `PF_REL_TRANS`, and `pchk_witness_entails_ob`-verified `PF_DISCHARGE`.
- **Excluded / conditioned fragment (`K_EXT` — see Assumption A1 below):** Producer-only certificate markers (`PF_BMC_CERT`, `PF_LEMMA_INST`, `PF_ASSUME_USER`, and non-standard/nonlinear loop or obligation shapes outside the `K_CORE` subset), which `proof_check_tape_bound` explicitly flags as `K_EXT` (`err_out[4] == 0`).

### T3. Lowering Refinement (Source Evaluation <-> SSA Tape <-> 4-ISA Backend Simulation)

**Exact statement:**
Define the representation relation `t3_rep_rel(ty, src_bits, tape_bits)` (`language_soundness.dew` & Lean 4 `LoweringRefinement.repRel`):
- For `Bool, U8, U16, U32, I32, U64, I64, F32, F64`: `tape_bits == src_bits`.
- For narrow signed `I8, I16`: `tape_bits == eval_sign_extend_64(kind, src_bits) & U64_LOW32_MASK`.

Then source-level evaluation in `eval_semantics.dew`, SSA tape evaluation (`wasm_operator`, `fold_typed`, `fp_fold`, `guard_failure`, `eval_is_div_overflow`, `eval_apply_ssa_binop`, `peval_apply_binop_typed`, real Pass D `pbridge_apply_kfacts_to_tape`, `t3_step_ssa_cfg_tape`), and target-ISA scalar register models satisfy:

1. **Word & Full 8-Width Integer Binary Op Refinement (`t3_binop_lowering_refinement_word_ints`, `t3_peval_typed_binop_refinement_all_ints_{a,b}`; Lean 4 `t3_rep_rel_binop_universal`):** Exact bit and trap-code parity across all 16 operators × all 8 integer widths, proven universally over all $2^{64} \times 2^{64}$ inputs in Lean 4.
2. **Float, `F16`, & Bool Refinement (`t3_binop_lowering_refinement_floats`, `t3_bool_eq_ne_refinement`, `T3.11` `t3_f16_roundtrip_all_exponents_and_signs`):** Exact parity across `F32`/`F64` arithmetic/comparisons (`fp_fold`), `Bool` `==`/`!=`, and `F16 <-> F64` round-trip lowering across all 64 exponent/sign classes (normals, subnormals, `±0.0`, `±Inf`, quiet-NaN sign preservation).
3. **Exact Trap-Guard Refinement (`t3_div_rem_trap_guard_refinement`; Lean 4 `t1_div_exact_trap_law`):** Exact biconditional parity for `OP_GUARD_ZERO` (`err == 10`) and `OP_GUARD_DIV_OVERFLOW` (`err == 11`, signed `/` only; `MIN % -1 == 0`) across all 12 integer types.
4. **Constant-Folding, Algebraic Identities, Unary `-`, Casts, & `**` Exponentiation (`t3_fold_typed_refinement_all_ints`, `t3_algebraic_identities_refinement`, `t3_unary_and_cast_lowering_refinement`, `T3.12` `t3_pow_u32_{ssa_loop,squaring_chain}_refinement`; Lean 4 `t3_alg_identities_64`, `t3_unary_neg_refines_sub_zero`, `t3_pow_sq_loop_refines_spec`):** Universal algebraic identities, `-x = 0 - x`, and binary-exponentiation `**` loop refinement for all `a : BitVec 32, e : Nat`.
5. **Real Pass D Kernel-Bound Guard-Elision & Multi-Step SSA CFG Simulation (`T3.9`, `t3_multistep_{branch,loop}_simulation`; Lean 4 `t3_passD_guard_{zero,div_ovf,bounds}_elision_sound`):** Invokes the real production `proof_check_tape_certify` -> pure-Dew `pbridge_apply_kfacts_to_tape` pipeline directly in Dew (driving `verified_suite.dew` to **`guard.zero=1->0, guard.bounds=3->0`** with `OP_DEBUG` byte-identity and `SVC_ARRAY_TRUNCATE` shrink invalidation), and proves universal Pass D elision soundness in Lean 4 directly from `ProofCheck.KFact.holds`.
6. **Unbounded Loop & Divergence Bisimulation (Lean 4 `a4_unbounded_loop_lockstep`, `a4_terminating_loop_exact_equivalence`, `a4_diverging_loop_exact_equivalence`):** Proves by universal induction on $k \in \mathbb{N}$ (zero fuel cap!) that lowered SSA CFG loops simulate source `while` loops in exact lockstep for **both terminating loops (identical return value) and non-terminating diverging loops (exact preservation of divergence)**.
7. **Extended Memory-Safety, 4-Lane `VEC_PLAN` SIMD, & 4-ISA Scalar Backend Lowering Refinement (`T3.10`, `T3.13` `t3_vec_plan_4lane_refinement`, `T3.14` `t3_4isa_scalar_backend_refinement`; Lean 4 `t3_vec_plan_4lane_universal`, `t3_4isa_scalar_refinement_universal`):** Verifies checked handles, bounds-checked arrays + `truncate`, enum `match`, call-depth guards, 4-lane `U32x4` SIMD vectorization parity, and universal bit-exact 64-bit register-projection refinement across all 4 Dewdrop target ISAs (`x86_64` & `aarch64` 32-bit zero-extension, `riscv64` W-op sign-extension, and `wasm32`).

- **Proof locations:** `self_host/20_midend/language_soundness.dew` (**32 lemmas**: 7 universal symbolic + 25 BMC, 3 `proof` blocks), `proofs/lean/Dewdrop/LoweringRefinement.lean` (**12 audited universal Lean 4 theorems**, `leanchecker` verified), and `scripts/check_formal_verification.py`.

## 5. ASSUMPTIONS

### Code-Level `assume` Statements: **0 (none)**

There are **zero** `assume` statements anywhere in `self_host/` (all 99 modules, verified by `just check-self-host-prove` and `just check-formal-verify`), the verified CLI tools (all 90 files, verified by `just check-cli-prove` and `just check-formal-verify`), or `fixtures/formal/verified_suite.dew`, and **zero `sorry`** / **zero custom `axiom`** declarations anywhere in `proofs/lean/` (verified by `just check-lean-proofs` via `leanchecker` + `#print axioms`).

### Explicit Proof-Scope & Trust-Boundary Audit (A1–A4)

- **A1. `K_EXT` Producer Certificates vs `K_CORE` Kernel Binding (Pass D & core rules CLOSED; producer-only `K_EXT` markers `UNDECIDED`):**
  - **Closed:**
    1. Pass D (`proof_opt_bridge.dew`) is **100% kernel-bound**: `pbridge_optimize_tape` consumes strictly `proof_check_tape_certify` output (`out_err[6..]`) via pure-Dew `pbridge_apply_kfacts_to_tape` (zero re-execution of untrusted `proof_abstract.dew`), driving `verified_suite.dew` to `guard.zero=1->0, guard.bounds=3->0` with post-birth shrink invalidation and `OP_DEBUG` byte-identity.
    2. `proof_check_tape_bound` / `proof_check_tape_certify` independently replay and certify in `K_CORE` (`err_out[4] == 1`): `PF_CONST`, `POB_REQUIRES`-verified `PF_ASSUME_PRE`, `PF_BRANCH_REFINE`, **32-bit & 64-bit** `PF_LOOP_INDUCT` & `PF_MEASURE_DEC`, `PF_IMPORT_CALL_FACT` (scalar + conditional enum payload contracts), interval & **relational** `PF_ARITH_TRANSFER`, `PF_REL_INTRO`, `PF_WEAKEN`, `PF_JOIN`, `PF_CASE_SPLIT`, `PF_POST_JOIN`, `PF_REL_TRANS`, and `pchk_witness_entails_ob`-verified `PF_DISCHARGE`, backed by **101/101** adversarial forged-tape tests across all **17** `PCHK_ERR_*` codes.
  - **Remaining `UNDECIDED`:** Producer-only `K_EXT` markers (`PF_BMC_CERT`, `PF_LEMMA_INST`, `PF_ASSUME_USER`, and non-standard/nonlinear loop or obligation shapes outside the `K_CORE` subset) enforce structural well-formedness while trusting the untrusted producer passes (`err_out[4] == 0`).
- **A2. Universal Bit-Vector & Unbounded Domain Quantification (CLOSED in Lean 4 + expanded to 72 universal Dew lemmas):**
  - **Closed:** All core T1 scalar operations (8 integer widths × 16 ops × $2^{64}$ inputs, exact div/overflow trap laws, all 64 cast pairs, bit-level checked/saturating `F64 -> I32`), M1–M8 memory-safety state machines (arbitrary capacities, generations, indices, depths), T2 `bitmaskCover32` & all 32/64-bit unsigned/signed/relational `PF_ARITH_TRANSFER` rules, and T3 `t3_rep_rel` / algebraic identities / `**` binary-squaring / Pass D guard elision / 4-lane SIMD / 4-ISA scalar lowering are now proven **universally** with zero BMC sampling in `proofs/lean/` (**57 audited Lean 4 theorems**, `leanchecker` verified, `just check-lean-proofs`) alongside **72 universal symbolic Dew lemmas** (`eval_semantics.dew`: 18, `proof_check.dew`: 47, `language_soundness.dew`: 7).
  - **Remaining `UNDECIDED`:** Unbounded IEEE-754 floating-point arithmetic rounding properties beyond `F64 -> I32` and `F16` round-trip classes (e.g., arbitrary `F32`/`F64` arithmetic rounding and transcendentals).
- **A3. External Independent Proof Assistant & Model-to-Implementation Boundary (Circular self-trust & core 4-ISA register semantics CLOSED in Lean 4; full Dew-source-to-Lean extraction & full backend codegen `UNDECIDED`):**
  - **Closed:** `proof_check.dew`'s `K_CORE` kernel soundness (`t2_kcore_replay_sound`), `eval_semantics.dew`'s T1 soundness, and T3/Pass D/4-ISA scalar register refinement (`t3_4isa_scalar_refinement_universal`) are now independently machine-checked outside Dewdrop in **Lean 4.37.1** and audited by **`leanchecker`** + `#print axioms` (`26 pure-kernel + 31 LRAT-verified bv_decide`, 0 `sorry`, 0 custom axioms). In Dew itself, every `self_host/` proof runs 100% under authoritative `peval` + differential JIT cross-checking, and `proof_check_tape*` always executes as AOT-compiled native code (never JIT'd).
  - **Remaining `UNDECIDED`:** Mechanical equivalence / verified extraction between the ~45,000-line Dew compiler implementation (`expr_emit.dew`, `control.dew`, full native register allocators, SIMD/FP16 emitters, and ELF/PE/Mach-O object linkers) and the mathematical models in `proofs/lean/` is not mechanically proven; those compiler layers are verified empirically by 3-stage fixed-point bootstrap (`just self-host`), `--verify-ir`, `--verify-clobber`, and 4-target differential fuzzing.
- **A4. Unbounded Loop & Divergence Bisimulation (CLOSED in Lean 4):**
  - **Closed:** `a4_unbounded_loop_lockstep`, `a4_terminating_loop_exact_equivalence`, and `a4_diverging_loop_exact_equivalence` in `proofs/lean/Dewdrop/LoweringRefinement.lean` (pure kernel axioms only: `propext`, `Classical.choice`; zero `bv_decide`, zero `sorry`) prove unbounded $k$-step lockstep bisimulation ($\forall k \in \mathbb{N}$) between source `while` loops and lowered SSA CFG loop tapes for **both terminating and non-terminating diverging loops**, removing the fuel-bounded-only limitation of Dew's `PEVAL_DEFAULT_FUEL = 8192` evaluator.
