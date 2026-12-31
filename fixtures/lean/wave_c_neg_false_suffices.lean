-- Wave C Negative Fixture: false `suffices` proposition MUST fail closed under `--prove-strict`.

def bad_suffices (x : Nat) : Nat :=
  suffices h : 1 = 2 from x
