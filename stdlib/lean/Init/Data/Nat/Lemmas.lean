-- Lean 4 `Init.Data.Nat.Lemmas` — Peano axioms (PA3, PA4) & Nat arithmetic lemmas.

theorem Init.Nat.zero_ne_succ (n : Nat) : 0 = Nat.succ n → False := by
  nofun

theorem Init.Nat.succ_ne_zero (n : Nat) : Nat.succ n = 0 → False := by
  nofun

theorem Init.Nat.succ_inj (a b : Nat) (h : Nat.succ a = Nat.succ b) : a = b := by
  injection h with hab
  exact hab

theorem Init.Nat.add_zero (n : Nat) : Nat.add n 0 = n := rfl

theorem Init.Nat.add_succ (n m : Nat) : Nat.add n (Nat.succ m) = Nat.succ (Nat.add n m) := rfl

theorem Init.Nat.zero_add (n : Nat) : Nat.add 0 n = n := by
  induction n
  · rfl
  · congr; assumption

theorem Init.Nat.mul_zero (n : Nat) : Nat.mul n 0 = 0 := rfl

theorem Init.Nat.add_comm_arith (a b : Nat) : a + b = b + a := by
  omega

theorem Init.Nat.add_assoc_arith (a b c : Nat) : (a + b) + c = a + (b + c) := by
  omega

theorem Init.Nat.mul_distrib_arith (a b c : Nat) : a * (b + c) = a * b + a * c := by
  ring

theorem Init.Nat.le_refl_arith (a : Nat) : a <= a := by
  omega

theorem Init.Nat.le_trans_arith (a b c : Nat) (h1 : a <= b) (h2 : b <= c) : a <= c := by
  omega
