-- Negative Wave 13 fixture: `MetaM` `check` on an ill-typed `Expr.app` MUST fail closed!
elab "w13_bad_check" : tactic => do
  let bad := Expr.app (Expr.const ``Nat.succ []) (Expr.const ``Bool.true [])
  check bad
  closeMainGoal bad

theorem w13_neg_bad_check : Nat := by
  w13_bad_check
