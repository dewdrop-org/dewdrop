-- Negative regression test for #259: dotted `A.f` colliding with `namespace A; def f` must be rejected.

namespace A
def f (x : Nat) : Nat := x
end A

def A.f (x : Nat) : Nat := x + 1
