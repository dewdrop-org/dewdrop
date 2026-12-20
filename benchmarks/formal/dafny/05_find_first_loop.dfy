// Formal Verification Benchmark 05: Search loop invariant, early return, termination & result bound
method FindFirst(xs: array<bv32>, target: bv32) returns (idx: int)
  ensures 0 <= idx <= xs.Length
{
  var i: int := 0;
  while i < xs.Length
    invariant 0 <= i <= xs.Length
    decreases xs.Length - i
  {
    if xs[i] == target {
      return i;
    }
    i := i + 1;
  }
  return xs.Length;
}
