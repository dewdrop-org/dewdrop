// Formal Verification Benchmark 17 (NEGATIVE): Classic broken midpoint `(lo + hi) / 2` overflow bug
method BadMidpoint(lo: int, hi: int) returns (m: int)
  requires 0 <= lo <= hi < 0x1_0000_0000
  ensures lo <= m && m <= hi
{
  m := ((lo + hi) % 0x1_0000_0000) / 2;
}
