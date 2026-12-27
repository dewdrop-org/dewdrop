-- Lean 4 `Lean.Meta` — standard MetaM/TacticM helper macros & elaborators.

elab "lean_meta_rfl" : tactic => do
  let g ← getMainTarget
  if ← isProp g then evalTactic (← `(tactic| rfl)) else throwError "expected Prop"

elab "lean_meta_try_tauto" : tactic => do
  try throwError "try fallback" catch _ => evalTactic (← `(tactic| first | rfl | tauto))

theorem Lean.Meta.rfl_check (n : Nat) : n = n := by
  lean_meta_rfl

theorem Lean.Meta.tauto_check (P Q : Prop) : (P ∧ Q) → (Q ∧ P) := by
  lean_meta_try_tauto

theorem Lean.Meta.classical_check (P : Prop) : ¬¬P → P := by
  lean_meta_try_tauto
