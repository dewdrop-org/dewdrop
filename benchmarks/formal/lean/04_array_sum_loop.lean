-- Formal Verification Benchmark 04: Loop invariant, array bounds safety & termination
def sumLoop (xs : Array UInt32) (i : Nat) (acc : UInt32) (hi : i ≤ xs.size) : UInt32 :=
  if h : i < xs.size then
    sumLoop xs (i + 1) (acc + xs[i]) (by omega)
  else
    acc
termination_by xs.size - i

def sumArray (xs : Array UInt32) : UInt32 := sumLoop xs 0 0 (Nat.zero_le _)
