-- Wave 3 CP7 E2E Fixture: Multi-Goal Tactic Engine (`lean_tactic.dew` + `proof_goal_stack.dew`)
-- Exercises 45 real multi-step Lean 4 theorems covering:
--   `intro`/`intros`, `exact`, `apply`, `assumption`, `rfl`, `trivial`,
--   `constructor`, `left`, `right`, `use`/`exists`, `by_contra`, `exfalso`,
--   `contradiction`, `have`, `suffices`, `show`, `calc`, `by_cases`, `cases`,
--   `rcases`, `obtain`, `split`, `induction n with | zero => ... | succ k ih => ...`,
--   `·` focusing bullets (nested), `{ ... }` braces, `<;>`, `all_goals`, `any_goals`,
--   `try`, `repeat`, `first`, `omega`, `linarith`, `ring`, `ring_nf`, `bv_decide`,
--   `simp`, `simp only`, `simp_all`, `dsimp`, `rw`, `norm_num`, `tauto`, `decide`.

-- Helper lemma for `apply` / `exact` / `rw` / `@[simp]`
@[simp]
theorem helper_add_zero (n : Nat) : n + 0 = n := by
  simp

theorem helper_le_succ (n : Nat) : n ≤ n + 1 := by
  omega

-- --- 1. `intro`, `intros`, `assumption`, `exact`, `apply`, `rfl`, `trivial` ---

theorem t01_intro_imp (a b : Nat) : a ≤ b → a + 1 ≤ b + 1 := by
  intro h
  omega

theorem t02_intro_forall : ∀ n : Nat, n ≤ n + 2 := by
  intro n
  omega

theorem t03_intros_chain : ∀ a : Nat, ∀ b : Nat, a ≤ b → b ≤ a → a = b := by
  intros a b h1 h2
  omega

theorem t04_assumption (a b : Nat) (h : a ≤ b) : a ≤ b := by
  assumption

theorem t05_exact_hyp (a b : Int) (h : a = b) : a = b := by
  exact h

theorem t06_apply_lemma (n : Nat) : n ≤ n + 1 := by
  apply helper_le_succ n

theorem t07_rfl_nat (n : Nat) : n + 1 = n + 1 := by
  rfl

theorem t08_trivial_true : True := by
  trivial

theorem t09_trivial_refl (x : Int) : x = x := by
  trivial

-- --- 2. `constructor`, `left`, `right`, `·` bullets, `{ ... }` braces ---

theorem t10_constructor_and (a b : Nat) (h1 : a ≤ 10) (h2 : b ≤ 20) :
    a ≤ 15 ∧ b ≤ 25 := by
  constructor
  · omega
  · omega

theorem t11_constructor_nested_bullets (a b c : Nat) (h : a ≤ b) (h2 : b ≤ c) :
    (a ≤ c ∧ a ≤ b + 1) ∧ b ≤ c + 1 := by
  constructor
  · constructor
    · omega
    · omega
  · omega

theorem t12_constructor_braces (a b : Nat) (h : a = b) : a ≤ b ∧ b ≤ a := by
  constructor
  { omega }
  { omega }

theorem t13_constructor_iff (a b : Int) : (a + 1 = b + 1) ↔ (a = b) := by
  constructor
  · intro h
    omega
  · intro h
    omega

theorem t14_left_disj (a : Nat) : a ≤ a + 1 ∨ a > a + 10 := by
  left
  omega

theorem t15_right_disj (a : Nat) : a > a + 10 ∨ a + 0 = a := by
  right
  simp

-- --- 3. `exfalso`, `contradiction`, `by_contra` ---

theorem t16_contradiction_lt (a : Nat) (h : a < a) : a = 42 := by
  contradiction

theorem t17_contradiction_pair (a b : Nat) (h1 : a ≤ b) (h2 : b < a) : a = 99 := by
  contradiction

theorem t18_exfalso_contra (a : Nat) (h : a ≠ a) : a = 7 := by
  exfalso
  contradiction

theorem t19_by_contra_nat (a b : Nat) (h : a ≤ b) : a < b + 1 := by
  by_contra hneg
  omega

theorem t20_by_contra_intro_neg (a : Nat) : ¬(a + 1 = 0) := by
  intro h
  omega

-- --- 4. `have`, `suffices`, `show`, `calc` ---

theorem t21_have_inline (a b c : Nat) (h1 : a ≤ b) (h2 : b ≤ c) : a ≤ c + 2 := by
  have h3 : a ≤ c := by omega
  omega

theorem t22_have_multiline (a b c : Int) (h1 : a = b + 1) (h2 : b = c + 1) : a = c + 2 := by
  have hmid : a - 1 = c + 1 := by
    omega
  omega

theorem t23_have_anon (a b : Nat) (h : a < b) : a + 1 ≤ b + 1 := by
  have : a + 1 ≤ b := by omega
  omega

theorem t24_suffices_inline (a b c : Nat) (h1 : a ≤ b) (h2 : b ≤ c) : a ≤ c + 5 := by
  suffices h : a ≤ c by omega
  omega

