-- Wave 10 Negative Soundness Fixture:
-- Finite-enum `∀` `by decide` MUST fail closed (exit 4)
-- when any enum case evaluates to `Decidable.isFalse`.

inductive Z4 | z0 | z1 | z2 | z3
  deriving DecidableEq

theorem false_enum_forall_decide : ∀ a : Z4, a = Z4.z0 := by decide
