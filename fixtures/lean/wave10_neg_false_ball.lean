-- Wave 10 Negative Soundness Fixture (`List.decidableBAll`):
-- False bounded universal over a list MUST fail closed (exit 4).

inductive Z4 | z0 | z1 | z2 | z3
  deriving DecidableEq

theorem false_ball_decide : ∀ x ∈ [Z4.z0, Z4.z1], x = Z4.z0 := by decide
