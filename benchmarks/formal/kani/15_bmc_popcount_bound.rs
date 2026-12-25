// Formal Verification Benchmark 15: Exhaustive 256-state 8-bit popcount soundness
fn popcount8(x: u32) -> u32 {
    (x & 1) +
    ((x >> 1) & 1) +
    ((x >> 2) & 1) +
    ((x >> 3) & 1) +
    ((x >> 4) & 1) +
    ((x >> 5) & 1) +
    ((x >> 6) & 1) +
    ((x >> 7) & 1)
}

#[kani::proof]
fn verify_popcount8_sound() {
    let x: u32 = kani::any();
    kani::assume(x <= 255);
    let c = popcount8(x);
    assert!(c <= 8);
    assert!((c == 0) == (x == 0));
    assert!(c + popcount8(255 - x) == 8);
}
