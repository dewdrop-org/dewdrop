// Negative unsafe-enforcement test: reading/writing `static mut` outside `unsafe { ... }`.
static mut GLOBAL_X: i64 = 0;

pub fn main() -> i32 {
    GLOBAL_X = 7;
    if GLOBAL_X == 7 { 0 } else { 1 }
}
