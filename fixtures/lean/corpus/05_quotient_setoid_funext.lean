-- Corpus 05: Native Quotients (`Quot`, `Quot.mk`, `Quot.lift`, `Quot.sound`) and `funext`
-- Exercises kernel quotient ι-reduction, soundness of lifting, and function extensionality.

universe u v

theorem quot_lift_const {α : Type u} (r : α → α → Prop) (c : Nat) (a : α) :
    Quot.lift (fun (_ : α) => c) (fun (x y : α) (_ : r x y) => Eq.refl c) (Quot.mk r a) = c := by
  rfl

theorem quot_sound_congr {α : Type u} (r : α → α → Prop) (a b : α) (h : r a b)
    (f : Quot r → Nat) : f (Quot.mk r a) = f (Quot.mk r b) :=
  congrArg.{u + 1, 1} f (Quot.sound h)

theorem quot_eq_rel_lift {α : Type u} {β : Type v} (f : α → β) (a : α) :
    Quot.lift f (fun (x y : α) (h : x = y) => congrArg.{u + 1, v + 1} f h) (Quot.mk (@Eq.{u + 1} α) a) = f a := by
  rfl

theorem funext_swap_args {α : Type u} {β : Type v} (f : α → β → Nat) :
    (fun (x : α) (y : β) => f x y) = f := by
  funext x
  funext y
  rfl

theorem funext_pointwise_chain {α : Type u} {β : Type v} (f g h : α → β)
    (h1 : ∀ x : α, f x = g x) (h2 : ∀ x : α, g x = h x) : f = h := by
  funext x
  exact Eq.trans (h1 x) (h2 x)

#print axioms quot_sound_congr
#print axioms funext_pointwise_chain
