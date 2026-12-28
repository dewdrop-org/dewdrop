-- Lean 4 `Init.Data.UInt` — Fixed-width unsigned integer identities (`bv_decide`).

theorem Init.UInt64.add_comm (a b : UInt64) : a + b = b + a := by
  bv_decide

theorem Init.UInt64.xor_self (a : UInt64) : (a ^^^ a) = 0 := by
  bv_decide

theorem Init.UInt64.xor_involution (a b : UInt64) : ((a ^^^ b) ^^^ b) = a := by
  bv_decide

theorem Init.UInt64.and_mask_le (a : UInt64) : (a &&& 255) <= 255 := by
  bv_decide

theorem Init.UInt32.add_comm (a b : UInt32) : a + b = b + a := by
  bv_decide

theorem Init.UInt32.or_self (a : UInt32) : (a ||| a) = a := by
  bv_decide

theorem Init.UInt32.and_self (a : UInt32) : (a &&& a) = a := by
  bv_decide
