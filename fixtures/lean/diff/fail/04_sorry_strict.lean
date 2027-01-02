-- diff-expect: reject-strict
-- Negative soundness fixture: sorry must fail closed under --prove-strict.

theorem badSorry (a : Nat) : a = a + 1 := by
  sorry
