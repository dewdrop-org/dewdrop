-- Lean 4 `Lean.Elab.Tactic` — Standard `TacticM` combinators & `Qq` quotation helpers.

elab "lean_tactic_auto" : tactic => do
  let g ← getMainGoal
  if ← isForall g then evalTactic (← `(tactic| aesop)) else evalTactic (← `(tactic| first | rfl | assumption | aesop))

elab "lean_tactic_qq_rfl" : tactic => do
  let g ← getMainGoal
  assignExprMVar g (q(rfl))

theorem Lean.Elab.Tactic.auto_prop (P Q : Prop) : (P ∧ Q) → (Q ∧ P) := by
  lean_tactic_auto

theorem Lean.Elab.Tactic.qq_rfl_demo (n : Nat) : n = n := by
  lean_tactic_qq_rfl
