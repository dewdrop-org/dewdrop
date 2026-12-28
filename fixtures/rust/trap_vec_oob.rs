// Runtime trap test: out-of-bounds Vec indexing must deterministically trap (exit 70).
fn bad_idx() -> usize { 10 }

pub fn main() -> i32 {
    let v = vec![1i64, 2, 3];
    let x = v[bad_idx()];
    if x == 0 { 0 } else { 1 }
}
