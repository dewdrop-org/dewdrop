-- Lean 4 `Init.Notation` — Core custom notation combinators & equality laws.

def initNotAdd (a b : UInt64) : UInt64 := a + b
infixl:65 " ⊞ " => initNotAdd

theorem Init.Notation.add_op_zero (n : UInt64) : (n ⊞ 0) = n := by
  bv_decide

theorem Init.Notation.mul_op_zero (n : Nat) : Nat.mul n 0 = 0 := rfl

theorem Init.Notation.eq_refl_id {α : Type} (a : α) : a = a := rfl

theorem Init.Notation.ne_zero_succ (n : Nat) : 0 = Nat.succ n → False := by
  nofun
