-- Positive diff fixture: structural induction on Nat.

theorem add_zero_ind (n : Nat) : n + 0 = n := by
  induction n with
  | zero => rfl
  | succ k ih =>
    omega

theorem add_comm_ind (a b : Nat) : a + b = b + a := by
  induction b with
  | zero => simp
  | succ k ih =>
    omega
