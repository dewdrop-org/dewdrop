// Formal Verification Benchmark 02: Division-by-zero safety & quotient upper bound
method SafeDiv(a: bv32, b: bv32) returns (q: bv32)
  requires a <= 1000
  requires b >= 1 && b <= 100
  ensures q <= 1000
{
  q := a / b;
}
