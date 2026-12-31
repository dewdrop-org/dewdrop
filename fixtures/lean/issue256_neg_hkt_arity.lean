-- Negative regression test for GitHub issue #256:
-- Applying `m : Type -> Type` to two type arguments (`m Nat Bool`) MUST be rejected fail-closed!
def bad_arity [Monad m] (x : m Nat Bool) : m Nat := x
