-- Negative Wave 11 fixture: `nomatch` on a non-contradictory equality MUST fail closed!
theorem bad_nomatch (n m : Nat) (h : n = m) : False := by
  nomatch h
