// Negative fixture: `<` on a struct without `#[derive(PartialOrd)]` or `impl PartialOrd` must be rejected.
struct NoOrd {
    a: i32,
}

fn main() {
    let x = NoOrd { a: 1 };
    let y = NoOrd { a: 2 };
    if x < y {
        println!("should not compile");
    }
}
