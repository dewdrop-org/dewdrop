-- Lean 4 `Std.Data.DHashMap` — bucket capacity & probe-step invariants.

structure DHashBucket where
  cap : Nat
  len : Nat

def DHashBucket.nextProbe (idx cap : Nat) : Nat :=
  if idx + 1 < cap then idx + 1 else 0

theorem Std.DHashMap.nextProbe_lt (idx cap : Nat) (hc : cap >= 1) :
    DHashBucket.nextProbe idx cap < cap := by
  unfold DHashBucket.nextProbe
  omega

theorem Std.DHashMap.load_bound (len cap : Nat) (h : len <= cap) : len <= cap + 1 := by
  omega

theorem Std.DHashMap.pow2_mask_bound (x : UInt64) : (x &&& 255) <= 255 := by
  bv_decide
