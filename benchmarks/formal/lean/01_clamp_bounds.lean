-- Formal Verification Benchmark 01: Scalar contract (clamp bounds)
def clampU32 (x lo hi : UInt32) : UInt32 :=
  if x < lo then lo else if x > hi then hi else x

theorem clampU32_bounds (x lo hi : UInt32) (h : lo ≤ hi) :
    lo ≤ clampU32 x lo hi ∧ clampU32 x lo hi ≤ hi := by
  unfold clampU32
  split
  · exact ⟨Nat.le_refl _, h⟩
  · split
    · exact ⟨h, Nat.le_refl _⟩
    · rename_i h1 h2
      constructor <;> omega
