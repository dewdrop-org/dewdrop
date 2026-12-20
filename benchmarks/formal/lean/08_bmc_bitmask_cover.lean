-- Formal Verification Benchmark 08: Exhaustive 4096-state bitmask-cover soundness
def bitmaskCover (v : UInt32) : UInt32 :=
  let x := v ||| (v >>> 1)
  let x := x ||| (x >>> 2)
  let x := x ||| (x >>> 4)
  let x := x ||| (x >>> 8)
  x ||| (x >>> 16)

theorem bitmaskCover_sound :
    (List.range 4096).all (fun n =>
      let x := UInt32.ofNat n
      let y := bitmaskCover x
      y ≥ x && ((y + 1) &&& y) == 0) = true := by decide +kernel
