-- CP14 NEGATIVE 9 (Doppio / Kernel Arena): false nonlinear ring identity (missing factor of 2) must fail closed
theorem forged_ring (a b : Nat) :
    (a + b) * (a + b) = a * a + a * b + b * b := by
  omega
