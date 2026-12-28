// Runtime trap test: integer division by zero must deterministically trap (exit 70).
fn zero() -> i64 { 0 }

pub fn main() -> i32 {
    let x = 10i64 / zero();
    if x == 0 { 0 } else { 1 }
}
