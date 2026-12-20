// Formal Verification Benchmark 07: ASCII character-class disjointness for 0..255
use vstd::prelude::*;

verus! {
spec fn is_digit(c: u32) -> bool {
    48 <= c && c <= 57
}

spec fn is_letter(c: u32) -> bool {
    (65 <= c && c <= 90) || (97 <= c && c <= 122)
}

proof fn ascii_digit_letter_disjoint(ch: u32)
    requires ch <= 255,
    ensures !(is_digit(ch) && is_letter(ch)),
{}
}
fn main() {}
