-- Phase 5 Negative Fixture: `throwError` inside `elab` tactic
-- MUST fail closed (exit 4)!

elab "always_fail" : tactic => do
  throwError "intentional MetaM failure"

theorem bad_throw_elab (n : Nat) : n = n := by
  always_fail
