-- Lean 4 `Init.Data.Option` prelude module for Dewdrop.
-- Verified under `dew lean --prove-strict` via `cic_kernel.dew` with zero `sorry` or `assume`.

universe u

def Init.Option.isSome {α : Type u} (o : Option α) : Bool :=
  match o with
  | Option.none => false
  | Option.some _ => true

def Init.Option.isNone {α : Type u} (o : Option α) : Bool :=
  match o with
  | Option.none => true
  | Option.some _ => false

def Init.Option.getD {α : Type u} (o : Option α) (d : α) : α :=
  match o with
  | Option.none => d
  | Option.some x => x

def Init.Option.map {α : Type u} {β : Type u} (f : α → β) (o : Option α) : Option β :=
  match o with
  | Option.none => Option.none
  | Option.some x => Option.some (f x)

theorem Init.Option.getD_some {α : Type u} (x d : α) :
    Init.Option.getD (Option.some x) d = x := by
  rfl

theorem Init.Option.getD_none {α : Type u} (d : α) :
    Init.Option.getD (@Option.none.{u} α) d = d := by
  rfl

theorem Init.Option.isSome_some {α : Type u} (x : α) :
    Init.Option.isSome (Option.some x) = true := by
  rfl

theorem Init.Option.isNone_none {α : Type u} :
    Init.Option.isNone (@Option.none.{u} α) = true := by
  rfl

theorem Init.Option.map_none {α : Type u} {β : Type u} (f : α → β) :
    Init.Option.map f (@Option.none.{u} α) = @Option.none.{u} β := by
  rfl

theorem Init.Option.map_some {α : Type u} {β : Type u} (f : α → β) (x : α) :
    Init.Option.map f (Option.some x) = Option.some (f x) := by
  rfl
