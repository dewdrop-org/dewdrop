-- Wave E Negative: `fin_cases x` where one case (x = 2) fails `x < 2` -> MUST fail with exit code 4
theorem we_neg_fin_cases (x : Fin 3) : x < 2 := by
  fin_cases x <;> omega
