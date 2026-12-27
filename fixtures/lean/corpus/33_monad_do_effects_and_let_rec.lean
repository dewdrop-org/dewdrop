-- Corpus 33: Full Executable Lean 4 `do`-Notation (`repeat`, `unless`, strided `for`, `try`/`throw`/`catch`/`finally`, `let rec`, nested record updates, `Float`/`Char`/`ByteArray`)

structure InnerCfg where
  scale : UInt64
  bias : UInt64

structure OuterCfg where
  inner : InnerCfg
  tag : UInt64

def helperBonus (x : UInt64) : IO UInt64 := do
  return x + 7

def testDoPipeline : IO UInt64 := do
  let mut acc : UInt64 := 0
  -- Strided `for` loop: 0, 2, 4, 6, 8 -> sum = 20
  for i in [0:10:2] do
    acc := acc + i
  -- `repeat` + `unless` + `break`: adds 10, 11, 12 -> +33 (acc = 53)
  let mut k : UInt64 := 10
  repeat do
    unless (k < 13) do
      break
    acc := acc + k
    k := k + 1
  -- Nested `(← action)` lifting: adds 7 + 5 = 12 (acc = 65)
  acc := acc + (← helperBonus 5)
  -- `try ... throw ... catch ... finally`: catch adds 100, finally adds 5 -> acc = 170
  let mut fin : UInt64 := 0
  try
    if acc == 65 then
      throw 100
    acc := 999
  catch e =>
    acc := acc + e
  finally
    fin := 5
  acc := acc + fin
  -- Scoped `let rec` Fibonacci(10) = 55 -> acc = 225
  let rec fib (n : UInt64) : UInt64 :=
    if n <= 1 then n else fib (n - 1) + fib (n - 2)
  acc := acc + fib 10
  -- Nested record update `{ cfg with inner.scale := 4 }`
  let cfg := OuterCfg.mk (InnerCfg.mk 1 3) 9
  let cfg2 := { cfg with inner.scale := 4 }
  acc := acc + cfg2.inner.scale * cfg2.inner.bias + cfg2.tag
  -- acc = 225 + 12 + 9 = 246
  return acc

theorem corp_do_arith_check (a b : UInt64) (ha : a <= 1000) (hb : b <= 1000) : a + b <= 2000 := by
  omega

def pureIdRunDemo : UInt64 := Id.run do
  let mut s : UInt64 := 0
  for i in [1:6:1] do
    s := s + i
  return s

def main : IO UInt32 := do
  let r ← testDoPipeline
  let id_r := pureIdRunDemo
  let mut ba : ByteArray := ByteArray.empty
  ba := ByteArray.push ba 65
  ba := ByteArray.push ba 66
  let bsz := ByteArray.size ba
  let f := Float.abs (0.0 - 3.5)
  let f_ok := Float.toUInt64 f == 3
  let c_ok := Char.isDigit (Char.ofNat 55) && Char.isAlpha (Char.ofNat 90)
  if r == 246 && id_r == 15 && bsz == 2 && f_ok && c_ok then
    return 0
  else
    return 1
