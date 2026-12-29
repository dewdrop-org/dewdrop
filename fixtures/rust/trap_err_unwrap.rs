// Runtime trap test: unwrapping `Result::Err` must deterministically trap (exit 70).
fn mk_err() -> Result<i64, i32> { Err(7) }

pub fn main() -> i32 {
    let x = mk_err().unwrap();
    if x == 0 { 0 } else { 1 }
}
