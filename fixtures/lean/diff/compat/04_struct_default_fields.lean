-- Compatibility baseline (COMPAT_GAP): structure literal relying on default field values.

structure Limits where
  lo : Nat := 0
  hi : Nat := 100
  step : Nat := 1

def defaultLimits : Limits := { hi := 42 }

theorem defaultLimits_sum : defaultLimits.lo + defaultLimits.hi + defaultLimits.step = 43 := rfl
