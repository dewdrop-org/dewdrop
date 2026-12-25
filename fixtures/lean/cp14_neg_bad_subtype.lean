-- CP14 NEGATIVE 8 (Doppio / Kernel Arena): broken subtype witness must fail closed
def badSubtype (xs : Array UInt32) : { idx : Nat // idx ≤ xs.size } :=
  ⟨xs.size + 1, by omega⟩
