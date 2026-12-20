// Formal Verification Benchmark 06: Euclidean GCD termination proof
use vstd::prelude::*;

verus! {
fn gcd(a_in: u32, b_in: u32) -> u32 {
    let mut a = a_in;
    let mut b = b_in;
    while b > 0
        decreases b,
    {
        let r = a % b;
        a = b;
        b = r;
    }
    a
}
}
fn main() {}
