-- Negative regression fixture for GitHub issue #260:
-- Explicit return type annotations that genuinely mismatch the body MUST fail closed.

def bad : Nat := "hello"
