-- Wave C Negative Fixture: reachable `nomatch` branch MUST fail closed under `--prove-strict`.

def bad_nomatch (x : Nat) : Nat :=
  if h : x > 0 then
    nomatch h
  else
    0
