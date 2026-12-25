-- Wave 3 CP7 Negative E2E Fixture: Incomplete `by` proof with an unsolved subgoal.
-- MUST fail closed under `--prove` / `--prove-strict` with exit code 4!

theorem neg_unsolved_second_goal (a b : Nat) (h1 : a ≤ 10) (h2 : b ≤ 20) :
    a ≤ 15 ∧ b ≤ 25 := by
  constructor
  · omega
