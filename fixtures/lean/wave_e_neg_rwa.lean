-- Wave E Negative: bogus `rwa [h]` does not close goal -> MUST fail with exit code 4
theorem we_neg_rwa (a b : Nat) (h : a = b) : a = 999 := by
  rwa [h]
