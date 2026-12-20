// Formal Verification Benchmark 04: Loop invariant, array bounds safety & termination
method SumArray(xs: array<bv32>) returns (acc: bv32)
{
  var i: int := 0;
  acc := 0;
  while i < xs.Length
    invariant 0 <= i <= xs.Length
    decreases xs.Length - i
  {
    acc := acc + xs[i];
    i := i + 1;
  }
}
