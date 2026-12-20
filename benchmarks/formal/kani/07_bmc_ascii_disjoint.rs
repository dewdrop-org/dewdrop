// Formal Verification Benchmark 07: Exhaustive 256-state ASCII character-class disjointness
fn is_digit(c: u32) -> bool { c >= 48 && c <= 57 }
fn is_letter(c: u32) -> bool { (c >= 65 && c <= 90) || (c >= 97 && c <= 122) }

#[kani::proof]
fn verify_ascii_disjoint() {
    let ch: u32 = kani::any();
    kani::assume(ch <= 255);
    assert!(!(is_digit(ch) && is_letter(ch)));
}
