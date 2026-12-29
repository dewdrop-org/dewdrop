// Negative CFG-NLL borrow-checker fixture: move non-Copy struct in `if` branch only
// without reinitializing before the join point, then use after join -> must be rejected.

struct Token {
    id: Box<i64>,
}

fn consume(t: Token) -> i64 {
    *t.id
}

pub fn main() -> i32 {
    let t = Token { id: Box::new(42i64) };
    let cond = true;
    let mut acc: i64 = 0;
    if cond {
        acc += consume(t);
    }
    // `t` was moved on the `if` branch and is not guaranteed initialized after the join!
    acc += consume(t);
    if acc == 0 { 1 } else { 0 }
}
