-- B11 positive regression: valid shipped standard-prefix imports must resolve cleanly.

import Init
import Init.Prelude
import Std
import Std.Data.HashMap
import Lean

theorem b11_valid_std_thm (m : HashMap Nat Nat) (k v : Nat) :
    Map.get (Map.set m k v) k = v := by
  simp

def main : UInt32 :=
  let slot := Std.HashMap.bucketIndex 11 4
  if slot == 3 then 0 else 1
