-- Formal Verification Benchmark 03: Relational min/max postconditions
def minU64 (a b : UInt64) : UInt64 := if a < b then a else b
def maxU64 (a b : UInt64) : UInt64 := if a > b then a else b

theorem minU64_le (a b : UInt64) : minU64 a b ≤ a ∧ minU64 a b ≤ b := by
  unfold minU64
  split <;> simp only [UInt64.le_iff_toNat_le, UInt64.lt_iff_toNat_lt] at * <;> omega

theorem maxU64_ge (a b : UInt64) : a ≤ maxU64 a b ∧ b ≤ maxU64 a b := by
  unfold maxU64
  split <;> simp only [UInt64.le_iff_toNat_le, UInt64.lt_iff_toNat_lt] at * <;> omega
