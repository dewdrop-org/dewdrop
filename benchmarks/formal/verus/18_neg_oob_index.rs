// Formal Verification Benchmark 18 (NEGATIVE): Off-by-one index bound violation must fail verification
use vstd::prelude::*;

verus! {
fn bad_next_index(i: u32, len: u32) -> (r: u32)
    requires
        i <= len,
        len <= 1000,
    ensures
        r <= len,
{
    i + 1
}
}
fn main() {}
