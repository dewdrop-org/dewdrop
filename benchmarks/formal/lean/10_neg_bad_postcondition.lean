-- Formal Verification Benchmark 10 (NEGATIVE): Broken postcondition must fail verification
theorem bad_add (a b : UInt32) (ha : a ≤ 100) (hb : b ≤ 100) : a + b ≤ 50 := by
  omega
