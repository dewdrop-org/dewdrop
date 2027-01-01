-- Mathlib compatibility slice: Logic, Mathlib attributes, and `ext` on Prop/functions
namespace Mathlib.Logic

@[ext, aesop safe apply]
theorem prop_eq_of_iff (P Q : Prop) (h : P ↔ Q) : P = Q := by
  ext
  exact h

@[to_additive prop_and_comm_add "commutativity of conjunction", simp]
theorem and_comm_eq (P Q : Prop) : (P ∧ Q) = (Q ∧ P) := by
  ext
  constructor
  intro h
  rcases h with ⟨hp, hq⟩
  exact ⟨hq, hp⟩
  intro h
  rcases h with ⟨hq, hp⟩
  exact ⟨hp, hq⟩

@[nolint unusedArguments, gcongr]
theorem contrapose_demo (P Q : Prop) (h : ¬Q → ¬P) : P → Q := by
  contrapose
  exact h

theorem push_neg_demo (P Q : Prop) (hp : ¬P) (hq : ¬Q) : ¬(P ∨ Q) := by
  push_neg
  exact ⟨hp, hq⟩

end Mathlib.Logic
