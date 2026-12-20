// Formal Verification Benchmark 06: Euclidean GCD termination proof
method Gcd(aIn: nat, bIn: nat) returns (res: nat)
{
  var a: nat := aIn;
  var b: nat := bIn;
  while b > 0
    decreases b
  {
    var r := a % b;
    a := b;
    b := r;
  }
  return a;
}
