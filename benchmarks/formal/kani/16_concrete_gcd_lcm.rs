// Formal Verification Benchmark 16: Concrete executable GCD & LCM specification checks
fn gcd_iter(mut a: u32, mut b: u32) -> u32 {
    while b > 0 {
        let r = a % b;
        a = b;
        b = r;
    }
    a
}

fn lcm_u32(a: u32, b: u32) -> u32 {
    let g = gcd_iter(a, b);
    if g == 0 { 0 } else { (a / g) * b }
}

#[kani::proof]
#[kani::unwind(16)]
fn verify_gcd_lcm_checks() {
    assert!(gcd_iter(48, 18) == 6);
    assert!(gcd_iter(1071, 462) == 21);
    assert!(gcd_iter(17, 13) == 1);
    assert!(gcd_iter(0, 42) == 42);
    assert!(lcm_u32(12, 18) == 36);
    assert!(lcm_u32(21, 6) == 42);
}
