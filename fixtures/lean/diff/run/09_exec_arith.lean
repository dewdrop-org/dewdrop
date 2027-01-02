-- diff-exec: true
-- diff-exec-rc: 42
-- Positive diff fixture (executable): arithmetic helper + IO UInt32 entry.

def clampAdd (a b : UInt32) : UInt32 :=
  if a + b > 50 then 50 else a + b

theorem add_bound (a b : Nat) (ha : a ≤ 20) (hb : b ≤ 30) : a + b ≤ 50 := by
  omega

def main : IO UInt32 :=
  pure (clampAdd 19 23)
