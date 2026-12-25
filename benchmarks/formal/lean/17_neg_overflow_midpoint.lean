-- Formal Verification Benchmark 17 (NEGATIVE): Broken midpoint `(lo + hi) / 2` overflow bug
theorem bad_midpoint (lo hi : UInt32) (h : lo ≤ hi) :
    lo ≤ (lo + hi) / 2 ∧ (lo + hi) / 2 ≤ hi := by
  omega
