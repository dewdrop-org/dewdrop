// Formal Verification Benchmark 01: Scalar contract (clamp bounds)
fn clamp_u32(x: u32, lo: u32, hi: u32) -> u32 {
    if x < lo { lo } else if x > hi { hi } else { x }
}

#[kani::proof]
fn verify_clamp_u32() {
    let x: u32 = kani::any();
    let lo: u32 = kani::any();
    let hi: u32 = kani::any();
    kani::assume(lo <= hi);
    let r = clamp_u32(x, lo, hi);
    assert!(r >= lo && r <= hi);
}
