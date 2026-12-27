// Negative borrow-checker fixture: dangling local ref escape (`BORROW_ERR_ESCAPE_LOCAL`)
fn dangling() -> &i32 {
    let local_val: i32 = 42;
    &local_val
}
fn main() -> i32 {
    *dangling()
}
