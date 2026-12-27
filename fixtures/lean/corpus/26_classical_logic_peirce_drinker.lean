-- Corpus 26: Classical Propositional Logic (LEM, DNE, Peirce's Law, Contrapositive, De Morgan)

theorem classical_lem (P : Prop) : P ∨ ¬P := by
  tauto

theorem classical_dne (P : Prop) : ¬¬P → P := by
  tauto

theorem classical_peirce (P Q : Prop) : ((P → Q) → P) → P := by
  tauto

theorem classical_contrapositive (P Q : Prop) (h : ¬Q → ¬P) : P → Q := by
  intro hp
  by_contra hnq
  exact h hnq hp

theorem classical_by_cases_or (P Q : Prop) (h : ¬P → Q) : P ∨ Q := by
  by_cases hp : P
  · left; exact hp
  · right; exact h hp

theorem classical_imp_to_or (P Q : Prop) (h : P → Q) : ¬P ∨ Q := by
  by_cases hp : P
  · right; exact h hp
  · left; exact hp

theorem classical_not_and_to_or (P Q : Prop) (h : ¬(P ∧ Q)) : ¬P ∨ ¬Q := by
  by_cases hp : P
  · right; intro hq; exact h (And.intro hp hq)
  · left; exact hp

theorem classical_de_morgan_or_fwd (P Q : Prop) : ¬(P ∨ Q) → (¬P ∧ ¬Q) := by
  tauto

theorem classical_de_morgan_or_bwd (P Q : Prop) : (¬P ∧ ¬Q) → ¬(P ∨ Q) := by
  tauto
