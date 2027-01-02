-- Negative soundness fixture: false linear arithmetic goal under omega.

theorem badOmega (a : Nat) : a + 1 = a := by
  omega
