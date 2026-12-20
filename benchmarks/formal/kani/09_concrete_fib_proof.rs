// Formal Verification Benchmark 09: Concrete specification checks
fn fib_iter(n: u32) -> u32 {
    let mut a: u32 = 0;
    let mut b: u32 = 1;
    let mut i: u32 = 0;
    while i < n {
        let next = a.wrapping_add(b);
        a = b;
        b = next;
        i += 1;
    }
    a
}

#[kani::proof]
#[kani::unwind(32)]
fn verify_fib_checks() {
    assert!(fib_iter(0) == 0);
    assert!(fib_iter(1) == 1);
    assert!(fib_iter(10) == 55);
    assert!(fib_iter(20) == 6765);
    assert!(fib_iter(30) == 832040);
}
