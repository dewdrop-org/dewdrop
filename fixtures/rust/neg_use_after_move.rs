// Negative borrow-checker fixture: use-after-move (`BORROW_ERR_USE_AFTER_MOVE`)
struct Boxed { x: i32 }
fn consume(b: Boxed) -> i32 { b.x }
fn main() -> i32 {
    let b = Boxed { x: 10 };
    let v = consume(b);
    let bad = b.x;
    v + bad
}
