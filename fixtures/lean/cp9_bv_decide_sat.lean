-- Wave 4 CP9 E2E fixture: Pure-Dew CDCL SAT & AIG Bit-Blaster (`bv_decide`)
-- Tests 24 hard 32-bit and 64-bit bitvector theorems (up to 10 symbolic variables),
-- all solved via AIG bit-blasting + Tseitin CNF + iterative CDCL + independent linear
-- RUP proof verification (`psat_verify_rup_proof`).

-- ============================================================================
-- 1. 6-var, 8-var, and 10-var Bitwise Algebra, De Morgan, Absorption, Mux
-- ============================================================================

theorem bv64_xor_6var_cancel (a b c d e f : UInt64) :
    ((a ^^^ b) ^^^ (c ^^^ d) ^^^ (e ^^^ f)) ^^^ ((f ^^^ d) ^^^ (b ^^^ e)) = a ^^^ c := by
  bv_decide

theorem bv64_and_or_distrib_6var (a b c d e f : UInt64) :
    (a &&& (b ||| c ||| d ||| e ||| f)) =
    ((a &&& b) ||| (a &&& c) ||| (a &&& d) ||| (a &&& e) ||| (a &&& f)) := by
  bv_decide

theorem bv64_demorgan_8var (a b c d e f g h : UInt64) :
    ~~~((a &&& b) ||| (c &&& d) ||| (e &&& f) ||| (g &&& h)) =
    ((~~~a ||| ~~~b) &&& (~~~c ||| ~~~d) &&& (~~~e ||| ~~~f) &&& (~~~g ||| ~~~h)) := by
  bv_decide

theorem bv64_absorption_6var (a b c d e f : UInt64) :
    ((a ||| b) &&& (a ||| b ||| c ||| d ||| e ||| f)) = (a ||| b) := by
  bv_decide

theorem bv64_xor_8var_assoc (a b c d e f g h : UInt64) :
    (((a ^^^ b) ^^^ (c ^^^ d)) ^^^ ((e ^^^ f) ^^^ (g ^^^ h))) =
    (h ^^^ (g ^^^ (f ^^^ (e ^^^ (d ^^^ (c ^^^ (b ^^^ a))))))) := by
  bv_decide

theorem bv64_10var_parity_mask (a b c d e f g h i j : UInt64) :
    (((a ^^^ b ^^^ c ^^^ d ^^^ e) &&& (i ||| j)) ^^^
     ((f ^^^ g ^^^ h ^^^ e ^^^ d) &&& (i ||| j))) =
    ((a ^^^ b ^^^ c ^^^ f ^^^ g ^^^ h) &&& (i ||| j)) := by
  bv_decide

theorem bv64_mux_select_6var (c1 c2 : Bool) (a b d e : UInt64) :
    (if c1 then (if c2 then a else b) else (if c2 then d else e)) =
    (if c2 then (if c1 then a else d) else (if c1 then b else e)) := by
  bv_decide

theorem bv32_bitwise_8var_mux (a b c d e f m n : UInt32) :
    (((a &&& m) ||| (b &&& ~~~m)) ^^^ ((c &&& m) ||| (d &&& ~~~m))) &&& (e ||| f ||| n) =
    ((((a ^^^ c) &&& m) ||| ((b ^^^ d) &&& ~~~m)) &&& (e ||| f ||| n)) := by
  bv_decide

-- ============================================================================
-- 2. 64-bit Multi-Variable Arithmetic & Subtraction Cancellation
-- ============================================================================

theorem bv64_add_sub_5var (a b c d e : UInt64) :
    ((a + b + c + d + e) - e - d) = (a + b + c) := by
  bv_decide

theorem bv64_add_xor_self (a b : UInt64) :
    ((a + b) ^^^ (a + b)) = 0 := by
  bv_decide

theorem bv64_add_sub_6var_group (a b c d e f : UInt64) :
    ((a + b + c + d + e + f) - (d + e + f)) = (a + b + c) := by
  bv_decide

theorem bv32_add_assoc_comm_5var (a b c d e : UInt32) :
    ((a + b) + (c + (d + e))) = ((e + d) + ((c + b) + a)) := by
  bv_decide

-- ============================================================================
-- 3. Hacker's Delight 64-bit & 32-bit Identities
-- ============================================================================

theorem bv64_hd_add_xor_and (x y : UInt64) :
    (x + y) = ((x ^^^ y) + 2 * (x &&& y)) := by
  bv_decide

theorem bv64_hd_or_xor_and (x y : UInt64) :
    (x ||| y) = ((x ^^^ y) + (x &&& y)) := by
  bv_decide

theorem bv64_hd_and_plus_or (x y : UInt64) :
    ((x &&& y) + (x ||| y)) = (x + y) := by
  bv_decide

theorem bv64_hd_twos_comp_not (x : UInt64) :
    (~~~x + 1) = (0 - x) := by
  bv_decide

theorem bv32_hd_sub_xor_and (x y : UInt32) :
    (x - y) = ((x ^^^ y) - 2 * (~~~x &&& y)) := by
  bv_decide

-- ============================================================================
-- 4. 64-bit Overflow-Free Binary Search Midpoint (Under lo <= hi)
-- ============================================================================

theorem bv64_midpoint_le_hi (lo hi : UInt64) (h : lo ≤ hi) :
    ((lo &&& hi) + ((lo ^^^ hi) >>> 1)) ≤ hi := by
  bv_decide

theorem bv64_midpoint_ge_lo (lo hi : UInt64) (h : lo ≤ hi) :
    lo ≤ ((lo &&& hi) + ((lo ^^^ hi) >>> 1)) := by
  bv_decide

-- ============================================================================
-- 5. 5-var & 8-var Chained Mask, Shift, Barrel-Shift, and Rotate Identities
-- ============================================================================

theorem bv64_rotate_roundtrip (x : UInt64) :
    ((((x <<< 13) ||| (x >>> 51)) >>> 13) ||| (((x <<< 13) ||| (x >>> 51)) <<< 51)) = x := by
  bv_decide

theorem bv64_var_shift_xor_6var (a b c d e s : UInt64) :
    ((a ^^^ b ^^^ c ^^^ d ^^^ e) <<< s) =
    ((a <<< s) ^^^ (b <<< s) ^^^ (c <<< s) ^^^ (d <<< s) ^^^ (e <<< s)) := by
  bv_decide

theorem bv32_shift_mask_chain_5var (a b c d m : UInt32) :
    ((((a &&& m) ||| (b &&& m)) <<< 5) >>> 5) ^^^ ((((c &&& m) ||| (d &&& m)) <<< 5) >>> 5) =
    (((((a ||| b) ^^^ (c ||| d)) &&& m) <<< 5) >>> 5) := by
  bv_decide

-- ============================================================================
-- 6. Multi-Variable Bitvector Hypothesis Reasoning (6+ vars)
-- ============================================================================

theorem bv64_hyp_mask_trans_6var (a b c d e m : UInt64)
    (h1 : (a &&& m) = (b &&& m))
    (h2 : (b &&& m) = (c &&& m))
    (h3 : (d &&& m) = (e &&& m)) :
    (((a ^^^ d) &&& m) = ((c ^^^ e) &&& m)) := by
  bv_decide

theorem bv64_hyp_xor_chain_8var (a b c d e f g h : UInt64)
    (h1 : (a ^^^ b) = (c ^^^ d))
    (h2 : (e ^^^ f) = (g ^^^ h)) :
    ((a ^^^ b ^^^ e ^^^ f) = (c ^^^ d ^^^ g ^^^ h)) := by
  bv_decide
