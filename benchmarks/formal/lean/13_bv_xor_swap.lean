-- Formal Verification Benchmark 13: Bitvector XOR swap & involution identity
theorem xor_swap_y (a b : UInt32) : ((a ^^^ b) ^^^ b) = a := by
  rw [UInt32.xor_assoc, UInt32.xor_self, UInt32.xor_zero]

theorem xor_swap_x (a b : UInt32) : ((a ^^^ b) ^^^ ((a ^^^ b) ^^^ b)) = b := by
  have h1 : (a ^^^ b) ^^^ b = a := by rw [UInt32.xor_assoc, UInt32.xor_self, UInt32.xor_zero]
  rw [h1, UInt32.xor_comm a b, UInt32.xor_assoc, UInt32.xor_self, UInt32.xor_zero]
