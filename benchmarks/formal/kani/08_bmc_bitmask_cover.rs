// Formal Verification Benchmark 08: Exhaustive 4096-state bitmask-cover soundness
fn bitmask_cover(mut x: u32) -> u32 {
    x |= x >> 1;
    x |= x >> 2;
    x |= x >> 4;
    x |= x >> 8;
    x |= x >> 16;
    x
}

#[kani::proof]
fn verify_bitmask_cover() {
    let x: u32 = kani::any();
    kani::assume(x <= 4095);
    let y = bitmask_cover(x);
    assert!(y >= x && (y.wrapping_add(1) & y) == 0);
}
