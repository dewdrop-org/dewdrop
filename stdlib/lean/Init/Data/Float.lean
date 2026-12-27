-- Lean 4 `Init.Data.Float` — IEEE-754 floating-point helpers & Nat conversion helpers.

def Init.Float.absNat (x : Float) : UInt64 :=
  Float.toUInt64 (Float.abs x)

def Init.Float.addNat (a b : UInt64) : Float :=
  Float.ofNat a + Float.ofNat b

theorem Init.Float.scale_bound (n : Nat) : n + n = 2 * n := by
  omega
