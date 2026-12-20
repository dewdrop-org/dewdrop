// Formal Verification Benchmark 02: Division-by-zero safety & quotient upper bound
use vstd::prelude::*;

verus! {
fn safe_div(a: u32, b: u32) -> (q: u32)
    requires
        a <= 1000,
        1 <= b && b <= 100,
    ensures
        q <= 1000,
{
    a / b
}
}
fn main() {}
