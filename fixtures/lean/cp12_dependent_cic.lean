-- Wave 5 CP12 E2E fixture: Dependent CIC, Universe Polymorphism, Higher-Order
-- `Prop` Proofs, Indexed Inductive Families (`Even`, `Vec`/`Fin`), and Erasure.
--
-- Exercises:
--   1. Universe-polymorphic `universe u` and `poly_id.{u}`
--   2. Higher-order `Prop` theorems (`modus_tollens`, `double_neg_intro`,
--      `imp_trans`, `and_comm_prop`, `or_comm_prop`)
--   3. Indexed inductive family `Even : Nat → Prop` (`Even.zero`, `Even.step`)
--   4. Length-indexed `Vec` / `Fin` dependent types and computational functions
--   5. Executable `main` verifying full `Prop` / `Sort u` type erasure!

universe u

-- ============================================================================
-- 1. Universe-Polymorphic Definitions (`universe u`, `poly_id.{u}`)
-- ============================================================================

def poly_id.{u} {α : Sort u} (x : α) : α :=
  x

def poly_const.{u} {α β : Sort u} (x : α) (_ : β) : α :=
  x

def id_u32 (x : UInt32) : UInt32 :=
  poly_id x

-- ============================================================================
-- 2. Higher-Order `Prop` Theorems (Impredicative `Prop = Sort 0`)
-- ============================================================================

theorem modus_tollens (P Q : Prop) (hpq : P → Q) (hnq : ¬Q) : ¬P :=
  fun hp => hnq (hpq hp)

theorem double_neg_intro (P : Prop) (hp : P) : ¬¬P :=
  fun hnp => hnp hp

theorem imp_trans (P Q R : Prop) (h1 : P → Q) (h2 : Q → R) : P → R :=
  fun hp => h2 (h1 hp)

theorem and_comm_prop (P Q : Prop) (h : P ∧ Q) : Q ∧ P := by
  cases h with
  | intro hp hq =>
    constructor
    · exact hq
    · exact hp

theorem or_comm_prop (P Q : Prop) (h : P ∨ Q) : Q ∨ P := by
  cases h with
  | inl hp =>
    right
    exact hp
  | inr hq =>
    left
    exact hq

-- ============================================================================
-- 3. Indexed Inductive Family `Even : Nat → Prop`
-- ============================================================================

inductive Even : Nat → Prop where
  | zero : Even 0
  | step : {n : Nat} → Even n → Even (n + 2)

theorem even_zero : Even 0 :=
  Even.zero

theorem even_two : Even 2 :=
  Even.step Even.zero

theorem even_four : Even 4 :=
  Even.step (Even.step Even.zero)

-- ============================================================================
-- 4. Length-Indexed `Vec` / `Fin` Dependent Types & Computational Functions
-- ============================================================================

inductive Vec (α : Type u) : Nat → Type u where
  | nil : Vec α 0
  | cons : {n : Nat} → α → Vec α n → Vec α (n + 1)

def fin_index_val (n : UInt32) (i : Fin n) : UInt32 :=
  i.val

def fin_head_index (n : { n : UInt32 // n > 0 }) : Fin n.val :=
  Fin.mk 0 (by omega)

def vec_len_add (m n : UInt32) : UInt32 :=
  m + n

theorem vec_append_len_comm (m n : Nat) : m + n = n + m := by
  omega

theorem fin_bounds_sound (n : Nat) (i : Fin n) : i.val < n := by
  omega

-- ============================================================================
-- 5. Executable `main` Verifying `Prop` / Type-Arg Erasure
-- ============================================================================

def main : UInt32 :=
  let a := id_u32 20
  let b := vec_len_add 12 10
  let idx := fin_head_index ⟨4, by omega⟩
  let z := fin_index_val 4 idx
  (a + b + z) - 42
