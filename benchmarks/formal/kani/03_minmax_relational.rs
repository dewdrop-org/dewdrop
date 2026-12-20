// Formal Verification Benchmark 03: Relational min/max postconditions
fn min_u64(a: u64, b: u64) -> u64 { if a < b { a } else { b } }
fn max_u64(a: u64, b: u64) -> u64 { if a > b { a } else { b } }

#[kani::proof]
fn verify_minmax_u64() {
    let a: u64 = kani::any();
    let b: u64 = kani::any();
    let mn = min_u64(a, b);
    let mx = max_u64(a, b);
    assert!(mn <= a && mn <= b);
    assert!(mx >= a && mx >= b);
}
