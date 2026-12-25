-- Wave 3 CP8 E2E fixture: Proof Tactics Automation
-- Tests upgraded `omega` (32 vars, 256 ineqs, DPLL(LA) disjunction splitting,
-- nested Nat.sub / div / mod / if-select), `ring` / `ring_nf` (powers ^,
-- hypothesis substitution, 16 vars), `simp` / `simp_all` / `dsimp` / `rw`
-- (deep subterm rewriting, conditional rewrites), `norm_num`, pure-Dew DPLL
-- `tauto`, and `decide`.

-- ============================================================================
-- 1. Upgraded `omega`: DPLL(LA) disjunctions, Nat.sub, div/mod, 12+ vars
-- ============================================================================

theorem omega_disj_eq (a : Nat) (h : a = 1 ∨ a = 2) : a ≥ 1 ∧ a ≤ 2 := by
  omega

theorem omega_disj_range (x : Int) (h : x ≤ -5 ∨ x ≥ 5) : x ≠ 0 := by
  omega

theorem omega_not_and (a b : Nat) (h : ¬(a < 5 ∧ b < 5)) : a ≥ 5 ∨ b ≥ 5 := by
  omega

theorem omega_imp_hyp (a b : Nat) (h1 : a ≤ 3 → b ≥ 10) (h2 : a = 2) : b ≥ 10 := by
  omega

theorem omega_neq_split (a b : Int) (h1 : a ≠ b) (h2 : a ≤ b) : a + 1 ≤ b := by
  omega

theorem omega_nested_disj (x : Nat) (h : x = 1 ∨ (x = 2 ∨ x = 3)) : x ≥ 1 ∧ x ≤ 3 := by
  omega

theorem omega_conj_goal (a b : Nat) (h : a < b) : a ≤ b ∧ a + 1 ≤ b := by
  omega

theorem omega_imp_chain (a b c d : Int) : a ≤ b → b ≤ c → c < d → a < d := by
  omega

theorem omega_nat_sub_nested (a b c : Nat) : (a - b) - c = a - (b + c) := by
  omega

theorem omega_nat_sub_cancel (n : Nat) : (n + 5) - 3 - 2 = n := by
  omega

theorem omega_nat_sub_le_lhs (a b : Nat) : a - b ≤ a := by
  omega

theorem omega_nat_div_mod_id (a : Nat) : (a / 2) * 2 + a % 2 = a := by
  omega

theorem omega_nat_div_nested (a : Nat) : (a / 2) / 3 = a / 6 := by
  omega

theorem omega_nat_mod_bound (a : Nat) : a % 7 < 7 := by
  omega

theorem omega_int_div_mod_id (x : Int) : (x / 4) * 4 + x % 4 = x := by
  omega

theorem omega_int_mod_bounds (x : Int) : 0 ≤ x % 5 ∧ x % 5 < 5 := by
  omega

theorem omega_select_eq (x : Nat) : (if x = 0 then 1 else x) ≥ 1 := by
  omega

theorem omega_select_nested (a b : Nat) :
    (if a ≤ b then b - a else a - b) ≥ 0 := by
  omega

theorem omega_12_vars
    (x1 x2 x3 x4 x5 x6 x7 x8 x9 x10 x11 x12 : Int)
    (h1 : x1 ≤ x2) (h2 : x2 ≤ x3) (h3 : x3 ≤ x4) (h4 : x4 ≤ x5)
    (h5 : x5 ≤ x6) (h6 : x6 ≤ x7) (h7 : x7 ≤ x8) (h8 : x8 ≤ x9)
    (h9 : x9 ≤ x10) (h10 : x10 ≤ x11) (h11 : x11 < x12) :
    x1 < x12 := by
  omega

