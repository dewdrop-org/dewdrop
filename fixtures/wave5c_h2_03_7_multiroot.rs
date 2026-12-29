// Regression test for H2-03-7: multi-alloca phi/select must preserve the second local root
// so conflicting borrows/mutations on the second local are still rejected.
fn check_multiroot(cond: bool) -> i32 {
    let mut a: i32 = 10;
    let mut b: i32 = 20;
    let r = if cond { &a } else { &b };
    b = 99;
    *r
}

pub fn main() -> i32 {
    check_multiroot(false)
}
