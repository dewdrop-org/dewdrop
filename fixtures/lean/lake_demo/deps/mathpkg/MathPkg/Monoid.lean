-- Local Lake dependency package `MathPkg.Monoid`

def MathPkg.mulAdd (a b c : UInt64) : UInt64 :=
  a * b + c

theorem MathPkg.add_assoc_nat (a b c : Nat) : (a + b) + c = a + (b + c) := by
  omega

theorem MathPkg.zero_add_nat (n : Nat) : 0 + n = n := by
  omega

theorem MathPkg.mul_comm_ring (a b : Int) : a * b = b * a := by
  ring
