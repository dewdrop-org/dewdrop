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
   - Proof expressions: `forall(i: T in lo..hi, cond)`, `old(expr)`, `by bmc(N)` (and parser-recognized `by split(...)` hints).
3. **Zero AST & side-table extraction:** Proof statements lower directly to temporary SSA rows (`OP_PROOF_FIRST..OP_PROOF_LAST`, `630..639`) only under `--prove`, then `normalize_tape_with_debug` strips every `OP_PROOF_*` row into a parallel per-function `proof_side` side-table (`self_host/00_schema/proof_tape.dew`), keeping the executable SSA tape `OP_DEBUG`-invariant and backend-agnostic.
4. **Trusted linear kernel (`proof_check.dew`):** Verification splits untrusted proof synthesis and execution (`proof_driver.dew`, `proof_abstract.dew`, `proof_induct.dew`, `proof_eval.dew`, shared `eval_semantics.dew`, and sandboxed W^X native `proof_jit.dew`) from a small, non-recursive, $O(\text{steps})$ linear checker (`proof_check.dew`) that replays flat 4-word `PROOF_TAPE` rows `[pf_op, dst_fact, a1, a2]`. Any unclosed obligation aborts compilation before emission with exit code `4`.
5. **Verified facts flow downstream to the optimizer (`proof_opt_bridge.dew`):** After `proof_check` passes, verified facts are committed into Dewdrop's compiler fact tables (`GUARD_ENTRY_FACTS`, `RF_REC_*`, `proof_facts`) whenever optimization is enabled:
   - Hoisted `requires` flow **out** to call sites as obligations and **in** to callee bodies as parameter facts.
   - Hoisted `returns(t => ...)` flow **out** of callees onto every caller's `OP_CALL` SSA node (intervals, signed bounds, known-bits, array lengths, `ret < param.length`, enum tag & payload bounds).
   - Verified `invariant` / `prove` / `proof` / `assume` facts feed `ssa_analysis`, `native_ssa_opt`, `vec_loop_plan`, and runtime guard/bounds/div-zero elision.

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

1. **Outcome & Type Partition (`t1_outcome_partition`, `t1_kind_partition`, `t1_mask_u8_universal`, `t1_mask_u16_universal`, `t1_mask_u32_universal`):** Every `EvalValue` outcome partitions pairwise-disjointly and exhaustively into normal value (`err == 0`), defined runtime trap (`core_is_runtime_trap(err)` iff `err == 10` div/rem-by-zero, `err == 11` signed `MIN / -1` overflow, or `err == 12` signed `**` negative exponent), or stuck type/encoding error (`core_is_stuck_error(err)` iff `err != 0 && !core_is_runtime_trap(err)`). All `U8`/`U16`/`U32` integer masking (`eval_mask_u8`, `eval_mask_u16`, `eval_mask_u32`, delegated to by `eval_mask_int`) produces canonical bit widths **universally** over all `U64`.
2. **Binary Operator Progress, Preservation, and Exact Trap Laws (`t1_binop_progress_and_preservation_{regular,min_edge,max_edge,extra_edge}`, `t1_binop_ill_typed_rejected`, `t1_binop_kind_mismatch_rejected`):** If `core_binop_well_typed(sym, k)` holds, then `r = eval_apply_binary(sym, v1, v2)` **never gets stuck** (`!core_is_stuck_error(r.err)`). Moreover:
   - `r` traps (`core_is_runtime_trap(r.err)`) **if and only if** `core_binop_must_trap(sym, k, v1.bits, v2.bits)` (specifically: integer `/` or `%` with `v2.bits == 0` yields `err == 10`; signed integer `/` with `v1 == MIN && v2 == -1` yields `err == 11`; signed integer `**` with `v2 < 0` yields `err == 12`; signed integer `MIN % -1` does **not** trap and evaluates to `0`; floats never trap).
   - Otherwise `r` produces a normal value preserving the static result type (`core_val_has_type(r, core_binop_result_kind(sym, k))`).
   - Conversely, ill-typed operator/kind pairs, mismatched operand kinds (`k1 != k2`), and incoming operand errors (`v.err != 0`) are rejected (`r.err != 0`).
