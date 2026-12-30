-- Formal Verification Benchmark 30 (Leaner Tactics m5/m6): Modular congruence & linear system
-- Mirrors Uncharted-Intelligence/leaner profiles/training-tactics.jsonl (`m5`, `m6`)
theorem mod4_implies_mod2 (n : Nat) (h : n % 4 = 3) : n % 2 = 1 := by
  omega

theorem linear_sum_diff (a b : Nat) (h₁ : a + b = 10) (h₂ : a - b = 2) (h₃ : b ≤ a) : a = 6 := by
  omega
