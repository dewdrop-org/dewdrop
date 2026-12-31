-- Negative regression test for #259: duplicate across a reopened namespace must be rejected.

namespace A
def f (x : Nat) : Nat := x
end A

namespace A
def f (x : Nat) : Nat := x + 1
end A
