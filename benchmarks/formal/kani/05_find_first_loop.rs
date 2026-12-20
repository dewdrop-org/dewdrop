// Formal Verification Benchmark 05: Search loop bounds safety & result bound
fn find_first(xs: &[u32], target: u32) -> usize {
    let mut i: usize = 0;
    while i < xs.len() {
        if xs[i] == target {
            return i;
        }
        i += 1;
    }
    xs.len()
}

#[kani::proof]
#[kani::unwind(17)]
fn verify_find_first() {
    let arr: [u32; 16] = kani::any();
    let len: usize = kani::any();
    let target: u32 = kani::any();
    kani::assume(len <= 16);
    let idx = find_first(&arr[..len], target);
    assert!(idx <= len);
}
