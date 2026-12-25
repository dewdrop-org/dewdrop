-- CP14 NEGATIVE 11 (Doppio / Kernel Arena): non-positive inductive type must fail closed
inductive BadNeg where
  | mk : (BadNeg → False) → BadNeg
