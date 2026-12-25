-- Lean 4 `Init.Data.Int` prelude module for Dewdrop.
-- Verified under `dew lean --prove-strict` with zero `sorry` or `assume`.

-- --- Executable & specification definitions ---

def Int.abs (x : Int) : Int :=
  if x < 0 then -x else x

def Int.sign (x : Int) : Int :=
  if x < 0 then -1 else if x > 0 then 1 else 0

def Int.min (a b : Int) : Int :=
  if a ≤ b then a else b

def Int.max (a b : Int) : Int :=
  if a ≥ b then a else b

def Int.clamp (x lo hi : Int) : Int :=
  if x < lo then lo else if x > hi then hi else x

def Int.square (x : Int) : Int :=
  x * x

def Int.absI64 (x : Int64) : Int64 :=
  if x < 0 then 0 - x else x

def Int.minI64 (a b : Int64) : Int64 :=
  if a <= b then a else b

def Int.maxI64 (a b : Int64) : Int64 :=
  if a >= b then a else b

-- --- Additive group theorems ---

@[simp] theorem Int.add_zero (a : Int) : a + 0 = a := by
  omega

@[simp] theorem Int.zero_add (a : Int) : 0 + a = a := by
  omega

theorem Int.add_comm (a b : Int) : a + b = b + a := by
  omega

theorem Int.add_assoc (a b c : Int) : (a + b) + c = a + (b + c) := by
  omega

theorem Int.add_left_comm (a b c : Int) : a + (b + c) = b + (a + c) := by
  omega

@[simp] theorem Int.add_neg_cancel (a : Int) : a + (-a) = 0 := by
  omega

@[simp] theorem Int.neg_add_cancel (a : Int) : (-a) + a = 0 := by
  omega

@[simp] theorem Int.neg_neg (a : Int) : -(-a) = a := by
  omega

@[simp] theorem Int.neg_zero : -(0 : Int) = 0 := by
  omega

@[simp] theorem Int.sub_self (a : Int) : a - a = 0 := by
  omega

@[simp] theorem Int.sub_zero (a : Int) : a - 0 = a := by
  omega

theorem Int.zero_sub (a : Int) : 0 - a = -a := by
  omega

theorem Int.sub_eq_add_neg (a b : Int) : a - b = a + (-b) := by
  omega

theorem Int.add_sub_cancel (a b : Int) : (a + b) - b = a := by
  omega

theorem Int.sub_add_cancel (a b : Int) : (a - b) + b = a := by
  omega

theorem Int.neg_add (a b : Int) : -(a + b) = (-a) + (-b) := by
  omega

theorem Int.neg_sub (a b : Int) : -(a - b) = b - a := by
  omega

theorem Int.add_right_cancel (a b c : Int) (h : a + c = b + c) : a = b := by
  omega

theorem Int.add_left_cancel (a b c : Int) (h : c + a = c + b) : a = b := by
  omega

-- --- Commutative ring theorems ---

@[simp] theorem Int.mul_zero (a : Int) : a * 0 = 0 := by
  ring

@[simp] theorem Int.zero_mul (a : Int) : 0 * a = 0 := by
  ring

@[simp] theorem Int.mul_one (a : Int) : a * 1 = a := by
  ring

@[simp] theorem Int.one_mul (a : Int) : 1 * a = a := by
  ring

theorem Int.mul_comm (a b : Int) : a * b = b * a := by
  ring

theorem Int.mul_assoc (a b c : Int) : (a * b) * c = a * (b * c) := by
  ring

theorem Int.left_distrib (a b c : Int) : a * (b + c) = a * b + a * c := by
  ring

theorem Int.right_distrib (a b c : Int) : (a + b) * c = a * c + b * c := by
  ring

theorem Int.mul_neg (a b : Int) : a * (-b) = -(a * b) := by
  ring

theorem Int.neg_mul (a b : Int) : (-a) * b = -(a * b) := by
  ring

theorem Int.neg_mul_neg (a b : Int) : (-a) * (-b) = a * b := by
  ring

theorem Int.diff_squares (a b : Int) : (a + b) * (a - b) = a * a - b * b := by
  ring

theorem Int.square_add (a b : Int) : (a + b) * (a + b) = a * a + 2 * a * b + b * b := by
  ring

theorem Int.square_sub (a b : Int) : (a - b) * (a - b) = a * a - 2 * a * b + b * b := by
  ring

-- --- Order, abs, and sign theorems ---

theorem Int.le_refl (a : Int) : a ≤ a := by
  omega

theorem Int.le_trans (a b c : Int) (h1 : a ≤ b) (h2 : b ≤ c) : a ≤ c := by
  omega

theorem Int.le_antisymm (a b : Int) (h1 : a ≤ b) (h2 : b ≤ a) : a = b := by
  omega

theorem Int.le_total (a b : Int) : a ≤ b ∨ b ≤ a := by
  omega

theorem Int.neg_le_neg (a b : Int) (h : a ≤ b) : -b ≤ -a := by
  omega

theorem Int.add_le_add (a b c d : Int) (h1 : a ≤ b) (h2 : c ≤ d) : a + c ≤ b + d := by
  omega

theorem Int.sub_nonneg_of_le (a b : Int) (h : b ≤ a) : 0 ≤ a - b := by
  omega

theorem Int.abs_nonneg (x : Int) : (if x < 0 then -x else x) ≥ 0 := by
  omega

theorem Int.abs_ge_self (x : Int) : x ≤ (if x < 0 then -x else x) := by
  omega

theorem Int.abs_ge_neg (x : Int) : -x ≤ (if x < 0 then -x else x) := by
  omega

theorem Int.sign_bounds (x : Int) :
    (if x < 0 then -1 else if x > 0 then 1 else 0) ≥ -1 ∧
    (if x < 0 then -1 else if x > 0 then 1 else 0) ≤ 1 := by
  omega
