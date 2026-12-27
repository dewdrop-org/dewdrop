-- Lean 4 `Init.WF` — Accessibility & well-founded recursion foundations.

inductive InitAcc (R : Nat → Nat → Prop) : Nat → Prop where
  | intro : ∀ x : Nat, (∀ y : Nat, R y x → InitAcc R y) → InitAcc R x

theorem Init.WF.acc_inv (R : Nat → Nat → Prop) (x : Nat) (h : InitAcc R x) : InitAcc R x :=
  h

theorem Init.WF.nat_pred_lt (n : Nat) (h : n >= 1) : n - 1 < n := by
  omega

theorem Init.WF.nat_halve_lt (n : Nat) (h : n >= 1) : n / 2 < n := by
  omega

theorem Init.WF.nat_mod_lt (a b : Nat) (hb : b >= 1) : a % b < b := by
  omega
