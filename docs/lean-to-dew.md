# Porting Lean 4 Proofs to Dewdrop

This guide is a practical, copy-paste-ready reference for translating **Lean 4** specifications, lemmas, and tactics into **Dewdrop's native `--prove` system**. Every Dewdrop proof runs 100% inside Dewdrop against the single shared semantics (`self_host/00_schema/eval_semantics.dew`) with zero external proof assistants, zero runtime overhead when `--prove` is omitted, and strict fail-closed checking on `[UNDECIDED]`.

For the kernel, optimizer-bridge, and T1/T2/T3 soundness specification, see [`docs/formal-verification.md`](formal-verification.md).

---

## 1. Quick Translation Table (Lean 4 → Dewdrop)

| Lean 4 | Dewdrop | Notes |
| --- | --- | --- |
| `theorem name (x : T) : P := ...` | `theorem name(x: T) { prove P }` | Also supports generic `theorem name<T>(...)` |
| `lemma name (x : T) : P := ...` | `lemma name(x: T) { prove P }` | Synonym for `theorem`; callable from lemmas and `proof { ... }` |
| `example : P := ...` | `proof "description" { prove P }` | Concrete or anonymous check; zero bytes emitted when `--prove` is off |
| `def f (x : T) : R := ...` (pure) | `spec fn f(x: T) -> R { ... }` | Proof-only pure function; use `recursive spec fn` + `decreases` for recursion |
| `inductive P : Prop where ...` | `spec enum P { A; B(MathNat); }` | Proof-only algebraic datatype (rejected in executable `fn`, `let`, `struct`, `Array`, `&T`, tuples, `const`, `extern`) |
| `have h : P := ...` | `have h: P` / `have h: P by ...` / `have h: P { ... }` | Supports anonymous `have P`, named `have h: P`, and scoped sub-proof blocks |
| `calc a = b := h1; _ = c := h2` | `calc { a == b by { h1 }; == c by { h2 } }` | Supports `==`, `<`, `<=`, `>`, `>=` chains (newlines or semicolons) |
| `cases x` / `by_cases h : p` | `by cases x` / `match x { ... }` | Works on `Bool`, bounded integers, and `enum` values |
| `rw [h1, h2]` | `by rw [h1, h2]` | Supports `<- h` reverse rewrite and `by rw h1` single rewrite |
| `induction n` / `termination_by (m, n)` | `recursive lemma` + `decreases` | Single measure `decreases n`, lexicographic `decreases (m, n)`, or structural `enum` `decreases e` |
| `∀ i, lo ≤ i ∧ i < hi → P` | `forall(i: T in lo..hi, P)` | Unbounded `forall(x: T, P)` also supported for `Bool` / masked bitvector goals |
| `∃ k, P` | `exists(k: T in lo..hi, P)` | Unbounded `exists(k: T, P)` also supported |
| `use w` | `witness w` | Explicit existential witness introduction before `prove exists(...)` |
| `obtain ⟨w, hw⟩ := h` | `obtain(w: T, hw) = exists(k: T in lo..hi, P)` | Skolem elimination from an existential hypothesis |
| pre-state reference (`x₀`) | `old(expr)` | Pre-state snapshot inside `returns(...)` contracts (e.g. `old(xs.length)`) |
| `P → Q` | `P ==> Q` | Right-associative implication (`a ==> b ==> c` parses as `a ==> (b ==> c)`) |
| `P ↔ Q` | `P <==> Q` | Biconditional equivalence |
| `Nat` | `MathNat` | Unbounded non-negative mathematical integer (proof-only; `+`, `*`, comparisons) |
| `Int` | `MathInt` | Unbounded signed mathematical integer (proof-only; `+`, `-`, `*`, comparisons) |
| `List T` / `Array T` (spec) | `Seq<T>` | Pure value sequence: `Seq::<T>::empty()`, `Seq::from_array(xs)`, `s.len()`, `Seq::push(s, v)`, `s.get(i)`, `s.slice(lo, hi)` |
| `Finset T` / `Set T` | `Set<T>` | Pure value set: `Set::<T>::empty()`, `Set::insert(s, x)`, `Set::remove(s, x)`, `s.contains(x)` |
| `HashMap K V` / `Std.HashMap` | `Map<K, V>` | Pure value map: `Map::<K, V>::empty()`, `Map::set(m, k, v)`, `m.get(k)`, `m.contains(k)` |
| `omega` | `by linear` | Linear integer/natural arithmetic decision procedure |
| `ring` | `by ring` | Polynomial ring normalizer (`MathInt`, `U32`, `U64`) |
| `bv_decide` | `by bitvec` | Fixed-width bitvector decision procedure (`U8`, `U32`, `U64`) |
| `simp [h1, h2]` | `by simp` / `by simp [h1, h2]` | Simplifier with optional named rewrite hypotheses |
| `decide` (finite bounded check) | `by bmc(N)` | Bounded model checking over finite input space |

