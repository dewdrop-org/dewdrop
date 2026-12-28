-- Corpus 07: Intuitionistic Propositional & Predicate Logic Tautologies
-- Proved via CIC proof-term tactics (`intro`, `cases`, `constructor`, `left`, `right`, `have`, `contradiction`).

theorem triple_neg_elim (P : Prop) : (¬ ¬ ¬ P) → ¬ P := by
  intro hnnnp hp
  exact hnnnp (fun hnp => hnp hp)

theorem de_morgan_or_to_and (P Q : Prop) : ¬ (P ∨ Q) → (¬ P ∧ ¬ Q) := by
  intro h
  constructor
  · intro hp
    exact h (Or.inl hp)
  · intro hq
    exact h (Or.inr hq)

theorem de_morgan_and_to_or (P Q : Prop) : (¬ P ∧ ¬ Q) → ¬ (P ∨ Q) := by
  intro h hpq
  cases h
  cases hpq
  · contradiction
  · contradiction

theorem curry_uncurry_iff (P Q R : Prop) : ((P ∧ Q) → R) ↔ (P → Q → R) := by
  constructor
  · intro f hp hq
    exact f (And.intro hp hq)
  · intro g hpq
    exact g (And.left hpq) (And.right hpq)

theorem and_or_distrib_left (P Q R : Prop) : (P ∧ (Q ∨ R)) ↔ ((P ∧ Q) ∨ (P ∧ R)) := by
  constructor
  · intro h
    have hp : P := And.left h
    have hqr : Q ∨ R := And.right h
    cases hqr
    · left; constructor; exact hp; assumption
    · right; constructor; exact hp; assumption
  · intro h
    cases h
    · have hpq : P ∧ Q := by assumption
      constructor
      · exact And.left hpq
      · left; exact And.right hpq
    · have hpr : P ∧ R := by assumption
      constructor
      · exact And.left hpr
      · right; exact And.right hpr

theorem modus_tollens_chain (P Q R : Prop) (f : P → Q) (g : Q → R) (hnr : ¬ R) : ¬ P := by
  intro hp
  exact hnr (g (f hp))

#print axioms and_or_distrib_left
