-- Wave B Negative Fixture 1:
-- An arrow type referencing an unknown domain type MUST fail closed.

theorem bad_arrow_type (f : UnknownArrowDomain → Nat) : 1 + 1 = 2 := by rfl
