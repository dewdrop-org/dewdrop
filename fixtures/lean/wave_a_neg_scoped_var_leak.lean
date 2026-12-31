-- Wave A Negative 6: `variable (...) in` must NOT leak variable into subsequent declarations
variable (z : Nat) in
def okVarUse : Nat := z + 1

def leakedVarUse : Nat := z + 1
