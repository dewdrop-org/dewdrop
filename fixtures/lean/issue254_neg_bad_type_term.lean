-- Negative regression test for issue #254:
-- A type constructor used where a `Nat` value is expected MUST fail closed in CIC.
def bad : Nat := List Nat
