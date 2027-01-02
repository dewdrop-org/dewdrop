-- Issue #295 B02 Negative: Layer 10 trailing tactic after `omega` closes goal -> MUST fail with exit code 4
theorem b02_neg_omega_rfl : 1 + 1 = 2 := by
  omega
  rfl
