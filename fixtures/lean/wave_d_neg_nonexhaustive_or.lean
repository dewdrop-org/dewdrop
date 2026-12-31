-- Wave D Fail-Closed Negative Fixture: Non-exhaustive or-pattern in proof mode
inductive Color where
  | red
  | green
  | blue

theorem bad_nonexhaustive_or (c : Color) :
    (match c with | .red | .blue => (1 : Nat)) = 1 := by
  omega
