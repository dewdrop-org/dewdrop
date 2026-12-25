// Formal Verification Benchmark 13: Bitvector XOR swap & involution identity
#[kani::proof]
fn verify_xor_swap() {
    let a: u32 = kani::any();
    let b: u32 = kani::any();
    let x1 = a ^ b;
    let y1 = x1 ^ b;
    let x2 = x1 ^ y1;
    assert!(y1 == a && x2 == b);
}
