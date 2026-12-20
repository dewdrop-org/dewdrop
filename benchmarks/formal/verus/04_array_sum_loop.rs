// Formal Verification Benchmark 04: Loop invariant, array bounds safety & termination
use vstd::prelude::*;

verus! {
fn sum_array(xs: &[u32]) -> u32 {
    let mut i: usize = 0;
    let mut acc: u32 = 0;
    while i < xs.len()
        invariant 0 <= i <= xs.len(),
        decreases xs.len() - i,
    {
        acc = acc.wrapping_add(xs[i]);
        i += 1;
    }
    acc
}
}
fn main() {}
