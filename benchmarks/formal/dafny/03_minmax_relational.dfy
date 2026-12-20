// Formal Verification Benchmark 03: Relational min/max postconditions
method MinU64(a: bv64, b: bv64) returns (m: bv64)
  ensures m <= a && m <= b
{
  if a < b { return a; } else { return b; }
}

method MaxU64(a: bv64, b: bv64) returns (m: bv64)
  ensures m >= a && m >= b
{
  if a > b { return a; } else { return b; }
}
