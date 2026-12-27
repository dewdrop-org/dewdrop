-- Corpus 45: Mathlib Tactics (`push_neg`, `contrapose`, `simpa`, `aesop`, `grind`, `exacts`)

theorem c45_push_neg_dne (P : Prop) (hp : P) : ¬¬P := by
  push_neg
  exacts [hp]

theorem c45_push_neg_or (P Q : Prop) (h1 : ¬P) (h2 : ¬Q) : ¬(P ∨ Q) := by
  push_neg
  constructor
  · exacts [h1]
  · exacts [h2]

theorem c45_push_neg_and (P Q : Prop) (h2 : ¬Q) : ¬(P ∧ Q) := by
  push_neg
  right
  exact h2

theorem c45_contrapose (P Q : Prop) (h : ¬Q → ¬P) : P → Q := by
  contrapose
  exact h

theorem c45_simpa_rw (a b : Nat) (P : Nat → Prop) (h : a = b) (hb : P b) : P a := by
  simpa [h] using hb

theorem c45_aesop_bool_contra (h : Bool.true = Bool.false) (P : Prop) : P := by
  aesop

theorem c45_grind_iff (P Q : Prop) : (P ↔ Q) → (Q ↔ P) := by
  grind