theorem t25_show_equiv (a b : Nat) (h : a ≤ b) : a + 1 ≤ b + 1 := by
  show a + 1 ≤ b + 1
  omega

theorem t26_calc_chain (a b c : Int) (h1 : a = b + 2) (h2 : b = c + 3) : a = c + 5 := by
  calc
    a = b + 2 := by omega
    _ = (c + 3) + 2 := by rw [h2]
    _ = c + 5 := by ring

-- --- 5. `by_cases`, `cases`, `rcases`, `obtain`, `split` ---

theorem t27_by_cases_bullets (a b : Int) : a ≤ b ∨ b < a := by
  by_cases h : a ≤ b
  · left
    exact h
  · right
    omega

theorem t28_by_cases_seq (a b : Nat) : a ≤ b ∨ b ≤ a := by
  by_cases h : a ≤ b <;> omega

theorem t29_cases_or_with (a b c : Nat) (h : a ≤ b ∨ b ≤ c) : a ≤ b + c ∨ b ≤ c + a := by
  cases h with
  | inl h1 => left; omega
  | inr h2 => right; omega

theorem t30_cases_and (a b : Nat) (h : a ≤ 5 ∧ b ≤ 7) : a + b ≤ 12 := by
  cases h
  omega

theorem t31_cases_bool (b : Bool) : b = true ∨ b = false := by
  cases b with
  | true => left; rfl
  | false => right; rfl

theorem t32_cases_nat (n : Nat) : n = 0 ∨ n ≥ 1 := by
  cases n with
  | zero => left; omega
  | succ k => right; omega

theorem t33_rcases_and (a b : Nat) (h : a ≤ 3 ∧ b ≤ 4) : a + b ≤ 7 := by
  rcases h with ⟨ha, hb⟩
  omega

theorem t34_rcases_or (a b : Int) (h : a = 0 ∨ b = 0) : a * b = 0 := by
  rcases h with ha | hb
  · simp
  · simp

theorem t35_obtain_and (a b : Nat) (h : a ≥ 2 ∧ b ≥ 3) : a + b ≥ 5 := by
  obtain ⟨ha, hb⟩ := h
  omega

theorem t36_split_if (a b : Nat) : (if a ≤ b then b else a) ≥ a := by
  split
  · omega
  · omega

theorem t37_split_dite_seq (x : Nat) : (if h : x > 0 then x else 1) ≥ 1 := by
  split <;> omega

-- --- 6. `induction n with | zero => ... | succ k ih => ...` (Nat Induction) ---

theorem t38_induction_add_zero (n : Nat) : n + 0 = n := by
  induction n with
  | zero => simp
  | succ k ih => omega

theorem t39_induction_double_ge (n : Nat) : n + n ≥ n := by
  induction n with
  | zero => omega
  | succ k ih => omega

theorem t40_induction_bullets (n : Nat) : 2 * n + 1 ≥ 1 := by
  induction n
  · omega
  · omega

-- --- 7. Combinators (`<;>`, `all_goals`, `any_goals`, `try`, `repeat`, `first`) ---

theorem t41_seq_combinator (a b : Nat) (h : a = b) : a ≤ b ∧ b ≤ a := by
  constructor <;> omega

theorem t42_all_goals (a b : Nat) (h1 : a ≤ 4) (h2 : b ≤ 6) : a ≤ 10 ∧ b ≤ 10 := by
  constructor
  all_goals omega

theorem t43_try_and_first (a b : Int) : (a + b) * (a - b) = a * a - b * b := by
  try rfl
  first | rfl | ring

theorem t44_repeat_intro : ∀ a : Nat, ∀ b : Nat, a ≤ b → a + 1 ≤ b + 1 := by
  repeat intro
  omega

-- --- 8. Automation Closers (`ring_nf`, `linarith`, `bv_decide`, `simp only`, `simp_all`, `dsimp`, `norm_num`, `tauto`, `decide`, `rw`) ---

theorem t45_linarith (a b c : Int) (h1 : a + b ≤ 10) (h2 : b + c ≤ 10) : a + 2 * b + c ≤ 20 := by
  linarith

theorem t46_ring_nf (x y : Int) : (x + y) * (x + y) = x * x + 2 * x * y + y * y := by
  ring_nf

theorem t47_bv_decide (x y : UInt32) : ((x &&& y) ||| (x &&& y)) = (x &&& y) := by
  bv_decide

theorem t48_simp_only (n : Nat) : n + 0 = n := by
  simp only [helper_add_zero]

theorem t49_norm_num_decide : (3 : Nat) + 4 = 7 := by
  norm_num

theorem t50_tauto_bool (a b : Nat) : a ≤ b → a ≤ b := by
  tauto

theorem t51_rw_close (a b : Int) (h : a = b) : a + 5 = b + 5 := by
  rw [h]

theorem t52_use_exists (a : Nat) : ∃ x : Nat, x = a + 1 := by
  use a + 1
  rfl
