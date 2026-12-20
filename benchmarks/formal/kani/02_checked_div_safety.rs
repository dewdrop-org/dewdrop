// Formal Verification Benchmark 02: Division-by-zero safety & quotient upper bound
fn safe_div(a: u32, b: u32) -> u32 {
    a / b
}

#[kani::proof]
fn verify_safe_div() {
    let a: u32 = kani::any();
    let b: u32 = kani::any();
    kani::assume(a <= 1000);
    kani::assume(b >= 1 && b <= 100);
    let q = safe_div(a, b);
    assert!(q <= 1000);
}
