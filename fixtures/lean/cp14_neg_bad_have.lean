-- CP14 NEGATIVE 6 (Doppio / Kernel Arena): unsound `have` claim inside `def` must fail closed
def badHave (a b : Nat) : Nat :=
  if h : b > 0 then
    have : a % b > b := by omega
    a % b
  else
    a
