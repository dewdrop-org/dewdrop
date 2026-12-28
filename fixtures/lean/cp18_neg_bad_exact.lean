-- Adversarial Negative Test (Phase 4):
-- `by exact hp` with wrong hypothesis type `P` for goal `Q` MUST fail closed (exit 4).

theorem bad_tac_exact {P Q : Prop} (hp : P) : Q := by
  exact hp
