-- Positive diff fixture: universe polymorphism in definitions and theorems.

def polyId.{u} {α : Sort u} (x : α) : α := x

theorem polyId_eq.{u} {α : Sort u} (x : α) : polyId x = x := rfl

structure PolyBox.{u} (α : Type u) where
  val : α

theorem polyBox_val.{u} {α : Type u} (x : α) : (PolyBox.mk x).val = x := rfl