### Syntax Gotchas for Lean 4 Users

- **Tuple vs named-field separators:** Tuple enum variants use commas (`Add(Expr, Expr);`); named struct/enum fields and patterns use newlines or semicolons (`;`).
- **Bitwise complement:** Dewdrop writes bitwise NOT on fixed-width unsigned values with explicit mask XOR (`x ^ 0xFFFF_FFFFu32`, `x ^ 0xFFu8`).
- **Precedence with bitwise ops:** Wrap bitwise subexpressions in parentheses around `==` (e.g., `(x & 15u32) == (x % 16u32)`).
- **`MathNat` vs `MathInt` subtraction:** `MathNat` intentionally omits unchecked subtraction; convert with `MathInt::from(x)` for subtraction or write additive equations (`s.slice(lo, hi).len() + lo == hi`).
- **Exact `by bitvec` / `Seq::push` / `Map::set` terms:** Inline `let` aliases when calling `by bitvec` or rewriting nested `Seq::push(...)` / `Map::set(...)` axioms so the tactic sees the constructor directly.

---

## 2. Worked Side-by-Side Examples

All Dewdrop excerpts below match the verified fixtures in `fixtures/formal/lean_ports/` and `fixtures/formal/phase6_spec_enum_and_ergonomics.dew`.

### 2.1 Arithmetic, `calc`, and Natural-Number Induction

**Lean 4:**
```lean
theorem square_of_sum (a b : Int) : (a + b) * (a + b) = a * a + 2 * a * b + b * b := by
  ring

theorem nat_add_le_add {a b c d : Nat} (h1 : a ≤ b) (h2 : c ≤ d) : a + c ≤ b + d := by
  omega

def sumTo : Nat → Nat
  | 0 => 0
  | n + 1 => (n + 1) + sumTo n

theorem sumTo_ge_n (n : Nat) : sumTo n ≥ n := by
  induction n with
  | zero => omega
  | succ k ih => simp [sumTo]; omega
```

**Dewdrop ([`nat_arithmetic.dew`](../fixtures/formal/lean_ports/nat_arithmetic.dew)):**
```dew
theorem square_of_sum(a: MathInt, b: MathInt) {
    prove (a + b) * (a + b) == a * a + MathInt::from(2i32) * a * b + b * b by ring
}

theorem nat_add_le_add(a: MathNat, b: MathNat, c: MathNat, d: MathNat) {
    requires a <= b && c <= d
    prove a + c <= b + d by linear
}

recursive spec fn sum_to(n: U32) -> U32 {
    decreases n
    if n == 0u32 { 0u32 } else { n + sum_to(n - 1u32) }
}

recursive lemma sum_to_bounded(n: U32) {
    requires n <= 1000u32
    decreases n
    if n == 0u32 {
        prove sum_to(n) <= n * 1000u32
    } else {
        sum_to_bounded(n - 1u32)
        prove sum_to(n) <= n * 1000u32
    }
}

recursive lemma sum_to_ge_n(n: U32) {
    requires n <= 1000u32
    decreases n
    if n == 0u32 {
        prove sum_to(n) >= n
    } else {
        sum_to_bounded(n - 1u32)
        sum_to_ge_n(n - 1u32)
        prove sum_to(n) >= n
    }
}
```

### 2.2 Bitvector Identities

