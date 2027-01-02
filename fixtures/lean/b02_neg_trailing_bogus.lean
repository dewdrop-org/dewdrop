-- Issue #295 B02 Negative: trailing unknown tactic after goal closes -> MUST fail with exit code 4
theorem b02_neg_trivial_bogus : True := by trivial; bogus_tactic
