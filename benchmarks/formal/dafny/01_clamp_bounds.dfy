// Formal Verification Benchmark 01: Scalar contract (clamp bounds)
newtype u32 = x: int | 0 <= x < 0x100000000

method ClampU32(x: u32, lo: u32, hi: u32) returns (r: u32)
  requires lo <= hi
  ensures lo <= r && r <= hi
{
  if x < lo {
    return lo;
  } else if x > hi {
    return hi;
  } else {
    return x;
  }
}
