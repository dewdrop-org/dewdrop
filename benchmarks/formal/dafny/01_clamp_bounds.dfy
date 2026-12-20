// Formal Verification Benchmark 01: Scalar contract (clamp bounds)
method ClampU32(x: bv32, lo: bv32, hi: bv32) returns (r: bv32)
  requires lo <= hi
  ensures r >= lo && r <= hi
{
  if x < lo {
    return lo;
  } else if x > hi {
    return hi;
  } else {
    return x;
  }
}
