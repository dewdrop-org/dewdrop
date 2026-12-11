import Dewdrop.RecordSource
import Dewdrop.RecordWasm
import Dewdrop.WasmModule

/-! Validate a full production checked Wasm module for canonical named
    records with scalar U32 fields and one inline scratch allocation per
    export. Decode and execute the selected function body independently of
    the source record model. -/
namespace Dewdrop.RecordArtifact

open ScalarSource WasmModule

private def imports : List Bytes :=
  [funcImport "mark" 0, funcImport "restore" 1, funcImport "object" 2,
    funcImport "get" 2, funcImport "set" 3]

private def prefixSections (module : RecordSource.Module) : List Section :=
  let arities := ([0, 1, 2, 3] ++ module.functions.map
    (fun (fn : RecordSource.Function module.schema) => fn.arity.val)).eraseDups
  let exports := module.functions.map fun (fn : RecordSource.Function module.schema) =>
    ExportedBody.mk fn.name.spelling (arities.idxOf fn.arity.val) []
  (scalarSections arities imports [[1, 1, 1]] [exportEntry "$scratch" 2 0] exports).take 5

def extract (wasm : ByteArray) (module : RecordSource.Module) : Option (List Bytes) :=
  extractBodies wasm (prefixSections module) module.functions.length

private def checkBodies : List (RecordSource.Function schema) → List Bytes → Bool
  | [], [] => true
  | fn :: functions, body :: bodies =>
    RecordWasm.checkBody (RecordSource.lowerExpr fn) body && checkBodies functions bodies
  | _, _ => false

def checkWasm (wasm : ByteArray) (module : RecordSource.Module) : Bool :=
  match extract wasm module with
  | none => false
  | some bodies => checkBodies module.functions bodies

def checkPair (source wasm : ByteArray) (module : RecordSource.Module) : Bool :=
  RecordSource.checkModule source.data.toList module && checkWasm wasm module

structure Returned where
  value : UInt32
  scratchTop : Nat
  deriving DecidableEq, Repr

def inspectFrame (wasm : ByteArray) (module : RecordSource.Module) (position : Nat)
    (args : List UInt32) : Option RecordWasm.FrameResult := do
  let fn ← module.functions[position]?
  if args.length = fn.arity.val then
    let bodies ← extract wasm module
    let body ← bodies[position]?
    RecordWasm.executeBodyFrame body args
  else none

def invokeFrame (wasm : ByteArray) (module : RecordSource.Module) (position : Nat)
    (args : List UInt32) (scratchTop : Nat) : Option RecordWasm.FrameResult :=
  if scratchTop < 256 then inspectFrame wasm module position args else none

/-- The scratch context follows the five runtime contracts. The caller
    supplies one free inline slot and the runtime invariants for using it.
    Successful execution restores the incoming top before returning. -/
def invoke (wasm : ByteArray) (module : RecordSource.Module) (position : Nat)
    (args : List UInt32) (scratchTop : Nat) : Option Returned :=
  (invokeFrame wasm module position args scratchTop).map fun result => ⟨result.value, scratchTop⟩

private theorem checkedBody (functions : List (RecordSource.Function schema)) (bodies : List Bytes)
    (accepted : checkBodies functions bodies = true) (position : Nat) (fn : RecordSource.Function schema)
    (selected : functions[position]? = some fn) :
    ∃ body, bodies[position]? = some body ∧ RecordWasm.checkBody (RecordSource.lowerExpr fn) body = true := by
  induction functions generalizing bodies position with
  | nil => simp at selected
  | cons first rest ih =>
    cases bodies with
    | nil => simp [checkBodies] at accepted
    | cons body tail =>
      obtain ⟨head, following⟩ := Bool.and_eq_true_iff.mp accepted
      cases position with
      | zero =>
        simp at selected
        subst fn
        exact ⟨body, rfl, head⟩
      | succ index => exact ih tail following index selected

theorem checkWasm_sound {wasm : ByteArray} {module : RecordSource.Module}
    (accepted : checkWasm wasm module = true) (position : Nat) (fn : RecordSource.Function module.schema)
    (selected : module.functions[position]? = some fn) (args : Env fn.arity.val) (scratchTop : Nat)
    (room : scratchTop < 256) :
    invoke wasm module position args.toList scratchTop = some ⟨RecordSource.eval fn args, scratchTop⟩ := by
  cases extracted : extract wasm module with
  | none => simp [checkWasm, extracted] at accepted
  | some bodies =>
    have checked : checkBodies module.functions bodies = true := by simpa [checkWasm, extracted] using accepted
    obtain ⟨body, bodySelected, bodyAccepted⟩ := checkedBody _ _ checked _ _ selected
    have executed := RecordWasm.checkBody_sound _ _ bodyAccepted args
    rw [RecordSource.lowerExpr_sound] at executed
    have frame := RecordWasm.executeBodyFrame_value body args.toList
    rw [executed] at frame
    cases result : RecordWasm.executeBodyFrame body args.toList with
    | none => simp [result, Except.toOption] at frame
    | some returned =>
      simp [result, Except.toOption] at frame
      simp [invoke, invokeFrame, inspectFrame, selected, extracted, bodySelected, room, result, frame]

theorem checkWasm_frame {wasm : ByteArray} {module : RecordSource.Module}
    (accepted : checkWasm wasm module = true) (position : Nat) (fn : RecordSource.Function module.schema)
    (selected : module.functions[position]? = some fn) (args : Env fn.arity.val) (scratchTop : Nat)
    (room : scratchTop < 256) :
    ∃ frame, invokeFrame wasm module position args.toList scratchTop = some frame ∧
      frame.value = RecordSource.eval fn args := by
  have returned := checkWasm_sound accepted position fn selected args scratchTop room
  unfold invoke at returned
  cases result : invokeFrame wasm module position args.toList scratchTop with
  | none => simp [result] at returned
  | some frame =>
    simp [result] at returned
    exact ⟨frame, rfl, returned⟩

theorem checkWasm_inspectFrame {wasm : ByteArray} {module : RecordSource.Module}
    (accepted : checkWasm wasm module = true) (position : Nat) (fn : RecordSource.Function module.schema)
    (selected : module.functions[position]? = some fn) (args : Env fn.arity.val) :
    ∃ frame, inspectFrame wasm module position args.toList = some frame ∧
      frame.value = RecordSource.eval fn args := by
  simpa [invokeFrame] using checkWasm_frame accepted position fn selected args 0 (by decide)

theorem checkPair_sound {source wasm : ByteArray} {module : RecordSource.Module}
    (accepted : checkPair source wasm module = true) :
    (∃ text, RecordSource.ModuleSpells module text ∧ source.data.toList = text.toUTF8.data.toList) ∧
    ∀ position (fn : RecordSource.Function module.schema), module.functions[position]? = some fn →
      ∀ (args : Env fn.arity.val) (scratchTop : Nat), scratchTop < 256 →
        invoke wasm module position args.toList scratchTop = some ⟨RecordSource.eval fn args, scratchTop⟩ := by
  obtain ⟨sourceAccepted, wasmAccepted⟩ := Bool.and_eq_true_iff.mp accepted
  exact ⟨RecordSource.checkModule_sound sourceAccepted, checkWasm_sound wasmAccepted⟩

end Dewdrop.RecordArtifact
