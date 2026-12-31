-- Wave E Negative: Layer 10 `done` called while active goal remains -> MUST fail with exit code 4
theorem we_neg_done_l10 (a : Nat) : a + 1 = 5 := by
  have _ : a + 0 = a := by omega
  done
