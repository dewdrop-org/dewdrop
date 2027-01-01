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
| **`20_midend/`** | `proof_goal_stack.dew`, `proof_tactics.dew`, `proof_sat.dew`, `proof_abstract.dew`, `proof_induct.dew`, `proof_check.dew`, `proof_opt_bridge.dew`, `cic_whnf.dew`, `cic_kernel.dew`, `lean_cic_elab.dew` | Multi-goal `GoalStack` engine, automation (`omega`, `ring`, `simp`, `rw`, `norm_num`, `tauto`, `decide`), pure-Dew AIG bit-blaster + iterative CDCL SAT + linear RUP verifier (`bv_decide`), trusted linear `K_CORE` certificate checker (`proof_check.dew`), Pass D optimizer fact bridge, proof-only CIC WHNF reduction + strict-positivity kernel (`cic_whnf.dew`, `cic_kernel.dew`), and full dependent CIC elaborator, tabled SLG typeclass synthesizer, proof-term tactic engine, and `MetaM`/`TacticM` evaluator (`lean_cic_elab.dew`). |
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
Resolved automatically by `import Init`, `import Init.*`, `import Std.*`, `import Lean`, and `import Lean.*` (**47 modules** verified under `dew lean --prove-strict` with zero `sorry` or `assume`):

- `stdlib/lean/Init.lean`, `Init/Prelude.lean`, `Init/Core.lean`, `Init/Logic.lean`, `Init/Classical.lean`, `Init/Coe.lean`, `Init/Notation.lean`, `Init/SimpLemmas.lean`, `Init/WF.lean`, `Init/ByCases.lean`, `Init/PropLemmas.lean`
- `stdlib/lean/Init/Data/` — `Bool`, `Nat`, `Nat/Lemmas`, `Int`, `UInt`, `BitVec`, `Char`, `Float`, `ByteArray`, `Fin`, `Subtype`, `Range`, `Ord`, `Hashable`, `List`, `List/Lemmas`, `Array`, `Option`, `Prod`, `Sum`, `String`
- `stdlib/lean/Init/Control/` — `Monad`, `Except`, `State`, `Reader`, `Id`
- `stdlib/lean/Std/Data/` — `HashMap`, `RBMap`, `DHashMap`, `TreeMap`, `HashSet`
- `stdlib/lean/Lean.lean`, `stdlib/lean/Lean/` — `Environment`, `Meta`, `Expr`, `Elab/Tactic`

### Auto-Resolved Dewdrop `stdlib/lean_*.dew` Modules
Exposed directly to `.dew` programs (and shared with lowered `.lean` code) via Dewdrop's standard auto-resolution (`fixtures/stdlib/lean_stdlib.dew`, `fixtures/stdlib/lean_bigint.dew`, `fixtures/stdlib/lean_rc.dew`):

- `stdlib/lean_core.dew`, `stdlib/lean_nat.dew`, `stdlib/lean_int.dew`, `stdlib/lean_bitvec.dew`, `stdlib/lean_list.dew`
- `stdlib/lean_bigint.dew` — Arbitrary-precision base-$2^{32}$ `LeanBigNat` & signed `LeanBigInt` (`add`, `sub`, `mul`, `div_u32`, `mod_u32`, `pow`, `factorial`, decimal parsing).
- `stdlib/lean_rc.dew` — Minimal deterministic Perceus RC + FBIP in-place reuse runtime (`mk_closure1`/`mk_closure2`, `tree_leaf`/`tree_node`) with zero tracing GC.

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

## 7. Full Lean 4 Capabilities & Soundness Guarantees

Dewdrop implements all **15 waves** of native Lean 4 compatibility while remaining zero-AST, zero-tracing-GC, and 100% self-hosted:

