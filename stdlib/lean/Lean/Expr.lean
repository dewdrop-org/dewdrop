-- Lean 4 `Lean.Expr` — Kernel-verified `MetaM`/`Expr` term-building utilities.

elab "lean_expr_refl" a:term : tactic => do
  let pf := mkEqRefl $a
  check pf
  closeMainGoal pf

elab "lean_expr_symm" h:term : tactic => do
  let pf := mkEqSymm $h
  check pf
  closeMainGoal pf

elab "lean_expr_trans" h1:term h2:term : tactic => do
  let pf := mkEqTrans $h1 $h2
  check pf
  closeMainGoal pf

theorem Lean.Expr.refl_demo (n : Nat) : n = n := by
  lean_expr_refl n

theorem Lean.Expr.symm_demo (a b : Nat) (h : a = b) : b = a := by
  lean_expr_symm h

theorem Lean.Expr.trans_demo (a b c : Nat) (h1 : a = b) (h2 : b = c) : a = c := by
  lean_expr_trans h1 h2
