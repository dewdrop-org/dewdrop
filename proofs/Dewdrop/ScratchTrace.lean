import Dewdrop.ScalarPipeline
import Dewdrop.ScratchRestore

/-! Interpret the checked scalar Wasm import trace against the packed scratch
state. Both runtime implementations of `dd_mark_impl` read the selected
context's top. The owner check, context selection and stability for the call
are premises of this model. On a numeric trap the observation ends at the
call to `checked_trap` in runtime/checked/numeric.dew. -/

namespace Dewdrop.ScratchTrace

open ProductionWasm (RuntimeCall)
open ScalarSource ScalarSourceText ScalarTapeDump

abbrev markValue (state : ScratchRestore.State) : UInt32 := UInt32.ofBitVec state.top

inductive Effect where
  | finished (state : ScratchRestore.State)
  | restoreTrap (code : Nat) (state : ScratchRestore.State)
  | checkedTrap (code : UInt32)

def calls : ProductionWasm.Outcome → List RuntimeCall
  | .returned _ trace | .trapped _ trace => trace

/-- A mismatched mark or an event after a numeric halt is inconsistent with
the imported functions. Successful restoration executes the packed-state
restore model with the caller's release hook. -/
def replay (hook : ScratchRestore.ReleaseHook) (state : ScratchRestore.State) :
    List RuntimeCall → Option Effect
  | [] => some (.finished state)
  | .mark reported :: rest =>
    if reported = (markValue state) then replay hook state rest else none
  | .restore mark :: rest =>
    match ScratchRestore.restore hook mark.toBitVec state with
    | .done next => replay hook next rest
    | .trap code next => if rest.isEmpty then some (.restoreTrap code next) else none
  | [.numericTrap reason] => some (.checkedTrap (34 + (if reason < 5 then reason else 5)))
  | .numericTrap _ :: _ :: _ => none

theorem balanced (hook : ScratchRestore.ReleaseHook) (state : ScratchRestore.State) :
    replay hook state [.mark (markValue state), .restore (markValue state)] =
      some (.finished state) := by
  simp [replay, ScratchRestore.restore_same_top]

def invoke (wasm : ByteArray) (declarations : List Declaration) (position : Nat)
    (args : List UInt32) (hook : ScratchRestore.ReleaseHook) (state : ScratchRestore.State) :
    Option (ProductionWasm.Outcome × Effect) := do
  let outcome ← MultiArtifact.invokeChecked wasm declarations position args (markValue state)
  let effect ← replay hook state (calls outcome)
  return (outcome, effect)

/-- For every accepted checked body returning normally, the modeled ABI calls
leave the entire packed scratch state at its entry value. -/
theorem checked_return {wasm : ByteArray} {declarations : List Declaration}
    (accepted : MultiArtifact.checkCheckedDeclarations wasm declarations = true)
    {position : Nat} {d : Declaration} (atPosition : declarations[position]? = some d)
    (args : Env d.arity.val) {value : d.result.Value} (result : eval args d.body = .ok value)
    (hook : ScratchRestore.ReleaseHook) (state : ScratchRestore.State) :
    invoke wasm declarations position args.toList hook state =
      some (.returned (encodeValue value) [.mark (markValue state), .restore (markValue state)],
        .finished state) := by
  have body := MultiArtifact.checkCheckedDeclarations_sound accepted position d atPosition args (markValue state)
  rw [MultiArtifact.checkedExpected, CheckedDivisionFamily.expected, result] at body
  change _ = some (ProductionWasm.Outcome.returned (encodeValue value) [.mark (markValue state), .restore (markValue state)]) at body
  simp [invoke, body, calls, balanced]

/-- Direct checked division by zero reaches the runtime's numeric diagnostic
34. An intrinsic Wasm divide-by-zero stops after the mark in this model. -/
theorem checked_divide_by_zero {wasm : ByteArray} {declarations : List Declaration}
    (accepted : MultiArtifact.checkCheckedDeclarations wasm declarations = true)
    {position : Nat} {d : Declaration} (atPosition : declarations[position]? = some d)
    (args : Env d.arity.val) (result : eval args d.body = .error .divideByZero)
    (hook : ScratchRestore.ReleaseHook) (state : ScratchRestore.State) :
    invoke wasm declarations position args.toList hook state =
      if CheckedDivisionFamily.needsNumericTrap d then
        some (.trapped (.numericTrap 0) [.mark (markValue state), .numericTrap 0], .checkedTrap 34)
      else some (.trapped .integerDivideByZero [.mark (markValue state)], .finished state) := by
  have body := MultiArtifact.checkCheckedDeclarations_sound accepted position d atPosition args (markValue state)
  rw [MultiArtifact.checkedExpected, CheckedDivisionFamily.expected, result] at body
  cases trap : CheckedDivisionFamily.needsNumericTrap d <;> rw [trap] at body
  · change _ = some (ProductionWasm.Outcome.trapped .integerDivideByZero [.mark (markValue state)]) at body
    simp [invoke, body, calls, replay]
  · change _ = some (ProductionWasm.Outcome.trapped (.numericTrap 0) [.mark (markValue state), .numericTrap 0]) at body
    simp [invoke, body, calls, replay]

/-- Compose a three-way source/report/Wasm certificate with the scratch ABI
at any selected export and any incoming state. -/
theorem pipeline_execution {source report wasm : ByteArray} {declarations : List Declaration}
    {checked : List CheckedExport} (cert : ScalarPipeline.Certificate source report wasm declarations checked)
    {position : Nat} {item : CheckedExport} (atPosition : checked[position]? = some item)
    (args : Env item.declaration.arity.val) (hook : ScratchRestore.ReleaseHook)
    (state : ScratchRestore.State) :
    ∃ value, item.entry.tape.run args item.declaration.result = some value ∧
      eval args item.declaration.body = .ok value ∧
      invoke wasm declarations position args.toList hook state =
        some (.returned (encodeValue value) [.mark (markValue state), .restore (markValue state)],
          .finished state) := by
  obtain ⟨_, value, tape, sourceEval, target⟩ := cert.execution position item atPosition args (markValue state)
  exact ⟨value, tape, sourceEval, by simp [invoke, target, calls, balanced]⟩

end Dewdrop.ScratchTrace
