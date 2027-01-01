-- Wave 12 negative regression: `change` with a non-defeq wildcard must fail closed (exit 4).
theorem bad_change_wildcard (n : Nat) : n + 0 = n := by
  change _ + 1 = _
  rfl
