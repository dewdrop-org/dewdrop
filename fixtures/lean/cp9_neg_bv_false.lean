-- Wave 4 CP9 Negative Fixture: Adversarial FALSE 64-bit bitvector claims
-- EVERY theorem in this file is mathematically FALSE and MUST be rejected
-- fail-closed by Dewdrop `--prove` with exit code 4 (zero false positives!).

theorem neg_bv64_hd_off_by_one (a b : UInt64) :
    ((a &&& b) + (a ||| b)) = (a + b + 1) := by
  bv_decide

theorem neg_bv64_xor_eq_or (a b : UInt64) :
    (a ^^^ b) = (a ||| b) := by
  bv_decide

theorem neg_bv64_5var_off_by_one (a b c d e : UInt64) :
    ((a + b + c + d + e) - e - d) = (a + b + c + 1) := by
  bv_decide

theorem neg_bv64_6var_xor_missing_term (a b c d e f : UInt64) :
    (a ^^^ b ^^^ c ^^^ d ^^^ e ^^^ f) = (a ^^^ b ^^^ c ^^^ d ^^^ e) := by
  bv_decide

theorem neg_bv64_midpoint_without_hyp (lo hi : UInt64) :
    ((lo &&& hi) + ((lo ^^^ hi) >>> 1)) ≤ hi := by
  bv_decide

theorem neg_bv64_shift_msb_loss (x : UInt64) :
    ((x <<< 1) >>> 1) = x := by
  bv_decide

theorem neg_bv64_hyp_wrong_mask (a b c m n : UInt64)
    (h1 : (a &&& m) = (b &&& m))
    (h2 : (b &&& m) = (c &&& m)) :
    (a &&& n) = (c &&& n) := by
  bv_decide

theorem neg_bv32_demorgan_sign_bug (a b c d e : UInt32) :
    ~~~(a &&& b &&& c &&& d &&& e) = (~~~a &&& ~~~b &&& ~~~c &&& ~~~d &&& ~~~e) := by
  bv_decide
