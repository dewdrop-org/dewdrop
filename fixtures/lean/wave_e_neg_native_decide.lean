-- Wave E Negative: bogus `native_decide` on false equality -> MUST fail with exit code 4
theorem we_neg_native_decide : 2 + 2 = 5 := by
  native_decide
