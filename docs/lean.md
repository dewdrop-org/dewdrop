# Dewdrop Lean 4 Frontend & Native Prover (`dew lean`)

Dewdrop includes a **native, zero-AST Lean 4 frontend and proof engine** written 100% in self-hosted Dew. `.lean` files lower directly into Dewdrop's packed 7-word SSA tape, proof side-table (`proof_side`), and proof-only dependent CIC tape, compiling and verifying alongside `.dew` sources through the exact same `K_CORE` linear proof checker, mid-end optimizer, and native/WebAssembly backends—with **zero external Lean binary, zero Z3, and zero external proof assistants**.

For porting idioms between Lean 4 and native Dew proof syntax, see [`docs/lean-to-dew.md`](lean-to-dew.md) and [`docs/formal-verification.md`](formal-verification.md).

---

## 1. Architecture & 5-Layer Placement

Consistent with Dewdrop's core compiler architecture, the Lean 4 frontend **never constructs a heap AST**. Source tokens stream directly into declarations, SSA rows, proof-side snapshots, and proof-only CIC terms across the repository's five strictly monotonic compiler layers (`just check-layers`):

| Layer | Modules | Role |
| --- | --- | --- |
| **`00_schema/`** | `ir_opcodes.dew`, `eval_semantics.dew`, `proof_tape.dew`, `cic_tape.dew` | Single shared executable semantics, `OP_MATH_NAT_SUB` and proof/SSA schema, flat 4-word `PROOF_TAPE` records, and proof-only dependent CIC term/universe arena (`cic_tape.dew`). |
| **`10_frontend/`** | `lean_lexer.dew`, `lean_scope.dew`, `lean_types.dew`, `lean_expr.dew`, `lean_decl.dew`, `lean_match.dew`, `lean_tactic.dew`, `lean_tc.dew`, `lean_unify.dew` | Unicode/offside Lean 4 lexer, namespace/section/variable scoping, type & subtype/Fin lowering, direct-to-SSA expression & `do`-notation lowering, equation/match compiler, multi-goal `by` tactic lowering, compile-time monomorphized typeclass/coercion resolver, and implicit unification + custom notation table. |
| **`20_midend/`** | `proof_goal_stack.dew`, `proof_tactics.dew`, `proof_sat.dew`, `proof_abstract.dew`, `proof_induct.dew`, `proof_check.dew`, `proof_opt_bridge.dew`, `cic_whnf.dew`, `cic_kernel.dew` | Multi-goal `GoalStack` engine, automation (`omega`, `ring`, `simp`, `rw`, `norm_num`, `tauto`, `decide`), pure-Dew AIG bit-blaster + iterative CDCL SAT + linear RUP verifier (`bv_decide`), trusted linear `K_CORE` certificate checker (`proof_check.dew`), Pass D optimizer fact bridge, and proof-only CIC WHNF reduction + strict-positivity kernel (`cic_whnf.dew`, `cic_kernel.dew`). |
| **`30_backends/`** | `x86`, `aarch64`, `rv64`, `wasm` | Unmodified shared native & WebAssembly backends; all proof-only terms (`theorem`, `lemma`, `Prop`, CIC terms, `Proof`) are completely erased before code emission. |
| **`40_driver/`** | `module.dew`, `main.dew`, `proof_driver.dew` | Multi-file `.lean` + `.dew` ingestion, `import` module resolution (`--lean-path` / `-I` + bundled `stdlib/lean/`), proof orchestration, and fail-closed exit-code enforcement. |

---

## 2. CLI & Entry Points

`.lean` files are first-class inputs across the `dew` CLI:

```sh
# Verify all theorems and definitions in a Lean 4 file strictly (zero sorry/axiom)
dew lean --prove-strict proofs.lean

# Verify with extra import search roots
dew lean --prove-strict --lean-path ./lib -I ./extra proofs.lean

# Verify using the unified `dew prove` subcommand
dew prove --prove-strict entry_main.lean

# Compile and run a standalone `.lean` executable (`def main : UInt32`) natively
dew run entry_main.lean

# Build a standalone native or Wasm executable from `.lean` sources
dew build -o app entry_main.lean
dew build --opt=release --prove -o app entry_main.lean

# Type-check without emitting a binary
dew check entry_main.lean
```

