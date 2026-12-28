-- Corpus 55: 64-Bit Bit-Twiddling & Overflow-Safe Hardware Identities (`bv_decide`)

-- Overflow-free average identity: `(a & b) + ((a ^ b) >> 1) <= a | b`
theorem bv55_avg_le_or (a b : UInt64) : ((a &&& b) + ((a ^^^ b) >>> 1)) <= (a ||| b) := by
  bv_decide

-- Double negation involution
theorem bv55_not_not (x : UInt64) : ~~~(~~~x) = x := by
  bv_decide

-- Isolate lowest set bit: `(x & (0 - x)) <= x`
theorem bv55_isolate_lsb_le (x : UInt64) : (x &&& (0 - x)) <= x := by
  bv_decide

-- Bitwise absorption: `(a & (a | b)) = a` and `(a | (a & b)) = a`
theorem bv55_absorb_and_or (a b : UInt64) : (a &&& (a ||| b)) = a := by
  bv_decide

theorem bv55_absorb_or_and (a b : UInt64) : (a ||| (a &&& b)) = a := by
  bv_decide

-- Distributivity of AND over XOR: `a & (b ^ c) = (a & b) ^ (a & c)`
theorem bv55_and_xor_distrib (a b c : UInt64) :
    (a &&& (b ^^^ c)) = ((a &&& b) ^^^ (a &&& c)) := by
  bv_decide
