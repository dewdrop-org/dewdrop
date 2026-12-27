-- Wave 8 Adversarial Negative 2: Negative mutual inductive cycle MUST be rejected (`CIC_ERR_NON_POSITIVE`)!
mutual
  inductive BadA : Prop where
    | mk : (BadB → False) → BadA

  inductive BadB : Prop where
    | mk : BadA → BadB
end
