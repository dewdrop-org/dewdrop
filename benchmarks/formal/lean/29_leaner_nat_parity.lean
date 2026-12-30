-- Formal Verification Benchmark 29 (Leaner Tactics m13): Inductive parity of consecutive naturals
-- Mirrors Uncharted-Intelligence/leaner profiles/training-tactics.jsonl (`m13`)
theorem consecutive_prod_even (n : Nat) : n * (n + 1) % 2 = 0 := by
  induction n with
  | zero => rfl
  | succ k ih => rw [Nat.succ_mul, Nat.mul_succ]; omega
