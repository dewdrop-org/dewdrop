-- Formal Verification Benchmark 02: Division-by-zero safety & quotient upper bound
def safeDiv (a b : UInt32) (_hb : b ≥ 1) : UInt32 := a / b

theorem safeDiv_bound (a b : UInt32) (ha : a ≤ 1000) (hb1 : b ≥ 1) (_hb2 : b ≤ 100) :
    safeDiv a b hb1 ≤ 1000 := by
  unfold safeDiv
  simp only [UInt32.le_iff_toNat_le, UInt32.toNat_div] at ha ⊢
  have h1 : a.toNat / b.toNat ≤ a.toNat := Nat.div_le_self a.toNat b.toNat
  omega
