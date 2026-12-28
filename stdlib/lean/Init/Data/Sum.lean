-- Lean 4 `Init.Data.Sum` prelude module for Dewdrop.
-- Verified under `dew lean --prove-strict` via `cic_kernel.dew` with zero `sorry` or `assume`.

universe u

inductive Init.Sum (α : Type u) (β : Type u) : Type u where
  | inl (val : α)
  | inr (val : β)

def Init.Sum.swap {α : Type u} {β : Type u} (s : Init.Sum α β) : Init.Sum β α :=
  match s with
  | Init.Sum.inl a => Init.Sum.inr a
  | Init.Sum.inr b => Init.Sum.inl b

def Init.Sum.isLeft {α : Type u} {β : Type u} (s : Init.Sum α β) : Bool :=
  match s with
  | Init.Sum.inl _ => true
  | Init.Sum.inr _ => false

def Init.Sum.isRight {α : Type u} {β : Type u} (s : Init.Sum α β) : Bool :=
  match s with
  | Init.Sum.inl _ => false
  | Init.Sum.inr _ => true

theorem Init.Sum.swap_inl {α : Type u} {β : Type u} (a : α) :
    Init.Sum.swap (@Init.Sum.inl.{u} α β a) = @Init.Sum.inr.{u} β α a := by
  rfl

theorem Init.Sum.swap_inr {α : Type u} {β : Type u} (b : β) :
    Init.Sum.swap (@Init.Sum.inr.{u} α β b) = @Init.Sum.inl.{u} β α b := by
  rfl

theorem Init.Sum.isLeft_inl {α : Type u} {β : Type u} (a : α) :
    Init.Sum.isLeft (@Init.Sum.inl.{u} α β a) = true := by
  rfl

theorem Init.Sum.isRight_inr {α : Type u} {β : Type u} (b : β) :
    Init.Sum.isRight (@Init.Sum.inr.{u} α β b) = true := by
  rfl
