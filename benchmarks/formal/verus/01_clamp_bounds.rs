// Formal Verification Benchmark 01: Scalar contract (clamp bounds)
use vstd::prelude::*;

verus! {
fn clamp_u32(x: u32, lo: u32, hi: u32) -> (r: u32)
    requires lo <= hi,
    ensures lo <= r && r <= hi,
{
    if x < lo { lo } else if x > hi { hi } else { x }
}
}
fn main() {}
