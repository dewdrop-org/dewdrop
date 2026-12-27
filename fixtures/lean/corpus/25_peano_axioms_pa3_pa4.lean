-- Corpus 25: Peano Arithmetic Foundations (PA3, PA4, induction, calc chains)

theorem pa3_zero_ne_succ (n : Nat) : 0 = Nat.succ n → False := by
  nofun

theorem pa3_succ_ne_zero (n : Nat) : Nat.succ n = 0 → False := by
  nofun

theorem pa4_succ_inj (a b : Nat) (h : Nat.succ a = Nat.succ b) : a = b := by
  injection h with hab
  exact hab

theorem pa4_succ_succ_inj (a b : Nat) (h : Nat.succ (Nat.succ a) = Nat.succ (Nat.succ b)) : a = b := by
  injection h with h1
  injection h1 with h2
  exact h2

theorem peano_pred_succ (n : Nat) : Nat.pred (Nat.succ n) = n := rfl

theorem peano_add_zero (n : Nat) : Nat.add n 0 = n := rfl

theorem peano_zero_add (n : Nat) : Nat.add 0 n = n := by
  induction n
  · rfl
  · congr; assumption

theorem peano_calc_chain (a b c d : Nat)
    (h1 : a = b) (h2 : b = c) (h3 : c = d) : Nat.succ a = Nat.succ d := by
  calc Nat.succ a = Nat.succ b := congrArg Nat.succ h1
    _ = Nat.succ c := congrArg Nat.succ h2
    _ = Nat.succ d := congrArg Nat.succ h3

#guard Nat.add 17 25 == 42
#guard Nat.mul 6 7 == 42
