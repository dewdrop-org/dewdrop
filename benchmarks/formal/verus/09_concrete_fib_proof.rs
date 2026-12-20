// Formal Verification Benchmark 09: Concrete specification / executable proof
use vstd::prelude::*;

verus! {
spec fn fib(n: nat) -> nat
    decreases n,
{
    if n == 0 { 0 } else if n == 1 { 1 } else { fib((n - 1) as nat) + fib((n - 2) as nat) }
}

proof fn fib_checks()
    ensures
        fib(0) == 0,
        fib(1) == 1,
        fib(10) == 55,
{
    assert(fib(10) == 55) by (compute);
}
}
fn main() {}
