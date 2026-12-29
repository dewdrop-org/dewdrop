// Runtime trap test: out-of-bounds slice indexing must deterministically trap (exit 70).
fn idx_val() -> usize { 5 }

pub fn main() -> i32 {
    let arr: [i64; 3] = [10, 20, 30];
    let s: &[i64] = &arr[..];
    let v = s[idx_val()];
    if v == 0 { 0 } else { 1 }
}
