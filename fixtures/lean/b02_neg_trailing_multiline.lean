-- Issue #295 B02 Negative: trailing multiline tactic after goal closes -> MUST fail with exit code 4
theorem b02_neg_multiline : 1 = 1 := by
  rfl
  exact 42
