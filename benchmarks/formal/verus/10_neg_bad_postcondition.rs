// Formal Verification Benchmark 10 (NEGATIVE): Broken postcondition must fail verification
use vstd::prelude::*;

verus! {
fn bad_add(a: u32, b: u32) -> (r: u32)
    requires
        a <= 100,
        b <= 100,
    ensures
        r <= 50,
{
    a + b
}
}
fn main() {}
