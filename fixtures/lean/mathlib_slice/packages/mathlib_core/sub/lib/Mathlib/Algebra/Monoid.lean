-- Mathlib compatibility slice: `outParam` typeclass synthesis + diamond-safe multi-parent `extends`
namespace Mathlib.Algebra

theorem nat_zero_add (n : Nat) : 0 + n = n := by
  induction n with
  | zero => rfl
  | succ k ih => exact congrArg Nat.succ ih

theorem nat_succ_add (a b : Nat) : Nat.succ a + b = Nat.succ (a + b) := by
  induction b with
  | zero => rfl
  | succ k ih => exact congrArg Nat.succ ih

theorem nat_add_comm (a b : Nat) : a + b = b + a := by
  induction b with
  | zero => exact Eq.symm (nat_zero_add a)
  | succ k ih => exact Eq.trans (congrArg Nat.succ ih) (Eq.symm (nat_succ_add k a))

theorem nat_add_assoc (a b c : Nat) : (a + b) + c = a + (b + c) := by
  induction c with
  | zero => rfl
  | succ k ih => exact congrArg Nat.succ ih

class HScale (α : Type) (β : Type) (γ : outParam Type) where
  hScale : α → β → γ

class MySemigroup (α : Type) where
  op : α → α → α
  op_assoc : ∀ a b c : α, op (op a b) c = op a (op b c)

class MyMonoid (α : Type) extends MySemigroup α where
  one : α
  one_op : ∀ a : α, MySemigroup.op one a = a

class MyCommSemigroup (α : Type) extends MySemigroup α where
  op_comm : ∀ a b : α, MySemigroup.op a b = MySemigroup.op b a

-- Pure diamond marker class with two parents and no `where` clause!
-- Flattens `MyCommSemigroup.op_comm` onto `MyCommMonoid` sharing `MyMonoid.toMySemigroup`
-- so `toMyCommSemigroup.toMySemigroup ≡ toMyMonoid.toMySemigroup` definitionally!
class MyCommMonoid (α : Type) extends MyMonoid α, MyCommSemigroup α

instance : HScale Nat Nat Nat where
  hScale a b := a + b

instance : MySemigroup Nat where
  op a b := a + b
  op_assoc a b c := nat_add_assoc a b c

instance : MyMonoid Nat where
  one := 0
  one_op a := nat_zero_add a

instance : MyCommSemigroup Nat where
  op_comm a b := nat_add_comm a b

-- Empty `where` instance synthesizing both diamond superclasses automatically!
instance : MyCommMonoid Nat where

section
variable {α : Type} [MyCommMonoid α]
local infixl:65 " ⋆ " => MySemigroup.op

@[to_additive add_op_one_left]
theorem op_one_right (a : α) : a ⋆ MyMonoid.one = a := by
  rw [MyCommSemigroup.op_comm, MyMonoid.one_op]

theorem op_left_comm (a b c : α) : a ⋆ (b ⋆ c) = b ⋆ (a ⋆ c) := by
  rw [← MySemigroup.op_assoc, MyCommSemigroup.op_comm a b, MySemigroup.op_assoc]

end

theorem hscale_nat_eval (a b : Nat) : HScale.hScale a b = a + b := rfl

end Mathlib.Algebra
