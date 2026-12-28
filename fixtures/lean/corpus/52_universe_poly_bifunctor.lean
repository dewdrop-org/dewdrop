-- Corpus 52: 3-Universe-Parameter Polymorphic Combinators (`universe u v w`)

universe u v w

def c52_bimap_fn {α : Sort u} {β : Sort v} {γ : Sort w}
    (g : β → γ) (f : α → β) (x : α) : γ := g (f x)

def c52_const {α : Sort u} {β : Sort v} (a : α) (_b : β) : α := a

def c52_swap {α : Sort u} {β : Sort v} {γ : Sort w}
    (f : α → β → γ) (b : β) (a : α) : γ := f a b

theorem c52_bimap_id {α : Sort u} {β : Sort v} (f : α → β) (x : α) :
    c52_bimap_fn (fun y : β => y) f x = f x := rfl

theorem c52_swap_invol {α : Sort u} {β : Sort v} {γ : Sort w}
    (f : α → β → γ) (a : α) (b : β) :
    c52_swap (c52_swap f) a b = f a b := rfl

theorem c52_const_drop {α : Sort u} {β : Sort v} (a : α) (b : β) :
    c52_const a b = a := rfl
