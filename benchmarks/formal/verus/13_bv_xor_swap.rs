// Formal Verification Benchmark 13: Bitvector XOR swap & involution identity
use vstd::prelude::*;

verus! {
proof fn xor_swap_correct(a: u32, b: u32)
    ensures
        ((a ^ b) ^ b) == a,
        ((a ^ b) ^ ((a ^ b) ^ b)) == b,
{
    assert(((a ^ b) ^ b) == a && ((a ^ b) ^ ((a ^ b) ^ b)) == b) by (bit_vector);
}
}
fn main() {}
