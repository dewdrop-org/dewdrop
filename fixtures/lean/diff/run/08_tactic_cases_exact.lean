-- Positive diff fixture: Or elimination, exact, and term-mode implication.

theorem or_comm_pf (P Q : Prop) (h : P ∨ Q) : Q ∨ P := by
  cases h with
  | inl hp => exact Or.inr hp
  | inr hq => exact Or.inl hq

theorem modus_tollens (P Q : Prop) (hpq : P → Q) (hnq : ¬Q) : ¬P :=
  fun hp => hnq (hpq hp)
