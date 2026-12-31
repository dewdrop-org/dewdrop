-- Wave E Negative: `subst x` leaves false equation `5 = 6` -> MUST fail with exit code 4
theorem we_neg_subst (x : Nat) (h : x = 5) : x = 6 := by
  subst x
  omega
