-- CP14 NEGATIVE 7 (Doppio / Kernel Arena): invalid call precondition (`i + 2 ≤ xs.size` under `i < xs.size`) must fail closed
def loopBadCall (xs : Array UInt32) (i : Nat) (hi : i ≤ xs.size) : UInt32 :=
  if h : i < xs.size then
    loopBadCall xs (i + 2) (by omega)
  else
    0
termination_by xs.size - i
