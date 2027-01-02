-- Positive diff fixture: dependent inductive predicate and indexed proofs.

inductive MyEven : Nat → Prop where
  | zero : MyEven 0
  | step : {n : Nat} → MyEven n → MyEven (n + 2)

theorem even_four : MyEven 4 :=
  MyEven.step (MyEven.step MyEven.zero)

theorem even_add_two (n : Nat) (h : MyEven n) : MyEven (n + 2) :=
  MyEven.step h
