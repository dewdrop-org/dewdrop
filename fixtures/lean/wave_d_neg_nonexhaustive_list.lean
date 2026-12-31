-- Wave D Fail-Closed Negative Fixture: Non-exhaustive fixed-length list pattern in proof mode
theorem bad_nonexhaustive_list (xs : List Nat) :
    (match xs with | [] => (0 : Nat) | [a] => a) = 0 := by
  omega
