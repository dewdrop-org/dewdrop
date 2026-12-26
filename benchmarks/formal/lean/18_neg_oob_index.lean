-- Formal Verification Benchmark 18 (NEGATIVE): Off-by-one index bound violation must fail
theorem bad_next_index (i len : UInt32) (hi : i ≤ len) (hlen : len ≤ 1000) :
    i + 1 ≤ len := by
  omega
