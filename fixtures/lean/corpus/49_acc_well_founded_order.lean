-- Corpus 49: Accessibility Predicate (`Acc49`) & Well-Founded Arithmetic Measures

inductive Acc49 (R : Nat → Nat → Prop) : Nat → Prop where
  | intro : ∀ x : Nat, (∀ y : Nat, R y x → Acc49 R y) → Acc49 R x

theorem acc49_step (R : Nat → Nat → Prop) (x : Nat)
    (h : ∀ y : Nat, R y x → Acc49 R y) : Acc49 R x :=
  Acc49.intro x h

theorem wf49_pred_decreases (n : Nat) (h : n >= 1) : n - 1 < n := by
  omega

theorem wf49_div2_decreases (n : Nat) (h : n >= 1) : n / 2 < n := by
  omega

theorem wf49_gcd_mod_decreases (a b : Nat) (hb : b >= 1) : a % b < b := by
  omega

theorem wf49_lex_pair_decreases (a b a1 : Nat) (h : a1 < a) :
    a1 + 1 <= a ∧ b <= b := by
  omega
