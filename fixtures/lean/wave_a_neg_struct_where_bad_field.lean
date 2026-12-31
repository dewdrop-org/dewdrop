-- Wave A Negative 4: Unknown field in `def ... : Struct where` must fail closed
structure Pt where
  x : Nat
  y : Nat

def badPt : Pt where
  x := 1
  z := 2
