-- Phase 6 Fixture: Full End-to-End Lean 4 / Mathlib-Grade Integration
-- Combines expanded `Init`, universe-polymorphic CIC proofs, `Quot` + `funext`,
-- `induction`/`conv`/`rw`/`cases`, multi-param typeclasses, hygienic macros + `elab`,
-- `#check`/`#print axioms`/`#reduce`/`#guard`, and zero-alloc DewIR execution.

import Init

universe u v w

-- 1. Universe-polymorphic algebraic composition & extensionality
theorem cp20_fun_comp_id {α : Type u} {β : Type v} (f : α → β) :
    Function.comp.{u, v, v} (@Function.id.{v} β) f = f := by
  funext x
  rfl

-- 2. Quotient lifting + universal property
theorem cp20_quot_const {α : Type u} (r : α → α → Prop) (a : α) :
    Quot.lift (fun (_ : α) => 0) (fun (x y : α) (_ : r x y) => Eq.refl 0) (Quot.mk r a) = 0 := by
  rfl

-- 3. Structural `Nat` induction + `rw` + `conv`
theorem cp20_add_zero_left (n : Nat) : Nat.add 0 n = n := by
  induction n
  · rfl
  · congr
    assumption

-- 4. Multi-parameter typeclass with `outParam`
class SemigroupAct (G : Type) (X : outParam Type) where
  act : G → X → X

instance : SemigroupAct UInt64 UInt64 where
  act := fun g x => g * x + 1

-- 5. Hygienic tactic macro + MetaM elaborator
macro "close_eq" : tactic => `(tactic| rfl)

elab "meta_refl" : tactic => do
  let _g ← getMainTarget
  evalTactic (← `(tactic| rfl))

theorem cp20_macro_and_elab (n : Nat) : Nat.add n 0 = n := by
  meta_refl

-- 6. Kernel-checked commands
#check cp20_add_zero_left
#print axioms cp20_add_zero_left
#reduce Nat.add 5 7
#guard Nat.add 5 7 == 12

-- 7. Zero-allocation DewIR execution with higher-order closure & typeclass dispatch
def main : IO UInt32 := do
  let step := fun x => SemigroupAct.act 3 x
  let a := step 4       -- 3*4 + 1 = 13
  let b := step a       -- 3*13 + 1 = 40
  if b == 40 then
    return 0
  else
    return 1
