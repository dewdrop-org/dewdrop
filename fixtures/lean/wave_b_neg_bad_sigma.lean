-- Wave B Negative Fixture 2:
-- A Sigma type with an unknown codomain type MUST fail closed.

theorem bad_sigma_type (p : Σ x : Nat, UnknownSigmaCodomain) : 1 + 1 = 2 := by rfl
