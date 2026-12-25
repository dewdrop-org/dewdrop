-- Wave 5 CP13 Negative Fixture: Unsupported Lean 4 `elab` metaprogramming
-- MUST fail closed (non-zero exit code with a clear source-pointed compile error
-- diagnostic; never silently skipped!).

elab "my_tac" : tactic => do
  pure ()

theorem cp13_neg_elab_unreachable (n : Nat) : n = n := by
  omega
