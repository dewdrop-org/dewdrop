-- Negative regression test for issue #254:
-- A numeric literal used where `Type` is expected MUST fail closed in CIC.
def bad : Type := 42
