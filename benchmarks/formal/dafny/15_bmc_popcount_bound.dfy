// Formal Verification Benchmark 15: Exhaustive 256-state 8-bit popcount soundness
function Popcount8(x: bv32): bv32
{
  (x & 1) +
  ((x >> 1) & 1) +
  ((x >> 2) & 1) +
  ((x >> 3) & 1) +
  ((x >> 4) & 1) +
  ((x >> 5) & 1) +
  ((x >> 6) & 1) +
  ((x >> 7) & 1)
}

lemma Popcount8Sound(x: bv32)
  requires x <= 255
  ensures Popcount8(x) <= 8
  ensures (Popcount8(x) == 0) <==> (x == 0)
  ensures Popcount8(x) + Popcount8(255 - x) == 8
{}
