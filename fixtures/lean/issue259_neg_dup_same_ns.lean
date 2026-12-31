-- Negative regression test for #259: genuine duplicate in the same namespace must be rejected.

namespace A
def f (x : Nat) : Nat := x
def f (x : Nat) : Nat := x + 1
end A
