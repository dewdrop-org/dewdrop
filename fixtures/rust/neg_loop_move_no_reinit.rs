// Negative borrow-check test: moving a non-Copy value inside a loop without reinitializing before backedge.
pub fn main() -> i32 {
    let b = Box::new(42i64);
    let mut i: i64 = 0;
    let mut acc: i64 = 0;
    while i < 3 {
        let moved = b;
        acc += *moved;
        i += 1;
    }
    if acc == 0 { 1 } else { 0 }
}
