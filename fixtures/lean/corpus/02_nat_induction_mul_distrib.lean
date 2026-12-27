-- Corpus 02: Structural induction for Peano multiplication (`Nat.mul`)
-- Proves zero annihilation, identity, and concrete evaluation purely in CIC.

theorem nat_mul_zero (n : Nat) : Nat.mul n 0 = 0 := by
  rfl

theorem nat_zero_mul (n : Nat) : Nat.mul 0 n = 0 := by
  induction n
  · rfl
  · have ih : Nat.mul 0 n = 0 := by assumption
    have hstep : Nat.mul 0 (Nat.succ n) = Nat.add (Nat.mul 0 n) 0 := Eq.refl (Nat.add (Nat.mul 0 n) 0)
    exact Eq.trans hstep ih

theorem nat_zero_add_aux (n : Nat) : Nat.add 0 n = n := by
  induction n
  · rfl
  · congr
    assumption

theorem nat_mul_one (n : Nat) : Nat.mul n 1 = n := by
  induction n
  · rfl
  · have h0 : Nat.mul (Nat.succ n) 1 = Nat.add 0 (Nat.succ n) := Eq.refl (Nat.add 0 (Nat.succ n))
    have h1 : Nat.add 0 (Nat.succ n) = Nat.succ (Nat.add 0 n) := Eq.refl (Nat.succ (Nat.add 0 n))
    exact Eq.trans (Eq.trans h0 h1) (congrArg Nat.succ (nat_zero_add_aux n))

theorem nat_mul_two_concrete : Nat.mul 6 7 = 42 := by
  rfl

#print axioms nat_zero_mul
#guard Nat.mul 6 7 == 42
