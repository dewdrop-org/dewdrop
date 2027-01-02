-- Negative soundness fixture: false decidable equality under decide.

theorem badDecide : 2 + 2 = 5 := by
  decide
