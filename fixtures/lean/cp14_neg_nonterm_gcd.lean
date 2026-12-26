-- CP14 NEGATIVE 5 (Doppio / Kernel Arena): non-decreasing `termination_by` must fail closed
def gcdNonTerm (a b : Nat) : Nat :=
  if h : b > 0 then
    gcdNonTerm b a
  else
    a
termination_by b