### Supported `dew lean` Flags

| Flag | Meaning |
| --- | --- |
| `--prove-strict` | Enforce strict verification: every theorem/lemma obligation must discharge through `K_CORE`, and `sorry` / `axiom` / `assume` are rejected with exit code `4`. |
| `--check` | Parse, type-check, and verify without writing an output artifact. |
| `--emit-obj` | Emit a relocatable object file instead of linking an executable. |
| `-o OUTPUT` | Output path for linked binary or object file. |
| `--lean-path DIR`, `-I DIR` | Prepend a directory to the Lean `import` search path (searched before bundled `stdlib/lean/`). |
| `--target T`, `--os OS` | Cross-compile executable Lean code (`x86_64`, `aarch64`, `riscv64`, `wasm32-wasi`, `wasm32-unknown`). |
| `--no-auto-stdlib` | Disable automatic resolution of Dewdrop `stdlib/` modules. |

---

## 3. Bidirectional Lean ↔ Dew Interoperability

`.lean` and `.dew` files compile inside the **same flat module unit** in **any CLI file order**—no FFI boundary, wrapper shims, or serialization overhead:

- **Dew consuming Lean (`fixtures/lean/interop_lean_defs.lean` + `fixtures/lean/interop_dew_consumer.dew`):**
  - Executable Lean `def` functions (`UInt64`, `UInt32`, `Int`, structs, inductives) are directly callable from Dew `fn` bodies and `proof` blocks.
  - Proven Lean `theorem` / `lemma` declarations are directly callable as verified lemmas from Dew `lemma` and `proof { ... }` blocks.
- **Lean consuming Dew (`fixtures/lean/interop_dew_defs.dew` + `fixtures/lean/interop_lean_consumer.lean`):**
  - Dew `pub fn` functions (including their verified `returns(...)` postconditions) are directly callable from Lean `def main` and Lean proofs.
  - Dew `lemma` / `theorem` declarations can be applied via `exact`, `apply`, `have`, or `rw` inside Lean `by` tactic scripts.

```sh
# Either CLI order compiles, proves, and executes identically:
dew prove --prove-strict interop_lean_defs.lean interop_dew_consumer.dew
dew run interop_dew_consumer.dew interop_lean_defs.lean

dew prove --prove-strict interop_dew_defs.dew interop_lean_consumer.lean
dew run interop_lean_consumer.lean interop_dew_defs.dew
```

---

## 4. Bundled Libraries

Dewdrop ships Lean libraries in two complementary forms so both `.lean` and `.dew` code share one verified foundation:

### Bundled Lean 4 Prelude & Data Modules (`stdlib/lean/`)
Resolved automatically by `import Init`, `import Init.Data.*`, and `import Std.Data.*` (verified under `dew lean --prove-strict` with zero `sorry` or `assume`):

- `stdlib/lean/Init.lean` — Umbrella prelude re-exporting `Init.Data.*`, `Init.Ordering`, `Bool` identities, and `Init.PairU64`.
- `stdlib/lean/Init/Data/Nat.lean` — `Nat` saturating subtraction (`OP_MATH_NAT_SUB`), arithmetic lemmas, and inequalities.
- `stdlib/lean/Init/Data/Int.lean` — `Int` ring/order lemmas and conversions.
- `stdlib/lean/Init/Data/BitVec.lean` — Fixed-width bitvector operations and `bv_decide`-certified identities.
- `stdlib/lean/Init/Data/List.lean` — List constructors, structural helpers, and length/append lemmas.
- `stdlib/lean/Init/Data/Array.lean` — Bounded array helpers and index-safety lemmas.
- `stdlib/lean/Std/Data/HashMap.lean` — HashMap specifications and lookup/insert laws.

### Auto-Resolved Dewdrop `stdlib/lean_*.dew` Modules
Exposed directly to `.dew` programs (and shared with lowered `.lean` code) via Dewdrop's standard auto-resolution (`fixtures/stdlib/lean_stdlib.dew`):

