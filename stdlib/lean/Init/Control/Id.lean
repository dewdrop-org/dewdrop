-- Lean 4 `Init.Control.Id` — Identity monad `Id` & `Id.run do` laws.

def CtrlId (α : Type) : Type := α

def CtrlId.run {α : Type} (x : CtrlId α) : α := x

def CtrlId.bind {α β : Type} (x : CtrlId α) (f : α → CtrlId β) : CtrlId β := f x

theorem Init.Control.Id.run_eq {α : Type} (x : α) : CtrlId.run x = x := rfl

theorem Init.Control.Id.bind_eq {α β : Type} (x : α) (f : α → β) : CtrlId.bind x f = f x := rfl

def Init.Control.Id.sumDemo : UInt64 := Id.run do
  let mut s : UInt64 := 0
  for i in [1:5:1] do
    s := s + i
  return s
