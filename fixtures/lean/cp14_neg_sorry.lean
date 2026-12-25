-- CP14 NEGATIVE 1 (Doppio / Kernel Arena): `sorry` must fail closed under `--prove-strict`
theorem forged_sorry (a : Nat) : a = a + 1 := by
  sorry
