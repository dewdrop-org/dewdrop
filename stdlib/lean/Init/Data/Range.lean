-- Lean 4 `Init.Data.Range` — Half-open range `[start:stop:step]` invariants.

structure InitRange where
  start : Nat
  stop : Nat
  step : Nat

def InitRange.len (r : InitRange) : Nat :=
  if r.stop > r.start then r.stop - r.start else 0

theorem Init.Range.step_progress (i step stop : Nat) (hs : step >= 1) (hi : i < stop) :
    i + step > i := by
  omega

theorem Init.Range.empty_when_ge (start stop : Nat) (h : start >= stop) :
    stop - start = 0 := by
  omega
