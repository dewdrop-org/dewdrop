-- Corpus 01: Full CIC structural induction for Peano arithmetic (`Nat.add`)
-- Proves right/left identity, successor shift, associativity, and commutativity
-- directly in `cic_kernel.dew` via `induction`, `congr`, `have`, and `Eq.trans`.

theorem nat_add_zero (n : Nat) : Nat.add n 0 = n := by
  rfl

theorem nat_zero_add (n : Nat) : Nat.add 0 n = n := by
  induction n
  · rfl
  · congr
    assumption

theorem nat_succ_add (a b : Nat) : Nat.add (Nat.succ a) b = Nat.succ (Nat.add a b) := by
  induction b
  · rfl
  · congr
    assumption

theorem nat_add_assoc (a b c : Nat) : Nat.add (Nat.add a b) c = Nat.add a (Nat.add b c) := by
  induction c
  · rfl
  · congr
    assumption

theorem nat_add_comm (a b : Nat) : Nat.add a b = Nat.add b a := by
  induction b
  · exact Eq.symm (nat_zero_add a)
  · have ih : Nat.add a b = Nat.add b a := by assumption
    have h1 : Nat.add a (Nat.succ b) = Nat.succ (Nat.add a b) := Eq.refl (Nat.succ (Nat.add a b))
    have h2 : Nat.succ (Nat.add a b) = Nat.succ (Nat.add b a) := congrArg Nat.succ ih
    have h3 : Nat.add (Nat.succ b) a = Nat.succ (Nat.add b a) := nat_succ_add b a
    exact Eq.trans (Eq.trans h1 h2) (Eq.symm h3)

#print axioms nat_add_comm
#guard Nat.add 7 8 == 15
