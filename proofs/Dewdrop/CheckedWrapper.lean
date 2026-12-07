import Dewdrop.ProductionWasm
import Dewdrop.WasmScalar

namespace Dewdrop.CheckedWrapper

open ProductionWasm

private def prologue (scratch : UInt32) : List Op := [.call 0, .localSet scratch]

private def epilogue (scratch : UInt32) : List Op :=
  [.localGet scratch, .call 1, .drop, .ret]

private def middleBytes (scratch : UInt32) (raw : List Nat) : Option (List UInt8) :=
  let first := [1, 1, 0x7f] ++ (prologue scratch).flatMap Op.encode
  let last := (epilogue scratch).flatMap Op.encode ++ [0x0b]
  let middle := (raw.drop first.length).take (raw.length - first.length - last.length)
  if raw = first ++ middle ++ last && middle.all (· < 256) then
    some (middle.map UInt8.ofNat)
  else none

private def allowed (arity : Nat) : WasmScalar.Instr → Bool
  | .localGet index => decide (index < arity)
  | .ifElse .. | .guardTrap .. | .unreachable => false
  | _ => true

/-- Read a checked body with one i32 local after the i32 parameters. Imports 0
    and 1 must be the mark and restore functions checked by the module reader.
    The scalar middle may only read the parameter locals. -/
def decodeMiddle (arity : Nat) (raw : List Nat) : Option (List WasmScalar.Instr) :=
  if arity < 2 ^ 32 then do
    let bytes ← middleBytes (UInt32.ofNat arity) raw
    let code ← WasmScalar.decodeBody (0x00 :: (bytes ++ [0x0f, 0x0b]))
    if code.all (allowed arity) && WasmScalar.validate arity none code then some code else none
  else none

private def marked (args : List UInt32) (top : UInt32) (stack : List UInt32) : State :=
  ⟨stack, args ++ [top], top, [.mark top]⟩

private def runFrame (args : List UInt32) (top : UInt32) (code : List WasmScalar.Instr) : Outcome :=
  let scratch := UInt32.ofNat args.length
  let initial : State := ⟨[], args ++ [0], top, []⟩
  let entered := run (instructions (prologue scratch)) initial
  match entered with
  | .normal state =>
    match WasmScalar.eval state.locals code state.stack with
    | .ok output =>
      finish (run (instructions (epilogue scratch)) { state with stack := output })
    | .trap => finish (.trapped .integerDivideByZero state)
    | .invalid => finish (.trapped .invalidState state)
  | other => finish other

def executeBody (raw : List Nat) (args : List UInt32) (top : UInt32) : Option Outcome :=
  (decodeMiddle args.length raw).map (runFrame args top)

/-- Observe the frame on a validated scalar middle. Division by zero traps
    after the mark and before the restore. -/
def wrapResult (top : UInt32) : WasmScalar.Result UInt32 → Outcome
  | .ok value => .returned value [.mark top, .restore top]
  | .trap => .trapped .integerDivideByZero [.mark top]
  | .invalid => .trapped .invalidState [.mark top]

private theorem scratchIndex (args : List UInt32) (fits : args.length < 2 ^ 32) :
    (UInt32.ofNat args.length).toNat = args.length :=
  UInt32.toNat_ofNat_of_lt' fits

private theorem enter (args : List UInt32) (top : UInt32) (fits : args.length < 2 ^ 32) :
    run (instructions (prologue (UInt32.ofNat args.length))) ⟨[], args ++ [0], top, []⟩ =
      .normal (marked args top []) := by
  have index := scratchIndex args fits
  simp [instructions, prologue, run, step, callImport, push, writeLocal, marked, index]

private theorem leave (args : List UInt32) (top : UInt32) (stack : List UInt32)
    (fits : args.length < 2 ^ 32) :
    finish (run (instructions (epilogue (UInt32.ofNat args.length))) (marked args top stack)) =
      match stack with
      | value :: _ => .returned value [.mark top, .restore top]
      | [] => .trapped .invalidState [.mark top, .restore top] := by
  have index := scratchIndex args fits
  cases stack <;>
    simp [finish, instructions, epilogue, run, step, callImport, push, marked, index]

