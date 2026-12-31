-- Wave E Negative: `generalize 2 = x` abstracts away `2`, making `x + x = 4` unprovable -> MUST fail with exit code 4
theorem we_neg_generalize : 2 + 2 = 4 := by
  generalize 2 = x
  omega
