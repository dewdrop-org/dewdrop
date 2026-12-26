// Formal Verification Benchmark 17 (NEGATIVE): Classic broken midpoint `(lo + hi) / 2` overflow bug
use vstd::prelude::*;

verus! {
fn bad_midpoint(lo: u32, hi: u32) -> (m: u32)
    requires lo <= hi,
    ensures lo <= m && m <= hi,
{
    lo.wrapping_add(hi) / 2u32
}
}
fn main() {}
