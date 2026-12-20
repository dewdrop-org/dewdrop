// Formal Verification Benchmark 03: Relational min/max postconditions
use vstd::prelude::*;

verus! {
fn min_u64(a: u64, b: u64) -> (m: u64)
    ensures m <= a && m <= b,
{
    if a < b { a } else { b }
}

fn max_u64(a: u64, b: u64) -> (m: u64)
    ensures m >= a && m >= b,
{
    if a > b { a } else { b }
}
}
fn main() {}
