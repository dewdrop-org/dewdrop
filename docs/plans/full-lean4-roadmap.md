# Full Lean 4 Support Architecture & Phased Roadmap

**Status:** Phases 1–6 & Waves 7–15 Complete (`feat/full-lean4-phase1-cic-elaboration`, PR #262)  
**Target:** 100% Lean 4 language, dependent type theory, tactic/proof-term elaboration, executable runtime, metaprogramming (`MetaM`/`TacticM`/`Elab`), and `Lake`/`Init`/`Std`/Mathlib-grade compatibility—implemented natively in Dewdrop (zero external proof assistants, zero external toolchains, strict fail-closed soundness).

### Completed Waves Summary (Waves 1–15)
- **Phases 1–6 (Waves 1–6):** Real `cic_kernel.dew` integration (`lean_cic_elab.dew`), dependent elaboration, `Quot`/`funext`/classical axioms, zero-GC executable runtime + Perceus RC (`stdlib/lean_rc.dew`), CIC proof-term tactics (`conv`, `rw`, `apply`, `cases`, `induction`), hygienic `macro`/`elab` & `MetaM`/`TacticM`, Lake resolution + `.dewolean` cache, and initial 24-proof corpus.
- **Wave 7:** Full 1..8 universe-parameter inference, named arguments `(x := e)`, `@f` explicit application, auto-implicits, and dependent equation compiler.
- **Wave 8:** Kernel completeness — O(1) `Nat` kernel fast-path, general structure η-reduction, strictly-positive nested (`RoseTree`, `OptChain`) & mutual inductives, `opaque`/`@[irreducible]` transparency barriers.
- **Wave 9:** Tabled SLG typeclasses (CIC + executable, cycle detection, 4-level recursive containers, `inferInstance`/`inferInstanceAs`), multi-param + `outParam`, 28 operator classes (`HAdd`..`GetElem`/`Monad`), BFS transitive coercions, standalone `deriving instance`.
- **Wave 10:** Arbitrary-precision `stdlib/lean_bigint.dew` (`2^100`, `50!`), Perceus RC closures & trees, full `do`-notation (`Id.run do`, `repeat`, `unless`, strided `[a:b:s]`, nested `(← expr)`, zero-cost single-pass SSA `try`/`throw`/`catch`/`finally`), `let rec`, nested `{ s with a.b := v }`, `Bool.true`/`Bool.false`, `Float`/`Char`/`ByteArray`.
- **Wave 11:** Classical axioms (`Classical.em`, `Classical.byContradiction`), kernel-verified `tauto`, `by_contra`, `by_cases`, `rcases`/`obtain`, pure zero-axiom `nofun`/`nomatch`/`injection`, `rwa`, `calc`, `induction ... generalizing` + `List`/`Option` induction, MetaM `synthInstance`/`mkFreshExprMVar`/`instantiateMVars`/`elabTerm`/`isProp`/`isType`/`try`/`catch`, `#check_failure`, `#guard_msgs`, `open scoped`/`hiding`/`renaming`.
- **Wave 12:** `.dewolean` v2 64-byte binary environment cache + `LEAN_PATH`/`lean-toolchain` Lake discovery, expanded stdlib and 40-proof corpus.
- **Wave 13:** Multi-index inductive families (`nindices <= 8`, e.g., `RTC`, `BigStep`), `Qq` (`q(...)`/`Q(...)`), full `Lean.Expr`/`MetaM` builders (`mkEqRefl`/`mkEqSymm`/`mkEqTrans`/`mkCongrArg`/`mkEq`/`mkArrow`/`Expr.const`/`Expr.app`/`Expr.getAppFn`/`check`/`trySynthInstance`/`assignExprMVar`/`isApp`/`isForall`/`isLambda`), and Mathlib tactics (`aesop`/`grind`/`contrapose`/`push_neg`/`simpa`/`exacts`).
- **Wave 14:** Native 72-byte Lean 4 `.olean` wire-format serializer/validator, `dew lake [build|check|run]` subcommand, and **45 verified `Init`/`Std`/`Lean` modules** under `stdlib/lean/`.
- **Wave 15:** Expanded conformance corpus to **60 complex verified proofs** + adversarial soundness tests (`223` total checks in `just check-lean`).

---

## 1. Guiding Principles

1. **Single Trusted CIC Kernel (`K_CORE`):**
   - `self_host/00_schema/cic_tape.dew`, `self_host/20_midend/cic_whnf.dew`, and `self_host/20_midend/cic_kernel.dew` form the small, self-contained trusted Calculus of Inductive Constructions (CIC) checker.
   - Elaborators, tactic engines, macros, and `MetaM` are untrusted producers (`K_EXT`). Every kernel-checked declaration (`inductive`, `structure`, `axiom`, `def`, `theorem`, `quot`) must pass `cic_check_decl` / `cic_check_type` before being accepted.
   - Strictly fail closed on every `[UNDECIDED]`, fuel exhaustion, universe cycle (`Type : Type`), non-positive inductive, or Prop large-elimination violation.
2. **DewIR-First Execution, Zero Tracing GC (Tiny Perceus RC Only for Escaping Heap Objects):**
   - Upstream Lean 4 itself has **no tracing garbage collector** (pure inductive values are acyclic DAGs; Lean 4 uses Perceus deterministic RC + FBIP in-place reuse).
   - Executable Lean code lowers directly into DewIR (`InstructionTape` SSA) to avoid heap allocations and even RC overhead wherever static lifetime analysis suffices:
     - **Value types & flat structs/enums:** Unboxed scalars (`UInt*`, `Int*`, `Bool`, `Char`, `Float`), non-recursive `structure`s, and small inductives stay in SSA registers / Dew stack frames.
     - **Escape-free closures & higher-order functions:** Lambda-lifted and monomorphized/defunctionalized directly in DewIR (zero heap closure objects, zero RC traffic).
     - **Perceus / FBIP static reuse & region allocation:** Single-owner linear/affine updates reuse stack/scratch/region slots in place in DewIR.
     - **Minimal opt-in freestanding Perceus RC (`runtime/lean/`, zero GC):** Only genuinely escaping boxed/recursive/closure/arbitrary-precision (`Nat`/`Int`/`String`/`Thunk`/`Task`/`Expr`/`MetaM`) values use a compact deterministic RC header (`[rc, tag, size, payload...]`) with `rc == 1` in-place reuse—zero tracing GC, zero stop-the-world pauses, zero overhead on Dew programs or non-escaping Lean functions.
3. **Strict Layer Purity & Zero-AST Flat Arenas:**
   - Preserve Dewdrop's monotonic layers (`00_schema` -> `10_frontend` -> `20_midend` -> `30_backends` -> `40_driver`), verified by `just check-layers`.
   - Zero overhead (`lean_base_of(module) == 0`) when compiling non-Lean modules.

---

## 2. Phased Architecture Roadmap

### Phase 1 — Real CIC Kernel Integration & Dependent Elaboration *(Implementing Now)*
- **New Layer 20 module (`self_host/20_midend/lean_cic_elab.dew`)** keeping `cic_kernel.dew` 100% pure:
  - Seeds the kernel-verified Lean prelude (`Nat`, `Bool`, `False`, `True`, `Not`, `And`, `Or`, `Eq`, `Iff`, `Exists`, `Prod`, `Sum`, `Unit`, `Empty`, `Option`, `List`, `Subtype`, `Fin`, `UInt8/16/32/64`, `Int`, `BitVec`) where every builtin declaration passes `cic_check_decl`.
  - Elaborates Lean declarations in source order into hash-consed `CicArena` terms:
    - `universe u v ...` declarations and explicit universe parameters `decl.{u, v}`.
    - `inductive` and `structure` declarations (uniform parameters, dependent indices, constructors, auto-generated `I.rec` recursors) verified end-to-end by `cic_check_decl` (strict positivity through WHNF unfolding of `abbrev`/`def` aliases, universe level constraints, constructor result checks, Prop large-elimination checks).
    - `abbrev` (transparent, δ-unfoldable in WHNF), `def`, `axiom`, and term-mode `theorem`/`lemma`/`example` declarations checked by `cic_check_decl` / `cic_check_type`.
  - Full dependent term elaborator supporting:
    - `Sort u`, `Type`, `Type u`, `Prop`, `∀`/`Π` dependent arrows, `→`, `fun`/`λ` abstractions (including typed and expected-type-checked untyped lambdas), `let x : T := v; body`, applications, implicit argument insertion (`{α : Sort u}` / `{n : Nat}`), projections (`s.field`, `.1`/`.2`), `rfl` / `Eq.refl`, `Eq.rec`, `Eq.symm`, `Eq.trans`, `congrArg`, `And.intro`/`And.left`/`And.right`, `Or.inl`/`Or.inr`/`Or.elim`, `False.elim`, `Nat` literals + `+`/`Nat.succ`/`Nat.zero` normalization (`0`, `n + 1`, `n + 2`, etc.).
  - Replaces the syntactic `ld_verify_indexed_ind_term` hack and syntactic-only positivity checks with real `cic_kernel.dew` checking, marking kernel-verified theorems with `LATTR_CIC_VERIFIED` while preserving full `K_CORE` verification for tactic/arithmetic/SMT/BV/Array proofs.
  - Strictly fail-closed: any CIC kernel error (`CIC_ERR_NON_POSITIVE`, `CIC_ERR_UNIVERSE_CYCLE`, `CIC_ERR_LARGE_ELIM`, `CIC_ERR_TYPE_MISMATCH`, `CIC_ERR_CTOR_RESULT`, `CIC_ERR_CTOR_UNIVERSE`, etc.) aborts compilation/verification immediately.

### Phase 2 — Full Kernel Completeness, Metavariable Unification & Parametric Typeclasses
- **CIC Kernel Extensions (`00_schema/cic_tape.dew`, `20_midend/cic_whnf.dew`, `20_midend/cic_kernel.dew`):**
  - Arbitrary universe parameter arity (> 2 universe params via flat side-table in `CicArena`).
  - `Quot`, `Quot.mk`, `Quot.lift`, `Quot.ind`, and `Quot.sound` quotient reduction rules in `cic_whnf` + `cic_kernel`.
  - Tracked classical axioms (`propext`, `Classical.choice`, `Quot.sound` / `funext`) with `#print axioms` auditability.
  - Mutual & nested inductive families and structural well-founded/mutual recursion checking.
  - `Nat` literal ↔ `Nat.zero`/`Nat.succ` + `Nat.add`/`Nat.mul`/`Nat.sub` kernel iota/lit reduction and `String` literals.
- **Full Elaborator & Higher-Order Unification (`self_host/20_midend/lean_unify_cic.dew`):**
  - First-class metavariables (`CIC_MVAR`) with local contexts, postponed unification constraints, pattern-fragment higher-order unification, and universe level constraint solving (`u = max v w`).
  - Explicit application `@f`, named arguments `(x := e)`, dot-notation (`.foo`), auto-implicits (`autoImplicit`), expected-type bidirectional propagation, and dependent `match` motive synthesis / inaccessible `.(_)` patterns.
- **Parametric & Higher-Kinded Typeclasses (`self_host/10_frontend/lean_tc.dew` -> tabled search):**
  - Tabled SLG-style resolution with cycle detection (matching Lean 4's tabled typeclass synthesis).
  - Multi-parameter classes, `outParam` / `semiOutParam`, parametric/recursive instances (`[BEq α] → BEq (List α)`), higher-kinded classes (`Functor`, `Applicative`, `Monad`, `HAdd`/`HMul`/`OfNat`/`GetElem`/`ForIn`/`Decidable`), and full `deriving` (`BEq`, `Inhabited`, `Repr`, `Ord`, `Hashable`, `DecidableEq`).

### Phase 3 — Executable Lean 4 on DewIR (Zero-GC + Tiny Freestanding Perceus RC)
- **DewIR Zero-Allocation Fast Path (default for non-escaping Lean code):**
  - Escape analysis + lambda lifting / closure conversion in DewIR for higher-order functions, currying, `let rec`, `where` local definitions, and mutual functions.
  - Unboxed value-type structs/enums, `{ s with f := v }` functional record updates (in-place DewIR mutation when uniquely owned), full `Float`, `Char`, `ByteArray`, `String` interpolation (`s!"..."`), and `partial` / `opaque` definitions.
  - Complete monadic `do`-notation desugaring (`Bind`/`Pure`/`ForIn`/`try`/`catch`/`finally`/`while`/`for ... in`/nested `←`/`IO`) inlined directly into DewIR control flow for `Id`/`Option`/`Except`/`StateM`/`IO` when statically known.
- **Minimal Opt-In Freestanding Perceus RC Runtime (`runtime/lean/`, zero tracing GC):**
  - Only linked when a Lean program actually uses escaping heap objects (boxed recursive inductives, escaping closures, arbitrary-precision `Nat`/`Int` limbs, `Thunk`, `Task`, or `MetaM` values).
  - Compact Perceus deterministic reference counting (`rc == 1` enables FBIP in-place reuse; `rc == 0` frees immediately with zero stop-the-world pauses) backed by a tiny freestanding slab/free-list allocator written in `freestanding;` Dew.

### Phase 4 — Proof-Term-Generating Tactics & `conv`
- **CIC-Backed Tactic Engine (`self_host/20_midend/lean_tactic_cic.dew`):**
  - Every tactic operates on a metavariable goal list (`List MVarId`) and constructs a real CIC proof term checked by `cic_kernel.dew`—bridging seamlessly with Dewdrop's `K_CORE` decision procedures (`omega`, `ring`, `bv_decide`, `decide`) via proof-term/certificate reflection.
  - Remove small fixed goal/step limits using growable flat `Words` arenas.
  - Full core tactic repertoire: `intro`/`intros`, `revert`, `clear`, `rename`, `generalize`, `subst`, `injection`, `contradiction`, `exfalso`, `exact`, `refine`, `apply`, `constructor`, `cases`, `rcases`, `obtain`, `induction ... generalizing`, `ext`/`funext`, `congr`, `specialize`, `unfold`/`dsimp`/`change`/`whnf`, `rw` (directed, `at h`, `at *`), `simp` / `simp_all` / `simp only`, `split` / `split_ifs`, `ac_rfl`, `conv`, `calc`, `<;>`, `all_goals`, `any_goals`, `first`, `try`, `repeat`, and arbitrary term↔tactic nesting (`by ...` inside expressions and terms inside tactics).

### Phase 5 — Hygienic Syntax/Macros & `MetaM`/`TacticM`/`Elab` VM
- **Extensible Pratt Parser & Hygiene (`self_host/10_frontend/lean_syntax.dew`):**
  - `declare_syntax_cat`, `syntax`, `macro`, `macro_rules`, `notation`, `scoped`/`local` syntax, hygienic macro scopes (`MacroScopes`), and quotation/antiquotation (`` `(term| ...) ``, `$x`).
- **Compiler-Embedded `MetaM`/`TacticM`/`Elab` Bytecode/DewIR VM (`self_host/20_midend/lean_meta_vm.dew`):**
  - Execute `elab`, `elab_rules`, `deriving` handlers, and custom Lean metaprograms (`Lean.Expr`, `Lean.MetaM`, `Lean.Elab.Tactic.TacticM`, `Lean.CoreM`, `Lean.Environment`) using Dewdrop's compact SSA/bytecode evaluator backed by the Phase 3 minimal RC/arena heap, with zero escape into the trusted `cic_kernel.dew`.
  - Full command support: `#check`, `#print` (including `#print axioms`), `#reduce`, `#eval`, `#guard`, `#guard_msgs`, `export`, `attribute`, `set_option`, `initialize`.

### Phase 6 — `Lake`, `.olean` Caching & Upstream `Init`/`Std`/Mathlib Compatibility
- **Module & Package System (`tooling/common/lean_resolve.dew`, `tooling/dew/`):**
  - Parse `lakefile.lean` / `lakefile.toml` and `lake-manifest.json`, resolve transitive package dependencies and search paths, and cache verified module environments (compact binary `.dewolean` / `.olean`-compatible summaries) for incremental builds.
- **Full `Init` / `Std` & Mathlib-Grade Corpus Verification:**
  - Expand `stdlib/lean/` to full upstream `Init` and `Std` APIs (and test directly against upstream Lean 4 test suites and progressively larger Mathlib modules).
  - Maintain strict compile-time/RSS budgets (`just check-compile-budget`) and zero regressions across all 4 targets (`x86_64`, `aarch64`, `riscv64`, `wasm32`).

---

## 3. Phase 1 Detailed Design (Immediate Execution)

### Module Layout
- **`self_host/20_midend/lean_cic_elab.dew`** *(new, Layer 20, placed after `20_midend/cic_kernel.dew` in `self_host/sources.txt`)*:
  - Entry point: `fn lean_cic_verify_module(module: Words) -> U32` (returns `0u32` on success, or non-zero diagnostic/proof failure code on any CIC kernel error).
  - Flat symbol/name interning table inside local scratch `Array<U32>` buffers (zero allocation when `lean_base_of(module) == 0u32`).
  - Kernel-verified prelude bootstrapper: registers `Nat`, `Bool`, `False`, `True`, `Not`, `And`, `Or`, `Eq`, `Iff`, `Exists`, `Prod`, `Sum`, `Unit`, `Empty`, `Option`, `List`, `Subtype`, `Fin`, plus `UInt8`/`UInt16`/`UInt32`/`UInt64`/`Int`/`BitVec`/`Array`/`Seq`/`HashMap`/`String` base types — all verified via `cic_check_decl`.
  - Declaration elaborator in source order:
    1. `universe u v ...` (records global universe names per file/section).
    2. `inductive` / `structure`: parses universe params, uniform params `(α : Type u)`, indices `: Nat → Prop`, constructor types, synthesizes the canonical recursor `I.rec`, and calls `cic_check_decl(arena, ind_did)`.
    3. `abbrev` / `def`: elaborates signature & body into `CicArena` (`CDEF_TRANSPARENT` for `abbrev` and non-recursive pure CIC `def`, `CDEF_OPAQUE` for opaque/computational defs), checks via `cic_check_decl(arena, did)`.
    4. `axiom`: checks type is a well-formed `Sort _` via `cic_check_decl`.
    5. `theorem` / `lemma` / `example`: elaborates full dependent statement & term-mode proof body (supporting `Sort u`, `Type u`, `Prop`, `∀`, `→`, `fun`, `let`, implicit args, `Eq.refl`/`rfl`, `Eq.rec`, `Eq.symm`, `Eq.trans`, `congrArg`, `And`/`Or`/`Not`/`False`/`True`/`Exists`/`Iff`, `Nat` literals + `+ 1`/`+ 2`, custom inductives & projections) and verifies with `cic_check_decl`. Marks verified theorems with `LATTR_CIC_VERIFIED`.
- **`self_host/10_frontend/lean_scope.dew` & `lean_decl.dew`**:
  - Add `LATTR_CIC_VERIFIED: U32 = 1024u32` and `LFN_OFF_UPARAMS` / universe-param span preservation (or parse `.{u, v}` directly from the declaration header span!).
  - Remove the brittle syntactic `ld_verify_indexed_ind_term` hack and delegate verified term-mode proofs to `LATTR_CIC_VERIFIED`.
  - Support `inductive` / `structure` / `def` / `theorem` with explicit `.{u}` / `.{u, v}` universe parameters and dependent return types without crashing Dew's scalar signature finalizer.
- **`self_host/40_driver/module.dew`**:
  - Invoke `lean_cic_verify_module(module)` when `lean_base_of(module) != 0u32` (after `lean_finalize_fn_signatures`, before `evaluate_all_functions`), failing closed on any CIC kernel error!
