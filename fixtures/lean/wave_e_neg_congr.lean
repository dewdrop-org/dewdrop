-- Wave E Negative: `congr 2` leaves unprovable `a = b` -> MUST fail with exit code 4
theorem we_neg_congr (a b : Nat) : (a + 1) + 2 = (b + 1) + 2 := by
  congr 2
  rfl
