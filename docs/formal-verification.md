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

Dewdrop formally verifies its own self-hosted compiler (`self_host/`, all 98 modules across `00_schema/` through `40_driver/`) using `--prove` with **zero `assume` statements**:

- **`00_schema/`**: IR stride/tag/FMA invariants (`ir_opcodes.dew`), exhaustive `by bmc(N)` opcode/effect disjointness and row-index exactness (`tape_core.dew`), width/int-float/signedness/mask semantics and `eval_pow_mod` termination (`eval_semantics.dew`), proof side-table loop invariants (`proof_tape.dew`), and IR verifier lane/type-class lemmas (`verify_ir.dew`).
- **`10_frontend/`**: Exhaustive ASCII lexer character-class disjointness and case-folding lemmas (`lexer.dew`), Wasm width/signature/span offset contracts and lemmas (`scalar_types.dew`), `local` visibility isolation and collision-only symbol disambiguation contracts/lemmas (`module_eval.dew`), and proof-lowering statement classification and non-local shift preservation (`proof_lower.dew`).
- **`20_midend/`**: Self-verification of the trusted linear proof-tape kernel's loop bounds and stride indexing (`proof_check.dew`), abstract domain min/max postconditions and bitmask-cover soundness (`proof_abstract.dew`), bounded edge-move/call-arg extraction invariants (`proof_induct.dew`), and bounds-service bridge range lemmas (`proof_opt_bridge.dew`).
- **`30_backends/`**: System V x86-64 ABI argument register bounds and non-stack-aliasing (`x86.dew`), register-clobber phi-walk termination (`native_clobber.dew`), AArch64 logical bitmask encoder termination and exact encodings (`aarch64.dew`), RISC-V 64 signed12/signed32 range subset and immediate loop invariants (`riscv64.dew`), Wasm ULEB128 termination (`wasm_encode.dew`), and JIT scalar eligibility (`proof_jit.dew`).
- **`40_driver/`**: Proof-driver worklist, parameter-bound collection, and map-lookup loop invariants and termination (`proof_driver.dew`).

Run the self-hosted compiler proof gate directly or via Tier 0:

```sh
just check-self-host-prove
just check-formal-verify
```
