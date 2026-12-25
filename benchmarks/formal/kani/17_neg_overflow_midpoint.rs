// Formal Verification Benchmark 17 (NEGATIVE): Classic broken midpoint `(lo + hi) / 2` overflow bug
fn bad_midpoint(lo: u32, hi: u32) -> u32 {
    lo.wrapping_add(hi) / 2
}

#[kani::proof]
fn verify_bad_midpoint() {
    let lo: u32 = kani::any();
    let hi: u32 = kani::any();
    kani::assume(lo <= hi);
    let m = bad_midpoint(lo, hi);
    assert!(m >= lo && m <= hi);
}
