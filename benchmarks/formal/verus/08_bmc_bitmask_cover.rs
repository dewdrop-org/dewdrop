// Formal Verification Benchmark 08: Bitmask-cover soundness for 0..4095
use vstd::prelude::*;

verus! {
spec fn bitmask_cover(v: u32) -> u32 {
    let x1 = v | (v >> 1u32);
    let x2 = x1 | (x1 >> 2u32);
    let x3 = x2 | (x2 >> 4u32);
    let x4 = x3 | (x3 >> 8u32);
    x4 | (x4 >> 16u32)
}

proof fn bitmask_cover_sound(x: u32)
    requires x <= 4095u32,
    ensures ({
        let y = bitmask_cover(x);
        y >= x && (add(y, 1u32) & y) == 0u32
    }),
{
    assert(bitmask_cover(x) >= x && (add(bitmask_cover(x), 1u32) & bitmask_cover(x)) == 0u32) by (bit_vector)
        requires x <= 4095u32;
}
}
fn main() {}
