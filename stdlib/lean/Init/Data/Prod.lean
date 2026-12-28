-- Lean 4 `Init.Data.Prod` prelude module for Dewdrop.
-- Verified under `dew lean --prove-strict` via `cic_kernel.dew` with zero `sorry` or `assume`.

universe u

def Init.Prod.swap {α : Type u} {β : Type u} (p : Prod α β) : Prod β α :=
  Prod.mk (Prod.snd p) (Prod.fst p)

def Init.Prod.map {α : Type u} {β : Type u} (f : α → α) (g : β → β) (p : Prod α β) : Prod α β :=
  Prod.mk (f (Prod.fst p)) (g (Prod.snd p))

theorem Init.Prod.fst_mk_poly {α : Type u} {β : Type u} (a : α) (b : β) :
    Prod.fst (Prod.mk a b) = a := by
  rfl

theorem Init.Prod.snd_mk_poly {α : Type u} {β : Type u} (a : α) (b : β) :
    Prod.snd (Prod.mk a b) = b := by
  rfl

theorem Init.Prod.swap_mk {α : Type u} {β : Type u} (a : α) (b : β) :
    Init.Prod.swap (Prod.mk a b) = Prod.mk b a := by
  rfl

theorem Init.Prod.swap_swap_mk {α : Type u} {β : Type u} (a : α) (b : β) :
    Init.Prod.swap (Init.Prod.swap (Prod.mk a b)) = Prod.mk a b := by
  rfl

theorem Init.Prod.map_mk {α : Type u} {β : Type u} (f : α → α) (g : β → β) (a : α) (b : β) :
    Init.Prod.map f g (Prod.mk a b) = Prod.mk (f a) (g b) := by
  rfl
