-- Negative regression test for GitHub issue #256:
-- Higher-kinded return type mismatch (`m Nat` vs `m Bool`) MUST be rejected fail-closed!
def bad [Monad m] (x : m Nat) : m Bool := x