private theorem step_extraLocal (args : List UInt32) (top : UInt32) (stack : List UInt32)
    (instr : WasmScalar.Instr) (valid : allowed args.length instr = true) :
    WasmScalar.step (args ++ [top]) instr stack = WasmScalar.step args instr stack := by
  cases instr <;> simp [allowed, WasmScalar.step] at valid ⊢
  case localGet =>
    exact congrArg (fun slot => match slot with
      | some value => WasmScalar.Result.ok (value :: stack)
      | none => WasmScalar.Result.invalid) (List.getElem?_append_left valid)
  case eqz => cases stack <;> simp only [WasmScalar.step]
  case select =>
    match stack with
    | [] | [_] | [_, _] | _ :: _ :: _ :: _ => simp only [WasmScalar.step]

private theorem eval_extraLocal (args : List UInt32) (top : UInt32) (stack : List UInt32)
    (code : List WasmScalar.Instr) (valid : code.all (allowed args.length) = true) :
    WasmScalar.eval (args ++ [top]) code stack = WasmScalar.eval args code stack := by
  induction code generalizing stack with
  | nil => simp [WasmScalar.eval]
  | cons instr rest ih =>
    have both := Bool.and_eq_true_iff.mp (by simpa only [List.all_cons] using valid)
    simp only [WasmScalar.eval, step_extraLocal args top stack instr both.1]
    cases WasmScalar.step args instr stack <;> simp [WasmScalar.Result.bind, ih, both.2]

private theorem runFrame_correct (args : List UInt32) (top : UInt32) (code : List WasmScalar.Instr)
    (fits : args.length < 2 ^ 32) (permitted : code.all (allowed args.length) = true)
    (valid : WasmScalar.validate args.length none code = true) :
    runFrame args top code = wrapResult top (WasmScalar.run args code) := by
  dsimp only [runFrame]
  rw [enter args top fits]
  have noInvalid := WasmScalar.run_of_valid_ne_invalid args none code valid
  unfold WasmScalar.run at noInvalid ⊢
  change (match WasmScalar.eval (args ++ [top]) code [] with
    | .ok output => finish (run (instructions (epilogue (UInt32.ofNat args.length)))
        (marked args top output))
    | .trap => .trapped .integerDivideByZero [.mark top]
    | .invalid => .trapped .invalidState [.mark top]) = _
  rw [eval_extraLocal args top [] code permitted]
  cases middle : WasmScalar.eval args code [] with
  | trap | invalid => rfl
  | ok stack =>
    change finish (run (instructions (epilogue (UInt32.ofNat args.length)))
      (marked args top stack)) = _
    rw [leave args top stack fits]
    match stack with
    | [] | _ :: _ :: _ => exact False.elim (noInvalid (by simp [middle, WasmScalar.Result.bind,
        WasmScalar.singleResult]))
    | [_] => rfl

private theorem decodeMiddle_sound {arity : Nat} {raw : List Nat} {code : List WasmScalar.Instr}
    (accepted : decodeMiddle arity raw = some code) :
    arity < 2 ^ 32 ∧ code.all (allowed arity) = true ∧ WasmScalar.validate arity none code = true := by
  unfold decodeMiddle at accepted
  split at accepted
  · rename_i fits
    refine ⟨fits, ?_⟩
    cases cut : middleBytes (UInt32.ofNat arity) raw with
    | none => simp [cut] at accepted
    | some bytes =>
      rw [cut] at accepted
      change (WasmScalar.decodeBody (0x00 :: (bytes ++ [0x0f, 0x0b]))).bind
        (fun middle => if middle.all (allowed arity) && WasmScalar.validate arity none middle then
          some middle else none) = some code at accepted
      cases decoded : WasmScalar.decodeBody (0x00 :: (bytes ++ [0x0f, 0x0b])) with
      | none => simp [decoded] at accepted
      | some middle =>
        rw [decoded, Option.bind_some] at accepted
        split at accepted
        · rename_i valid
          cases accepted
          exact Bool.and_eq_true_iff.mp valid
        · contradiction
  · contradiction

/-- The decoded checked frame preserves the validated scalar result. Successful
    paths restore the same scratch mark, and trapping paths stop at the trap. -/
theorem executeBody_of_decodeMiddle (args : List UInt32) (raw : List Nat)
    (code : List WasmScalar.Instr) (top : UInt32)
    (accepted : decodeMiddle args.length raw = some code) :
    executeBody raw args top = some (wrapResult top (WasmScalar.run args code)) := by
  obtain ⟨fits, permitted, valid⟩ := decodeMiddle_sound accepted
  simp only [executeBody, accepted, Option.map_some, runFrame_correct args top code fits permitted valid]

end Dewdrop.CheckedWrapper
