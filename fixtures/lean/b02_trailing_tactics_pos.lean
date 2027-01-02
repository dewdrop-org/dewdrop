-- Issue #295 B02 Positive: valid closing, multi-goal, bullet, brace, paren, `<;>`, `all_goals`, and `done` tactics.

theorem b02_pos_rfl_done : 1 = 1 := by
  rfl
  done

theorem b02_pos_parens : 1 = 1 := by (rfl)

theorem b02_pos_parens_done : 1 = 1 := by (rfl; done)

theorem b02_pos_ctor_semi : 1 = 1 ∧ 2 = 2 := by constructor; rfl; rfl

theorem b02_pos_ctor_done : 1 = 1 ∧ 2 = 2 := by
  constructor
  rfl
  rfl
  done

theorem b02_pos_seq_all : 1 = 1 ∧ 2 = 2 := by constructor <;> rfl

theorem b02_pos_bullets : 1 = 1 ∧ 2 = 2 := by
  constructor
  · rfl
  · rfl

theorem b02_pos_braces : 1 = 1 ∧ 2 = 2 := by
  constructor
  { rfl }
  { rfl }

theorem b02_pos_parens_ctor : 1 = 1 ∧ 2 = 2 := by (constructor; rfl; rfl)

theorem b02_pos_all_goals_omega : 1 + 1 = 2 ∧ 2 + 2 = 4 := by
  constructor
  all_goals omega

theorem b02_pos_parens_omega_done : 1 + 1 = 2 := by (omega; done)

theorem b02_pos_zero_goal_try : 1 = 1 := by rfl; try rfl

theorem b02_pos_zero_goal_repeat : 1 = 1 := by rfl; repeat rfl

theorem b02_pos_zero_goal_all_goals : 1 = 1 := by rfl; all_goals rfl

theorem b02_pos_zero_goal_skip : 1 = 1 := by rfl; skip

theorem b02_pos_leading_skip : 1 = 1 := by skip; rfl

theorem b02_pos_simp_done : 1 = 1 := by simp; done

theorem b02_pos_simp_add_zero_done (n : Nat) : n + 0 = n := by simp; done

theorem b02_pos_simp_zero_goal_try : 1 = 1 := by simp; try rfl

syntax "b02_bt_tac" : tactic
macro_rules
  | `(tactic| b02_bt_tac) => `(tactic| (rfl; rfl))
macro_rules
  | `(tactic| b02_bt_tac) => `(tactic| rfl)

theorem b02_pos_macro_rules_backtrack : 1 = 1 := by b02_bt_tac

theorem b02_pos_65_valid_done : 1 = 1 := by
  rfl; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done; done
