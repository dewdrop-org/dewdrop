-- Negative soundness fixture: non-decreasing termination_by recursion.

def badNonTerm (a b : Nat) : Nat :=
  if h : b > 0 then
    badNonTerm b a
  else
    a
termination_by b
