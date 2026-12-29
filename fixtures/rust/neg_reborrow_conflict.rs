// Negative CFG-NLL borrow-checker fixture: take `&mut x`, create a sub-borrow, and
// mutate/read through the original `&mut x` while the sub-borrow is still live -> rejected.

pub fn main() -> i32 {
    let mut x: i64 = 10;
    let r = &mut x;
    let sub = &mut *r;
    *r = 20;
    *sub = 30;
    if *r + *sub == 0 { 1 } else { 0 }
}
