// Rust `#[test]` + `#[cfg(test)]` unit-test runner parity fixture.

fn fib(n: u64) -> u64 {
    let mut a: u64 = 0;
    let mut b: u64 = 1;
    let mut i: u64 = 0;
    while i < n {
        let next = a + b;
        a = b;
        b = next;
        i += 1;
    }
    a
}

#[cfg(test)]
fn helper_expected() -> u64 {
    55
}

#[test]
fn test_fib_10() {
    assert_eq!(fib(10), helper_expected());
}

#[test]
fn test_vec_and_iter() {
    let v = vec![1i64, 2, 3, 4, 5];
    let s: i64 = v.iter().filter(|x| **x % 2 == 1).map(|x| *x * *x).sum();
    assert_eq!(s, 35);
}

#[test]
fn test_option_result() {
    let a: Option<i64> = Some(21);
    let b: Result<i64, i32> = Ok(21);
    assert_eq!(a.unwrap() + b.unwrap(), 42);
}