theorem omega_12_vars_sum
    (x1 x2 x3 x4 x5 x6 x7 x8 x9 x10 x11 x12 : Nat)
    (h1 : x1 ≥ 1) (h2 : x2 ≥ 1) (h3 : x3 ≥ 1) (h4 : x4 ≥ 1)
    (h5 : x5 ≥ 1) (h6 : x6 ≥ 1) (h7 : x7 ≥ 1) (h8 : x8 ≥ 1)
    (h9 : x9 ≥ 1) (h10 : x10 ≥ 1) (h11 : x11 ≥ 1) (h12 : x12 ≥ 1) :
    x1 + x2 + x3 + x4 + x5 + x6 + x7 + x8 + x9 + x10 + x11 + x12 ≥ 12 := by
  omega

-- ============================================================================
-- 2. Upgraded `ring` & `ring_nf`: powers `^`, hyp substitution, 14+ vars
-- ============================================================================

theorem ring_sq_sum (a b : Int) : (a + b) ^ 2 = a ^ 2 + 2 * a * b + b ^ 2 := by
  ring

theorem ring_sq_diff (a b : Int) : (a - b) ^ 2 = a ^ 2 - 2 * a * b + b ^ 2 := by
  ring

theorem ring_cube_sum (a b : Int) :
    (a + b) ^ 3 = a ^ 3 + 3 * a ^ 2 * b + 3 * a * b ^ 2 + b ^ 3 := by
  ring

theorem ring_diff_cubes (a b : Int) :
    (a - b) * (a ^ 2 + a * b + b ^ 2) = a ^ 3 - b ^ 3 := by
  ring

theorem ring_pow_zero (x : Int) : x ^ 0 = 1 := by
  ring

theorem ring_pow_mul (x : Int) : (x ^ 2) ^ 3 = x ^ 6 := by
  ring

theorem ring_quartic (a b : Int) :
    (a + b) ^ 4 = a ^ 4 + 4 * a ^ 3 * b + 6 * a ^ 2 * b ^ 2 + 4 * a * b ^ 3 + b ^ 4 := by
  ring

theorem ring_hyp_subst (a b : Int) (h : a = b + 1) :
    a * a = b * b + 2 * b + 1 := by
  ring

theorem ring_hyp_chain (a b c : Int) (h1 : a = b + 1) (h2 : b = c + 2) :
    a ^ 2 = c ^ 2 + 6 * c + 9 := by
  ring

theorem ring_imp_subst (a b : Int) : a = b + 1 → a * a = b * b + 2 * b + 1 := by
  ring

theorem ring_nf_expand (x : Int) : (x + 1) ^ 2 - 2 * x - 1 = x ^ 2 := by
  ring_nf

theorem ring_14_vars
    (a1 a2 a3 a4 a5 a6 a7 a8 a9 a10 a11 a12 a13 a14 : Int) :
    (a1 + a2 + a3 + a4 + a5 + a6 + a7) * (a8 + a9 + a10 + a11 + a12 + a13 + a14) =
    (a8 + a9 + a10 + a11 + a12 + a13 + a14) * (a1 + a2 + a3 + a4 + a5 + a6 + a7) := by
  ring

-- ============================================================================
-- 3. Upgraded `simp`, `simp_all`, `dsimp`, `rw` (deep subterm rewriting)
-- ============================================================================

theorem rw_deep_arith (a b c : Int) (h : a = b) :
    (a + c) * 2 + 3 = (b + c) * 2 + 3 := by
  rw [h]

theorem rw_reverse_deep (a b c : Int) (h : b = a) :
    (a + c) * 2 + 3 = (b + c) * 2 + 3 := by
  rw [← h]

theorem simp_identities (n : Nat) : (n + 0) * 1 + (n - n) = n := by
  simp

theorem simp_pow_zero_one (x : Int) : x ^ 1 + x ^ 0 - 1 = x := by
  simp

theorem simp_nested_hyp (a b c : Int) (h : a = b + 1) :
    (a * 2 + c) = ((b + 1) * 2 + c) := by
  simp [h]

theorem dsimp_if_true (x y : Nat) : (if True then x else y) = x := by
  dsimp

theorem dsimp_if_false (x y : Nat) : (if False then x else y) = y := by
  dsimp

theorem simp_all_mutual (a b c : Int) (h1 : a = b) (h2 : b = c) : a + 1 = c + 1 := by
  simp_all

