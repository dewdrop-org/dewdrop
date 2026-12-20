-- Formal Verification Benchmark 01: Scalar contract (clamp bounds)
def clampU32 (x lo hi : UInt32) : UInt32 :=
  if x < lo then lo else if x > hi then hi else x

theorem clampU32_bounds (x lo hi : UInt32) (h : lo ≤ hi) :
    lo ≤ clampU32 x lo hi ∧ clampU32 x lo hi ≤ hi := by
  unfold clampU32
  simp only [UInt32.le_iff_toNat_le, UInt32.lt_iff_toNat_lt] at h ⊢
  split
  · omega
  · split <;> omega