**Lean 4:**
```lean
theorem bv_xor_cancel (x y : BitVec 32) : (x ^^^ y) ^^^ y = x := by
  bv_decide

theorem bv_demorgan_and (x y : BitVec 32) : ~~~(x &&& y) = ~~~x ||| ~~~y := by
  bv_decide

theorem bv_mod_pow2_16 (x : BitVec 32) : x % 16 = x &&& 15 := by
  bv_decide
```

**Dewdrop ([`bitvec_identities.dew`](../fixtures/formal/lean_ports/bitvec_identities.dew)):**
```dew
theorem bv_xor_cancel_u32(x: U32, y: U32) {
    prove ((x ^ y) ^ y) == x by bitvec
}

theorem bv_demorgan_and_u32(x: U32, y: U32) {
    prove ((x & y) ^ 0xFFFF_FFFFu32) == ((x ^ 0xFFFF_FFFFu32) | (y ^ 0xFFFF_FFFFu32)) by bitvec
}

theorem bv_mod_pow2_16_u32(x: U32) {
    prove (x % 16u32) == (x & 15u32) by bitvec
}

fn xor_mask_roundtrip(x: U32, key: U32) -> U32 {
    returns(r => r == x) by bitvec
    (x ^ key) ^ key
}
```

### 2.3 Pure Collections (`Seq`, `Set`, `Map`) & Binary Search Bounds

**Lean 4:**
```lean
theorem list_slice_len (s : List Int) (lo hi : Nat) (h1 : lo ≤ hi) (h2 : hi ≤ s.length) :
    ((s.drop lo).take (hi - lo)).length + lo = hi := by ...

theorem map_set_other (m : Std.HashMap Int Int) (k1 k2 v : Int) (h : k1 ≠ k2) :
    (m.insert k1 v).get? k2 = m.get? k2 := by ...

theorem bsearch_mid_bounds (lo hi : UInt32) (h : lo < hi) :
    let mid := lo + (hi - lo) / 2
    lo ≤ mid ∧ mid < hi := by bv_decide
```

**Dewdrop ([`collections_and_sort.dew`](../fixtures/formal/lean_ports/collections_and_sort.dew)):**
```dew
theorem seq_slice_len(s: Seq<MathInt>, lo: MathNat, hi: MathNat) {
    requires lo <= hi && hi <= s.len()
    prove s.slice(lo, hi).len() + lo == hi by linear
}

theorem map_store_load_frame(m: Map<MathInt, MathInt>, k1: MathInt, k2: MathInt, v: MathInt) {
    requires k1 != k2
    prove Map::set(m, k1, v).get(k2) == m.get(k2)
}

theorem bsearch_mid_in_bounds(lo: U32, hi: U32) {
    requires lo < hi
    let mid = lo + (hi - lo) / 2u32;
    prove lo <= mid && mid < hi
}

fn array_seq_len_bridge(xs: &Array<U32>) -> U32 {
    returns(r => MathNat::from(r) == Seq::from_array(xs).len())
    xs.length
}
```

### 2.4 Small-Step Semantics & Structural Induction

**Lean 4:**
```lean
inductive Expr where
  | val : UInt32 → Expr
  | succ : Expr → Expr
  | add : Expr → Expr → Expr

def stepTag : Expr → UInt32
  | .val _ => 0
  | .succ _ => 1
  | .add _ _ => 2

theorem value_stability (tag : UInt32) (h : tag ≤ 2) :
    (tag == 0) ↔ (tag = 0) := by cases tag <;> decide
```

