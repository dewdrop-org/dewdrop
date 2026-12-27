-- Corpus 34: Universe-Polymorphic Higher-Order Combinators, Named Args, `@f`, Auto-Implicits

universe u v w

def polyId {α : Sort u} (x : α) : α := x

def polyConst {α : Sort u} {β : Sort v} (a : α) (_b : β) : α := a

def polyComp {α : Sort u} {β : Sort v} {γ : Sort w}
    (f : β → γ) (g : α → β) (x : α) : γ := f (g x)

def polyFlip {α : Sort u} {β : Sort v} {γ : Sort w}
    (f : α → β → γ) (b : β) (a : α) : γ := f a b

def subPair (left : Nat) (right : Nat) : Nat := Nat.sub left right

theorem poly_id_law {α : Sort u} (x : α) : @polyId.{u} α x = x := rfl

theorem poly_const_law {α : Sort u} {β : Sort v} (a : α) (b : β) :
    polyConst a b = a := rfl

theorem poly_comp_id_left {α : Sort u} {β : Sort v} (f : α → β) (x : α) :
    polyComp (@polyId.{v} β) f x = f x := rfl

theorem poly_comp_id_right {α : Sort u} {β : Sort v} (f : α → β) (x : α) :
    polyComp f (@polyId.{u} α) x = f x := rfl

theorem poly_flip_invol {α : Sort u} {β : Sort v} {γ : Sort w}
    (f : α → β → γ) (a : α) (b : β) :
    polyFlip (polyFlip f) a b = f a b := rfl

theorem named_arg_eval : subPair (right := 3) (left := 10) = 7 := rfl

-- Auto-implicit type variable `α`
def autoDup (x : α) : Prod α α := Prod.mk x x

theorem auto_dup_fst (x : Nat) : Prod.fst (autoDup x) = x := rfl
