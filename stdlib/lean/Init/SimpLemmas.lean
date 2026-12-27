-- Lean 4 `Init.SimpLemmas` — Core propositional & arithmetic simplification identities.

theorem Init.Simp.and_true (P : Prop) : (P ∧ True) ↔ P := by
  tauto

theorem Init.Simp.true_and (P : Prop) : (True ∧ P) ↔ P := by
  tauto

theorem Init.Simp.or_false (P : Prop) : (P ∨ False) ↔ P := by
  tauto

theorem Init.Simp.false_or (P : Prop) : (False ∨ P) ↔ P := by
  tauto

theorem Init.Simp.and_self (P : Prop) : (P ∧ P) ↔ P := by
  tauto

theorem Init.Simp.or_self (P : Prop) : (P ∨ P) ↔ P := by
  tauto

theorem Init.Simp.imp_self (P : Prop) : P → P := by
  tauto

theorem Init.Simp.not_false : ¬False := by
  tauto

theorem Init.Simp.add_zero_nat (n : Nat) : n + 0 = n := by
  omega

theorem Init.Simp.zero_add_nat (n : Nat) : 0 + n = n := by
  omega
