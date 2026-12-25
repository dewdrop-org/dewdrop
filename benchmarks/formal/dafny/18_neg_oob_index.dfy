// Formal Verification Benchmark 18 (NEGATIVE): Off-by-one index bound violation must fail verification
method BadNextIndex(i: bv32, len: bv32) returns (r: bv32)
  requires i <= len
  requires len <= 1000
  ensures r <= len
{
  r := i + 1;
}
