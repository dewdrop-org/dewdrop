// Negative borrow-checker fixture: overlapping mutable borrows (`BORROW_ERR_MUT_CONFLICT`)
fn main() -> i32 {
    let mut x: i32 = 10;
    let a = &mut x;
    let b = &mut x;
    *a = 1;
    *b = 2;
    *a + *b
}
