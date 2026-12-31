-- Wave E Negative: `interval_cases x` on unbounded `x : Nat` -> MUST fail with exit code 4
theorem we_neg_interval_unbounded (x : Nat) : x = x := by
  interval_cases x
  rfl
