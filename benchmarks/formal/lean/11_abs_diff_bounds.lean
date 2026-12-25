-- Formal Verification Benchmark 11: Symmetric absolute difference & upper bound
def absDiff (a b : Nat) : Nat :=
  if a ≥ b then a - b else b - a

theorem absDiff_symm_bound (a b : Nat) :
    absDiff a b = absDiff b a ∧ (absDiff a b ≤ a ∨ absDiff a b ≤ b) := by
  unfold absDiff
  split <;> split <;> omega
