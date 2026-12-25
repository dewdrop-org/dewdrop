-- Wave 4 CP10 E2E fixture: K_CORE Certificate Verifiers & Soundness
-- Exercises:
--   1. Farkas-certified `omega` refutations (2-var, 3-var, 4-var, 6-var weighted systems)
--   2. `OP_MATH_NAT_SUB` monotonicity (`a - b <= a`), non-negativity, & sound Nat.sub cancellation
--   3. `ring` canonical sparse-polynomial identities & fixed-width/Int cancellation
--   4. Multi-argument congruence `rw` (Math add/sub/mul/nat_sub/div/mod/select, UInt64)
--   5. Polymorphic / reusable lemma instantiation via `exact` and `apply`
-- Verified under `./build/dew lean --prove-strict fixtures/lean/cp10_kcore_certs.lean`.

import Init

-- ============================================================================
-- 1. Farkas-certified `omega` refutations (2-var, 3-var, 4-var, 6-var)
-- ============================================================================

theorem cp10_farkas_2var_weighted (x y : Int) (h1 : x + y ≤ 5) (h2 : x - y ≤ 3) :
    x ≤ 4 := by
  omega

theorem cp10_farkas_3var_scaled (x y z : Int)
    (h1 : 2 * x + y ≤ 10) (h2 : z - x ≤ 4) :
    y + 2 * z ≤ 18 := by
  omega

theorem cp10_farkas_4var_chain (a b c d : Int)
    (h1 : a ≤ b) (h2 : b ≤ c) (h3 : c ≤ d) :
    a ≤ d := by
  omega

theorem cp10_farkas_4var_sum (a b c d : Int)
    (h1 : a + b ≤ 10) (h2 : b + c ≤ 12) (h3 : c + d ≤ 14) (h4 : d + a ≤ 16) :
    a + b + c + d ≤ 26 := by
  omega

theorem cp10_farkas_6var_cycle (x1 x2 x3 x4 x5 x6 : Int)
    (h1 : x1 + x2 ≤ 10) (h2 : x2 + x3 ≤ 10) (h3 : x3 + x4 ≤ 10)
    (h4 : x4 + x5 ≤ 10) (h5 : x5 + x6 ≤ 10) (h6 : x6 + x1 ≤ 10) :
    x1 + x2 + x3 + x4 + x5 + x6 ≤ 30 := by
  omega

theorem cp10_farkas_nat_nonneg (a b c : Nat)
    (h1 : a + b ≤ 10) (h2 : b + c ≤ 12) :
    a + 2 * b + c ≤ 22 := by
  omega

-- ============================================================================
-- 2. `OP_MATH_NAT_SUB` monotonicity, non-negativity, & sound cancellation
-- ============================================================================

theorem cp10_nat_sub_le_self (a b : Nat) : a - b ≤ a := by
  omega

theorem cp10_nat_sub_nested_le (a b c : Nat) : (a - b) - c ≤ a := by
  omega

theorem cp10_nat_sub_add_cancel_right (a b : Nat) : (a + b) - b = a := by
  omega

theorem cp10_nat_sub_add_cancel_left (a b : Nat) : (a + b) - a = b := by
  omega

theorem cp10_nat_sub_zero_id (a : Nat) : a - 0 = a := by
  omega

theorem cp10_nat_sub_self_zero (a : Nat) : a - a = 0 := by
  omega

theorem cp10_nat_div_mod_nonneg (a : Nat) : a / 3 ≥ 0 ∧ a % 3 ≥ 0 := by
  omega

-- ============================================================================
-- 3. `ring` polynomial identities & algebraic cancellation
-- ============================================================================

theorem cp10_ring_int_add_sub_cancel (a b : Int) : (a + b) - b = a := by
  ring

theorem cp10_ring_int_sub_add_cancel (a b : Int) : (a - b) + b = a := by
  ring

theorem cp10_ring_diff_squares (a b : Int) : (a + b) * (a - b) = a ^ 2 - b ^ 2 := by
  ring

theorem cp10_ring_trinomial_sq (a b c : Int) :
    (a + b + c) ^ 2 = a ^ 2 + b ^ 2 + c ^ 2 + 2 * a * b + 2 * b * c + 2 * a * c := by
  ring

theorem cp10_ring_u32_cancel (a b : UInt32) : (a + b) - b = a := by
  ring

theorem cp10_ring_u64_distrib (a b c : UInt64) : a * (b + c) = a * b + a * c := by
  ring

-- ============================================================================
-- 4. Multi-argument congruence `rw`
-- ============================================================================

theorem cp10_cong_rw_math_add (a b c d : Int) (h1 : a = b) (h2 : c = d) :
    a + c = b + d := by
  rw [h1]
  rw [h2]

theorem cp10_cong_rw_math_mul_sub (a b c d : Int) (h1 : a = b) (h2 : c = d) :
    a * c - a = b * d - b := by
  rw [h1]
  rw [h2]

theorem cp10_cong_rw_nat_sub_div (a b c : Nat) (h : a = b) :
    (a - c) + (a / 2) = (b - c) + (b / 2) := by
  rw [h]

theorem cp10_cong_rw_select (a b c d : Int) (p : Bool) (h1 : a = b) (h2 : c = d) :
    (if p then a else c) = (if p then b else d) := by
  rw [h1]
  rw [h2]

theorem cp10_cong_rw_u64_ops (a b c : UInt64) (h : a = b) :
    (a + c) * a = (b + c) * b := by
  rw [h]

-- ============================================================================
-- 5. Parametric & reusable lemma instantiation across types
-- ============================================================================

theorem cp10_lemma_nat_add_le_right {a b : Nat} : a ≤ a + b := by
  omega

theorem cp10_lemma_int_cancel_add {a b : Int} : (a + b) - b = a := by
  ring

theorem cp10_lemma_u32_xor_cancel (x y : UInt32) : (x ^^^ y) ^^^ y = x := by
  bv_decide

theorem cp10_inst_nat_add_le (m n : Nat) : m ≤ m + n := by
  exact cp10_lemma_nat_add_le_right m n

theorem cp10_inst_int_cancel (p q : Int) : (p + q) - q = p := by
  exact cp10_lemma_int_cancel_add p q

theorem cp10_inst_u32_xor (u v : UInt32) : (u ^^^ v) ^^^ v = u := by
  exact cp10_lemma_u32_xor_cancel u v

theorem cp10_inst_prelude_nat_comm (x y : Nat) : x + y = y + x := by
  exact Nat.add_comm x y

theorem cp10_inst_prelude_int_cancel (x : Int) : x + (-x) = 0 := by
  exact Int.add_neg_cancel x

theorem cp10_inst_prelude_bv_cancel (x y : BitVec 32) : (x + y) - y = x := by
  exact BitVec.add_sub_cancel x y

theorem cp10_inst_prelude_seq_push (s : Seq Nat) (v : Nat) :
    Seq.get (Seq.push s v) (Seq.len s) = v := by
  exact List.seq_push_get_last s v
