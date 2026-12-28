-- Corpus 59: Deep Executable `do`-Notation Stress Test (Nested `try`/`throw`/`catch`/`finally`, `repeat`, `unless`, `let rec`, Nested Record Updates)

structure C59Leaf where
  a : UInt64
  b : UInt64

structure C59Root where
  leaf : C59Leaf
  c : UInt64

def c59Run : UInt64 := Id.run do
  let mut acc : UInt64 := 0
  -- Outer try throws 10; trailing `acc := 9999` MUST be skipped!
  let mut fin1 : UInt64 := 0
  try
    acc := 5
    if acc == 5 then
      throw 10
    acc := 9999
  catch e =>
    acc := acc + e
  finally
    fin1 := 1
  -- acc = 15, fin1 = 1
  acc := acc + fin1
  -- Second try does NOT throw; trailing `acc := acc + 4` MUST execute!
  try
    if acc == 999 then
      throw 777
    acc := acc + 4
  catch _ =>
    acc := 0
  -- acc = 20
  let rec sumTo (n : UInt64) : UInt64 :=
    if n == 0 then 0 else n + sumTo (n - 1)
  acc := acc + sumTo 6
  -- acc = 20 + 21 = 41
  let r0 := C59Root.mk (C59Leaf.mk 1 2) 3
  let r1 := { r0 with leaf.a := 10 }
  -- 41 + 10 + 2 + 3 = 56
  return acc + r1.leaf.a + r1.leaf.b + r1.c

def main : IO UInt32 := do
  if c59Run == 56 then return 0 else return 1
