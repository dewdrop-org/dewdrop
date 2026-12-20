// Formal Verification Benchmark 04: Bounded array sum bounds safety & termination
fn sum_array(xs: &[u32]) -> u32 {
    let mut i: usize = 0;
    let mut acc: u32 = 0;
    while i < xs.len() {
        acc = acc.wrapping_add(xs[i]);
        i += 1;
    }
    acc
}

#[kani::proof]
#[kani::unwind(17)]
fn verify_sum_array() {
    let arr: [u32; 16] = kani::any();
    let len: usize = kani::any();
    kani::assume(len <= 16);
    let _ = sum_array(&arr[..len]);
}
