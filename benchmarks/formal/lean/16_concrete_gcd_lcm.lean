-- Formal Verification Benchmark 16: Concrete executable GCD & LCM specification checks
def gcdFuel (fuel a b : Nat) : Nat :=
  match fuel with
  | 0 => a
  | k + 1 => if b == 0 then a else gcdFuel k b (a % b)

def gcdIter (a b : Nat) : Nat := gcdFuel (b + 1) a b

def lcmNat (a b : Nat) : Nat :=
  let g := gcdIter a b
  if g == 0 then 0 else (a / g) * b

theorem gcd_lcm_checks :
    gcdIter 48 18 = 6 ∧ gcdIter 1071 462 = 21 ∧ gcdIter 17 13 = 1 ∧
    gcdIter 0 42 = 42 ∧ lcmNat 12 18 = 36 ∧ lcmNat 21 6 = 42 := by decide
