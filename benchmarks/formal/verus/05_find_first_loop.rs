// Formal Verification Benchmark 05: Search loop invariant, early return, termination & result bound
use vstd::prelude::*;

verus! {
fn find_first(xs: &[u32], target: u32) -> (idx: usize)
    ensures idx <= xs.len(),
{
    let mut i: usize = 0;
    while i < xs.len()
        invariant 0 <= i <= xs.len(),
        decreases xs.len() - i,
    {
        if xs[i] == target {
            return i;
        }
        i += 1;
    }
    xs.len()
}
}
fn main() {}
