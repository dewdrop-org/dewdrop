// Negative CFG-NLL borrow-checker fixture: borrow `&x` escapes across loop back-edge
// while `x = 2` mutates `x` on the next iteration -> must be rejected.

pub fn main() -> i32 {
    let mut x: i64 = 1;
    let mut r: &i64 = &x;
    let mut i: i64 = 0;
    let mut sum: i64 = 0;
    while i < 3 {
        sum += *r;
        x = 2;
        r = &x;
        i += 1;
    }
    if sum == 0 { 1 } else { 0 }
}
