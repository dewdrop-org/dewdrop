-- Wave 11 Negative Soundness Fixture:
-- Inline `(by decide)` inside `exact absurd h (by decide)` MUST fail closed (exit 4)
-- when the decided proposition evaluates to `Decidable.isFalse`!

theorem neg_inline_decide_false (h : true = true) : false = true := by
  exact absurd h (by decide)
