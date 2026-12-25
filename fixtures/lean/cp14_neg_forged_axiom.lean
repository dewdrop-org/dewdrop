-- CP14 NEGATIVE 2 (Doppio / Kernel Arena): custom forged `axiom` must fail closed under `--prove-strict`
axiom forged_false : False

theorem boom : 1 = 2 := by
  exact False.elim forged_false
