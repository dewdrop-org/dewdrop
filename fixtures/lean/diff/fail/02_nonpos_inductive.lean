-- Negative soundness fixture: indirect non-positive inductive via abbrev.

abbrev NegWrap (A : Type) := A → False

inductive BadNonPos : Type where
  | mk : NegWrap BadNonPos → BadNonPos
