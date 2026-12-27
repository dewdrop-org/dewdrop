-- Corpus 60: Full Lean 4 Grand Finale (Stdlib Imports + 2-Index RTC + SLG `inferInstance` + MetaM/Qq + Mathlib Tactics + `Id.run do` Execution)

import Init.Classical
import Init.Data.Nat.Lemmas
import Lean.Expr

inductive FinaleRTC (R : Nat → Nat → Prop) : Nat → Nat → Prop where
  | refl : ∀ x : Nat, FinaleRTC R x x
  | step : ∀ x y z : Nat, R x y → FinaleRTC R y z → FinaleRTC R x z

theorem finale_rtc_2 (R : Nat → Nat → Prop) (a b c : Nat)
    (h1 : R a b) (h2 : R b c) : FinaleRTC R a c :=
  FinaleRTC.step a b c h1 (FinaleRTC.step b c c h2 (FinaleRTC.refl c))

class FinaleTag (α : Type) where
  ftag : Nat

instance : FinaleTag Nat where
  ftag := 60

theorem finale_inst : FinaleTag Nat := inferInstance

theorem finale_push_neg (P Q : Prop) (h1 : ¬P) (h2 : ¬Q) : ¬(P ∨ Q) := by
  push_neg
  constructor
  · exact h1
  · exact h2

theorem finale_contrapose (P Q : Prop) (h : ¬Q → ¬P) : P → Q := by
  contrapose
  exact h

theorem finale_simpa (a b : Nat) (P : Nat → Prop) (h : a = b) (hb : P b) : P a := by
  simpa [h] using hb

theorem finale_meta_trans (a b c : Nat) (h1 : a = b) (h2 : b = c) : a = c := by
  lean_expr_trans h1 h2

theorem finale_pa3_pa4 (a b : Nat) (h : Nat.succ a = Nat.succ b) : a = b := by
  injection h with hab
  exact hab

#check_failure (Nat.succ Bool.false)
#guard_msgs in #guard Nat.add 30 30 == 60

def finaleExec : UInt64 := Id.run do
  let mut s : UInt64 := 0
  try
    for i in [1:6:1] do
      s := s + i
    if s == 15 then
      throw 45
    s := 0
  catch e =>
    s := s + e
  return s

def main : IO UInt32 := do
  if finaleExec == 60 then return 0 else return 1
