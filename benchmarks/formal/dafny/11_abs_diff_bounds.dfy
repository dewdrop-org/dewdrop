// Formal Verification Benchmark 11: Symmetric absolute difference & upper bound
newtype u32 = x: int | 0 <= x < 0x100000000

function AbsDiff(a: u32, b: u32): u32
{
  if a >= b then a - b else b - a
}

lemma AbsDiffSymmBound(a: u32, b: u32)
  ensures AbsDiff(a, b) == AbsDiff(b, a)
  ensures AbsDiff(a, b) <= a || AbsDiff(a, b) <= b
{}
