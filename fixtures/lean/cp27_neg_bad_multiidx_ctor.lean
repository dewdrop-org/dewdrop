-- Negative Wave 15 fixture: 2-index inductive with negative self-occurrence MUST fail closed!
inductive BadMultiIdx : Nat → Nat → Prop where
  | bad : ∀ a b : Nat, (BadMultiIdx a b → False) → BadMultiIdx a b
