// Formal Verification Benchmark 16: Concrete executable GCD & LCM specification checks
function GcdIter(a: nat, b: nat): nat
  decreases b
{
  if b == 0 then a else GcdIter(b, a % b)
}

function LcmNat(a: nat, b: nat): nat
{
  var g := GcdIter(a, b);
  if g == 0 then 0 else (a / g) * b
}

lemma GcdLcmChecks()
  ensures GcdIter(48, 18) == 6
  ensures GcdIter(1071, 462) == 21
  ensures GcdIter(17, 13) == 1
  ensures GcdIter(0, 42) == 42
  ensures LcmNat(12, 18) == 36
  ensures LcmNat(21, 6) == 42
{}
