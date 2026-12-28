-- Phase 3 End-to-End Executable Lean 4 Fixture (Zero-GC DewIR + Perceus RC):
-- Capturing closures via zero-allocation DewIR lambda-lifting, immediate lambdas,
-- pipe `|> fun`, zero-allocation `Array.map` / `Array.foldl` loops, struct update
-- `{ s with f := v }`, `do` with `try`/`catch`/`finally`, `s!"...{expr}..."`,
-- `Float`, `Char`, and Perceus RC + FBIP in-place reuse.

structure Config where
  scale : UInt64
  bias  : UInt64

def evalClosure (k : UInt64) (x : UInt64) : UInt64 :=
  let affine := fun v => v * k + 7
  affine x

def evalImmediate (a : UInt64) (b : UInt64) : UInt64 :=
  (fun x y => x * 3 + y * 2) a b

def evalPipe (n : UInt64) : UInt64 :=
  let bump := fun z => z + 10
  n |> (fun y => y * 2) |> bump

def updateConfig (c : Config) (newBias : UInt64) : Config :=
  { c with bias := newBias }

def main : IO UInt32 := do
  -- 1. Capturing local lambda + immediate lambda + pipe `|>`
  let c1 := evalClosure 5 6        -- 6 * 5 + 7 = 37
  let c2 := evalImmediate 4 5      -- 12 + 10 = 22
  let c3 := evalPipe 8             -- 8 * 2 + 10 = 26

  -- 2. Zero-allocation DewIR `Array.map` & `Array.foldl` with capturing lambdas
  let factor : UInt64 := 3
  let xs : Array UInt64 := #[1, 2, 3, 4]
  let ys := xs.map (fun x => x * factor)
  let total := ys.foldl (fun acc x => acc + x) 0   -- (3 + 6 + 9 + 12) = 30

  -- 3. Functional record update `{ s with f := v }`
  let cfg0 := Config.mk 2 1
  let cfg1 := updateConfig cfg0 9

  -- 4. `do` local capturing lambda + `try` / `catch` / `finally` + `s!"...{expr}..."`
  let mut cleanupRan : UInt64 := 0
  let addBias := fun v => v + cfg1.bias
  let mut tryVal : UInt64 := 0
  try
    tryVal := addBias 11           -- 11 + 9 = 20
    IO.println s!"val={tryVal}, total={total}"
  catch _ =>
    tryVal := 999
  finally
    cleanupRan := 1

  -- 5. Float & Char operations
  let f : Float := 2.5 + 1.5
  let ch : Char := 'A'
  let fOk := f > 3.5 && ch == 'A'

  if c1 != 37 then return 11
  if c2 != 22 then return 12
  if c3 != 26 then return 13
  if total != 30 then return 14
  if cfg1.scale != 2 || cfg1.bias != 9 then return 15
  if tryVal != 20 then return 16
  if cleanupRan != 1 then return 17
  if !fOk then return 18
  return 0
