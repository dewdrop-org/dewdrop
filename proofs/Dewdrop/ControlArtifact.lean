import Dewdrop.ControlBranchFamily
import Dewdrop.ControlDump
import Dewdrop.ControlLoopFamily
import Dewdrop.ControlTyping
import Dewdrop.ScalarSourceText
import Dewdrop.StructuredLoopRefinement

namespace Dewdrop.ControlArtifact

open ScalarSource ScalarSourceText

structure Candidate where
  entry : ControlDump.Export
  typing : ControlTyping.Certificate

def checkReport (source report : ByteArray) (signature : ControlTyping.Signature)
    (candidate : Candidate) : Bool :=
  ControlDump.reportMatches source report [candidate.entry] &&
    ControlTyping.verify signature candidate.entry.program candidate.typing

def ReportBinding (source report : ByteArray) (candidate : Candidate) : Prop :=
  ∃ text, ControlDump.renderReport source [candidate.entry] = some text ∧
    text.toUTF8.data = report.data

theorem checkReport_sound {source report : ByteArray} {signature : ControlTyping.Signature}
    {candidate : Candidate} (accepted : checkReport source report signature candidate = true) :
    ReportBinding source report candidate ∧
      ControlTyping.verify signature candidate.entry.program candidate.typing = true := by
  obtain ⟨rendered, typed⟩ := Bool.and_eq_true_iff.mp accepted
  exact ⟨ControlDump.reportMatches_sound source report [candidate.entry] rendered, typed⟩

theorem checkReport_notInvalid {source report : ByteArray} {signature : ControlTyping.Signature}
    {candidate : Candidate} (accepted : checkReport source report signature candidate = true)
    (args : List ControlTape.Value) (fuel : Nat) (typed : ControlTyping.ArgsTyped signature args) :
    ControlTape.run candidate.entry.program args fuel ≠ .invalid :=
  ControlTyping.verify_runner_not_invalid signature candidate.entry.program candidate.typing args fuel
    (checkReport_sound accepted).2 typed

def branchDeclaration (name : ExportName) (arity : Fin 33) {ty : Ty}
    (diamond : ControlBranchFamily.Diamond arity.val ty) : Declaration :=
  ⟨name, arity, ty, diamond.expression⟩

def scalarSignature (arity : Nat) (result : Ty) : ControlTyping.Signature :=
  ⟨List.replicate arity .u32, match result with | .u32 => .u32 | .bool => .bool⟩

def checkBranch (source report : ByteArray) (name : ExportName) (arity : Fin 33) {ty : Ty}
    (candidate : Candidate) (diamond : ControlBranchFamily.Diamond arity.val ty) : Bool :=
  sourceMatches source [branchDeclaration name arity diamond] &&
    (candidate.entry.name == name.spelling) &&
    decide (candidate.entry.program = diamond.program) &&
    diamond.valid &&
    checkReport source report (scalarSignature arity.val ty) candidate

def loopSource (name : ExportName) (initial : ControlLoopFamily.Initial) : String :=
  let (parameters, start) := match initial with
    | .literal value => ("n: U32", toString value.toNat ++ "u32")
    | .parameter => ("n: U32, start: U32", "start")
  "freestanding;\nexport fn " ++ name.spelling ++ "(" ++ parameters ++ ") -> U32 {\n" ++
    "  var i = " ++ start ++ ";\n" ++
    "  while i < n {\n    i = i + 1u32;\n  }\n  i\n}\n"

def loopSignature (initial : ControlLoopFamily.Initial) : ControlTyping.Signature :=
  match initial with
  | .literal _ => scalarSignature 1 .u32
  | .parameter => scalarSignature 2 .u32

def checkLoop (source report : ByteArray) (name : ExportName) (candidate : Candidate)
    (ids : ControlLoopFamily.Ids) (initial : ControlLoopFamily.Initial) : Bool :=
  decide (source.data = (loopSource name initial).toUTF8.data) &&
    (candidate.entry.name == name.spelling) &&
    decide (candidate.entry.program = ControlLoopFamily.loop ids initial) &&
    (decide ids.blocks.Nodup && decide ids.registers.Nodup) &&
    checkReport source report (loopSignature initial) candidate

private theorem exactSource (source expected : ByteArray) (matched : source.data = expected.data) :
    source = expected := by
  cases source
  cases expected
  exact congrArg ByteArray.mk matched

