// Formal Verification Benchmark 14: Binary search loop invariant, overflow-free midpoint & bounds
fn bsearch_u32(xs: &[u32], target: u32) -> usize {
    let mut lo: usize = 0;
    let mut hi: usize = xs.len();
    while lo < hi {
        let mid = lo + (hi - lo) / 2;
        let v = xs[mid];
        if v == target {
            return mid;
        }
        if v < target {
            lo = mid + 1;
        } else {
            hi = mid;
        }
    }
    xs.len()
}

#[kani::proof]
#[kani::unwind(7)]
fn verify_bsearch_u32() {
    let xs: [u32; 16] = kani::any();
    let len: usize = kani::any();
    kani::assume(len <= 16);
    let target: u32 = kani::any();
    let idx = bsearch_u32(&xs[..len], target);
    assert!(idx <= len);
}
