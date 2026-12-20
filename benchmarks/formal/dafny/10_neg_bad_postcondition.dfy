// Formal Verification Benchmark 10 (NEGATIVE): Broken postcondition must fail verification
method BadAdd(a: bv32, b: bv32) returns (r: bv32)
  requires a <= 100
  requires b <= 100
  ensures r <= 50
{
  r := a + b;
}
