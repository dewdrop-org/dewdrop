-- Phase 5 Negative Fixture: Forged term passed to `closeMainGoal` in `elab`
-- MUST fail closed (exit 4) because `cic_check_type` rejects `True.intro : False`!

elab "forge_false" : tactic => do
  let bogus := mkConst ``True.intro
  closeMainGoal bogus

theorem bad_forged_elab : False := by
  forge_false
