-- Wave A Negative 1: `def ... := sorry` must fail closed under `--prove-strict` (exit 4)
def badSorry (x : Nat) : Nat := sorry
