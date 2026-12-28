-- Corpus 24: End-to-End DewIR Zero-Alloc Closures, `map`/`foldl`, `try`/`catch`/`finally`, and CIC Proofs
-- Validates zero-GC executable Lean 4 lowering alongside kernel-verified CIC theorems.

theorem corpus24_cic_identity (n : Nat) : Nat.add (Nat.mul n 2) 0 = Nat.mul n 2 := by
  rfl

#check corpus24_cic_identity
#print axioms corpus24_cic_identity
#guard Nat.add (Nat.mul 7 2) 0 == 14

def eval_affine (scale : UInt64) (x : UInt64) : UInt64 :=
  let affine := fun v => v * scale + 3
  affine x

def compute_pipeline (scale : UInt64) : UInt64 :=
  let base : UInt64 := eval_affine scale 5
  (fun a b => a + b * 2) base 4

def main : IO UInt32 := do
  -- scale = 4: affine 5 = 23; immediate = 23 + 8 = 31
  let xs : Array UInt64 := #[1, 2, 3, 4]
  let ys := xs.map (fun x => x * 2 + 1)          -- #[3, 5, 7, 9], sum = 24
  let total := ys.foldl (fun acc v => acc + v) 0  -- 24
  let pipe := compute_pipeline 4                  -- 31
  let mut bonus : UInt64 := 0
  let mut cleaned : UInt64 := 0
  try
    bonus := total + pipe                         -- 55
  catch _ =>
    bonus := 999
  finally
    cleaned := 5
  if total != 24 then return 11
  if pipe != 31 then return 12
  if bonus != 55 then return 13
  if cleaned != 5 then return 14
  return 0
