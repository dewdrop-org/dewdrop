-- Formal Verification Benchmark 15: Exhaustive 256-state 8-bit popcount soundness
def popcount8 (x : UInt32) : UInt32 :=
  (x &&& (1 : UInt32)) +
  ((x >>> (1 : UInt32)) &&& (1 : UInt32)) +
  ((x >>> (2 : UInt32)) &&& (1 : UInt32)) +
  ((x >>> (3 : UInt32)) &&& (1 : UInt32)) +
  ((x >>> (4 : UInt32)) &&& (1 : UInt32)) +
  ((x >>> (5 : UInt32)) &&& (1 : UInt32)) +
  ((x >>> (6 : UInt32)) &&& (1 : UInt32)) +
  ((x >>> (7 : UInt32)) &&& (1 : UInt32))

theorem popcount8_sound :
    (List.range 256).all (fun n =>
      let x := UInt32.ofNat n
      let c := popcount8 x
      let comp := popcount8 (255 - x)
      c ≤ 8 && ((c == 0) == (x == 0)) && c + comp == 8) = true := by decide +kernel
