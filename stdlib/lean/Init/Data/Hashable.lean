-- Lean 4 `Init.Data.Hashable` — Deterministic hash mixing & equality congruence laws.

def Init.Hashable.mixHash (a b : UInt64) : UInt64 :=
  (a ^^^ (b * 1099511628211)) ^^^ (a >>> 16)

theorem Init.Hashable.mix_congr (a1 a2 b : UInt64) (h : a1 = a2) :
    Init.Hashable.mixHash a1 b = Init.Hashable.mixHash a2 b := by
  rw [h]
  rfl

theorem Init.Hashable.bucket_mask (h : UInt64) : (h &&& 1023) < 1024 := by
  bv_decide
