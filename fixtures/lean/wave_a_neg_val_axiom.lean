-- Wave A Negative 2: Value-typed `axiom` registers real type cleanly, but MUST fail closed under `--prove-strict` (exit 4)
axiom magicNat : Nat

def useMagic : Nat := magicNat + 1
