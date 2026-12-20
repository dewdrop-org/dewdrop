// Formal Verification Benchmark 06: Euclidean GCD bounded verification
fn gcd(mut a: u32, mut b: u32) -> u32 {
    while b > 0 {
        let r = a % b;
        a = b;
        b = r;
    }
    a
}

#[kani::proof]
#[kani::unwind(16)]
fn verify_gcd() {
    let a: u32 = kani::any();
    let b: u32 = kani::any();
    kani::assume(a <= 255 && b <= 255);
    let _ = gcd(a, b);
}
