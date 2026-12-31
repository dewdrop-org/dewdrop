-- Adversarial negative test: invalid Prop law proof in a pure-CIC `instance` MUST fail closed!
class BadSemi (α : Type) where
  op : α → α → α
  op_comm : ∀ a b : α, op a b = op b a

instance : BadSemi Nat where
  op a _ := a
  op_comm a b := rfl