3. **Unary Negation Progress & Preservation (`t1_unop_neg_progress_and_preservation`, `t1_i8_neg_and_cast_exhaustive`):** If `core_unop_neg_well_typed(k)` holds, then `r = eval_negate_value(k, v.bits)` never traps and never gets stuck, and satisfies `core_val_has_type(r, k)`. Non-numeric kinds (`Bool`, `Unit`, `Handle`, etc.) are rejected with `err == 9`.
4. **Scalar Cast Progress & Preservation (`t1_cast_progress_and_preservation`, `t1_i8_neg_and_cast_exhaustive`):** If `core_cast_well_typed(src_k, dst_k)` holds, then `r = eval_cast_value(v, dst_k)` never traps and never gets stuck, and satisfies `core_val_has_type(r, dst_k)` (including single-rounded `U64`/`I64 -> F32` via `eval_f32_bits_from_u64`). Invalid cast targets (`Bool`, `Unit`, `Handle`, etc.) and incoming errors are rejected. Both `U8` and `I8` are verified exhaustively over all 256 values (`0..255`).
5. **Compiler-to-Semantics Type Bridge (`t1_compiler_to_semantics_type_bridge` in `language_soundness.dew`):** Across `ty <= 19`, every compiler scalar type (`TY_BOOL`, `TY_U8..TY_I64`, `TY_USIZE32`, `TY_ISIZE32`, `TY_USIZE64`, `TY_ISIZE64`, `TY_F32`, `TY_F64`) maps via `eval_kind_from_ty(ty)` into `core_is_concrete_kind` preserving `integer_type`, `float_type`, `is_signed`, `Bool`, and exact bit width, while non-scalar/invalid type IDs map to `0u32`. (`F16` is compile-time const-eval only and has no standalone `TY_F16` scalar ID in `scalar_types.dew`.)

- **Covered fragment:** All 12 concrete scalar kinds (`Bool, U8, I8, U16, I16, U32, I32, U64, I64, F16, F32, F64`), all 17 binary operators (`eval_semantics` symbols `12..28`: `|`, `^`, `&`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `<<`, `>>`, `+`, `-`, `*`, `/`, `%`, `**`), unary negation (`-`), and all valid scalar casts (`Int -> Int` across all 8 integer types, `Int -> Float`, and `Float -> Float` across `F16/F32/F64`).
- **Excluded fragment (explicitly outside T1 / `UNDECIDED`):** `Unit`, unsuffixed `Literal`/`NegLit` before type resolution, `Float -> Int` casts (not represented in `eval_cast_value`), compound types (`struct`, `enum`, `Array<T>`, `&T` checked handles, scratch/arena lifetimes), function calls/recursion, SIMD lanes, scoped `spawn`/`join` concurrency, and `unsafe`/`freestanding` memory operations.
- **Proof locations:** `self_host/00_schema/eval_semantics.dew` (15 T1 lemmas + 1 T1 `proof` block, alongside 4 base lemmas + 1 base `proof` block) and `self_host/20_midend/language_soundness.dew` (`t1_compiler_to_semantics_type_bridge`).

### T2. Kernel Verdict Soundness

**Exact statement:**
Let `proof_check_tape(pt, ft, n_obligations, tape, err_out)` be the trusted linear, non-recursive $O(\text{steps})$ kernel in `self_host/20_midend/proof_check.dew`.

