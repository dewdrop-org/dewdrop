-- Lean 4 `Init.PropLemmas` — Propositional laws verified via `push_neg`, `contrapose`, `tauto`, `aesop`.

theorem Init.Prop.push_neg_dne (P : Prop) (hp : P) : ¬¬P := by
  push_neg
  exact hp

theorem Init.Prop.push_neg_or (P Q : Prop) (hnp : ¬P) (hnq : ¬Q) : ¬(P ∨ Q) := by
  push_neg
  constructor
  · exact hnp
  · exact hnq

theorem Init.Prop.push_neg_and_left (P Q : Prop) (hnp : ¬P) : ¬(P ∧ Q) := by
  push_neg
  left
  exact hnp

theorem Init.Prop.iff_comm (P Q : Prop) : (P ↔ Q) ↔ (Q ↔ P) := by
  tauto

theorem Init.Prop.curry (P Q R : Prop) : ((P ∧ Q) → R) ↔ (P → Q → R) := by
  tauto

theorem Init.Prop.contrapose_imp (P Q : Prop) (h : ¬Q → ¬P) : P → Q := by
  contrapose
  exact h
