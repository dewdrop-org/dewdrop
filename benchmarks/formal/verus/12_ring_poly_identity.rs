// Formal Verification Benchmark 12: Polynomial / ring algebraic identity
use vstd::prelude::*;

verus! {
proof fn sq_add_identity(a: nat, b: nat)
    ensures (a + b) * (a + b) == a * a + 2 * a * b + b * b,
{
    assert((a + b) * (a + b) == a * a + 2 * a * b + b * b) by (nonlinear_arith);
}
}
fn main() {}
