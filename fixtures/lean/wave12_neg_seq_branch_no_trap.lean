-- Wave 12 negative regression: bare `cases a <;> cases b` with no closing tactic
-- must fail closed with exit 4 (never trap with exit 70 scratch exhaustion).
theorem bad_seq_branch_no_close (a b : Bool) : a = b := by
  cases a <;> cases b