- **Trusted CIC Kernel (`cic_kernel.dew`, `cic_whnf.dew`):** 1..8 universe-parameter polymorphism, multi-index inductive families (`nindices <= 8`, e.g., `RTC`, `BigStep`, `Vec`, `Even`, `Eq`) with kernel-verified `I.rec`, `Quot`/`Quot.sound` + kernel-proved `funext`, tracked classical axioms (`propext`, `Classical.choice`, `Classical.em`, `Classical.byContradiction`), strictly-positive nested (`RoseTree`, `OptChain`) & mutual inductives, `opaque`/`@[irreducible]` transparency barriers, general structure η-reduction, and O(1) `Nat` kernel fast-path.
- **Tabled SLG Typeclasses & Coercions (`lean_tc.dew`, `lean_cic_elab.dew`):** Cycle-safe tabled SLG resolution (including 4-level recursive instances like `BEq (List (Option (Prod Nat Bool)))` + `inferInstance`/`inferInstanceAs`), multi-parameter classes + `outParam`, superclass `extends`, priority ordering, standalone `deriving instance`, operator desugaring (`+`, `*`, `a[i]`, `OfNat`, `CoeFun`), and BFS transitive coercion chaining.
- **Zero-GC Executable Runtime (`lean_expr.dew`, `stdlib/lean_bigint.dew`, `stdlib/lean_rc.dew`):** Full `do`-notation (`Id.run do`, `repeat`, `unless`, strided `for i in [a:b:step]`, nested `(← expr)`, zero-cost single-pass SSA `try`/`throw`/`catch`/`finally`), scoped `let rec`, nested `{ s with a.b := v }` updates, `Bool.true`/`Bool.false`, `Float`/`Char`/`ByteArray`, arbitrary-precision `LeanBigNat`/`LeanBigInt`, and minimal Perceus RC + FBIP reuse.
- **Proof-Term Tactics, `MetaM`/`Expr`/`Qq`, Commands, `.olean` & `dew lake`:** Kernel-verified `tauto`, `aesop`, `grind`, `push_neg`, `contrapose`, `simpa`, `exacts`, `by_contra`, `by_cases`, `rcases`/`obtain`, pure zero-axiom `nofun`/`nomatch`/`injection`, `rwa`, `calc`, `conv`, `induction ... generalizing` (`Nat`/`List`/`Option`/`Bool`), hygienic `declare_syntax_cat`/`syntax`/`macro`/`macro_rules`/`elab`/`elab_rules` + `Qq` (`q(...)`) + `Lean.Expr`/`MetaM` (`mkEqRefl`, `mkEqSymm`, `mkEqTrans`, `mkCongrArg`, `mkEq`, `mkArrow`, `Expr.const`, `Expr.app`, `Expr.getAppFn`, `check`, `synthInstance`, `trySynthInstance`, `mkFreshExprMVar`, `instantiateMVars`, `elabTerm`, `isProp`/`isType`/`isApp`/`isForall`/`isLambda`, `isDefEq`, `assignExprMVar`, `try`/`catch`), commands (`#check`, `#check_failure`, `#print`, `#print axioms`, `#reduce`, `#guard`, `#guard_msgs`), `open scoped`/`hiding`/`renaming`, `dew lake [build|check|run|olean]` with `lakefile.toml`/`lakefile.lean`/`lake-manifest.json`/`lean-toolchain`/`LEAN_PATH`, upstream Lean 4 v2/v3/v4 `.olean` compacted-region decoding and strict axiom auditing (`tooling/common/lean_olean.dew`), and `.dewolean` v3 proof-stripped verified interface caching.
- **Logical Soundness (Always Enforced):** Inconsistent `Type : Type`, non-strictly-positive nested/mutual/multi-index inductives, Prop large elimination, forged `elab`/`Expr` terms, failed `MetaM` `check`, unsatisfied `#check_failure`, cyclic typeclass instances, and unproved `[UNDECIDED]` goals always fail closed with exit code `4`.

---

## 8. Verification Gates

```sh
# Full Lean 4 suite: 47 stdlib/lean modules, 60-proof conformance corpus, dew lake + .olean/.dewolean v3, negatives & interop
just check-lean

# Fast Tier 0 Lean 4 smoke gate + 60-proof corpus (runs inside `just check-tier0`)
just check-lean-smoke

# Standalone 60-proof conformance corpus smoke test
just check-lean-corpus

# Pure-Dew Lake workspace build (emits .olean + .dewolean v3)
./build/dew lake build fixtures/lean/lake_demo

# Audit an upstream Lean 4 .olean build tree (v2/v3/v4 .olean files)
./build/dew lake olean --prove-strict <upstream-lake-dir>
```
