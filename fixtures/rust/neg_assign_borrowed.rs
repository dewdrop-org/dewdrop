// Negative borrow-checker fixture: assign while borrowed (`BORROW_ERR_ASSIGN_BORROWED`)
fn main() -> i32 {
    let mut x: i32 = 10;
    let r = &x;
    x = 20;
    *r
}
