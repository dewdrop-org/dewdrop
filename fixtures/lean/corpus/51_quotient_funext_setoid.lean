-- Corpus 51: Quotient Types (`Quot.mk`, `Quot.lift`, `Quot.sound`), `propext` & `funext`

theorem c51_funext_eta {α : Type} {β : Type} (f : α → β) :
    (fun (x : α) => f x) = f :=
  funext (fun (x : α) => Eq.refl (f x))

theorem c51_funext_pointwise {α : Type} {β : Type} (f g : α → β)
    (h : ∀ x : α, f x = g x) : f = g :=
  funext h

theorem c51_propext_comm (P Q : Prop) : (P ∧ Q) = (Q ∧ P) :=
  propext (Iff.intro (fun h => And.intro (And.right h) (And.left h))
                     (fun h => And.intro (And.right h) (And.left h)))

def C51Rel (a b : Nat) : Prop := True

theorem c51_quot_sound_demo (a b : Nat) :
    Quot.mk C51Rel a = Quot.mk C51Rel b :=
  Quot.sound True.intro

theorem c51_quot_lift_const (a : Nat) :
    Quot.lift (fun (_ : Nat) => 7) (fun (x y : Nat) (_ : C51Rel x y) => Eq.refl 7) (Quot.mk C51Rel a) = 7 := rfl