**Dewdrop ([`small_step_semantics.dew`](../fixtures/formal/lean_ports/small_step_semantics.dew)):**
```dew
enum Expr {
    Val(U32);
    Succ(Expr);
    Add(Expr, Expr);
}

spec fn step_tag(e: Expr) -> U32 {
    returns(t => t <= 2u32)
    match e {
        Val(_) => 0u32;
        Succ(_) => 1u32;
        Add(_, _) => 2u32;
    }
}

spec fn is_value_tag_code(tag: U32) -> Bool {
    tag == 0u32
}

theorem value_stability(tag: U32) {
    requires tag <= 2u32
    by cases tag
    prove is_value_tag_code(tag) <==> (tag == 0u32)
}

lemma multi_step_exact_small(steps: U32) {
    requires steps <= 8u32
    prove multi_step_val(steps) == steps by bmc(9)
}

lemma expr_semantics_concrete() {
    prove expr_depth(sample_val(42u32)) == 1u32
    prove expr_depth(sample_succ(41u32)) == 2u32
    prove expr_depth(sample_add(40u32, 2u32)) == 2u32
    prove eval_expr(sample_val(42u32)) == 42u32
    prove eval_expr(sample_succ(41u32)) == 42u32
    prove eval_expr(sample_add(40u32, 2u32)) == 42u32
    prove is_value_tag(sample_val(42u32))
    prove !is_value_tag(sample_succ(41u32))
    prove !is_value_tag(sample_add(40u32, 2u32))
    prove step_tag(sample_val(42u32)) == 0u32
    prove step_tag(sample_succ(41u32)) == 1u32
    prove step_tag(sample_add(40u32, 2u32)) == 2u32
}
```

### 2.5 `spec enum` Proof Witnesses & Inversion

**Lean 4:**
```lean
inductive EvenProof : Prop where
  | zero : EvenProof
  | step : Nat → EvenProof

def evenVal : EvenProof → Nat
  | .zero => 0
  | .step k => k + k + 2

theorem even_proof_inversion (p : EvenProof) : True := by
  cases p with
  | zero => decide
  | step k => omega
```

**Dewdrop ([`phase6_spec_enum_and_ergonomics.dew`](../fixtures/formal/phase6_spec_enum_and_ergonomics.dew)):**
```dew
spec enum EvenProof {
    Zero;
    Step(MathNat);
}

spec fn even_witness_val(p: EvenProof) -> MathNat {
    returns(r => r >= MathNat::from(0u32))
    match p {
        Zero => MathNat::from(0u32);
        Step(k) => k + k + MathNat::from(2u32);
    }
}

theorem even_proof_inversion(p: EvenProof) {
    match p {
        Zero => {
            let v = MathNat::from(0u32);
            prove v >= MathNat::from(0u32) by linear
        };
        Step(k) => {
            prove k + k + MathNat::from(2u32) >= MathNat::from(2u32) by linear
            prove k + k + MathNat::from(2u32) == MathNat::from(2u32) * k + MathNat::from(2u32) by ring
        };
    }
}
```

`spec enum` is strictly proof-only: Dewdrop rejects any attempt to use it as an executable `fn` parameter/return type, inside a `let` binding in an executable `fn`, inside `Array<T>` / `&T` / tuples / regular `struct` fields, or in `const` / `extern` declarations.

---

## 3. Standard Proof Library Modules

The reusable proof library lives under `stdlib/` and verifies cleanly under `--prove-strict` with zero `assume` statements:

| Module | Key Exported Lemmas & Helpers |
| --- | --- |
| `stdlib/proof_arith.dew` | `proof_math_add_comm`, `proof_math_add_assoc`, `proof_math_mul_comm`, `proof_math_mul_dist`, `proof_math_square_sum`, `proof_math_diff_squares`, `proof_math_sub_self`, `proof_math_add_sub_cancel`, `proof_math_add_le_limit`, `proof_nat_add_ge_left`, `proof_nat_add_ge_right`, `proof_nat_add_mono`, `proof_u32_add_no_overflow`, `proof_u32_le_trans`, `proof_u32_add_comm`, `proof_u32_midpoint_in_bounds`, `proof_sum_to`, `proof_sum_to_bound` |
| `stdlib/proof_bitvec.dew` | `proof_u32_xor_self`, `proof_u32_xor_involution`, `proof_u32_xor_comm`, `proof_u32_and_idemp`, `proof_u32_or_idemp`, `proof_u32_and_le_left`, `proof_u32_le_or_left`, `proof_u32_de_morgan_and`, `proof_u32_de_morgan_or`, `proof_u32_mask_low8_bound`, `proof_u32_align4_idemp`, `proof_u32_mod_pow2_eq_and`, `proof_u64_xor_involution`, `proof_u64_and_le_left` |
| `stdlib/proof_seq.dew` | `proof_seq_empty_len`, `proof_seq_push_len`, `proof_seq_push_get_last`, `proof_seq_push_get_prev`, `proof_seq_from_array_len`, `proof_set_empty_not_contains`, `proof_set_insert_contains`, `proof_set_remove_not_contains`, `proof_set_insert_other`, `proof_map_empty_not_contains`, `proof_map_set_contains`, `proof_map_set_get_same`, `proof_map_set_get_other` |
| `stdlib/proof_sort.dew` | `proof_sorted2_u32`, `proof_sorted3_u32`, `proof_sorted2_refl`, `proof_sorted3_trans`, `proof_math_sorted3_trans`, `proof_swap_preserves_sum`, `proof_swap_orders_u32`, `proof_bsearch_mid_bounds`, `proof_math_bsearch_shrinks`, `proof_seq_sorted_pair_push` |

