// Formal Verification Benchmark 14: Binary search loop invariant, overflow-free midpoint & bounds
newtype u32 = x: int | 0 <= x < 0x100000000

method BsearchU32(xs: array<u32>, target: u32) returns (idx: int)
  ensures 0 <= idx <= xs.Length
{
  var lo := 0;
  var hi := xs.Length;
  while lo < hi
    invariant 0 <= lo <= hi <= xs.Length
    decreases hi - lo
  {
    var mid := lo + (hi - lo) / 2;
    var v := xs[mid];
    if v == target {
      return mid;
    }
    if v < target {
      lo := mid + 1;
    } else {
      hi := mid;
    }
  }
  return xs.Length;
}
