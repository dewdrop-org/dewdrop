-- Wave 5 CP13 / Phase 5 Negative Fixture: `elab` tactic doing `pure ()` leaves goal unsolved
-- MUST fail closed (non-zero exit code; never silently succeeds!).

elab "my_tac" : tactic => do
  pure ()

theorem cp13_neg_elab_unreachable (n : Nat) : n = n := by
  my_tac
