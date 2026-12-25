// Formal Verification Benchmark 12: Polynomial / ring algebraic identity
#[kani::proof]
fn verify_sq_add_identity() {
    let a: u32 = kani::any();
    let b: u32 = kani::any();
    kani::assume(a <= 1000 && b <= 1000);
    assert!((a + b) * (a + b) == a * a + 2 * a * b + b * b);
}
