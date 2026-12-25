-- Wave 2 CP3 E2E fixture: Lean 4 expressions, primitive & math types,
-- total Nat arithmetic (truncating subtraction, total div/mod by 0),
-- Int / ℤ, UInt32 / BitVec 32, let bindings, dependent if (`if h : ...`),
-- and Unicode logical/comparison operators (`∀`, `≤`, `≥`, `≠`, `∧`, `∨`, `→`).

-- --- Nat / ℕ truncating subtraction and total division/modulo ---

theorem nat_trunc_sub : 3 - 5 = 0 := by
  simp

theorem nat_sub_self (n : ℕ) : n - n = 0 := by
  omega

theorem nat_trunc_sub_le (a b : Nat) (h : a ≤ b) : a - b = 0 := by
  omega

theorem nat_div_zero (a : Nat) : a / 0 = 0 := by
  simp

theorem nat_mod_zero (a : Nat) : a % 0 = a := by
  simp

-- --- Int / ℤ arithmetic ---

theorem int_add_sub (a b : Int) : (a + b) - b = a := by
  omega

theorem int_diff_squares (x y : ℤ) : (x + y) * (x - y) = x * x - y * y := by
  ring

theorem int_linear_system (a b : ℤ) (h1 : a + b = 10) (h2 : a - b = 2) : a = 6 := by
  omega

-- --- UInt32 and BitVec 32 ---

theorem u32_xor_cancel (a b : UInt32) : (a ^^^ b) ^^^ b = a := by
  bv_decide

theorem u32_and_le (a b : UInt32) : (a &&& b) ≤ a := by
  bv_decide

theorem bv32_xor_self (x : BitVec 32) : x ^^^ x = 0 := by
  bv_decide

theorem bv32_or_comm (x y : BitVec 32) : (x ||| y) = (y ||| x) := by
  bv_decide

-- --- `let` expressions ---

def let_compute (x : UInt64) : UInt64 :=
  let a := x + 1
  let b := a * 2
  b + 3

theorem let_add_bound (n : ℕ) :
    let m := n + 1
    m > n := by
  omega

-- --- Dependent `if h : x > 0 then ... else ...` ---

def clamped_pred (x : Nat) : Nat :=
  if h : x > 0 then x - 1 else 0

def safe_div_u64 (a b : UInt64) : UInt64 :=
  if h : b > 0 then a / b else 0

theorem dite_pos_branch (x : ℕ) : (if h : x > 0 then x else 1) ≥ 1 := by
  omega

-- --- Unicode operators (`∀`, `≤`, `≥`, `≠`, `∧`, `∨`, `→`) ---

theorem unicode_forall_le : ∀ n : ℕ, n ≤ n + 1 := by
  omega

theorem unicode_imp_ge (a b : ℕ) : a ≥ b → a + 1 ≥ b + 1 := by
  omega

theorem unicode_and_antisymm (a b : ℕ) : (a ≤ b ∧ b ≤ a) → a = b := by
  omega

theorem unicode_neq_trichotomy (a b : ℕ) : a ≠ b → (a < b ∨ b < a) := by
  omega

theorem unicode_le_trans (a b c : ℤ) : a ≤ b → b ≤ c → a ≤ c := by
  omega
