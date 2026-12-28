-- Corpus 39: 64-Bit Hardware & Crypto Invariants (Feistel Involution, Bitmask De Morgan, Power-of-2 Alignment)

-- Feistel round XOR involution: `(l ^ f) ^ f = l`
theorem bv_feistel_involution (l f : UInt64) : (l ^^^ f) ^^^ f = l := by
  bv_decide

-- Bitwise De Morgan laws (64-bit)
theorem bv_demorgan_and (a b : UInt64) : ~~~(a &&& b) = ((~~~a) ||| (~~~b)) := by
  bv_decide

theorem bv_demorgan_or (a b : UInt64) : ~~~(a ||| b) = ((~~~a) &&& (~~~b)) := by
  bv_decide

-- XOR-AND-OR arithmetic decomposition: `a + b = (a ^ b) + 2 * (a & b)`
theorem bv_add_xor_and (a b : UInt64) : a + b = (a ^^^ b) + ((a &&& b) <<< 1) := by
  bv_decide

-- Clearing lowest set bit: `(x & (x - 1)) <= x`
theorem bv_clear_lsb_le (x : UInt64) : (x &&& (x - 1)) <= x := by
  bv_decide

-- Page alignment (4096-byte boundary): low 12 bits of `(x & ~~~4095)` are zero
theorem bv_page_align_low_zero (x : UInt64) : ((x &&& (~~~4095)) &&& 4095) = 0 := by
  bv_decide

-- Rotate-like split/recombine identity: `((x >>> 16) <<< 16) | (x & 65535) = x`
theorem bv_split_recombine_16 (x : UInt64) : (((x >>> 16) <<< 16) ||| (x &&& 65535)) = x := by
  bv_decide