theorem branch_binding {source report : ByteArray} {name : ExportName} {arity : Fin 33}
    {ty : Ty} {candidate : Candidate} {diamond : ControlBranchFamily.Diamond arity.val ty}
    (accepted : checkBranch source report name arity candidate diamond = true) :
    source = (renderModule [branchDeclaration name arity diamond]).toUTF8 ∧
      candidate.entry.name = name.spelling ∧
      ReportBinding source report candidate ∧
      ControlTyping.verify (scalarSignature arity.val ty) candidate.entry.program candidate.typing = true ∧
      candidate.entry.program = diamond.program ∧ diamond.valid = true := by
  simp only [checkBranch, Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at accepted
  obtain ⟨⟨⟨⟨spelling, named⟩, program⟩, valid⟩, reportChecked⟩ := accepted
  obtain ⟨rendered, typed⟩ := checkReport_sound reportChecked
  have bytes := (Bool.and_eq_true_iff.mp spelling).1
  exact ⟨exactSource _ _ (of_decide_eq_true bytes), named, rendered, typed, program, valid⟩

theorem loop_binding {source report : ByteArray} {name : ExportName} {candidate : Candidate}
    {ids : ControlLoopFamily.Ids} {initial : ControlLoopFamily.Initial}
    (accepted : checkLoop source report name candidate ids initial = true) :
    source = (loopSource name initial).toUTF8 ∧
      candidate.entry.name = name.spelling ∧
      ReportBinding source report candidate ∧
      ControlTyping.verify (loopSignature initial) candidate.entry.program candidate.typing = true ∧
      candidate.entry.program = ControlLoopFamily.loop ids initial ∧ ids.Distinct := by
  simp only [checkLoop, Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at accepted
  obtain ⟨⟨⟨⟨spelling, named⟩, program⟩, distinct⟩, reportChecked⟩ := accepted
  obtain ⟨rendered, typed⟩ := checkReport_sound reportChecked
  exact ⟨exactSource _ _ spelling, named, rendered, typed, program, distinct⟩

/-- Accept a scalar diamond only when the entire reported graph computes the
    typed, lazily evaluated source expression for every argument list. -/
theorem branch_sound {source report : ByteArray} {name : ExportName} {arity : Fin 33}
    {ty : Ty} {candidate : Candidate} {diamond : ControlBranchFamily.Diamond arity.val ty}
    (accepted : checkBranch source report name arity candidate diamond = true) :
    source = (renderModule [branchDeclaration name arity diamond]).toUTF8 ∧
    ReportBinding source report candidate ∧
    ∀ args : Env arity.val,
      ControlTape.run candidate.entry.program (ControlBranchFamily.tapeArguments args) 3 =
        ControlBranchFamily.observe ty (eval args diamond.expression) := by
  obtain ⟨spelling, _, rendered, _, program, valid⟩ := branch_binding accepted
  refine ⟨spelling, rendered, ?_⟩
  intro args
  rw [program]
  exact diamond.run_sound args valid

/-- The proven dynamic block budget covers every U32 start and bound. The
    reported graph agrees with the independently evaluated source loop. -/
theorem loop_sound {source report : ByteArray} {name : ExportName} {candidate : Candidate}
    {ids : ControlLoopFamily.Ids} {initial : ControlLoopFamily.Initial}
    (accepted : checkLoop source report name candidate ids initial = true) :
    source = (loopSource name initial).toUTF8 ∧
    ReportBinding source report candidate ∧
    ∀ bound arg : UInt32,
      ControlTape.run candidate.entry.program (initial.inputs bound arg)
          (ControlLoopFamily.fuelNeeded (initial.resolve arg) bound) =
        .ret (.u32 (ControlLoopFamily.evalSource (initial.resolve arg) bound)) := by
  obtain ⟨spelling, _, rendered, _, program, distinct⟩ := loop_binding accepted
  refine ⟨spelling, rendered, ?_⟩
  intro bound arg
  rw [program]
  exact ControlLoopFamily.run_loop_sufficient ids initial distinct bound arg _ (Nat.le_refl _)

/-- The canonical source command terminates. The reported tape reaches the
    same final counter exactly when its evaluator has the proven block budget. -/
theorem loop_structured_sound {source report : ByteArray} {name : ExportName} {candidate : Candidate}
    {ids : ControlLoopFamily.Ids} {initial : ControlLoopFamily.Initial}
    (accepted : checkLoop source report name candidate ids initial = true) :
    source = (loopSource name initial).toUTF8 ∧
    ReportBinding source report candidate ∧
    ∀ (bound arg : UInt32) (fuel : Nat),
      StructuredControl.Executes (StructuredLoopRefinement.command initial)
        (StructuredLoopRefinement.initialEnv bound arg)
        (.done (StructuredLoopRefinement.finalEnv initial bound arg)) ∧
      ControlTape.run candidate.entry.program (initial.inputs bound arg) fuel =
        if ControlLoopFamily.fuelNeeded (initial.resolve arg) bound ≤ fuel then
          .ret (.u32 (StructuredLoopRefinement.counter (StructuredLoopRefinement.finalEnv initial bound arg)))
        else .timeout := by
  obtain ⟨spelling, _, rendered, _, program, distinct⟩ := loop_binding accepted
  refine ⟨spelling, rendered, ?_⟩
  intro bound arg fuel
  rw [program]
  exact StructuredLoopRefinement.refines_exact ids initial distinct bound arg fuel

end Dewdrop.ControlArtifact
