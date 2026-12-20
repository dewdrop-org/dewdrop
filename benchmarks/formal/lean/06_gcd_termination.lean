-- Formal Verification Benchmark 06: Euclidean GCD termination proof
def gcdNat (a b : Nat) : Nat :=
  if h : b > 0 then
    have : a % b < b := Nat.mod_lt a h
    gcdNat b (a % b)
  else
    a
termination_by b
