// Negative borrow-check test: returning a struct containing a reference to a local variable.
struct RefWrap<'a> {
    tag: i64,
    r: &'a i64,
}

fn bad_escape<'a>() -> RefWrap<'a> {
    let local_val: i64 = 99;
    RefWrap { tag: 1, r: &local_val }
}

pub fn main() -> i32 {
    let w = bad_escape();
    if *w.r == 99 { 0 } else { 1 }
}
