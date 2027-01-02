-- Issue #295 B02 Negative: trailing `rfl` after goal closes -> MUST fail with exit code 4
theorem b02_neg_rfl_rfl : 1 = 1 := by rfl; rfl
