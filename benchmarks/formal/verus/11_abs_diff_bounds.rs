// Formal Verification Benchmark 11: Symmetric absolute difference & upper bound
use vstd::prelude::*;

verus! {
spec fn abs_diff(a: u32, b: u32) -> u32 {
    if a >= b { sub(a, b) } else { sub(b, a) }
}

proof fn abs_diff_symm_bound(a: u32, b: u32)
    ensures
        abs_diff(a, b) == abs_diff(b, a),
        abs_diff(a, b) <= a || abs_diff(a, b) <= b,
{}
}
fn main() {}
