-- Wave E Negative: bogus `simpa [h] using hb` on false goal -> MUST fail with exit code 4
theorem we_neg_simpa (a b : Nat) (h : a = b) (hb : b > 0) : a > 100 := by
  simpa [h] using hb
