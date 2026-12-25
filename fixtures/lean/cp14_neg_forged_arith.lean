-- CP14 NEGATIVE 3 (Doppio / Kernel Arena): forged arithmetic claim must be refuted
theorem forged_arith (a b : UInt32) (ha : a ≤ 50) (hb : b ≤ 50) : a + b ≤ 99 := by
  omega
