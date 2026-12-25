// Formal Verification Benchmark 14: Binary search loop invariant, overflow-free midpoint & bounds
use vstd::prelude::*;

verus! {
fn bsearch_u32(xs: &Vec<u32>, target: u32) -> (idx: usize)
    ensures idx <= xs.len(),
{
    let mut lo: usize = 0;
    let mut hi: usize = xs.len();
    while lo < hi
        invariant
            lo <= hi,
            hi <= xs.len(),
        decreases hi - lo,
    {
        let mid = lo + (hi - lo) / 2;
        let v = xs[mid];
        if v == target {
            return mid;
        }
        if v < target {
            lo = mid + 1;
        } else {
            hi = mid;
        }
    }
    xs.len()
}
}
fn main() {}
