-- Wave 5 CP13 E2E fixture: Metavariable Unification, Implicit Binders, `_` Holes,
-- Dynamic File-Scoped Custom Operators (`infixl`/`infixr`/`prefix`), and `notation`.
-- Verified under `./build/dew lean --prove-strict fixtures/lean/cp13_unify_notations.lean`
-- and executed natively via `./build/dew run fixtures/lean/cp13_unify_notations.lean` (exit 42).

-- ============================================================================
-- 1. Polymorphic functions with implicit `{α : Type}` / `{n : Nat}` binders
-- ============================================================================

def id_val {α : Type} (x : α) : α := x

def first_of {α : Type} {β : Type} (x : α) (y : β) : α := x

def tag_nat {n : Nat} (x : UInt64) : UInt64 := x

-- ============================================================================
-- 2. Custom operators & pattern notations (file-scoped)
-- ============================================================================

def xor_add (a b : UInt64) : UInt64 :=
  (a ^^^ b) + (a &&& b)

def mul_plus (a b : UInt64) : UInt64 :=
  a * b + 1

def double_u64 (a : UInt64) : UInt64 :=
  a + a

def combine_u64 (a b : UInt64) : UInt64 :=
  a + b + 2

infixl:65 " ⊕ " => xor_add
infixr:70 " ⊗ " => mul_plus
prefix:75 "♯" => double_u64
notation "⟪" x ", " y "⟫" => combine_u64 x y

-- ============================================================================
-- 3. Verified theorems over custom operators, notations, implicit binders & `_` holes
-- ============================================================================

theorem cp13_xor_add_comm (a b : UInt64) : (a ⊕ b) = (b ⊕ a) := by
  bv_decide

theorem cp13_xor_add_zero (a : UInt64) : (a ⊕ 0) = a := by
  bv_decide

theorem cp13_mul_plus_comm (a b : UInt64) : (a ⊗ b) = (b ⊗ a) := by
  ring

theorem cp13_mul_plus_right_assoc : (2 ⊗ 3 ⊗ 1) = (9 : UInt64) := by
  bv_decide

theorem cp13_prefix_double (a : UInt64) : (♯a) = a + a := by
  ring

theorem cp13_mixfix_comm (a b : UInt64) : ⟪a, b⟫ = ⟪b, a⟫ := by
  ring

theorem cp13_implicit_nat_comm {n : Nat} (k : Nat) : n + k = k + n := by
  omega

theorem cp13_implicit_nat_mono {a b : Nat} (h : a ≤ b) : a + 1 ≤ b + 1 := by
  omega

theorem cp13_type_hole_let (n : Nat) :
    let m : _ := n + 1
    m > n := by
  omega

-- ============================================================================
-- 4. Executable entry point combining implicit args, `_` holes & custom ops (= 42)
-- ============================================================================

def main : UInt32 :=
  let x : _ := 42
  let a : _ := id_val (2 ⊕ 3 ⊗ 4)
  let b : _ := first_of (♯5) (2 ⊗ 3 ⊗ 1)
  let c : _ := tag_nat ⟪6, 9⟫
  let total : _ := a + b + c
  if x == 42 then total.toUInt32 else 0
