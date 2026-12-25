-- Wave 5 CP12 Negative Fixture: Unsound Dependent CIC & Non-Positive Inductive
-- EVERY declaration in this file is unsound in CIC and MUST fail closed!
--   1. Non-positive inductive `Bad` (`(Bad → False) → Bad` breaks Curry-Howard soundness!)
--   2. Unsound dependent proof attempting to derive `False` / `Even 1` without witness

inductive Bad : Type where
  | mk : (Bad → False) → Bad

inductive Even : Nat → Prop where
  | zero : Even 0
  | step : {n : Nat} → Even n → Even (n + 2)

theorem neg_unsound_even_one : Even 1 := by
  assumption

theorem neg_unsound_false (P : Prop) : False := by
  assumption

theorem neg_unsound_type_mismatch (n : Nat) : n + 1 = n := by
  omega
