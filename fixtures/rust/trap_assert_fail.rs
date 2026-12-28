// Runtime trap test: failed `assert_eq!` must deterministically trap (exit 70).
fn two() -> i64 { 2 }

pub fn main() -> i32 {
    assert_eq!(two() + two(), 5);
    0
}
