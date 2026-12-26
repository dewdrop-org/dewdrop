-- CP14 NEGATIVE 10 (Doppio / Kernel Arena): false bitvector XOR identity must fail closed
theorem forged_bv (a b : UInt32) : ((a ^^^ b) ^^^ a) = a := by
  rw [UInt32.xor_assoc]
