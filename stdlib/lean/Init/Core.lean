-- Lean 4 `Init.Core` prelude module for Dewdrop.
-- Verified under `dew lean --prove-strict` via `cic_kernel.dew` with zero `sorry` or `assume`.

universe u v w

def Function.id {α : Type u} (a : α) : α := a

def Function.const {α : Type u} {β : Type v} (a : α) (_ : β) : α := a

def Function.comp {α : Type u} {β : Type v} {γ : Type w} (g : β → γ) (f : α → β) (x : α) : γ :=
  g (f x)

theorem Function.id_comp {α : Type u} {β : Type v} (f : α → β) :
    Function.comp.{u, v, v} (@Function.id.{v} β) f = f := by
  funext x
  rfl

theorem Function.comp_id {α : Type u} {β : Type v} (f : α → β) :
    Function.comp.{u, u, v} f (@Function.id.{u} α) = f := by
  funext x
  rfl

theorem Function.comp_assoc {α : Type u} {β : Type v} {γ : Type w}
    (h : γ → γ) (g : β → γ) (f : α → β) :
    Function.comp.{u, v, w} (Function.comp.{v, w, w} h g) f =
      Function.comp.{u, w, w} h (Function.comp.{u, v, w} g f) := by
  funext x
  rfl

theorem Init.Core.eq_symm_symm {α : Type u} {a b : α} (h : a = b) :
    Eq.symm (Eq.symm h) = h := by
  rfl

theorem Init.Core.eq_trans_refl {α : Type u} {a b : α} (h : a = b) :
    Eq.trans h (Eq.refl b) = h := by
  rfl

theorem Init.Core.congr_id {α : Type u} {a b : α} (h : a = b) :
    congrArg (@Function.id.{u} α) h = h := by
  rfl
