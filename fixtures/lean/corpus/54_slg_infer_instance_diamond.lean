-- Corpus 54: Diamond Typeclass Hierarchy with `extends`, `inferInstance` & `inferInstanceAs`

class C54Base (α : Type) where
  tag : Nat

class C54Left (α : Type) extends C54Base α where
  lval : Nat

class C54Right (α : Type) extends C54Base α where
  rval : Nat

class C54Top (α : Type) extends C54Left α where
  dval : Nat

instance : C54Base Nat where
  tag := 1

instance : C54Left Nat where
  lval := 2

instance : C54Right Nat where
  rval := 3

instance : C54Top Nat where
  dval := 4

theorem c54_synth_top : C54Top Nat := inferInstance

theorem c54_synth_left_as : C54Left Nat := inferInstanceAs (C54Left Nat)

theorem c54_synth_right_as : C54Right Nat := inferInstanceAs (C54Right Nat)
