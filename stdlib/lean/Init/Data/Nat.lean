-- Lean 4 `Init.Data.Nat` prelude module for Dewdrop.
-- Verified under `dew lean --prove-strict` with zero `sorry` or `assume`.

-- --- Executable & specification definitions ---

def Nat.double (n : Nat) : Nat :=
  n + n

def Nat.isZero (n : Nat) : Bool :=
  n == 0

def Nat.dist (a b : Nat) : Nat :=
  (a - b) + (b - a)

def Nat.clampSub (a b : Nat) : Nat :=
  a - b

def Nat.divTotal (a b : Nat) : Nat :=
  a / b

def Nat.modTotal (a b : Nat) : Nat :=
  a % b

def Nat.clamp (x lo hi : Nat) : Nat :=
  if x < lo then lo else if x > hi then hi else x

def Nat.predMatch (n : Nat) : Nat :=
  match n with
  | 0 => 0
  | k + 1 => k

def Nat.triSum : Nat → Nat
  | 0 => 0
  | n + 1 => (n + 1) + Nat.triSum n

def Nat.addU64 (a b : UInt64) : UInt64 :=
  a + b

def Nat.subU64 (a b : UInt64) : UInt64 :=
  if a <= b then 0 else a - b

def Nat.divU64 (a b : UInt64) : UInt64 :=
  if b == 0 then 0 else a / b

def Nat.modU64 (a b : UInt64) : UInt64 :=
  if b == 0 then a else a % b

def Nat.minU64 (a b : UInt64) : UInt64 :=
  if a <= b then a else b

def Nat.maxU64 (a b : UInt64) : UInt64 :=
  if a >= b then a else b

-- --- Addition theorems ---

@[simp] theorem Nat.add_zero (n : Nat) : n + 0 = n := by
  omega

@[simp] theorem Nat.zero_add (n : Nat) : 0 + n = n := by
  omega

theorem Nat.add_comm (a b : Nat) : a + b = b + a := by
  omega

theorem Nat.add_assoc (a b c : Nat) : (a + b) + c = a + (b + c) := by
  omega

theorem Nat.add_left_comm (a b c : Nat) : a + (b + c) = b + (a + c) := by
  omega

theorem Nat.add_right_cancel (a b c : Nat) (h : a + c = b + c) : a = b := by
  omega

theorem Nat.add_left_cancel (a b c : Nat) (h : c + a = c + b) : a = b := by
  omega

theorem Nat.succ_add (a b : Nat) : (a + 1) + b = (a + b) + 1 := by
  omega

theorem Nat.add_succ (a b : Nat) : a + (b + 1) = (a + b) + 1 := by
  omega

-- --- Multiplication & distributivity theorems ---

@[simp] theorem Nat.mul_zero (n : Nat) : n * 0 = 0 := by
  ring

@[simp] theorem Nat.zero_mul (n : Nat) : 0 * n = 0 := by
  ring

@[simp] theorem Nat.mul_one (n : Nat) : n * 1 = n := by
  ring

@[simp] theorem Nat.one_mul (n : Nat) : 1 * n = n := by
  ring

theorem Nat.mul_comm (a b : Nat) : a * b = b * a := by
  ring

theorem Nat.mul_assoc (a b c : Nat) : (a * b) * c = a * (b * c) := by
  ring

theorem Nat.left_distrib (a b c : Nat) : a * (b + c) = a * b + a * c := by
  ring

theorem Nat.right_distrib (a b c : Nat) : (a + b) * c = a * c + b * c := by
  ring

theorem Nat.mul_two (n : Nat) : n * 2 = n + n := by
  omega

theorem Nat.two_mul (n : Nat) : 2 * n = n + n := by
  omega

-- --- Truncating subtraction theorems ---

@[simp] theorem Nat.sub_zero (n : Nat) : n - 0 = n := by
  omega

@[simp] theorem Nat.zero_sub (n : Nat) : 0 - n = 0 := by
  omega

@[simp] theorem Nat.sub_self (n : Nat) : n - n = 0 := by
  omega

theorem Nat.sub_eq_zero_of_le (a b : Nat) (h : a ≤ b) : a - b = 0 := by
  omega

theorem Nat.add_sub_cancel (a b : Nat) : (a + b) - b = a := by
  omega

theorem Nat.add_sub_cancel_left (a b : Nat) : (a + b) - a = b := by
  omega

theorem Nat.sub_add_cancel (a b : Nat) (h : b ≤ a) : (a - b) + b = a := by
  omega

theorem Nat.sub_le (a b : Nat) : a - b ≤ a := by
  omega

theorem Nat.sub_le_sub_right (a b c : Nat) (h : a ≤ b) : a - c ≤ b - c := by
  omega

-- --- Total division & modulo by zero ---

@[simp] theorem Nat.div_zero (a : Nat) : a / 0 = 0 := by
  simp

@[simp] theorem Nat.mod_zero (a : Nat) : a % 0 = a := by
  simp

-- --- Order theorems ---

theorem Nat.zero_le (n : Nat) : 0 ≤ n := by
  omega

theorem Nat.le_refl (n : Nat) : n ≤ n := by
  omega

theorem Nat.le_trans (a b c : Nat) (h1 : a ≤ b) (h2 : b ≤ c) : a ≤ c := by
  omega

theorem Nat.le_antisymm (a b : Nat) (h1 : a ≤ b) (h2 : b ≤ a) : a = b := by
  omega

theorem Nat.le_total (a b : Nat) : a ≤ b ∨ b ≤ a := by
  omega

theorem Nat.le_succ (n : Nat) : n ≤ n + 1 := by
  omega

theorem Nat.lt_succ_self (n : Nat) : n < n + 1 := by
  omega

theorem Nat.le_add_right (a b : Nat) : a ≤ a + b := by
  omega

theorem Nat.le_add_left (a b : Nat) : b ≤ a + b := by
  omega

theorem Nat.add_le_add_left (a b c : Nat) (h : a ≤ b) : c + a ≤ c + b := by
  omega

theorem Nat.add_le_add_right (a b c : Nat) (h : a ≤ b) : a + c ≤ b + c := by
  omega

theorem Nat.lt_irrefl (n : Nat) : n < n → False := by
  omega

theorem Nat.lt_trans (a b c : Nat) (h1 : a < b) (h2 : b < c) : a < c := by
  omega

-- --- Min & max theorems ---

theorem Nat.min_le_left (a b : Nat) : Nat.min a b ≤ a := by
  omega

theorem Nat.min_le_right (a b : Nat) : Nat.min a b ≤ b := by
  omega

theorem Nat.le_max_left (a b : Nat) : a ≤ Nat.max a b := by
  omega

theorem Nat.le_max_right (a b : Nat) : b ≤ Nat.max a b := by
  omega

theorem Nat.min_comm (a b : Nat) : Nat.min a b = Nat.min b a := by
  omega

theorem Nat.max_comm (a b : Nat) : Nat.max a b = Nat.max b a := by
  omega

theorem Nat.min_add_max (a b : Nat) : Nat.min a b + Nat.max a b = a + b := by
  omega
