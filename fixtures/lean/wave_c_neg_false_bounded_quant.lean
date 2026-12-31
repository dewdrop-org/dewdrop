-- Wave C Negative Fixture: false bounded quantifier MUST fail closed under `--prove-strict`.

theorem bad_bounded_quant : ∀ x < 5, x < 3 := by omega
