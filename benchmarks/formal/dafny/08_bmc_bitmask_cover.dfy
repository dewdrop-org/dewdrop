// Formal Verification Benchmark 08: Bitmask-cover soundness for 0..4095
function BitmaskCover(v: bv32): bv32 {
  var x1 := v | (v >> 1);
  var x2 := x1 | (x1 >> 2);
  var x3 := x2 | (x2 >> 4);
  var x4 := x3 | (x3 >> 8);
  x4 | (x4 >> 16)
}

lemma BitmaskCoverSound(x: bv32)
  requires x <= 4095
  ensures BitmaskCover(x) >= x && ((BitmaskCover(x) + 1) & BitmaskCover(x)) == 0
{}
