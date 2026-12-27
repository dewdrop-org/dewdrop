// Negative borrow-checker fixture: shared + mutable overlap (`BORROW_ERR_SHARED_CONFLICT`)
fn main() -> i32 {
    let mut x: i32 = 10;
    let r = &x;
    let m = &mut x;
    *m = 20;
    *r + *m
}
