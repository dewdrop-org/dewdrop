-- Issue #295 B02 Negative: trailing tactic inside parenthesized block -> MUST fail with exit code 4
theorem b02_neg_parens : 1 = 1 := by (rfl; rfl)
