// Formal Verification Benchmark 15: Exhaustive 256-state 8-bit popcount soundness
use vstd::prelude::*;

verus! {
spec fn popcount8(x: u32) -> u32 {
    add(add(add(add(add(add(add(
        x & 1u32,
        (x >> 1u32) & 1u32),
        (x >> 2u32) & 1u32),
        (x >> 3u32) & 1u32),
        (x >> 4u32) & 1u32),
        (x >> 5u32) & 1u32),
        (x >> 6u32) & 1u32),
        (x >> 7u32) & 1u32)
}

proof fn popcount8_sound(x: u32)
    requires x <= 255u32,
    ensures
        popcount8(x) <= 8u32,
        (popcount8(x) == 0u32) == (x == 0u32),
        add(popcount8(x), popcount8(sub(255u32, x))) == 8u32,
{
    assert(
        popcount8(x) <= 8u32 &&
        ((popcount8(x) == 0u32) == (x == 0u32)) &&
        add(popcount8(x), popcount8(sub(255u32, x))) == 8u32
    ) by (bit_vector)
        requires x <= 255u32;
}
}
fn main() {}
