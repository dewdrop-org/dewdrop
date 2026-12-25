// Formal Verification Benchmark 18 (NEGATIVE): Off-by-one index bound violation must fail
fn bad_next_index(i: u32) -> u32 {
    i + 1
}

#[kani::proof]
fn verify_bad_next_index() {
    let i: u32 = kani::any();
    let len: u32 = kani::any();
    kani::assume(i <= len && len <= 1000);
    let r = bad_next_index(i);
    assert!(r <= len);
}
