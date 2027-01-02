-- Issue #295 B02 Negative: trailing `sorry` after goal closes -> MUST fail with exit code 4
theorem b02_neg_rfl_sorry : 1 = 1 := by rfl; sorry
