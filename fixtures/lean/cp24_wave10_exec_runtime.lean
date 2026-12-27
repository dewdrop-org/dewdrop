-- Wave 10: Perceus RC Heap & Closures, Arbitrary-Precision BigInt (`2^100`, `50!`),
-- Full `do`-Notation (`repeat`, `unless`, strided `[a:b:s]`, nested `(← expr)`, real
-- `try`/`throw`/`catch`/`finally`), `let rec`, Nested `{ s with a.b := v }`, and `Float`/`Char`/`ByteArray`.

structure Inner where
  x : UInt64
  y : UInt64

structure Outer where
  inner : Inner
  tag : UInt64

def getSeven : IO UInt64 := do
  return 7

def getFlag : IO Bool := do
  return true

def main : IO UInt32 := do
  -- 1. Nested `{ s with inner.x := v }` record update (zero GC!)
  let o0 := Outer.mk (Inner.mk 1 2) 10
  let o1 := { o0 with inner.x := 99 }
  if o1.inner.x != 99 || o1.inner.y != 2 || o1.tag != 10 then return 1

  -- 2. Nested `(← action)` monadic lifting inside expressions
  let lifted := (← getSeven) * 6
  if lifted != 42 then return 2
  let mut flagOk : UInt64 := 0
  if (← getFlag) then
    flagOk := 1
  if flagOk != 1 then return 3

  -- 3. `repeat`, `unless`, and strided `for i in [a:b:step] do`
  let mut rsum : UInt64 := 0
  let mut ri : UInt64 := 0
  repeat do
    ri := ri + 1
    rsum := rsum + ri
    if ri >= 10 then break
  if rsum != 55 then return 4

  let mut uval : UInt64 := 10
  unless (uval == 99) do
    uval := 20
  unless (uval == 20) do
    uval := 999
  if uval != 20 then return 5

  let mut strideSum : UInt64 := 0
  for k in [1:10:2] do
    strideSum := strideSum + k
  -- 1 + 3 + 5 + 7 + 9 = 25
  if strideSum != 25 then return 6

  -- 4. Real `try ... throw e ... catch err => ... finally ...` control flow
  let mut caughtVal : UInt64 := 0
  let mut finRan : UInt64 := 0
  try
    if uval == 20 then
      throw 77
    caughtVal := 999
  catch e =>
    caughtVal := e + 3
  finally
    finRan := 1
  if caughtVal != 80 || finRan != 1 then return 7

  -- 5. Scoped `let rec` native recursive function
  let rec fact (n : UInt64) : UInt64 := if n <= 1 then 1 else n * fact (n - 1)
  if fact 6 != 720 then return 8

  -- 6. `Float`, `Char`, and `ByteArray` operations
  let f1 := Float.abs (0.0 - 12.5)
  let f2 := Float.ofNat 3 + f1
  if Float.toUInt64 f2 != 15 then return 9
  let ch := Char.ofNat 65
  if Char.toNat ch != 65 || !Char.isAlpha ch || Char.isDigit ch then return 10
  let dch := Char.ofNat 53
  if !Char.isDigit dch || Char.isAlpha dch then return 11
  let mut ba : ByteArray := ByteArray.empty
  ba := ByteArray.push ba 11
  ba := ByteArray.push ba 22
  ba := ByteArray.push ba 33
  if ByteArray.size ba != 3 || ByteArray.get! ba 1 != 22 then return 12

  return 0
