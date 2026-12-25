// Formal Verification Benchmark 13: Bitvector XOR swap & involution identity
lemma XorSwapCorrect(a: bv32, b: bv32)
  ensures ((a ^ b) ^ b) == a
  ensures ((a ^ b) ^ ((a ^ b) ^ b)) == b
{}
