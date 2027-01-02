-- Compatibility baseline (COMPAT_GAP): superclass extends instance synthesis.

class HasZero (α : Type) where
  zero : α

class HasAdd (α : Type) extends HasZero α where
  add : α → α → α

instance : HasAdd Nat where
  zero := 0
  add := fun x y => x + y

def addToZero {α : Type} [HasAdd α] (x : α) : α :=
  HasAdd.add x HasZero.zero

theorem addToZero_nat (n : Nat) : addToZero n = n := by
  simp [addToZero, HasAdd.add, HasZero.zero]