1. **Per-Rule Semantic Soundness (`proof_check.dew`, 20 T2 lemmas + 1 proof block):** Every `K_CORE` kernel inference rule accepted by `proof_check_tape` preserves semantic truth in the shared `eval_semantics.dew` semantics:
   - `PF_CONST` (`pchk_valid_const`, verified directly by `t2_const_weaken_join_impl_sound`): verifies `pchk_row_valid` (wrap-safe bounds + stride alignment), `tape[row] == OP_CONST`, `flags == 0`, integer/bool scalar types only (rejecting floats, unknowns, `TY_BOOL > 1`, signed/unsigned mismatch, and 64-bit `TY_I64`/`TY_ISIZE64` as 32-bit `PFACT_SINTERVAL`), and exact singleton equality against masked/sign-extended immediate bits.
   - `PF_WEAKEN` (`t2_weaken_uinterval_sound`, `t2_rel_weaken_lt_le`, `t2_rel_weaken_lt_ne`, `t2_rel_weaken_eq_le`, `t2_sinterval_bias_matches_eval_signed_lt`, `t2_const_weaken_join_impl_sound`): **universally** over all `U32`, if a premise holds for concrete values then any accepted weakened interval (`dlo <= slo && shi <= dhi`, matching `flags`) or relational fact (`< => <=`, `< => !=`, `== => <=`) holds.
   - `PF_JOIN` (`t2_join_uinterval_left_sound`, `t2_join_uinterval_right_sound`, `t2_const_weaken_join_impl_sound`): requires matching `target_row` and `flags` on both inputs and output; **universally** over all `U32`, if either branch interval holds then any accepted join interval covering the hull holds.
   - `PF_REL_TRANS` (`t2_rel_trans_{lt_lt,lt_le,lt_eq,le_lt,eq_lt,le_le,eq_eq}`): **universally** over all `U32`, all 7 relational transitivity rules preserve concrete order/equality (with matching `flags`), and irreflexive `x < x` / `x != x` is rejected by `pchk_fact_well_formed`.
   - `PF_ARITH_TRANSFER` (`t2_arith_transfer_all_18_ops_impl_sound` invoking the actual `pchk_valid_arith_transfer`, plus `t2_arith_transfer_{add_sub_mul,bit,div_rem}_sound` and `t2_bitmask_cover32_sound`): across all 18 supported 32-bit ops (`OP_I32_{ADD,SUB,MUL,DIV_U,REM_U,AND,OR,XOR,SHL,SHR_U,MIN_U,MAX_U,EQ,NE,LT_U,LE_U,GT_U,GE_U}`), `pchk_valid_arith_transfer` checks 32-bit int/bool result type, valid operand rows, exact operand-row binding (rejecting swapped operands), `flags == 0`, and rejects `U32_MAX` premises on intervals; accepted output bounds soundly over-approximate `eval_apply_ssa_binop`.
   - `PF_LOOP_INDUCT` & `PF_MEASURE_DEC`: `PF_LOOP_INDUCT` restricts all three facts to `PFACT_REL_EQ` with distinct phase tags `0 / 1 / 2` and matching anchor/aux; `PF_MEASURE_DEC` requires `bd+1 != bd+2` (`anchor != aux`), `PFACT_REL_LE` + `PFACT_REL_LT` -> `PFACT_REL_LT` with matching anchor/aux.
   - `PF_DISCHARGE`: rejects witness-less `a1 == U32_MAX`, rejects out-of-range obligation IDs (`dst >= ob_count`), rejects **double discharge** (`PCHK_ERR_BAD_OB`), caps `n_facts`/`ob_count` at `PCHK_MAX_STEPS` (`PCHK_ERR_BUDGET`), and requires every obligation `0..ob_count-1` to be closed before returning `true`. (Note: `proof_check_tape` does not receive obligation predicate ASTs/mini-tapes, so semantic binding between witness fact `a1` and obligation `dst`'s predicate is part of Assumption A1 below.)
2. **End-to-End Verdict Soundness (`language_soundness.dew`):**
   - `t2_kernel_verdict_implies_semantic_truth`: executing the actual `proof_check_tape` on multi-step `K_CORE` proof tapes (`PF_CONST -> PF_ARITH_TRANSFER(ADD) -> PF_ARITH_TRANSFER(MUL) -> PF_WEAKEN -> PF_DISCHARGE`) implies every discharged obligation holds under `t2_eval_straight_tape_u32` (backed by `eval_semantics.dew`).
   - `t2_param_arith_join_verdict_sound`: for parametric tapes (`PF_ASSUME_PRE -> PF_ARITH_TRANSFER(REM_U/DIV_U) -> PF_WEAKEN -> PF_JOIN -> PF_DISCHARGE`), whenever inputs satisfy the preconditions, every discharged obligation holds in `eval_semantics.dew`.
3. **Adversarial Forged-Tape Rejection:**
   - In-Dew proof block `proof "T2 kernel verdict soundness rejects forged proof tapes"` (`language_soundness.dew`, **12** forged-tape rejections verified under `--prove`).
   - Standalone adversarial test suite in `scripts/check_formal_verification.py` (`check_adversarial_tcb`, **38/38** valid and forged `PROOF_TAPE` cases exercising **all 15** non-OK `PCHK_ERR_*` codes `1..15` plus `PCHK_OK = 0`: malformed tape/fact shapes, bad `pf_op`, undefined/forward references, out-of-bounds `dst`, bad `PF_CONST` on wrong value/non-const/float/`I64`/`Bool(2)`/`I8(255)`/misaligned/`0xFFFF_FFFC` wraparound, tightened `PF_WEAKEN`, relational target swap, non-covering `PF_JOIN`, cross-row `PF_JOIN`, `U32_MAX`/tight/overflow/swapped/div-by-0 `PF_ARITH_TRANSFER`, irreflexive `x < x`, invalid `PF_REL_TRANS`, `PF_LOOP_INDUCT` phase & non-`REL_EQ` interval forgery, `PF_MEASURE_DEC` non-`LT`, witness-less `PF_DISCHARGE`, out-of-range & double-discharge `PCHK_ERR_BAD_OB`, unclosed obligation, budget overflow, and inverted unsigned/signed intervals).

- **Covered fragment (`K_CORE`):** Self-contained linear proof derivations built from `PF_CONST`, interval `PF_ARITH_TRANSFER` against `tape`, `PF_WEAKEN`, `PF_JOIN`, `PF_REL_TRANS`, and `PF_DISCHARGE` (plus precondition-conditioned `PF_ASSUME_PRE`).
- **Excluded / conditioned fragment (`K_EXT` — see Assumption A1 below):** Producer-emitted certificate markers (`PF_REL_INTRO`, `PF_IMPORT_CALL_FACT`, `PF_BRANCH_REFINE`, `PF_BMC_CERT`, `PF_POST_JOIN`, `PF_CASE_SPLIT`, `PF_LEMMA_INST`, `PF_ASSUME_USER`, `PF_LOOP_INDUCT`/`PF_MEASURE_DEC` base/step/bound premises, and marker-form non-interval `PF_ARITH_TRANSFER` with `a1 == U32_MAX`), plus semantic binding of `PF_DISCHARGE` witness fact `a1` to obligation `dst`. **Current production pipeline note:** `proof_driver.dew` currently emits 0% `K_CORE` steps (100% `K_EXT` certificate markers) and Pass D / `proof_opt_bridge.dew` re-runs `proof_abstract.dew` rather than consuming `proof_check_tape`'s `fact_table`.

### T3. Lowering Refinement (Source Evaluation <-> SSA Tape Evaluation Simulation)

**Exact statement:**
Define the representation relation `t3_rep_rel(ty, src_bits, tape_bits)` (`language_soundness.dew`):
- For `Bool, U8, U16, U32, I32, U64, I64, F32, F64`: `tape_bits == src_bits` (exact bit identity).
- For narrow signed `I8, I16`: `tape_bits == eval_sign_extend_64(kind, src_bits) & U64_LOW32_MASK` (the 32-bit sign-extended representation produced by `wrap_int_value` in `scalar_types.dew`).

Then for the covered fragment, source-level evaluation in `eval_semantics.dew` (`eval_apply_binary`, `eval_negate_value`, `eval_cast_value`) and SSA tape-level evaluation (`wasm_operator`, `fold_typed`, `fp_fold`, `guard_failure`, `eval_is_div_overflow`, `eval_apply_ssa_binop`, and SSA CFG execution via `t3_step_ssa_cfg_tape`) satisfy a simulation:

1. **Word Integer Binary Op Refinement (`t3_binop_lowering_refinement_word_ints`):** For all 16 frontend integer/comparison operators (`+`, `-`, `*`, `/`, `%`, `&`, `|`, `^`, `<<`, `>>`, `==`, `!=`, `<`, `<=`, `>`, `>=`) and all 4 word integer types (`U32, I32, U64, I64`), including shift counts `>= width` and `MIN`/`MAX` boundary pairs, `eval_apply_ssa_binop(wasm_operator(op, ty), a, b)` produces the exact same error code and result bits as `eval_apply_binary(sym, eval_ok(k, a), eval_ok(k, b))`.
2. **Float & Bool Binary Op Refinement (`t3_binop_lowering_refinement_floats`, `t3_bool_eq_ne_refinement`):** For all 10 `F32`/`F64` arithmetic and comparison operators (`+`, `-`, `*`, `/`, `==`, `!=`, `<`, `<=`, `>`, `>=`) across 7 IEEE-754 sample pairs (including `+0.0`, `-0.0`, `1.0`, `-2.0`, subnormal, `+Inf`, `qNaN`, plus real frontend `fp_fold` parity on all 6 comparisons) and `Bool` `==`/`!=` via real `wasm_operator`, source and SSA-tape evaluation agree identically.
3. **Exact Trap-Guard Refinement (`t3_div_rem_trap_guard_refinement` + `proof "T3 lowering refinement: ..."`):** Across all 8 integer types (`U8, I8, U16, I16, U32, I32, U64, I64`) and both `/` and `%`:
   - `OP_GUARD_ZERO` (`guard_failure`) traps **if and only if** `eval_apply_binary` returns `err == 10` (division/remainder by zero).
   - `OP_GUARD_DIV_OVERFLOW` (`guard_failure` and `eval_is_div_overflow`) traps **if and only if** the operation is signed `/` and `eval_apply_binary` returns `err == 11` (`MIN / -1`).
   - Signed `MIN % -1` never triggers `OP_GUARD_DIV_OVERFLOW` and evaluates to `0` on both sides.
   - `TY_ISIZE32` / `TY_ISIZE64` div-overflow and non-overflowing 64-bit cases (`0x8000_0000i64 / 0xFFFF_FFFFi64`) match exactly, and `--opt=release --prove` preserves `OP_GUARD_DIV_OVERFLOW` on `I8`/`I16` `MIN / -1` (verified end-to-end with exit 70 in `scripts/check_formal_verification.py`).
4. **Constant-Folding & Algebraic Identity Refinement (`t3_fold_typed_refinement_all_ints`, `t3_algebraic_identities_refinement`):** Across all 16 integer/comparison ops and all 8 integer types (`U8..I64`), frontend constant folding `fold_typed(op, ty, ta, tb)` preserves `t3_rep_rel` with `eval_apply_binary`, and frontend algebraic rewrites (`x & x`, `x | x`, `x - x`, `x ^ x`, reflexive comparisons, and neutral elements) preserve `eval_apply_binary`.
5. **Unary & Scalar Cast Refinement (`t3_unary_and_cast_lowering_refinement`):** Lowering unary `-x` to `0 - x` (`OP_I32_SUB`/`OP_I64_SUB`) and lowering scalar integer casts (`U8->U32`, `U32->U64`, `I32->I64`, `U64->U32`, `I64->I32`) agree bit-for-bit with `eval_negate_value` and `eval_cast_value`.
6. **Multi-Step SSA CFG & Trap Simulation (`t3_multistep_branch_simulation`, `t3_multistep_loop_simulation`, `t3_run_div_i32_ssa_tape`):** Executing constructed SSA CFG tapes (`OP_PARAM`, `OP_CONST`, `OP_BLOCK`, `OP_BRANCH`, `OP_EDGE`, `OP_EDGE_MOVE`, `OP_PHI`, `OP_GUARD_ZERO`, `OP_GUARD_DIV_OVERFLOW`, `OP_RETURN`) through `t3_step_ssa_cfg_tape` agrees with source-level `eval_semantics.dew` stepping on branches (`x <= 63`), backedge loops (`while i < n`, `n <= 3`, exercising 0-, 1-, 2-, and 3-trip phi swaps), and div-by-zero (`10`) / div-overflow (`11`) traps. Evaluation exceeding fuel (`PEVAL_FUEL`) fails closed as `[UNDECIDED]` rather than producing a spurious verdict.

- **Covered fragment:** All 16 frontend integer/comparison operators (word ints via `eval_apply_ssa_binop`, all 8 ints via `fold_typed`), all 10 `F32`/`F64` arithmetic/comparison operators (and `fp_fold` on float comparisons), `Bool` `==`/`!=`, unary `-`, scalar integer casts, algebraic identities, exact `/` and `%` trap guards across all 8 integer types + `ISize32`/`ISize64`, and bounded multi-step SSA CFG branches, loops, and trap sequences.
- **Excluded fragment (explicitly outside T3 / `UNDECIDED`):** Direct non-folded SSA binop lowering for narrow integers (`U8/I8/U16/I16`, which lower to 32-bit `OP_I32_*` plus explicit masking/sign-extension rows rather than standalone narrow opcodes in `eval_apply_ssa_binop`), `F16` SSA tape lowering, `**` lowering (expanded to loop/runtime helper), full frontend parser/lowering pass (`expr_emit.dew`/`control.dew`) symbolic simulation on arbitrary AST-free source text, heap/array/struct mutation and aliasing, SIMD/vectorized `VEC_PLAN` lowering, scoped `spawn`/`join` concurrency, `unsafe`/`freestanding` code, unbounded non-termination bisimulation (fuel-bounded only), and backend ISA emission past the SSA tape (SSA tape -> x86-64/AArch64/RV64/Wasm32 machine code).
- **Proof locations:** `self_host/20_midend/language_soundness.dew` (8 T3 lemmas + 1 T3 `proof` block) and `scripts/check_formal_verification.py` (I8/I16/I64 div/rem trap & optimizer-preservation regressions).

## 5. ASSUMPTIONS

### Code-Level `assume` Statements: **0 (none)**

There are **zero** `assume` statements anywhere in `self_host/` (all 99 modules) or the verified CLI tools (all 90 files). This invariant is enforced automatically by a comment- and string-stripping keyword scanner in `just check-formal-verify` and `just check-self-host-prove` (catching inline `{ assume ... }` as well as line-leading statements).

### Explicit Proof-Scope & Trust-Boundary Assumptions

Although zero Dew `assume` statements are used, the overarching soundness argument relies on four explicitly bounded trust assumptions. Nothing below is hidden or claimed as proven without qualification:

- **A1. `K_EXT` Producer Certificates & Production Pipeline Binding (T2 boundary — `UNDECIDED` for full proof-term replay):**
  `proof_check_tape` independently verifies every `K_CORE` inference step (`PF_CONST`, interval `PF_ARITH_TRANSFER` against `tape`, `PF_WEAKEN`, `PF_JOIN`, `PF_REL_TRANS`, `PF_DISCHARGE`) directly against the SSA tape and `eval_semantics.dew` with zero trust in the prover engine. However:
  1. For `K_EXT` steps (`PF_REL_INTRO`, `PF_ASSUME_PRE` beyond caller obligation checks, `PF_IMPORT_CALL_FACT`, `PF_BRANCH_REFINE`, `PF_BMC_CERT`, `PF_POST_JOIN`, `PF_CASE_SPLIT`, `PF_LEMMA_INST`, `PF_ASSUME_USER`, `PF_LOOP_INDUCT`/`PF_MEASURE_DEC` base/step/bound premises, and marker-form non-interval `PF_ARITH_TRANSFER` with `a1 == U32_MAX`), the linear kernel enforces structural integrity (defined premises, non-empty intervals, phase tags, matching anchors/obligations, complete obligation closure) while trusting the untrusted prover passes (`proof_abstract.dew`, `proof_induct.dew`, `proof_eval.dew`, `proof_jit.dew`) that generated those certificates.
  2. `PF_DISCHARGE` validates that witness fact `a1` is defined and well-formed and that every obligation `0..ob_count-1` is discharged exactly once, but `proof_check_tape` does not receive the obligation mini-tape predicates to semantically check that fact `a1` entails obligation `dst`.
  3. Production `proof_driver.dew` currently emits 0% `K_CORE` steps (100% `K_EXT` certificate markers), and Pass D (`proof_opt_bridge.dew`) harvests/re-runs `proof_abstract.dew` rather than consuming `proof_check_tape`'s verified `fact_table`.
  Upgrading `proof_driver.dew` to emit self-contained `K_CORE` derivations, checking witness-to-obligation entailment inside `proof_check_tape`, and driving Pass D strictly from `proof_check_tape`'s output are currently `UNDECIDED`.
- **A2. Bounded BMC Domain vs Unbounded Bit-Vector Quantification (T1, T2, T3):**
  Universal unbounded proofs hold for `t1_mask_{u8,u16,u32}_universal` (all `U64`) and all 13 universal T2 interval/relational lemmas in `proof_check.dew` (all `U32`), and exhaustive finite BMC covers all 12 scalar kinds, all 17 binary ops, all 144 cast pairs, all 256 `U8` & `I8` values, all 18 `PF_ARITH_TRANSFER` opcodes, and all 16 frontend ops. However, for 16/32/64-bit/float nonlinear, bitwise, division, and constant-folding lemmas, Dew's current abstract domain (`proof_abstract.dew`) cannot discharge unbounded symbolic quantification over $2^{32}$ or $2^{64}$ bit-vectors; those lemmas are verified by `by bmc(N)` over representative boundary bit-vectors (`0, 1, 3, 7, MIN, -1/MAX, 42, max_pos` and IEEE-754 `+0.0, 1.0, -2.0, subnormal, +Inf, -0.0, qNaN`). Unbounded symbolic proofs over all $2^{64}$ inputs for nonlinear/float/bitwise ops are `UNDECIDED`.
- **A3. Trusted Compiler Execution & Backend Lowering Boundary:**
  `--prove` executes lemmas and `proof` blocks via the compiled Dewdrop binary's `peval_run_fn_objs` and gas-metered native `proof_jit.dew` (fixed-point verified across 3 bootstrap stages via `just self-host`). T3 proves source-to-SSA-tape refinement for the covered fragment only; SSA-tape-to-machine-code lowering across x86-64, AArch64, RV64, and Wasm32 is outside T3 (`UNDECIDED` formally) and checked empirically by `--verify-ir`, `--verify-clobber`, and 4-target differential fuzzing.
- **A4. Fuel-Bounded Multi-Step Simulation (T3):**
  Multi-step SSA CFG branch/loop simulation (`t3_multistep_branch_simulation`, `t3_multistep_loop_simulation`) is verified over bounded inputs (`x <= 63` for clamp; `n <= 3` i.e. 0–3 loop trips for `sum`) under fuel-bounded evaluation (`PEVAL_FUEL` fails closed as `[UNDECIDED]`). Unbounded divergence bisimulation for arbitrary non-terminating loops is `UNDECIDED`.
