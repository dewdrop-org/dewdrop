-- Wave 13: Multi-Index Inductives, Full MetaM/Expr/Qq API, Multi-Arm macro_rules & Mathlib Tactics

-- 1. 2-Index Inductive Family (`RTC : Nat → Nat → Prop`) verified end-to-end by `cic_kernel.dew` + `RTC.rec`!
inductive W13RTC (R : Nat → Nat → Prop) : Nat → Nat → Prop where
  | refl : ∀ a : Nat, W13RTC R a a
  | step : ∀ a b c : Nat, R a b → W13RTC R b c → W13RTC R a c

theorem w13_rtc_single (R : Nat → Nat → Prop) (a b : Nat) (h : R a b) : W13RTC R a b :=
  W13RTC.step a b b h (W13RTC.refl b)

theorem w13_rtc_two (R : Nat → Nat → Prop) (a b c : Nat)
    (h1 : R a b) (h2 : R b c) : W13RTC R a c :=
  W13RTC.step a b c h1 (w13_rtc_single R b c h2)

-- 2. `declare_syntax_cat` + `syntax` + multi-arm `macro_rules`
declare_syntax_cat w13_tac_cat
syntax "w13_close" : tactic
macro_rules
  | `(tactic| w13_close) => `(tactic| first | rfl | assumption | aesop)

theorem w13_macro_rfl (n : Nat) : n = n := by
  w13_close

theorem w13_macro_peirce (P Q : Prop) : ((P → Q) → P) → P := by
  w13_close

-- 3. `MetaM` / `Expr` / `Qq` (`q(...)`) builders: `mkEqRefl`, `mkEqSymm`, `mkEqTrans`, `mkCongrArg`, `check`, `isForall`, `assignExprMVar`
elab "w13_meta_refl" a:term : tactic => do
  let g ← getMainGoal
  let pf := mkEqRefl $a
  check pf
  assignExprMVar g pf

elab "w13_meta_symm" h:term : tactic => do
  let pf := mkEqSymm $h
  check pf
  closeMainGoal pf

elab "w13_meta_trans" h1:term h2:term : tactic => do
  let pf := mkEqTrans $h1 $h2
  check pf
  closeMainGoal pf

elab "w13_meta_congr" f:term h:term : tactic => do
  let pf := mkCongrArg $f $h
  check pf
  closeMainGoal pf

elab "w13_meta_qq" : tactic => do
  let g ← getMainTarget
  if ← isForall g then evalTactic (← `(tactic| intro x; exact x)) else closeMainGoal (q(rfl))

theorem w13_test_mk_refl (n : Nat) : n = n := by
  w13_meta_refl n

theorem w13_test_mk_symm (a b : Nat) (h : a = b) : b = a := by
  w13_meta_symm h

theorem w13_test_mk_trans (a b c : Nat) (h1 : a = b) (h2 : b = c) : a = c := by
  w13_meta_trans h1 h2

theorem w13_test_mk_congr (f : Nat → Nat) (a b : Nat) (h : a = b) : f a = f b := by
  w13_meta_congr f h

theorem w13_test_qq_forall (P : Prop) : P → P := by
  w13_meta_qq

theorem w13_test_qq_rfl : 7 = 7 := by
  w13_meta_qq

-- 4. Mathlib CIC tactics: `aesop`, `grind`, `contrapose`, `push_neg`, `simpa`, `exacts`
theorem w13_aesop_disjoint (n : Nat) (h : 0 = Nat.succ n) : False := by
  aesop

theorem w13_grind_prop (P Q : Prop) : (P ∧ Q) → (Q ∧ P) := by
  grind

theorem w13_contrapose_demo (P Q : Prop) (h : ¬Q → ¬P) : P → Q := by
  contrapose
  exact h

theorem w13_push_neg_dne (P : Prop) (hp : P) : ¬¬P := by
  push_neg
  exact hp

theorem w13_push_neg_or (P Q : Prop) (hnp : ¬P) (hnq : ¬Q) : ¬(P ∨ Q) := by
  push_neg
  constructor
  · exact hnp
  · exact hnq

theorem w13_push_neg_and (P Q : Prop) (hnp : ¬P) : ¬(P ∧ Q) := by
  push_neg
  left
  exact hnp

theorem w13_simpa_demo (a b : Nat) (P : Nat → Prop) (h : a = b) (hb : P b) : P a := by
  simpa [h] using hb

theorem w13_exacts_demo (P : Prop) (hp : P) : P := by
  exacts [hp]
