import Dewdrop.ProductionWasm

namespace Dewdrop.ProductionWasm

/-!
This decoder reads the canonical encodings used by the checked Wasm subset.
It takes a code-section body payload, starting at the vector of local
declarations and ending at the function's final `end`.
-/

private def readUnsigned : Nat → List Nat → Option (Nat × List Nat)
  | digits + 1, byte :: rest =>
    if byte < 128 then some (byte, rest)
    else if byte < 256 then do
      let (high, remaining) ← readUnsigned digits rest
      if high = 0 then none else some (high * 128 + (byte - 128), remaining)
    else none
  | _, _ => none

private def readSigned : Nat → List Nat → Option (Int × List Nat)
  | digits + 1, byte :: rest =>
    if byte < 128 then
      let low := Int.ofNat byte
      some ((if byte < 64 then low else low - 128), rest)
    else if byte < 256 then do
      let low := byte - 128
      let (high, remaining) ← readSigned digits rest
      if (high = 0 ∧ low < 64) ∨ (high = -1 ∧ 64 ≤ low) then none
      else some (high * 128 + Int.ofNat low, remaining)
    else none
  | _, _ => none

def readU32 (bytes : List Nat) : Option (UInt32 × List Nat) := do
  let (value, rest) ← readUnsigned 5 bytes
  if value < 2 ^ 32 then some (UInt32.ofNat value, rest) else none

def readI32 (bytes : List Nat) : Option (UInt32 × List Nat) := do
  let (value, rest) ← readSigned 5 bytes
  if -(2 ^ 31 : Int) ≤ value ∧ value < 2 ^ 31 then
    some (UInt32.ofNat (value % 2 ^ 32).toNat, rest)
  else none

private def readOperand (makeOp : UInt32 → Op) (bytes : List Nat) : Option (Op × List Nat) := do
  let (value, rest) ← readU32 bytes
  return (makeOp value, rest)

private def readOp (opcode : Nat) (rest : List Nat) : Option (Op × List Nat) :=
  match opcode with
  | 0x00 => some (.unreachable, rest)
  | 0x0c => readOperand .br rest
  | 0x0d => readOperand .brIf rest
  | 0x0f => some (.ret, rest)
  | 0x10 => readOperand .call rest
  | 0x1a => some (.drop, rest)
  | 0x20 => readOperand .localGet rest
  | 0x21 => readOperand .localSet rest
  | 0x22 => readOperand .localTee rest
  | 0x41 => do
    let (value, remaining) ← readI32 rest
    return (.i32Const value, remaining)
  | 0x45 => some (.i32Eqz, rest)
  | 0x49 => some (.i32LtU, rest)
  | 0x6e => some (.i32DivU, rest)
  | _ => none

private def readCode : Nat → List Nat → Option (Code × List Nat)
  | _ + 1, 0x0b :: rest => some (.done, rest)
  | fuel + 1, 0x02 :: 0x40 :: rest => do
    let (body, afterBody) ← readCode fuel rest
    let (tail, remaining) ← readCode fuel afterBody
    return (.block body tail, remaining)
  | fuel + 1, 0x04 :: 0x40 :: rest => do
    let (body, afterBody) ← readCode fuel rest
    let (tail, remaining) ← readCode fuel afterBody
    return (.ifThen body tail, remaining)
  | fuel + 1, opcode :: rest => do
    let (op, afterOp) ← readOp opcode rest
    let (tail, remaining) ← readCode fuel afterOp
    return (.next op tail, remaining)
  | _, _ => none

def readLocals : List Nat → Option (UInt32 × List Nat)
  | 0 :: rest => some (0, rest)
  | 1 :: bytes => do
    let (count, rest) ← readU32 bytes
    match rest with
    | 0x7f :: remaining => if count = 0 then none else some (count, remaining)
    | _ => none
  | _ => none

/-- Decode one complete body. Every byte must belong to the local declarations
    or the instruction sequence terminated by the function's `end`. -/
def decodeBody (raw : List Nat) : Option Function := do
  let (locals, codeBytes) ← readLocals raw
  let (code, remaining) ← readCode codeBytes.length codeBytes
  match remaining with
  | [] => some ⟨locals, code⟩
  | _ :: _ => none

def executeBody (raw : List Nat) (args : List UInt32) (scratchTop : UInt32) : Option Outcome :=
  (decodeBody raw).map fun function => execute function args scratchTop

theorem quotient_decode : decodeBody quotientBytes = some quotient := rfl
theorem unsignedLt_decode : decodeBody unsignedLtBytes = some unsignedLt := rfl
theorem divide_decode : decodeBody divideBytes = some divide := rfl

theorem quotient_body_correct (n d scratchTop : UInt32) :
    executeBody quotientBytes [n, d] scratchTop =
      some (.returned (if d = 0 then 17 else n / d) [.mark scratchTop, .restore scratchTop]) := by
  simp only [executeBody, quotient_decode, Option.map_some, quotient_correct]

theorem unsignedLt_body_correct (n d scratchTop : UInt32) :
    executeBody unsignedLtBytes [n, d] scratchTop =
      some (.returned (boolWord (decide (n < d))) [.mark scratchTop, .restore scratchTop]) := by
  simp only [executeBody, unsignedLt_decode, Option.map_some, unsignedLt_correct]

theorem divide_body_correct (n d scratchTop : UInt32) :
    executeBody divideBytes [n, d] scratchTop =
      some (if d = 0 then .trapped (.numericTrap 0) [.mark scratchTop, .numericTrap 0]
        else .returned (n / d) [.mark scratchTop, .restore scratchTop]) := by
  simp only [executeBody, divide_decode, Option.map_some, divide_correct]

end Dewdrop.ProductionWasm
