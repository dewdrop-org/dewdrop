-- B09 regression: Lean program importing Init, Nat, Int, List, BitVec, and Std.Data.HashMap
-- must build, prove, and run cleanly under `--opt=debug --prove-strict` and `--opt=release --prove-strict`.

import Init
import Init.Data.Nat
import Init.Data.Int
import Init.Data.List
import Init.Data.BitVec
import Std.Data.HashMap

theorem b09_nat_add (a b : Nat) : a + b = b + a := by omega

theorem b09_int_cancel (x : Int) : x + 0 = x := by omega

theorem b09_hashmap_get (m : HashMap Nat Nat) (k v : Nat) :
    Map.get (Map.set m k v) k = v := by simp

def main : UInt32 :=
  let slot := Std.HashMap.bucketIndex 19 8
  let next := Std.HashMap.probeNext slot 8
  let rot := LeanBitVec.rotate_left 8 0x81 1
  if slot == 3 && next == 4 && rot == 3 then 0 else 1
