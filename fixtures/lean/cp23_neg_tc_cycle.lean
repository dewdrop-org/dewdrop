-- Wave 9 Negative: Cyclic typeclass instance MUST be cut by SLG active-goal cycle detection (fail-closed!)

class Loop (α : Type) where
  loopVal : α

instance [Loop α] : Loop α where
  loopVal := Loop.loopVal

theorem bad_cycle : (Loop.loopVal : Nat) = 0 := rfl