Run your program together with any subset of these modules (or rely on standard auto-resolution):

```sh
dew prove --prove-strict my_proofs.dew stdlib/proof_arith.dew stdlib/proof_bitvec.dew
dew build --prove -o app my_proofs.dew
dew build -o app my_proofs.dew   # --prove OFF: lex-validated and skipped (zero runtime overhead)
```

---

## 4. Reading `goal state:` Diagnostics & VS Code Infoview

When a proof obligation fails with `[UNDECIDED]` or `[REFUTED]`, `dew prove` prints a source-pointed diagnostic followed by a Lean-style `goal state:` block:

```text
dewdrop: proof verification failed in `prove x * y <= 100u32` [UNDECIDED]: prove (obligation 1, step 7)

 --> example.dew:4:5
  |
4 |     prove x * y <= 100u32 by linear
  |     ^^^^^^^^^^^^^^^^^^^^^
  trace: undecided goal at row 14 (op=77, detail=0)
  goal state: 2 active hypotheses in scope (ob=0)
  hyp param#0 in [0..100]
  hyp param#1 in [0..200]
```

In VS Code (`editors/vscode/`), hovering over a proof statement or querying the LSP custom request `dewdrop/proofGoal` surfaces the same active goal state in the Infoview without leaving the editor.

Tips for closing an `[UNDECIDED]` goal:
1. Check whether the goal needs an explicit tactic (`by linear`, `by ring`, `by bitvec`, `by simp [h]`, or `by bmc(N)`).
2. Break multi-step reasoning into `have h: P by ...` sub-goals or a `calc { ... }` chain.
3. For `U32`/`U64` arithmetic without wrapping, lift the invariant into `MathInt::from(...)` and close with `by linear`.
4. Never silence `[UNDECIDED]` with `assume`—`--prove-strict` rejects every `assume` with exit code `4`.

---

## 5. Honest Architectural Boundary vs Lean 4

Dewdrop is **not** a general-purpose interactive theorem prover replacing Lean 4 for arbitrary higher-order mathematics. It is a **systems compiler with an integrated, linear, zero-external-dependency formal verifier**:

| Dimension | Lean 4 | Dewdrop `--prove` |
| --- | --- | --- |
| Primary goal | General-purpose mathematics & dependent-type verification | Verified systems code compiled directly to x86-64 / AArch64 / RV64 / Wasm32 |
| Type theory | Calculus of Inductive Constructions with universe hierarchy & runtime-erased `Prop` | Fixed-width machine types at runtime; proof-only `MathInt`, `MathNat`, `Seq`, `Set`, `Map`, and `spec enum` |
| GC / closures / runtime dependent types | Supported (runtime Lean interpreter/VM) | Intentional non-goals (zero GC, zero closures, zero raw pointers in checked code) |
| Trusted kernel | Recursive CIC type-checker + Lean runtime | Small, non-recursive $O(\text{steps})$ linear checker (`proof_check.dew`) over flat 4-word `PROOF_TAPE` rows |
| Optimizer integration | Separate extraction step | Strictly `K_CORE`-certified facts flow into Pass D (`proof_opt_bridge.dew`) for bounds/guard elision |
| Failure mode | Unsolved goals / `sorry` warning | Strict fail-closed `[UNDECIDED]` (exit code `4`); `--prove-strict` forbids all `assume` |
| When `--prove` is off | N/A | Lex-validated and skipped when `--prove` is off (zero `.text` / runtime overhead) |
