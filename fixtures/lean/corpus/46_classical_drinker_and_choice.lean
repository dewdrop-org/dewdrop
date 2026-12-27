-- Corpus 46: Classical Logic Laws (`Classical.em`, `Classical.byContradiction`, Peirce, Excluded Middle)

theorem c46_em_or_comm (P : Prop) : ¬P ∨ P := by
  by_cases hp : P
  · right; exact hp
  · left; exact hp

theorem c46_dne_iff (P : Prop) : ¬¬P ↔ P := by
  tauto

theorem c46_peirce_nested (P Q R : Prop) : (((P → Q) → P) → P) ∧ (R ∨ ¬R) := by
  tauto

theorem c46_contrapose_iff (P Q : Prop) : (P → Q) ↔ (¬Q → ¬P) := by
  tauto

theorem c46_de_morgan_and (P Q : Prop) : ¬(P ∧ Q) ↔ (¬P ∨ ¬Q) := by
  constructor
  · intro h; by_cases hp : P
    · right; intro hq; exact h (And.intro hp hq)
    · left; exact hp
  · intro h; push_neg; exact h
