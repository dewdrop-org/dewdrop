-- Wave E Negative: bogus `contrapose` with wrong implication -> MUST fail with exit code 4
theorem we_neg_contrapose (P Q : Prop) (h : ¬P → ¬Q) : P → Q := by
  contrapose
  exact h
