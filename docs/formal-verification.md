# Dewdrop Formal Verification Specification

This document specifies Dew's first-class formal verification syntax, the `--prove` compilation contract, the pre-emission **Proof Tape + Verification Schedule**, the **trusted linear proof-tape checker**, and **verified compiler-fact promotion** into Dewdrop's optimizer.

All formal specifications, invariants, and soundness theorems in Dewdrop are **100% dogfooded in Dew** against the single shared semantics in `self_host/00_schema/eval_semantics.dew` (no external proof assistants, no second interpreter, and fail-closed on `[UNDECIDED]`).

Coming from Lean 4? Dewdrop now includes **full native Lean 4 compatibility** (`dew lean` / `dew lake`, dependent CIC kernel, elaborator, tabled SLG typeclasses, tactics, `MetaM`/`Qq`, `.olean`/`.dewolean` v2, 45 `stdlib/lean/` modules, 60-proof corpus; see [`docs/lean.md`](lean.md)), as well as the copy-paste-ready porting guide in [`docs/lean-to-dew.md`](lean-to-dew.md), the real ported benchmark suite in `fixtures/formal/lean_ports/`, and the reusable standard proof library (`stdlib/proof_arith.dew`, `stdlib/proof_bitvec.dew`, `stdlib/proof_seq.dew`, `stdlib/proof_sort.dew`).

On the **18-case formal verification benchmark suite** ([`benchmarks/formal/RESULTS.md`](../benchmarks/formal/RESULTS.md)), Dewdrop (`--prove-only`) verifies each case in **~1.3–2.0 ms** median (~3.7–4.4 MiB peak RSS)—**17.0× faster than Doppio**, **24.6× faster than CBMC**, **39.9× faster than Rocq 9.3.0**, **53.5× faster than `bee-lean`**, **62.8× faster than CleverLang**, **83.9× faster than Lean 4**, **115.8× faster than `slean`**, **278.7× faster than Verus**, and **349.2× faster than Dafny** (with v0.8.0 delivering a further **2.3×** speedup across `--prove-strict` pipelines).

