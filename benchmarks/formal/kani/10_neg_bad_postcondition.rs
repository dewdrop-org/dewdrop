// Formal Verification Benchmark 10 (NEGATIVE): Broken postcondition must fail verification
fn bad_add(a: u32, b: u32) -> u32 {
    a + b
}

#[kani::proof]
fn verify_bad_add() {
    let a: u32 = kani::any();
    let b: u32 = kani::any();
    kani::assume(a <= 100 && b <= 100);
    let r = bad_add(a, b);
    assert!(r <= 50);
}
