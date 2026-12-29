// Regression test for H2-03-5: second backedge targeting the same loop header must still replay
// and catch use-after-move across iterations.
struct Boxed {
    v: i32,
}

fn consume(b: Boxed) -> i32 {
    b.v
}

pub fn main() -> i32 {
    let a = Boxed { v: 1 };
    let b = Boxed { v: 2 };
    let mut i: i32 = 0;
    let mut acc: i32 = 0;
    while i < 4 {
        i = i + 1;
        if i == 1 {
            acc = acc + consume(a);
            continue;
        }
        if i == 2 {
            acc = acc + consume(b);
            continue;
        }
        acc = acc + b.v;
    }
    acc
}
