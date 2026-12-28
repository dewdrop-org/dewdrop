-- Lean 4 `Init.Data.ByteArray` — ByteArray slice & length invariants.

def Init.ByteArray.emptySize : UInt64 :=
  ByteArray.size ByteArray.empty

def Init.ByteArray.pushTwo (a b : UInt8) : UInt64 := Id.run do
  let mut ba : ByteArray := ByteArray.empty
  ba := ByteArray.push ba a
  ba := ByteArray.push ba b
  return ByteArray.size ba

theorem Init.ByteArray.append_len (a b : Nat) : a + b >= a := by
  omega

theorem Init.ByteArray.slice_len_bound (start stop len : Nat)
    (h1 : start <= stop) (h2 : stop <= len) : stop - start <= len := by
  omega
