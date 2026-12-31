-- Regression test for issue #261:
-- Per-declaration recovery in `--prove-only` mode and specific layer+construct diagnostics.
-- Must recover past unsupported/refuted declarations, prove `t1` and `t2`, report
-- specific `lean(<layer>): ...` diagnostics + per-declaration verdicts, and STILL fail
-- closed (exit code 4) because not all declarations succeeded.

theorem t1 : 1 + 1 = 2 := by rfl

def bad_expr : Nat := @unknown_construct

theorem bad_type (x : UnknownCustomType) : 1 + 1 = 2 := by rfl

theorem bad_tactic : 1 + 1 = 2 := by
  unknown_custom_tactic

theorem bad_refuted : 1 + 1 = 3 := by
  omega

theorem t2 : 2 + 2 = 4 := by rfl
