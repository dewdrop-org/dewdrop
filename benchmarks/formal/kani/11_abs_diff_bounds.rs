// Formal Verification Benchmark 11: Symmetric absolute difference & upper bound
fn abs_diff(a: u32, b: u32) -> u32 {
    if a >= b { a - b } else { b - a }
}

#[kani::proof]
fn verify_abs_diff_bounds() {
    let a: u32 = kani::any();
    let b: u32 = kani::any();
    let d1 = abs_diff(a, b);
    let d2 = abs_diff(b, a);
    assert!(d1 == d2);
    assert!(d1 <= a || d1 <= b);
}
