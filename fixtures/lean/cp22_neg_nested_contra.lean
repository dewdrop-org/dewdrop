-- Wave 8 Adversarial Negative 1: Contravariant nested inductive MUST be rejected (`CIC_ERR_NON_POSITIVE`)!
inductive Contra (α : Type) where
  | mk : (α → False) → Contra α

inductive BadNested where
  | mk : Contra BadNested → BadNested
