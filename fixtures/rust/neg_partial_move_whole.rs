// Negative borrow-check test: using whole struct after partial field move without reinit.
struct Holder { a: Box<i64>, b: Box<i64> }

fn take_all(h: Holder) -> i64 { *h.a + *h.b }

pub fn main() -> i32 {
    let h = Holder { a: Box::new(1), b: Box::new(2) };
    let _a = h.a;
    let _s = take_all(h);
    0
}
