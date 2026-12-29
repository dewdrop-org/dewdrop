// Negative unsafe-enforcement test: dereferencing a raw pointer outside `unsafe { ... }`.
pub fn main() -> i32 {
    let x: i64 = 12;
    let p: *const i64 = &x as *const i64;
    let v = *p;
    if v == 12 { 0 } else { 1 }
}
