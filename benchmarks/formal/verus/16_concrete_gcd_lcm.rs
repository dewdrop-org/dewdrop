// Formal Verification Benchmark 16: Concrete executable GCD & LCM specification checks
use vstd::prelude::*;

verus! {
spec fn gcd_iter(a: nat, b: nat) -> nat
    decreases b,
{
    if b == 0 { a } else { gcd_iter(b, a % b) }
}

spec fn lcm_nat(a: nat, b: nat) -> nat {
    let g = gcd_iter(a, b);
    if g == 0 { 0 } else { (a / g) * b }
}

proof fn gcd_lcm_checks()
    ensures
        gcd_iter(48, 18) == 6,
        gcd_iter(1071, 462) == 21,
        gcd_iter(17, 13) == 1,
        gcd_iter(0, 42) == 42,
        lcm_nat(12, 18) == 36,
        lcm_nat(21, 6) == 42,
{
    assert(gcd_iter(48, 18) == 6) by (compute);
    assert(gcd_iter(1071, 462) == 21) by (compute);
    assert(gcd_iter(17, 13) == 1) by (compute);
    assert(gcd_iter(0, 42) == 42) by (compute);
    assert(lcm_nat(12, 18) == 36) by (compute);
    assert(lcm_nat(21, 6) == 42) by (compute);
}
}
fn main() {}
