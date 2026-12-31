-- Adversarial negative test: missing `outParam` instance MUST fail closed!
class HScaleBad (α : Type) (β : Type) (γ : outParam Type) where
  hScale : α → β → γ

instance : HScaleBad Nat Nat Nat where
  hScale a b := a + b

theorem missing_outparam_inst : HScaleBad.hScale true 4 = 4 := rfl
