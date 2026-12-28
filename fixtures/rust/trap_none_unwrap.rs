// Runtime trap test: unwrapping `Option::None` must deterministically trap (exit 70).
fn mk_none() -> Option<i64> { None }

pub fn main() -> i32 {
    let x = mk_none().unwrap();
    if x == 0 { 0 } else { 1 }
}
