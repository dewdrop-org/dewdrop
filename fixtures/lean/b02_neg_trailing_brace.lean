-- Issue #295 B02 Negative: trailing tactic inside braced block -> MUST fail with exit code 4
theorem b02_neg_brace : 1 = 1 := by
  { rfl; rfl }
