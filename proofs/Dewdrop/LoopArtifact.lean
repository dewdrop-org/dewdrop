import Dewdrop.WasmLoop
import Dewdrop.WasmModule

namespace Dewdrop.LoopArtifact

/-!
Translation validation for the exact freestanding Dew declaration below,
compiled by Dewdrop with `--no-optimize -Dtarget=wasm32-unknown`. Its sole
function export has one i32 parameter and one i32 result, with no imports.
The source has one mutable U32, the unsigned strict loop comparison, and
one wrapping U32 increment. The target evaluator models core Wasm control
and integer semantics with sufficient resources to run the loop to completion.
-/

def canonicalSource : String :=
  "freestanding;\n" ++
  "export fn counted(n: U32) -> U32 {\n" ++
  "  var i = 0u32;\n" ++
  "  while i < n {\n" ++
  "    i = i + 1u32;\n" ++
  "  }\n" ++
  "  i\n" ++
  "}\n"

private def sourceLoop (bound : UInt32) : Nat → UInt32 → UInt32
  | 0, index => index
  | fuel + 1, index =>
    if index < bound then sourceLoop bound fuel (index + 1) else index

/-- Starting at zero, the unsigned bound allocates one step per potential
    source iteration. `sourceLoop_reaches_bound` shows that this is exact. -/
def evalSource (input : UInt32) : UInt32 := sourceLoop input input.toNat 0

private theorem sourceLoop_reaches_bound (bound : UInt32) (fuel : Nat) (index : UInt32)
    (inRange : index.toNat ≤ bound.toNat) (remaining : fuel = bound.toNat - index.toNat) :
    sourceLoop bound fuel index = bound := by
  induction fuel generalizing index with
  | zero =>
    simp only [sourceLoop]
    apply UInt32.toNat_inj.mp
    omega
  | succ fuel ih =>
    have beforeNat : index.toNat < bound.toNat := by omega
    have before : index < bound := UInt32.lt_iff_toNat_lt.mpr beforeNat
    have limit := UInt32.toNat_lt_size bound
    have nextIndex : (index + 1).toNat = index.toNat + 1 := by
      simpa using Nat.mod_eq_of_lt (show index.toNat + 1 < UInt32.size by omega)
    simp only [sourceLoop, ite_eq_left before]
    apply ih
    · rw [nextIndex]; omega
    · rw [nextIndex]; omega

theorem evalSource_eq (input : UInt32) : evalSource input = input := by
  apply sourceLoop_reaches_bound <;> simp

private def sections := WasmModule.freeSections "counted" 1 WasmLoop.loopBytes

/-- Match every byte of the source and the entire module, including its
    signature, memory declarations, export index, and sole code body. -/
def accepts (source wasm : ByteArray) : Bool :=
  decide (source.data = canonicalSource.toUTF8.data) && WasmModule.matchesImage wasm sections

private def extractBody (wasm : ByteArray) : Option WasmModule.Bytes := do
  let [body] ← WasmModule.extractBodies wasm (sections.take 5) 1 | none
  return body

/-- Extract the named function after checking the module layout, then execute
    the actual extracted bytes using the independent loop decoder. -/
def invoke (wasm : ByteArray) (input : UInt32) : Option UInt32 := do
  let body ← extractBody wasm
  WasmLoop.executeBody body input

/-- Run that export and report its result and number of loop backedges. -/
def invokeWithTrips (wasm : ByteArray) (input : UInt32) : Option (UInt32 × Nat) := do
  let body ← extractBody wasm
  WasmLoop.executeWithTrips body input

private theorem extract_counted (wasm : ByteArray)
    (matched : WasmModule.matchesImage wasm sections = true) :
    WasmModule.extractBodies wasm (sections.take 5) 1 = some [WasmLoop.loopBytes] := by
  apply WasmModule.extractBodies_image wasm (sections.take 5) [WasmLoop.loopBytes]
  · decide
  · decide +kernel
  · decide +kernel
  · exact WasmModule.matches_sound matched

/-- Accepted bytes have the exact Dew spelling and the named Wasm export
    agrees with its independently evaluated source for every U32 input. -/
theorem accepted_pair_sound {source wasm : ByteArray} (accepted : accepts source wasm = true) :
    source = canonicalSource.toUTF8 ∧ ∀ input : UInt32, invoke wasm input = some (evalSource input) := by
  obtain ⟨spelling, matched⟩ := Bool.and_eq_true_iff.mp accepted
  refine ⟨?_, ?_⟩
  · have exactBytes : source.data = canonicalSource.toUTF8.data := of_decide_eq_true spelling
    generalize canonicalSource.toUTF8 = rendered at exactBytes ⊢
    cases source
    cases rendered
    exact congrArg ByteArray.mk exactBytes
  · intro input
    simp [invoke, extractBody, extract_counted wasm matched, WasmLoop.loopBytes_correct, evalSource_eq]

/-- The same accepted module takes one backedge per source iteration and
    returns the source result for every input, including U32.max. -/
theorem accepted_pair_trips {source wasm : ByteArray} (accepted : accepts source wasm = true) :
    source = canonicalSource.toUTF8 ∧
      ∀ input : UInt32, invokeWithTrips wasm input = some (evalSource input, input.toNat) := by
  have matched := (Bool.and_eq_true_iff.mp accepted).2
  refine ⟨(accepted_pair_sound accepted).1, ?_⟩
  intro input
  simp [invokeWithTrips, extractBody, extract_counted wasm matched, WasmLoop.loopBytes_tripCount, evalSource_eq]

end Dewdrop.LoopArtifact
