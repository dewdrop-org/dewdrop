-- Wave D Fail-Closed Negative Fixture: Non-exhaustive string pattern in proof mode
theorem bad_nonexhaustive_string (s : String) :
    (match s with | "a" | "b" => (1 : Nat)) = 1 := by
  omega
