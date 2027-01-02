-- Compatibility baseline (COMPAT_GAP): well-founded recursion with termination_by and decreasing_by.

def countDown (n : Nat) : Nat :=
  if h : n = 0 then 0 else countDown (n / 2) + 1
termination_by n
decreasing_by
  exact Nat.div_lt_self (Nat.pos_of_ne_zero h) (by decide)

theorem countDown_zero : countDown 0 = 0 := by
  unfold countDown
  rfl
