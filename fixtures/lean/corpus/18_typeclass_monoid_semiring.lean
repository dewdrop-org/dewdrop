-- Corpus 18: Multi-Parameter Typeclasses, `outParam`, Superclass `extends`, and `Coe`
-- Exercises static monomorphized dispatch, superclass inheritance, and algebraic execution.

class HasZero (α : Type) where
  zval : α → α

class AddMonoidLike (α : Type) extends HasZero α where
  combine : α → α → α

class Action (G : Type) (X : outParam Type) where
  act : G → X → X

instance : HasZero UInt64 where
  zval _ := 0

instance : AddMonoidLike UInt64 where
  zval _ := 0
  combine a b := a + b

instance : Action UInt64 UInt64 where
  act g x := g * x + 2

theorem monoid_combine_comm (a b : Nat) : a + b = b + a := by
  omega

theorem monoid_combine_assoc (a b c : Nat) : (a + b) + c = a + (b + c) := by
  omega

def run_tc_algebra (x : UInt64) : UInt64 :=
  let a := Action.act 3 x
  let b := AddMonoidLike.combine a (HasZero.zval a)
  b

def main : IO UInt32 := do
  -- Action.act 3 10 = 32; combine 32 0 = 32
  if run_tc_algebra 10 == 32 then
    return 0
  else
    return 1