- `stdlib/lean_core.dew`
- `stdlib/lean_nat.dew`
- `stdlib/lean_int.dew`
- `stdlib/lean_bitvec.dew`
- `stdlib/lean_list.dew`

---

## 5. Supported Lean 4 Profile

1. **Lexer, Unicode & Offside Layout (`lean_lexer.dew`, `lean_scope.dew`):**
   - Full Unicode math/logic operators (`∀`, `∃`, `→`, `↔`, `∧`, `∨`, `¬`, `≤`, `≥`, `≠`, `×`, `·`, `λ`, `⟨...⟩`, `«...»`), nested `/- ... -/` block comments, `/-- ... -/` doc comments, `--` line comments, and indentation-sensitive offside layout.
   - `import`, `namespace` / `end`, `open`, `section`, `variable`, `universe`, `private`/`protected`, and `@[simp]` / attributes.
2. **Declarations, Inductive Types & Pattern Matching (`lean_decl.dew`, `lean_match.dew`):**
   - `def`, `abbrev`, `theorem`, `lemma`, `example`, `structure` (with field projections & `where`/`mk`), `inductive` (recursive & non-recursive ADTs), structural recursion, `match ... with`, and equation-compiler pattern clauses (`def f : T → R | pat => ...`).
3. **Subtypes, `Fin n` & `do`-Notation (`lean_types.dew`, `lean_expr.dew`):**
   - Refinement subtypes `{x : T // P x}` (`Subtype.val` / `Subtype.property`), bounded indices `Fin n`, and monadic `do`-blocks (`let`, `let mut`, `<-`, `if`, `for`, `return`) lowered directly to structured SSA without heap closures.
4. **Multi-Goal `GoalStack` Tactic Engine (`lean_tactic.dew`, `proof_goal_stack.dew`, `proof_tactics.dew`, `proof_sat.dew`):**
   - Structural & branching tactics: `intro`, `intros`, `exact`, `apply`, `assumption`, `rfl`, `trivial`, `constructor`, `left`, `right`, `use`/`exists`, `by_contra`, `exfalso`, `contradiction`, `have`, `let`, `suffices`, `show`, `calc`, `by_cases`, `cases`, `rcases`, `obtain`, `split`, `induction ... with | ... => ...`.
   - Focusing & combinators: `·` (and `. `) nested bullets, `{ ... }` goal braces, `case <tag> =>`, `<;>`, `;`, `all_goals`, `any_goals`, `try`, `repeat`, `first`.
   - Decision procedures & automation:
     - `omega` / `linarith` — Linear integer & natural-number arithmetic (including `Nat` saturating subtraction `OP_MATH_NAT_SUB`) producing Farkas refutation certificates.
     - `ring` / `ring_nf` — Canonical sparse multivariate polynomial normalization & equality checking.
     - `bv_decide` — Pure-Dew AIG bit-blasting + Tseitin CNF + iterative CDCL SAT solver producing linear RUP proofs for 32-bit/64-bit bitvector & boolean identities.
     - `simp`, `simp only [...]`, `simp_all`, `dsimp`, `rw [...]` — Rewriting with `@[simp]` lemmas and multi-argument congruence (`PF_CONG`).
     - `norm_num`, `tauto`, `decide` — Ground numeric evaluation, propositional tautologies, and finite decidable predicates.
5. **Compile-Time Monomorphized Typeclasses (`lean_tc.dew`):**
   - `class`, `instance`, `deriving`, and `Coe` coercions resolved statically at compile time via monomorphization—**zero runtime dictionaries or vtables**, preserving Dewdrop's static zero-overhead execution model.
6. **Proof-Only Dependent CIC (`cic_tape.dew`, `cic_whnf.dew`, `cic_kernel.dew`):**
   - Universe-checked dependent products (`Π`/`∀`), proof-only type families (`Vec`, `Eq`), WHNF β/δ/ι/ζ reduction, conversion checking, and strict positivity checking for inductive types. All proof-only CIC objects are erased prior to backend emission.
