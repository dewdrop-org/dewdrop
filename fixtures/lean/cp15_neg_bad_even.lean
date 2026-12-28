-- Phase 1 Adversarial Negative 6: Wrong indexed inductive witness (`Even.step Even.zero : Even 2 != Even 3`).
inductive Even : Nat → Prop where
  | zero : Even 0
  | step : {n : Nat} → Even n → Even (n + 2)

theorem bad_even_three : Even 3 :=
  Even.step Even.zero