theorem simp_all_cond_rw (x y : Nat) (h1 : x > 0 → y = 10) (h2 : x = 5) : y = 10 := by
  simp_all

theorem simp_all_select_hyp (x y : Nat) (h : x < y) :
    (if x < y then x + 1 else y + 1) = x + 1 := by
  simp_all

-- ============================================================================
-- 4. New `norm_num`: ground arithmetic, powers, div/mod, Nat/Int/UInt32
-- ============================================================================

theorem norm_num_nat_arith : (2 : Nat) + 3 * 4 = 14 := by
  norm_num

theorem norm_num_nat_pow : (2 : Nat) ^ 10 = 1024 := by
  norm_num

theorem norm_num_nat_div_mod : (100 : Nat) / 7 = 14 ∧ (100 : Nat) % 7 = 2 := by
  norm_num

theorem norm_num_nat_trunc_sub : (3 : Nat) - 10 = 0 := by
  norm_num

theorem norm_num_nat_cmp : (17 : Nat) > 5 ∧ (3 : Nat) ≤ 3 := by
  norm_num

theorem norm_num_int_pow : (-3 : Int) ^ 3 = -27 := by
  norm_num

theorem norm_num_int_arith : (12 : Int) * 12 - 100 = 44 := by
  norm_num

theorem norm_num_u32_add : (100 : UInt32) + 23 = 123 := by
  norm_num

-- ============================================================================
-- 5. New `tauto`: pure-Dew Tseitin CNF + iterative DPLL propositional prover
-- ============================================================================

theorem tauto_em (P : Bool) : P ∨ ¬P := by
  tauto

theorem tauto_dne (P : Bool) : ¬¬P ↔ P := by
  tauto

theorem tauto_demorgan_and (P Q : Bool) : ¬(P ∧ Q) ↔ (¬P ∨ ¬Q) := by
  tauto

theorem tauto_demorgan_or (P Q : Bool) : ¬(P ∨ Q) ↔ (¬P ∧ ¬Q) := by
  tauto

theorem tauto_contrapositive (P Q : Bool) : (P → Q) ↔ (¬Q → ¬P) := by
  tauto

theorem tauto_peirce (P Q : Bool) : ((P → Q) → P) → P := by
  tauto

theorem tauto_syllogism (P Q R : Bool) : (P → Q) → (Q → R) → (P → R) := by
  tauto

theorem tauto_distrib (P Q R : Bool) : (P ∧ (Q ∨ R)) ↔ ((P ∧ Q) ∨ (P ∧ R)) := by
  tauto

theorem tauto_modus_tollens (P Q : Bool) (h1 : P → Q) (h2 : ¬Q) : ¬P := by
  tauto

theorem tauto_disj_syllogism (P Q : Bool) (h1 : P ∨ Q) (h2 : ¬P) : Q := by
  tauto

theorem tauto_ex_falso (P Q : Bool) (h : P ∧ ¬P) : Q := by
  tauto

theorem tauto_iff_symm (P Q : Bool) : (P ↔ Q) ↔ (Q ↔ P) := by
  tauto

theorem tauto_pred_em (a b : Nat) : a < b ∨ ¬(a < b) := by
  tauto

theorem tauto_pred_demorgan (a b c : Nat) :
    ¬(a < b ∧ b < c) ↔ (¬(a < b) ∨ ¬(b < c)) := by
  tauto

-- ============================================================================
-- 6. New `decide`: closed/decidable composite decision procedure
-- ============================================================================

theorem decide_nat_mul : (7 : Nat) * 8 = 56 := by
  decide

theorem decide_nat_pow : (2 : Nat) ^ 8 = 256 := by
  decide

theorem decide_prop_comm (P Q : Bool) : (P ∧ Q) → (Q ∧ P) := by
  decide

theorem decide_nat_lt : ∀ n : Nat, n < n + 1 := by
  decide

theorem decide_bv_xor_self (x : UInt32) : (x ^^^ x) = 0 := by
  decide

theorem decide_bool_ground : (True ∧ False) ∨ True := by
  decide