7. **Implicit Unification & Custom Notations (`lean_unify.dew`):**
   - Metavariable unification for implicit `{α}` arguments and `_` placeholders, plus user-defined `prefix`, `infix`, `infixl`, `infixr`, `postfix`, and `notation` rules scoped to the active namespace/section.
8. **VS Code Infoview (`editors/vscode/`):**
   - Dewdrop's VS Code extension activates on `.lean` (`lean4`/`lean`), provides document symbols, signature hover, go-to-definition, and `"Run Proof"` CodeLens, and serves the `dewdrop/proofGoal` LSP request with live per-line `GoalStack` state (`{ uri, line, character, language: 'lean', theorem, goals, goalCount, status }`).

---

## 6. Trust Boundaries: `K_CORE` vs `K_EXT`

Dewdrop enforces a strict separation between untrusted proof search (`K_EXT`) and the small trusted linear kernel (`K_CORE`):

| Component | Layer / Trust | What `K_CORE` Checks |
| --- | --- | --- |
| **`omega` / `linarith`** | Search in `K_EXT`; check in `K_CORE` | Verifies non-negative **Farkas multipliers** combining active inequalities and `OP_MATH_NAT_SUB` monotonicity/non-negativity facts into a contradiction `0 ≤ -c` (`c > 0`). |
| **`ring`** | Normalization in `K_EXT`; check in `K_CORE` | Independently expands and compares **canonical sparse polynomials** on both sides of the equality. |
| **`bv_decide`** | AIG + Tseitin + CDCL in `K_EXT`; check in `K_CORE` | Independently replays the emitted **linear RUP (Reverse Unit Propagation) proof** (`psat_verify_rup_proof`) from the Tseitin CNF to the empty clause `⊥`. |
| **`rw` / `simp` / `apply`** | Matching in `K_EXT`; check in `K_CORE` | Verifies congruence (`PF_CONG`) and lemma instantiation (`PF_LEMMA_INST`) against previously kernel-certified `K_CORE` facts. |
| **Dependent CIC** | Elaboration/unification in `K_EXT`; check in `K_CORE` | Independently type-checks terms, WHNF conversion, universe level constraints (`Prop : Type 0 : Type 1 ...`), and **strict positivity** of inductive constructors (`cic_kernel.dew`). |
| **Optimizer Bridge (Pass D)** | `proof_opt_bridge.dew` | Only **`K_CORE`-certified** facts (`state_buf[id] == 2`) are promoted into guard/bounds/enum elision; `K_EXT`-only or `assume`-tainted facts are never promoted. |

### Fail-Closed Contract
- Any unclosed subgoal, refuted proposition, unverified certificate, or `[UNDECIDED]` outcome **fails closed** and aborts compilation before emission with **exit code `4`**.
- Under `--prove-strict`, `sorry`, `axiom`, and `assume` are strictly forbidden and fail closed with exit code `4`.

---

## 7. Explicitly Unsupported Features

To keep the compiler fast, linear-memory, self-hosted, and free of a garbage collector or metaprogramming VM, the following Lean 4 features are intentionally out of scope:

- **Arbitrary `Lean.Elab` / `MetaM` / `TacticM` monadic metaprogramming & external Lake/FFI plugins:** Dewdrop does not embed an interpreter for user-written tactic monads or custom elaborators.
- **Runtime capturing closures & garbage-collected heap objects:** Executable `def` functions lower to Dewdrop's bounded, GC-free runtime (static monomorphization and non-capturing function pointers only).
- **Inconsistent type-in-type (`Type : Type`) & non-strictly-positive inductives:** Rejected by `cic_kernel.dew` to preserve logical soundness.

---

## 8. Verification Gates

```sh
# Full Lean 4 frontend, bundled stdlib/lean, checkpoint, negative, and interop suite
just check-lean

# Fast Tier 0 Lean 4 smoke gate (< 5s, runs inside `just check-tier0`)
just check-lean-smoke

# VS Code LSP & `.lean` Infoview tests
just check-language-service
```