Verifying C99 translation units with CBMC-style `__CPROVER_*` contracts and harnesses? See [Section 3](#3-c99-formal-verification-cbmc-style-contracts--harnesses) below and [`docs/c99.md`](c99.md).

### Lean-Parity Rollout Summary (Phases 1–6)

| Phase | Scope | Fixture / Guide |
| --- | --- | --- |
| **Phase 1** | Compositional `lemma`/`theorem`, `have` chaining, `==>`, `<==>`, `PF_LEMMA_INST` | `fixtures/formal/phase1_compositional_lemmas.dew` |
| **Phase 2** | Generic `lemma<T>`/`theorem<T>`, `by cases`, `calc { ... }`, `by rw [...]`, `PF_CONG` | `fixtures/formal/phase2_generics_cases_calc_rw.dew` |
| **Phase 3** | `recursive lemma`/`theorem`/`spec fn`, lexicographic & structural `decreases`, `PF_WELL_FOUNDED_IND` | `fixtures/formal/phase3_inductive_lemmas.dew` |
| **Phase 4** | First-class `forall`/`exists`, `witness`, `obtain`, `old(...)` pre-state contracts | `fixtures/formal/phase4_quantifiers_and_old.dew` |
| **Phase 5** | Proof-only `MathInt`, `MathNat`, `Seq<T>`, `Set<T>`, `Map<K, V>`, `by linear`/`ring`/`bitvec`/`simp` | `fixtures/formal/phase5_math_types_and_tactics.dew` |
| **Phase 6** | Proof-only `spec enum`, Lean-style `goal state:` diagnostics / `dewdrop/proofGoal`, `stdlib/proof_*.dew`, Lean 4 port suite & guide | [`docs/lean-to-dew.md`](lean-to-dew.md), `fixtures/formal/phase6_spec_enum_and_ergonomics.dew`, `fixtures/formal/lean_ports/*.dew` |

## 1. Core Principles

1. **Single execution trigger (`--prove` / `--prove-strict`):** Formal proofs execute at compile time **only** when `--prove`, `--prove-only`, or `--prove-strict` is passed (`dew check --prove`, `dew build --prove`, `dew prove --prove-strict`, `dewdrop-dew --prove`). When omitted, proof statements are lex-validated and skipped with zero compile-time/RSS overhead and zero codegen impact.
   - Under `--prove-strict`, **every** concrete non-`spec` function (including constant-folded functions, `guard`-split bodies without proof statements on either side, and empty `proof`/`lemma` units) must carry at least one verifiable formal proof obligation (`returns`, `invariant`, `decreases`, or `prove`) and **zero `assume` statements**; any unproven function or `assume` is reported as `[UNDECIDED]` and aborts compilation with exit code `4`.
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
   - Proof expressions: `forall(i: T in lo..hi, cond)`, `old(expr)`, `by bmc(N)` (unsupported hints such as `by split` fail closed cleanly at lowering time).
3. **Zero AST & side-table extraction:** Under `--prove`, `lower_proof_statement` (`self_host/10_frontend/proof_lower.dew`) lowers each proof predicate directly onto a temporary tail slice of the SSA tape (using `OP_PROOF_FORALL` / `OP_PROOF_BEGIN` for `forall`/`old`, unwrapping alias/view/borrow chains during purity checks and allocating distinct nested quantifier ordinals), snapshots that slice via `proof_snapshot_mini` into a parallel per-function `proof_side` side-table (`self_host/00_schema/proof_tape.dew`), and immediately rolls the executable SSA tape back so the executable tape stays `OP_DEBUG`-invariant and backend-agnostic.
4. **Trusted linear kernel (`proof_check.dew`):** Verification splits untrusted proof synthesis and execution (`proof_driver.dew`, `proof_abstract.dew`, `proof_induct.dew`, `proof_eval.dew`, shared `eval_semantics.dew`, and sandboxed W^X native `proof_jit.dew` restricted to a strict pure-scalar allowlist `pjit_is_pure_scalar_op`) from a small, non-recursive, $O(\text{steps})$ linear checker (`proof_check.dew`) that replays flat 4-word `PROOF_TAPE` rows `[pf_op, dst_fact, a1, a2]`. Any unclosed obligation aborts compilation before emission with exit code `4`.
5. **Strictly `K_CORE` kernel-certified facts flow downstream to the optimizer (`proof_opt_bridge.dew`):** After `proof_check_tape_certify` passes 100%, **strictly `K_CORE` (`state_buf[id] == 2`)** real SSA facts (`out_err[6..]`, excluding all `K_EXT` facts, synthetic obligation placeholders, and any function containing `assume`) are saved into `proof_facts` (`proof_facts_save`) and consumed directly by Pass D (`pbridge_apply_kfacts_to_tape` in `proof_opt_bridge.dew`, with zero re-execution of untrusted `proof_abstract.dew`) whenever optimization is enabled (`(debug_profile & 4) == 0`):
   - Hoisted `requires` flow **out** to call sites as obligations and **in** to callee bodies as kernel-verified `PF_ASSUME_PRE` parameter facts (`PFACT_UINTERVAL`, `PFACT_SINTERVAL`, `PFACT_IDX_LT_LEN`, `PFACT_ARR_MIN_LEN`).
   - Verified `K_CORE` callee return summaries (`PFACT_SCOPE_RETURN`: scalar intervals derived from `PF_POST_JOIN` or single-return `K_CORE` facts, plus verified conditional enum payload facts `PFACT_TAG_IDX_LT_LEN` for tags `0..7` on non-`assume` callees) are appended into the caller's `pside` contract table (`pside[3]`) and imported onto callers' `OP_CALL` / payload `OP_OBJECT_LOAD` rows via kernel-checked `K_CORE` `PF_IMPORT_CALL_FACT` (requiring a fresh, unaliased, non-escaping `OP_OBJECT_ALLOC` sret buffer).
   - Pass D (`pbridge_apply_kfacts_to_tape`) drives in-place `OP_GUARD_ZERO`, `OP_GUARD_DIV_OVERFLOW`, `OP_GUARD_TRUE`, `OP_GUARD_BOUNDS`, array-bounds (`RUNTIME_SVC_PROVEN_BOUNDS_BIT`), and non-loop constant-comparison elision strictly from `K_CORE` `kfacts` (invalidating array-bounds elision via `pchk_arr_shrunk_in_range` + `pabs_collect_len_mutated_mod` whenever `SVC_ARRAY_TRUNCATE`, `OP_ARRAY_PUSH*`, or a callee with `MOD_EFFECT_ARR_MUT` can mutate the array's length, and keeping `OP_DEBUG` rows untouched in-place).

## 2. Example

```dew
fn clamp_u32(x: U32, lo: U32, hi: U32) -> U32 {
    requires lo <= hi;
    returns(res => res >= lo && res <= hi);
    if x < lo { return lo; }
    if x > hi { return hi; }
    x
}

proof "clamp bounds hold" {
    let v = clamp_u32(100u32, 10u32, 50u32);
    prove v >= 10u32 && v <= 50u32;
}
```

Run verification standalone (`dew prove` / `--prove-only`, skipping all backend codegen and emitting zero bytes) or alongside a build (see `fixtures/formal/verified_suite.dew`, `benchmarks/formal/`, and `just check-formal-verify`):

```sh
dew prove main.dew
dew prove --prove-strict main.dew
dewdrop-dew --prove-only --prove-strict main.dew
dew check --prove main.dew
dew build --opt=release --prove -o app main.dew
```

## 3. C99 Formal Verification (CBMC-Style Contracts & Harnesses)

Dewdrop natively verifies C99 translation units and mixed `.c` + `.dew` programs through the exact same direct-to-SSA pipeline, pre-emission `proof_side` side-table, trusted linear `K_CORE` kernel (`proof_check.dew`), and Pass D optimizer bridge (`proof_opt_bridge.dew`) — with zero AST and zero external solver or proof assistant.

### 3.1 CLI Invocation

| Command / Flag | Behavior |
| --- | --- |
| `dew cc --prove [CC FLAGS] file.c` | Verify `__CPROVER_*` contracts, `assert()`, and `nondet_*()` proof harnesses, promote `K_CORE`-certified facts into Pass D, and emit the executable/object. |
| `dew cc --prove-only file.c` / `dew prove file.c` | Verify C99 contracts and harnesses only; skips all backend codegen and emits zero bytes. |
| `dew cc --prove-strict file.c` | Require verifiable proof obligations on concrete functions and reject **all** `__CPROVER_assume` / `assume` statements (`[UNDECIDED]`, exit code `4`). |
| `dew cc --prove-c-ub file.c` | Enable `--prove` plus automatic verification of all 5 C99 undefined-behavior classes across every C translation-unit function. |
| `--cprover-compat` | Preprocessor flag (on `dew cc`, `dew prove`, `dew check`, `dew build`, `dew run`, `dew compile`) that additionally defines `CBMC=1` and `CPROVER=1` alongside `__DEWDROP_PROVE__=1` so existing CBMC harnesses work unmodified. |
| `dew build --prove -o app a.c b.dew` | Compile and jointly verify mixed C99 + Dew sources with cross-language contract propagation (also supported by `dew check --prove`, `dew prove`, and `dew run --prove`). |
| `dewdrop-dew --prove\|--prove-only\|--prove-strict\|--prove-c-ub` | Low-level compiler driver flags (`MODE_FLAG_PROVE_C_UB = 2097152`, `INFO_PROVE_C_UB_BIT = 4096`; `--cprover-compat` is handled at the `dew` CLI / `c_pp.dew` preprocessor layer). |

Any `--prove-only`, `--prove-strict`, or `--prove-c-ub` flag automatically activates proof mode (and triggers proof-mode preprocessing under `dew cc -E` as well).

### 3.2 Preprocessor Integration & Headers

- **Macro definitions (`tooling/common/c_pp.dew`):**
  - When proof mode is active, `cpp_init_prove_macros` defines `__DEWDROP_PROVE__=1`.
  - When `--cprover-compat` is also passed, it defines `CBMC=1` and `CPROVER=1`. Predefined proof macros are injected before user `-D`/`-U` flags, so `-U CBMC` or `-U __DEWDROP_PROVE__` cleanly overrides them.
  - When proof mode is **off**, none of `__DEWDROP_PROVE__`, `CBMC`, or `CPROVER` are defined.
- **`<cprover.h>` (`stdlib/libc/include/cprover.h`):**
  - Under `__DEWDROP_PROVE__`, `CBMC`, or `CPROVER`, declares standard scalar `nondet_*()` prototypes (`nondet_bool`, `nondet_char`, `nondet_schar`, `nondet_uchar`, `nondet_short`, `nondet_ushort`, `nondet_int`, `nondet_uint`, `nondet_long`, `nondet_ulong`, `nondet_llong`, `nondet_ullong`, `nondet_size_t`, `nondet_int8_t`..`nondet_uint64_t`, `nondet_float`, `nondet_double`), plus `__CPROVER_r_ok`, `__CPROVER_w_ok`, `__CPROVER_is_fresh`, and `__CPROVER_OBJECT_SIZE` under `__DEWDROP_PROVE__`.
  - When proof mode is off, expands `__CPROVER_requires`, `__CPROVER_ensures`, `__CPROVER_assigns`, `__CPROVER_frees`, `__CPROVER_loop_invariant`, `__CPROVER_decreases` to empty and `__CPROVER_assert`/`__CPROVER_assume` to `((void)0)`, without including `<stdbool.h>` or polluting user macros.
  - Even without `<cprover.h>`, the C99 frontend fast-skips `__CPROVER_*` clauses and `__CPROVER_assert`/`__CPROVER_assume` calls with zero SSA or codegen overhead whenever `--prove` is off.
- **`<assert.h>` (`stdlib/libc/include/assert.h`):**
  - Unless `NDEBUG` is defined, under `__DEWDROP_PROVE__`, `assert(expr)` expands to `((expr) ? (void)0 : (__CPROVER_assert(0, #expr), __assert_fail(#expr, __FILE__, __LINE__, __func__)))`, turning every C99 `assert(...)` into a compile-time proof obligation while keeping the runtime fallback until Pass D proves and elides it.

### 3.3 Supported `__CPROVER_*` Contracts, Predicates & Proof Harnesses

- **Function contracts** (attached to prototypes and/or definitions, with automatic prototype-to-definition inheritance even when parameter names differ — see `fixtures/formal/c_cbmc_scalar.c`):
  - `__CPROVER_requires(expr)` → `POB_REQUIRES`
  - `__CPROVER_ensures(expr)` → `POB_RETURNS` (supports `__CPROVER_return_value` and pre-state `__CPROVER_old(expr)` via `OP_PROOF_BEGIN`)
  - `__CPROVER_assigns(target, ...)` → `POB_ASSIGNS` (supports empty `__CPROVER_assigns()` for read-only functions, dereferenced output parameters like `*out`, static globals like `g_counter`, and `__CPROVER_object_whole(ptr)`)
  - `__CPROVER_decreases(expr)` → `POB_DECREASES`
- **Loop contracts** (immediately before the loop body on `while`, `for`, or `do`):
  - `__CPROVER_loop_invariant(expr)` → `POB_INVARIANT`
  - `__CPROVER_decreases(expr)` → `POB_DECREASES`
  - `__CPROVER_assigns(...)` → `POB_ASSIGNS`
- **In-body assertions & assumptions:**
  - `__CPROVER_assert(cond, "msg")` → `POB_PROVE`
  - `__CPROVER_assume(cond)` → `POB_ASSUME`
  - Standard C99 `assert(cond)` (via `<assert.h>`)
- **Pointer & object predicates** (`self_host/00_schema/ir_opcodes.dew`):
  - `__CPROVER_r_ok(ptr, size)` → `OP_PROOF_PTR_OK` (`673`, `PTR_OK_READ = 1`)
  - `__CPROVER_w_ok(ptr, size)` → `OP_PROOF_PTR_OK` (`PTR_OK_READ | PTR_OK_WRITE`, `3`)
  - `__CPROVER_is_fresh(ptr, size)` → `OP_PROOF_PTR_OK` (`PTR_OK_READ | PTR_OK_WRITE | PTR_OK_FRESH`, `7`)
  - `__CPROVER_OBJECT_SIZE(ptr)` → `OP_PROOF_OBJ_SIZE` (`674`)
- **Nondeterministic proof harnesses (`nondet_*()`):**
  - Calling any scalar `nondet_*()` in a zero-arity non-`main` C function (outside loops and proof expressions) lowers to `OP_PROOF_NONDET` (`672`) and automatically classifies that function as a `POB_PROOF_UNIT` (`PSIDE_FLAG_PROOF_UNIT`, verified under `VERIFY_STAGE_PROOF_UNIT = 256`).
  - `plan_reachability` (`self_host/10_frontend/module_eval.dew`) automatically strips `POB_PROOF_UNIT` harnesses from executable codegen and rejects executable code that calls or takes the address of a proof unit (`DIAG_PROOF_POSITION`). `proof_check.dew` rejects `OP_PROOF_NONDET` outside `POB_PROOF_UNIT` with `PCHK_ERR_BAD_SHAPE`.
  - Bounded `malloc`/`calloc`/`free` allocations inside harnesses are tracked for `__CPROVER_OBJECT_SIZE`, `__CPROVER_r_ok`, and `__CPROVER_w_ok` (see `fixtures/formal/c_cbmc_memory.c`).
- **Fail-closed unimplemented CBMC extensions:** `__CPROVER_frees(...)`, `__CPROVER_object_upto(...)`, and C-syntax `__CPROVER_forall`/`__CPROVER_exists` are not yet lowered under `--prove` and fail closed rather than being silently accepted (native `forall`/`exists` remain available in `.dew` files; `__CPROVER_frees(...)` is still expanded to empty by `<cprover.h>` / fast-skipped when `--prove` is off).

Example (adapted from `fixtures/formal/c_cbmc_memory.c` and `fixtures/formal/c_cbmc_scalar.c`):

```c
#include <cprover.h>
#include <stddef.h>
#include <stdint.h>

static int sum_u8(const uint8_t *buf, size_t len, uint32_t *out)
__CPROVER_requires(len <= 1000000u)
__CPROVER_requires(buf != NULL && __CPROVER_is_fresh(buf, len))
__CPROVER_requires(out != NULL && __CPROVER_is_fresh(out, sizeof(*out)))
__CPROVER_assigns(*out)
__CPROVER_ensures(__CPROVER_return_value == 0)
__CPROVER_ensures(*out <= (uint32_t)len * 255u)
{
    uint32_t acc = 0u;
    for (size_t i = 0; i < len; i = i + 1)
    __CPROVER_loop_invariant(i <= len)
    __CPROVER_loop_invariant(acc <= (uint32_t)i * 255u)
    __CPROVER_decreases(len - i)
    {
        acc = acc + (uint32_t)buf[i];
    }
    *out = acc;
    return 0;
}

#if defined(__DEWDROP_PROVE__) || defined(CBMC)
void harness_sum_u8(void) {
    size_t len = nondet_size_t();
    __CPROVER_assume(len > 0 && len <= 16);
    uint8_t *buf = (uint8_t *)calloc(len, 1);
    __CPROVER_assume(buf != NULL);
    uint32_t out = 0u;
    int rc = sum_u8(buf, len, &out);
    __CPROVER_assert(rc == 0 && out <= (uint32_t)len * 255u, "sum_u8 postcondition");
    free(buf);
}
#endif
```

### 3.4 Pre-Proof `mem2reg` & Automatic C99 UB Obligations (`--prove-c-ub`)

Because C99 lowers local variables to stack allocas, `self_host/40_driver/module.dew` runs `c_midend_mem2reg_for_proof` *before* `run_formal_proofs` so C locals become SSA registers and `OP_PHI` nodes visible to the abstract domain, loop-induction prover, and `K_CORE` kernel (under `-O0`/`-Og` with codegen enabled, original C stores are snapshotted and restored after proving so debug builds keep stack slots intact).

When `--prove-c-ub` is passed, `pdrv_verify_c_ub_checks` (`self_host/40_driver/proof_driver.dew`) automatically verifies all 5 C99 undefined-behavior classes across every C translation-unit function (see `fixtures/formal/c_cbmc_ub.c`):

1. **Pointer dereferences, atomics & bounds (`POB_PTR_BOUNDS`):** Every `OP_MEM_LOAD`, `OP_MEM_STORE` (including vector accesses), and `OP_ATOMIC_*` must prove non-null, read/write provenance, and in-bounds byte width from `__CPROVER_r_ok`/`__CPROVER_w_ok`/`__CPROVER_is_fresh`, static arrays, stack allocas, or harness allocations.
2. **Bulk memory operations (`OP_MEM_BULK` → `POB_PTR_BOUNDS`):** `memcpy` requires writable `dst`, readable `src`, and proven non-overlap; `memmove` requires writable `dst` and readable `src`; `memset` requires writable `dst`.
3. **Division & remainder (`POB_DIV_ZERO`):** Unsigned and signed 32/64-bit `/` and `%` require a non-zero divisor, and signed `/` and `%` additionally exclude `INT_MIN / -1` (`INT32_MIN` / `INT64_MIN`).
4. **Signed integer arithmetic overflow (`POB_NO_OVERFLOW`):** Signed 32/64-bit `+`, `-`, `*`, and unary `-` must stay within `[MIN, MAX]` (compiler-synthesized narrow signed casts are exempt from false UB).
5. **Shift-count & signed left-shift UB (`POB_NO_OVERFLOW`):** Shift counts must satisfy `0 <= s < width` (32 or 64), and signed left shifts (`<<`) additionally require a non-negative LHS and `lhs <= MAX >> s`.

On any unproven or refuted UB obligation, `pdrv_probe_c_ub_cex` searches for concrete violating parameter inputs, prints counterexample bindings via `proof_report_cex_arg` alongside `[REFUTED]` / `[UNDECIDED]`, and aborts compilation with exit code `4`.

### 3.5 `K_CORE` Pointer/Frame Rules, Pass D Optimizer Utilization & C ↔ Dew Interop

- **Trusted `K_CORE` kernel rules (`self_host/20_midend/proof_check.dew`):**
  - `PF_PTR_PRE` (`29`): extracts `PFACT_PTR_NONNULL` (`34`) and `PFACT_PTR_VALID` (`35`, carrying `PTR_OK_READ`/`PTR_OK_WRITE`/`PTR_OK_FRESH` mode bits) directly from `POB_REQUIRES`, rejecting forged sizes or mode escalation with `PCHK_ERR_BAD_PTR` (`27`).
  - `PF_PTR_BOUNDS` (`30`): derives `PFACT_PTR_OFFSET_OK` (`36`) from `PFACT_PTR_VALID` + index/offset bounds, rejecting out-of-bounds or alias-forged claims with `PCHK_ERR_BAD_PTR` (`27`).
  - `PF_FRAME_CHECK` (`31`): linearly verifies every store and call in the function against `POB_ASSIGNS` (approving local allocas, assigned parameters/globals, `__CPROVER_object_whole`, and modular interprocedural callee frame contracts), certifying `PFACT_MEM_ASSIGNS` (`37`) with `PFACT_ASSIGNS_NO_BARRIER_BIT` (`64`) when transitively free of fences, atomics, volatiles, and indirect calls, and rejecting violations with `PCHK_ERR_BAD_FRAME` (`28`).
- **Pass D optimizer promotions (`self_host/20_midend/proof_opt_bridge.dew`, `fixtures/formal/c_cbmc_opt.c`):**
  - **Auto-restrict → `VEC_PLAN` & store-load CSE:** Certified `PFACT_PTR_VALID(..., PTR_OK_FRESH)` stamps `MEM_FLAG_RESTRICT` (`512`) onto non-volatile `OP_MEM_LOAD` / `OP_MEM_STORE` rows derived from fresh pointer parameters, unlocking `VEC_PLAN` SIMD auto-vectorization and store-to-load CSE without requiring C99's `restrict` keyword.
  - **Load-CSE across read-only calls:** Certified `PFACT_MEM_ASSIGNS` with empty write set and `PFACT_ASSIGNS_NO_BARRIER_BIT` (`pbridge_callee_proven_ro_mem`) lets `mem2reg.dew` and `native_ssa_opt.dew` preserve Load-CSE across non-inlined `OP_CALL`s to functions verified with `__CPROVER_assigns()`.
  - **Dead null-check & `assert()` elision:** Tombstones proven `OP_GUARD_NULL`, `OP_GUARD_TRUE`, `OP_GUARD_ZERO`, `OP_GUARD_DIV_OVERFLOW`, and `OP_GUARD_BOUNDS`, and folds proven non-null `OP_I32_EQZ`/`OP_I64_EQZ` and `==`/`!=` pointer comparisons to constants (eliminating dead `if (!p)` branches and proven `<assert.h>` checks).
- **C ↔ Dew cross-language contract interop:** Because C99 and Dew share the same SSA tape, `proof_side`, and `proof_facts` tables, verified C `__CPROVER_ensures` / `__CPROVER_assigns` summaries flow directly into Dew callers (and vice versa) — for example, `fixtures/formal/c_cbmc_interop_c.c` + `fixtures/formal/c_cbmc_interop_dew.dew` proves `d >= 1 && d <= 63` from a C callee and elides `OP_GUARD_ZERO` at the Dew division site.

### 3.6 Soundness & ABI Guardrails

- **`__CPROVER_assume` stays in `K_EXT`:** `__CPROVER_assume` lowers to `POB_ASSUME` → `PF_ASSUME_USER` (`K_EXT`). Any function containing `__CPROVER_assume` is marked `fn_has_assume = true` and exports **zero** `proof_facts` to Pass D or interprocedural callers (preventing 1-hop assume laundering). Under `--prove-strict`, **all** `__CPROVER_assume` statements are rejected as `[UNDECIDED]` (use `--prove`, `--prove-only`, or `--prove-c-ub` when verifying `nondet_*()` + `__CPROVER_assume(...)` harnesses).
- **Public C ABI boundary preservation (`MOD_KIND_PUB`):** In `pbridge_optimize_tape`, parameter-precondition-driven optimizations (`PBRIDGE_OPT_ALLOW_PARAM_PRE` — including `OP_GUARD_NULL` / `if (!p)` elision and `MEM_FLAG_RESTRICT` stamping from `__CPROVER_requires`) apply **only** to internal (`static`), non-exposed, non-address-taken functions (`MOD_FN_KIND != MOD_KIND_PUB && (MOD_FN_SIG_FLAGS & MOD_FLAG_EXPOSED) == 0 && !is_address_taken`). Exported non-`static` C functions preserve defensive entry null/bounds checks at runtime so unverified external callers cannot bypass them (`pub_guarded_read` in `fixtures/formal/c_cbmc_opt.c`).

## 4. 100% Full-Repository Self-Verification (`just check-formal-verify`)

Dewdrop formally verifies **100% of its own codebase — all 426/426 `.dew` files** — natively under `--prove-strict` with **zero `assume` statements** and **zero external proof assistants**, enforced automatically by `just check-formal-verify`:

| Layer | Verified Files | Scope |
| --- | ---: | --- |
| **`self_host/`** | **140 / 140** | Unified zero-AST 6-frontend compiler (Dew, C99, Rust, Zig, Lean 4, K1), `InstructionTape`, SSA-tape NLL borrow checker, `--prove` kernel (`proof_check.dew`), CIC kernel/elaborator, tactics/JIT engines, Pass D bridge, and T1/T2/T3 theorems (`language_soundness.dew`) |
| **`runtime/`** | **88 / 88** | Freestanding checked runtime, driver, scratch/arena, collections, SWAR/SIMD, streams/FS/net/TLS, WASI/macOS/Windows/Linux adapters |
| **`stdlib/`** | **90 / 90** | All 70 auto-resolved modules (including `proof_*.dew`, `lean_*.dew`, `rust_rt.dew`, `k1_rt.dew`, `checked_math.dew`), 11 pure-Dew C99 `libc_*` modules, and 9 freestanding/specialized modules (`ptr`, `slice`, `addr`, `atomic`, `alloc_foundation`, `wasi`, `facet`, `k1_posix`, `zig_rt`) |
| **`tooling/`** | **78 / 78** | `dew`, `dewlink`, `dewfmt`, `dewtest`, `dewbench`, `dewdis`, `dewpkg`, Wasm LSP (`tooling/analysis/`), Cargo/Zig/Lean resolvers, and differential fuzzers (`dewfuzz`, `dewtapefuzz`) |
| **`dewbug/`** | **16 / 16** | Self-hosted DWARF/PDB/Mach-O/PE decoders, `in_tape_reter`, stdio DAP server, and OS hosts |
| **`scripts/dew/`** | **14 / 14** | Self-hosted encoder, register-clobber, spill, and fixed-point matrix verification runners |
| **Total** | **426 / 426 (100%)** | **0 `assume` statements** · enforced by `just check-formal-verify` |

Compiler layer highlights across `self_host/` (`just check-self-host-prove`):

- **`00_schema/`**: IR stride/tag/FMA invariants (`ir_opcodes.dew`), exhaustive `by bmc(N)` opcode/effect disjointness and row-index exactness (`tape_core.dew`), width/int-float/signedness/mask semantics, `eval_pow_mod` termination, and **T1 Core Language Type Soundness + M1–M8 Memory-Safety Models** (`eval_semantics.dew`), proof side-table loop invariants (`proof_tape.dew`), and IR verifier lane/type-class lemmas (`verify_ir.dew`).
- **`10_frontend/`**: Exhaustive ASCII lexer character-class disjointness and case-folding lemmas (`lexer.dew`), Wasm width/signature/span offset contracts and lemmas (`scalar_types.dew`), `local` visibility isolation and collision-only symbol disambiguation contracts/lemmas (`module_eval.dew`), and proof-lowering statement classification and non-local shift preservation (`proof_lower.dew`).
- **`20_midend/`**: Self-verification and **T2 per-rule soundness** of the trusted linear proof-tape kernel (`proof_check.dew`), abstract domain min/max postconditions and bitmask-cover soundness (`proof_abstract.dew`), bounded edge-move/call-arg extraction invariants (`proof_induct.dew`), bounds-service bridge range lemmas (`proof_opt_bridge.dew`), and the overarching **T1-bridge / T2 end-to-end / T3 lowering refinement** proof module (`language_soundness.dew` — proof-only `spec fn`/`lemma`/`proof`, emitting zero bytes when `--prove` is off).
- **`30_backends/`**: System V x86-64 ABI argument register bounds and non-stack-aliasing (`x86.dew`), register-clobber phi-walk termination (`native_clobber.dew`), AArch64 logical bitmask encoder termination and exact encodings (`aarch64.dew`), RISC-V 64 signed12/signed32 range subset and immediate loop invariants (`riscv64.dew`), Wasm ULEB128 termination (`wasm_encode.dew`), and verified pure-scalar JIT allowlist soundness (`proof_jit.dew`).
- **`40_driver/`**: Proof-driver worklist, parameter-bound collection, and map-lookup loop invariants and termination (`proof_driver.dew`).

Run the self-hosted compiler proof gate or full 426/426 formal-verification suite directly:

```sh
just check-self-host-prove
just check-formal-verify
```

## 5. Overarching Language Soundness Theorems (T1, T2, T3)

All three overarching soundness theorems are written and verified **100% natively in Dew** via `--prove` against the **single shared executable semantics** in `self_host/00_schema/eval_semantics.dew`: **149 core soundness lemmas** (**74 universal symbolic** + **75 finite/exhaustive BMC**) and **16 `proof` blocks** across `eval_semantics.dew`, `proof_check.dew`, `language_soundness.dew`, and `proof_jit.dew` (**183 lemmas** and **48 `proof` blocks** across all 115 `self_host/` files), with **zero `assume` statements**, checked automatically by `just check-self-host-prove` and `just check-formal-verify`. No second independent interpreter exists.

### T1. Core Language Type Soundness (Progress + Preservation)

**Exact statement:**
For every concrete scalar type `k` satisfying `core_is_concrete_kind(k)` (`Bool, U8, I8, U16, I16, U32, I32, U64, I64, F16, F32, F64`) and well-typed canonical values `v1, v2` (`core_val_has_type(v, k)` — i.e., `v.err == 0 && v.kind == k && core_bits_canonical(k, v.bits)`):

1. **Outcome & Type Partition + Universal Mask/Cast Bounds (`t1_outcome_partition`, `t1_kind_partition`, `t1_sample_bits_canonical`, `t1_mask_{u8,u16,u32}_universal`, `t1_cast_{u8_to_u32,u8_to_u64,u16_to_u32,u16_to_u64,u32_to_u64,u32_narrow_u8,u32_narrow_u16,u64_narrow_u32,i8_to_i32,i16_to_i32}_universal`):** Every scalar `EvalValue` outcome partitions pairwise-disjointly and exhaustively into normal value (`err == 0`), defined runtime trap (`core_is_runtime_trap(err)` iff `err == 10` div/rem-by-zero, `err == 11` signed `MIN / -1` overflow, or `err == 12` signed `**` negative exponent), or stuck type/encoding error (`core_is_stuck_error(err)` iff `err != 0 && !core_is_runtime_trap(err)`). Core masking and integer widening/narrowing casts preserve canonical bit-widths universally.
2. **Binary Operator Progress, Preservation, and Exact Trap Laws (`t1_binop_progress_and_preservation_{regular,min_edge,max_edge,extra_edge}`, `t1_binop_ill_typed_rejected`, `t1_binop_kind_mismatch_rejected`):** If `core_binop_well_typed(sym, lhs_k, rhs_k)` holds, then `r = eval_apply_binary(sym, v1, v2)` **never gets stuck** (`!core_is_stuck_error(r.err)`). Moreover:
   - `r` traps (`core_is_runtime_trap(r.err)`) **if and only if** `core_binop_must_trap(sym, k, v1.bits, v2.bits) != 0` (returning `10` for integer `/` or `%` with `v2.bits == 0`; `11` for signed integer `/` with `v1 == MIN && v2 == -1`; `12` for signed integer `**` with `v2 < 0`; `0` for signed integer `MIN % -1`, which evaluates to `0`, and for all floats).
   - Otherwise `r` produces a normal value preserving the static result type (`core_val_has_type(r, core_binop_result_kind(sym, k))`).
   - Conversely, ill-typed operator/kind pairs, mismatched operand kinds, and incoming operand errors are rejected (`r.err != 0`).
3. **Unary Negation Progress & Preservation (`t1_unop_neg_progress_and_preservation`, `t1_i8_neg_and_cast_exhaustive`):** If `core_unop_neg_well_typed(k)` holds, `r = eval_negate_value(k, v.bits)` never traps and never gets stuck, preserving canonical typing.
4. **Scalar Cast Progress & Preservation (`t1_cast_progress_and_preservation`, `t1_i8_neg_and_cast_exhaustive`):** Valid integer/float casts never trap and never get stuck, preserving canonical typing across all 12×12 scalar pairs + single-rounded `U64`/`I64 -> F32`.
5. **Compiler-to-Semantics Type Bridge (`t1_compiler_to_semantics_type_bridge` in `language_soundness.dew`):** Across `ty <= 19`, every compiler scalar type maps via `eval_kind_from_ty(ty)` into `core_is_concrete_kind` preserving signedness, int/float class, exact `F32`/`F64` identity, `Bool`, and exact bit width.
6. **Extended Memory-Safety & Language-Primitive Soundness (`T1.M` & `T1.X` in `eval_semantics.dew`, proof-only `spec fn`/`lemma`/`proof` with zero bytes emitted when `--prove` is off):** Extends the single shared `eval_semantics.dew` model with full 64-bit `(lo, hi)` slot/payload storage and deterministic runtime traps `13..17` (`13` stale/invalid handle, `14` array/arena bounds, `15` struct field / enum tag mismatch, `16` recursion depth / scratch or arena exhaustion, `17` invalid float-to-int cast):
   - **M1 Checked Handles `&T` / `&Array<T>` (`t1_handle_reclaim_gen_distinct_universal`, `t1_handle_liveness_and_lifo_reclaim_sound`, `t1_mem_edge_traps_ok`):** Full 64-bit generational handle `(slot, gen)` allocation in a bounded LIFO scratch region, live deref/store preservation (including 64-bit round-trip fidelity), deterministic trap `13` on reclaimed, ABA-reused, out-of-bounds, or generation-0 handles, and trap `16` on slot exhaustion.
   - **M2 Bounds-Checked `Array<T>` & Length Mutation (`t1_array_truncate_invalidates_tail_universal`, `t1_array_bounds_and_mutation_sound`):** Checked `&Array<T>` `reserve`, `push`, `get`, `set`, and `truncate` preserving `len <= cap <= max_cap`, trapping `14` iff out of bounds, invalidating tail indices after `truncate`, and trapping `13` after scratch reclaim.
   - **M3 `struct` & `enum` Tag/Payload `match` Soundness (`t1_struct_and_enum_match_sound`, `t1_mem_edge_traps_ok`):** Full 64-bit struct field-offset non-interference, tagged-union construction (`tag < n_variants`), exact `match` dispatch preserving payload types and 64-bit bit-patterns, and trap `15` on out-of-range fields/tags or mismatched arm loads.
   - **M4 Call Frames & Bounded Recursion Depth (`t1_recursion_depth_guard_universal`, `t1_call_frame_and_recursion_depth_sound`):** Call entry/exit with saved scratch marks, LIFO callee-frame handle reclamation preserving caller handles, and trap `16` when `cur_depth >= max_depth`.
   - **M5 Checked & Saturating `Float -> Int` (`F64 -> I32`) Casts (`t1_f64_to_i32_cast_sound`, `t1_ext_edge_cases_ok`):** Bit-level IEEE-754 F64 extraction trapping `17` on NaN/±Inf/out-of-range and producing canonical 32-bit `I32` on in-range floats, with total saturating cast agreement.
   - **M6 Recursive Immutable 256-Node Arena (`t1_arena_acyclic_child_strictly_smaller_universal`, `t1_recursive_arena_immutability_and_bounds_sound`):** Bounded append-only arena trapping `16` on exhaustion and `14` on invalid handles, preserving strict immutability of prior nodes and DAG acyclicity (`child < id`).
   - **M7 128-Bit SIMD Lane-Wise Operations (`t1_simd_u32x4_lane_sound`, `t1_ext_edge_cases_ok`):** 4-lane `U32x4`/`I32x4` elementwise execution preserving lane independence, canonical lane widths, and deterministic trap propagation (`10` on lane div-by-zero).
   - **M8 Scoped `spawn` / `join` Task Isolation (`t1_spawn_disjoint_ranges_universal`, `t1_scoped_spawn_join_isolation_sound`):** Disjoint child scratch sub-regions guarantee non-aliasing between parent and spawned tasks, and scoped `join` reclaims child handles (trap `13`) while keeping parent handles live.

- **Covered fragment:** All 12 concrete scalar kinds (`Bool, U8..I64, F16, F32, F64`), all 17 binary operators, unary `-`, all valid scalar casts + bit-level checked/saturating `F64 -> I32`, and operational models M1–M8 (full 64-bit checked handles, bounds-checked arrays, full 64-bit `struct`/`enum` `match`, call frames/recursion depth, immutable recursive arena, 128-bit SIMD lanes, and scoped `spawn`/`join`).
- **Excluded fragment (explicitly outside T1 / `UNDECIDED`):** `Unit`, unsuffixed `Literal`/`NegLit` before type resolution, IEEE-754 transcendental library routines, OS/FFI `extern` runtime calls, and `unsafe`/`freestanding` raw pointer arithmetic.
- **Proof locations:** `self_host/00_schema/eval_semantics.dew` (**46 lemmas**: 16 universal symbolic + 30 BMC, 4 `proof` blocks) and `self_host/20_midend/language_soundness.dew` (`t1_compiler_to_semantics_type_bridge`).

### T2. Kernel Verdict Soundness

**Exact statement:**
Let `proof_check_tape(pt, ft, n_obligations, tape, err_out)`, `proof_check_tape_bound(pt, ft, n_obligations, tape, pside, err_out)`, and `proof_check_tape_certify(pt, ft, n_obligations, tape, pside, out_err)` be the trusted linear, non-recursive $O(\text{steps})$ kernel in `self_host/20_midend/proof_check.dew`.

1. **Per-Rule Semantic Soundness (`proof_check.dew`, 60 lemmas: 47 universal symbolic + 13 BMC, 6 `proof` blocks):** Every `K_CORE` kernel inference rule preserves semantic truth in `eval_semantics.dew`:
   - `PF_CONST` (`pchk_valid_const`): verifies wrap-safe bounds/alignment, `OP_CONST`, canonical integer/bool scalar types, and exact singleton equality.
   - `PF_ASSUME_PRE` (`pchk_valid_kcore_param_pre` + `pchk_valid_kcore_arr_param_pre`): verifies `POB_REQUIRES`-backed scalar and array (`PFACT_IDX_LT_LEN`, `PFACT_ARR_MIN_LEN`) preconditions against `pside` (requiring matching unsigned integer operand types, rejecting host `tag == 0` length rows on mutated arrays, and rejecting shrunken arrays).
   - `PF_BRANCH_REFINE` (`pchk_valid_branch_refine`, `PCHK_ERR_BAD_BRANCH = 16`): independently verifies `a2 = br_row | (br_truth << 31)` against `OP_BRANCH`, single-predecessor forward target blocks, and block-scoped Bool, interval, relational, and array-bounds refinements (with `pchk_arr_shrunk_in_range` shrink invalidation).
   - `PF_LOOP_INDUCT` & `PF_MEASURE_DEC` (`pchk_valid_kcore_loop_induct`, `pchk_valid_kcore_measure_dec`): independently verifies **both 32-bit AND 64-bit** (`TY_U32`/`TY_USIZE32`/`TY_U64`/`TY_USIZE64`) unsigned inductive upper bounds and strictly decreasing countdown/difference measures directly against `tape` (`OP_PHI`, preheader/backedge `OP_EDGE_MOVE`, header guard, non-reentrant loop-body CFG via `pchk_loop_no_external_reentry`, pre-loop array-mutation rejection via `pchk_resolve_loop_lim`, and strict dst scope/flag checks `(fl == 0 || fl == PFACT_SCOPE_ROW) && hi <= 1`) and `pside` (`POB_INVARIANT`/`POB_DECREASES`), hard-rejecting forged claims with `PCHK_ERR_BAD_INDUCT` / `PCHK_ERR_BAD_MEASURE`.
   - `PF_IMPORT_CALL_FACT` (`pchk_valid_import_call_fact`, `PCHK_ERR_BAD_CALL = 17`): verifies scalar return intervals AND conditional enum payload `PFACT_IDX_LT_LEN` facts directly against `OP_CALL` arguments, fresh unaliased non-escaping `OP_OBJECT_ALLOC` `sret_obj`, tag-branch guards, shrink checks, and verified trailing `pside[ci + 7] == PFACT_SCOPE_RETURN` contracts at `pside[3]`.
   - `PF_WEAKEN`, `PF_JOIN`, `PF_CASE_SPLIT`, & `PF_POST_JOIN`: universally verified interval/known-bits/relational weakening and hulls, including `K_CORE` `OP_SELECT`/2-pred `OP_PHI` joins, `PF_CASE_SPLIT` (merging complementary `yes_blk`/`no_blk` facts of a dominating `OP_BRANCH` into a global hull with `hi == 0` for relational facts), and `PF_POST_JOIN` (merging exhaustive 2-return function intervals into `PFACT_SCOPE_RETURN` while verifying per-return scope dominance over both `OP_RETURN` rows).
   - `PF_REL_INTRO` & `PF_REL_TRANS`: universally verified across all 9 transitive combinations of `<`, `<=`, `=`, rejecting synthetic `lo == 2` markers.
   - `PF_ARITH_TRANSFER`: verified for all 18 unsigned + signed 32-bit interval ops PLUS `K_CORE` **relational `PF_ARITH_TRANSFER`** (`&`, `|`, `>>`, `/`, `%`, `-` producing `PFACT_REL_LE`/`PFACT_REL_LT` for 32-bit and 64-bit unsigned rows, canonicalizing narrow-int `OP_CONST` divisors in `pchk_row_proven_ge1` and rejecting synthetic `lo == 2` premises).
   - `PF_PTR_PRE`, `PF_PTR_BOUNDS`, & `PF_FRAME_CHECK` (`PCHK_ERR_BAD_PTR = 27`, `PCHK_ERR_BAD_FRAME = 28`): linearly verify `POB_REQUIRES`-backed pointer non-null/validity (`PFACT_PTR_NONNULL`, `PFACT_PTR_VALID` with `PTR_OK_READ`/`PTR_OK_WRITE`/`PTR_OK_FRESH`), bounds-checked pointer offsets (`PFACT_PTR_OFFSET_OK`), and store/call write-set conformance against `POB_ASSIGNS` (`PFACT_MEM_ASSIGNS`).
   - `PF_DISCHARGE`, `pchk_witness_entails_ob`, & `proof_check_tape_certify`: verifies single-assignment, obligation bounds, semantic witness entailment, and exports **strictly `K_CORE` (`state_buf[id] == 2`)** facts into `out_err[6..]` ONLY after replay passes 100%.
2. **End-to-End Verdict Soundness & Adversarial Forged-Tape Rejection:**
   - In-Dew `t2_kernel_verdict_implies_semantic_truth`, `t2_param_arith_join_verdict_sound`, `t2_kcore_{arith_select,rel_trans,branch_refine_clamp}_bound_sound`, `t2_cbmc_ptr_bounds_kcore_parametric`, 12 in-Dew forged-tape proofs (`t2_forged_tapes_rejected_part{1,2}`), and in-Dew CBMC `PF_PTR_PRE`/`PF_PTR_BOUNDS`/`PF_FRAME_CHECK` proof blocks (`proof_check.dew` + `language_soundness.dew`).
   - Standalone adversarial TCB test suites in `scripts/check_formal_verification.py`: **315/315** valid and forged cases exercising **all 28** non-OK `PCHK_ERR_*` codes `1..28` plus `PCHK_OK = 0` — **246/246** valid and forged `PROOF_TAPE` cases in `check_adversarial_tcb` (`PCHK_ERR_*` `1..26`, including 38 64-bit `K_CORE` cases, relational `PF_ARITH_TRANSFER`, non-canonical U8 divisors, synthetic `lo == 2` rejection, 64-bit `PF_LOOP_INDUCT`/`PF_MEASURE_DEC`, external loop re-entry, pre-loop array truncation, `PF_CASE_SPLIT`, per-return `PF_POST_JOIN` dominance, `PF_BRANCH_REFINE`, `PF_IMPORT_CALL_FACT` sret aliasing/escape, `K_EXT`-exclusion from `proof_check_tape_certify`, float/mutated-host `PF_ASSUME_PRE` checks, bogus `PFACT_SCOPE_RETURN` flag rejection, and Phase 1–5 lemma/congruence/induction/quantifier/linear/ring/bitvec/math rules), **57/57** `K_CORE` certificate & Lean adversarial cases in `check_adversarial_lean_kcore_tcb`, and **12/12** CBMC pointer/frame cases (**21** subchecks) in `check_adversarial_cbmc_tcb` covering `PCHK_ERR_BAD_PTR = 27` and `PCHK_ERR_BAD_FRAME = 28`.

- **Covered fragment (`K_CORE`):** Self-contained linear proof derivations checked by `proof_check_tape_bound` / `proof_check_tape_certify` (`err_out[4] == 1`) built from `PF_CONST`, `POB_REQUIRES`-verified `PF_ASSUME_PRE`, `PF_BRANCH_REFINE`, 32/64-bit `PF_LOOP_INDUCT` & `PF_MEASURE_DEC`, `PF_IMPORT_CALL_FACT`, interval & relational `PF_ARITH_TRANSFER`, `PF_REL_INTRO`, `PF_WEAKEN`, `PF_JOIN`, `PF_CASE_SPLIT`, `PF_POST_JOIN`, `PF_REL_TRANS`, `PF_PTR_PRE`, `PF_PTR_BOUNDS`, `PF_FRAME_CHECK`, and `pchk_witness_entails_ob`-verified `PF_DISCHARGE`.
- **Excluded / conditioned fragment (`K_EXT` — see Assumption A1 below):** Producer-only certificate markers (`PF_BMC_CERT`, `PF_LEMMA_INST`, `PF_ASSUME_USER`, and non-standard/nonlinear loop or obligation shapes outside the `K_CORE` subset), which `proof_check_tape_bound` explicitly flags as `K_EXT` (`err_out[4] == 0`) and `proof_check_tape_certify` never exports to Pass D.

### T3. Lowering Refinement (Source Evaluation <-> SSA Tape <-> Mid-End Transforms)

**Exact statement:**
Define the representation relation `t3_rep_rel(ty, src_bits, tape_bits)` (`language_soundness.dew`):
- For `Bool, U8, U16, U32, I32, U64, I64, F32, F64`: `tape_bits == src_bits`.
- For narrow signed `I8, I16`: `tape_bits == eval_sign_extend_64(kind, src_bits) & U64_LOW32_MASK`.

Then source-level evaluation in `eval_semantics.dew` and SSA tape / mid-end evaluation (`wasm_operator`, `fold_typed`, `fp_fold`, `guard_failure`, `eval_is_div_overflow`, `eval_apply_ssa_binop`, `peval_apply_binop_typed`, real Pass D `pbridge_apply_kfacts_to_tape`, real `vp_is_wide_idx_ty` in `vec_loop_plan.dew`, `t3_step_ssa_cfg_tape`) satisfy:

1. **Word & Full 8-Width Integer Binary Op Refinement (`t3_binop_lowering_refinement_word_ints`, `t3_peval_typed_binop_refinement_all_ints_{a,b}`):** Exact bit and trap-code parity across all 16 operators × all 8 integer widths.
2. **Float, `F16`, & Bool Refinement (`t3_binop_lowering_refinement_floats`, `t3_bool_eq_ne_refinement`, `T3.11` `t3_f16_roundtrip_all_exponents_and_signs`):** Exact parity across `F32`/`F64` arithmetic/comparisons (`fp_fold`), `Bool` `==`/`!=`, and `F16 <-> F64` round-trip lowering across all 64 exponent/sign classes (normals, subnormals, `±0.0`, `±Inf`, quiet-NaN sign preservation).
3. **Exact Trap-Guard Refinement (`t3_div_rem_trap_guard_refinement`):** Exact biconditional parity for `OP_GUARD_ZERO` (`err == 10`) and `OP_GUARD_DIV_OVERFLOW` (`err == 11`, signed `/` only; `MIN % -1 == 0`) across all 12 integer types.
4. **Constant-Folding, Algebraic Identities, Unary `-`, Casts, & `**` Exponentiation (`t3_fold_typed_refinement_all_ints`, `t3_algebraic_identities_refinement`, `t3_unary_and_cast_lowering_refinement`, `T3.12` `t3_pow2_ssa_loop_refinement` & `t3_pow_u32_squaring_chain_refinement`):** Universal algebraic identities, `-x = 0 - x`, and binary-exponentiation `**` loop refinement.
5. **Real Pass D Kernel-Bound Guard-Elision & Multi-Step SSA CFG Simulation (`T3.9`, `t3_multistep_{branch,loop}_simulation`):** Invokes the real production `proof_check_tape_certify` -> pure-Dew `pbridge_apply_kfacts_to_tape` pipeline directly in Dew (driving `verified_suite.dew` to **`guard.zero=1->0, guard.bounds=3->0`** with `OP_DEBUG` byte-identity and `SVC_ARRAY_TRUNCATE` shrink invalidation) and simulates multi-step SSA CFG branches and loops under strict cross-call fuel accounting (`PEVAL_DEFAULT_FUEL = 16384`).
6. **Extended Memory-Safety, Real `VEC_PLAN` Mid-End Guard, & RV64 Sign-Extension Lowering (`T3.10`, `T3.13` `t3_vec_plan_4lane_refinement`, `t3_vec_plan_wide_idx_guard_sound`, `t3_rv64_sext32_low32_identity_universal`):** Verifies checked handles, bounds-checked arrays + `truncate`, enum `match`, call-depth guards, 4-lane `U32x4` SIMD vectorization parity, real `vec_loop_plan.dew` wide-index guard soundness (`vp_is_wide_idx_ty`), and universal 32-bit sign-extension low-32 identity for RV64 W-ops.

- **Proof locations:** `self_host/20_midend/language_soundness.dew` (**40 lemmas**: 11 universal symbolic + 29 BMC, 5 `proof` blocks), `self_host/30_backends/proof_jit.dew` (**3 BMC lemmas**, 1 `proof` block verifying strict `pjit_is_pure_scalar_op` allowlist soundness), and `scripts/check_formal_verification.py`.

## 6. ASSUMPTIONS

### Code-Level `assume` Statements: **0 (none)**

There are **zero** `assume` statements anywhere in `self_host/` (all 140 modules, verified by `just check-self-host-prove` and `just check-formal-verify`), the verified CLI tools (all 94 files — 78 in `tooling/` and 16 in `dewbug/`, verified by `just check-cli-prove` and `just check-formal-verify`), or `fixtures/formal/verified_suite.dew`.

### Explicit Proof-Scope & Trust-Boundary Audit (A1–A4)

Every unproven boundary below is explicitly labeled **`UNDECIDED`** and treated as **fail-closed**:

- **A1. `K_EXT` Producer Certificates vs `K_CORE` Kernel Binding (Pass D & core rules CLOSED; producer-only `K_EXT` markers `UNDECIDED`):**
  - **Closed:**
    1. Pass D (`proof_opt_bridge.dew`) is **100% `K_CORE` kernel-bound**: `pbridge_optimize_tape` consumes strictly `K_CORE` (`state_buf == 2`) facts exported by `proof_check_tape_certify` (`out_err[6..]`) via pure-Dew `pbridge_apply_kfacts_to_tape` (zero re-execution of untrusted `proof_abstract.dew`, zero export from functions with `assume`, zero `K_EXT` promotion into `PF_IMPORT_CALL_FACT`), driving `verified_suite.dew` to `guard.zero=1->0, guard.bounds=3->0` with post-birth shrink/mutation invalidation and `OP_DEBUG` byte-identity.
    2. `proof_check_tape_bound` / `proof_check_tape_certify` independently replay and certify in `K_CORE` (`err_out[4] == 1`): `PF_CONST`, `POB_REQUIRES`-verified `PF_ASSUME_PRE`, `PF_BRANCH_REFINE`, **32-bit & 64-bit** `PF_LOOP_INDUCT` & `PF_MEASURE_DEC`, `PF_IMPORT_CALL_FACT` (scalar + conditional enum payload contracts on fresh non-escaping `OP_OBJECT_ALLOC` sret buffers), interval & **relational** `PF_ARITH_TRANSFER`, `PF_REL_INTRO`, `PF_WEAKEN`, `PF_JOIN`, `PF_CASE_SPLIT`, `PF_POST_JOIN` (per-return scope dominance), `PF_REL_TRANS`, `PF_PTR_PRE`, `PF_PTR_BOUNDS`, `PF_FRAME_CHECK`, and `pchk_witness_entails_ob`-verified `PF_DISCHARGE`, backed by **315/315** adversarial TCB tests (**246/246** in `check_adversarial_tcb`, **57/57** in `check_adversarial_lean_kcore_tcb`, and **12/12** cases / 21 subchecks in `check_adversarial_cbmc_tcb`) across all **28** `PCHK_ERR_*` codes (`1..28`, including `PCHK_ERR_BAD_PTR = 27` and `PCHK_ERR_BAD_FRAME = 28`).
  - **Remaining `UNDECIDED`:** Producer-only `K_EXT` markers (`PF_BMC_CERT`, `PF_LEMMA_INST`, `PF_ASSUME_USER`, and non-standard/nonlinear loop or obligation shapes outside the `K_CORE` subset) enforce structural well-formedness while trusting the untrusted producer passes (`err_out[4] == 0`) and are never exported into Pass D.
- **A2. Universal Symbolic Quantification vs Finite BMC (`74` universal Dew lemmas CLOSED; nonlinear/float/tape-level unbounded quantification `UNDECIDED`):**
  - **Closed:** **74 universal symbolic lemmas** proven directly in Dew (`eval_semantics.dew`: 16, `proof_check.dew`: 47, `language_soundness.dew`: 11) covering integer masking/widening/narrowing casts, `eval_width` bounds, `F16` canonical conversion, M8 spawn disjointness, `proof_check` relational transitivity/weakening/hulls/arithmetic transfer/branch & loop bounds, Pass D guard/null-elision & `MEM_FLAG_RESTRICT` non-interference, and RV64 low-32 sign-extension identity, plus **75 exhaustive/boundary BMC lemmas** (`eval_semantics.dew`: 30, `proof_check.dew`: 13, `language_soundness.dew`: 29, `proof_jit.dew`: 3) across all 12 scalar types, M1–M8 models, and Pass D / `VEC_PLAN` / `proof_jit` allowlist checks.
  - **Remaining `UNDECIDED`:** Full unbounded symbolic bit-vector and IEEE-754 quantification for nonlinear/float/tape-level lemmas currently discharged via `by bmc(N)` awaits stronger native symbolic/SMT-free algebraic & inductive decision procedures inside Dewdrop's own prover (treated as a native prover expressiveness roadmap item rather than reaching for external proof assistants).
- **A3. Self-Verification TCB & SSA-to-ISA Backend Emission (`UNDECIDED` formally; empirically verified):**
  - Every `self_host/` proof executes 100% natively in Dew under authoritative `peval` (`proof_eval.dew`, with narrow-return canonicalization and strict cross-call fuel accounting) + differential sandboxed W^X JIT cross-checking (`proof_jit.dew`, strict pure-scalar allowlist, fail-closed on `PEVAL_FUEL`), and `proof_check_tape*` always executes as AOT-compiled native code (never JIT'd) across a byte-identical 3-stage self-hosted fixed point (`just self-host`).
  - **Remaining `UNDECIDED`:** Mechanical formal verification of full SSA-to-ISA native backend emission (`x86_64`, `aarch64`, `riscv64`, `wasm32` register allocators, SIMD/FP16 emitters, and object linkers) and non-circular external kernel checking remain outside Dewdrop's current formal proof scope; those layers are verified empirically via 3-stage fixed-point bootstrap (`just self-host`), `--verify-ir`, `--verify-clobber`, and 4-target differential fuzzing (`dewfuzz`, `dewtapefuzz`).
- **A4. Fuel-Bounded Execution & Unbounded Divergence Bisimulation (`UNDECIDED`):**
  - Multi-step SSA CFG simulation and executable proof evaluation run under `PEVAL_DEFAULT_FUEL = 16384` (strictly deducted across nested `OP_CALL`s) and fail closed as `[UNDECIDED]` on fuel exhaustion.
  - **Remaining `UNDECIDED`:** Unbounded $k$-step bisimulation for arbitrary non-terminating diverging loops without a fuel cap remains outside Dewdrop's current native prover expressiveness and is explicitly marked `UNDECIDED`.
