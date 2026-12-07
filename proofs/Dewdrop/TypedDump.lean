import Dewdrop.ControlDump
import Dewdrop.ControlTyping

/-!
Static certificates for complete reported scalar CFGs. The signatures are
inputs to the checker. The report fingerprint binds its header to the
source bytes, while the type and progress guarantees concern the reported
program and its declared signature.
-/
namespace Dewdrop.TypedDump

open ControlTape ControlTyping

structure CheckedExport where
  entry : ControlDump.Export
  signature : Signature
  contexts : ControlTyping.Certificate
  checked : verify signature entry.program contexts = true

private def booleanComparisons (signature : Signature) (types : Types) : List Instr → List Nat
  | [] => []
  | instr :: rest =>
    match checkInstr signature types instr with
    | none => []
    | some next =>
      let rows := booleanComparisons signature next rest
      match instr with
      | .bin dst .eq src _ | .bin dst .ne src _ | .eqz dst src =>
        if typeAt types src = some .bool then dst :: rows else rows
      | _ => rows

def CheckedExport.booleanRows (entry : CheckedExport) : List Nat :=
  entry.entry.program.blocks.flatMap fun block =>
    match findSpec entry.contexts block.id with
    | none => []
    | some spec =>
      match blockInput block spec with
      | none => []
      | some types => booleanComparisons entry.signature types block.body

def renderReportWithFingerprintAt (stage : ControlDump.Stage) (fingerprint : String)
    (exports : List CheckedExport) : Option String :=
  ControlDump.renderReportWithFingerprintAtRows stage fingerprint
    (exports.map fun entry => (entry.entry, entry.booleanRows))

def renderReportAt (stage : ControlDump.Stage) (source : ByteArray)
    (exports : List CheckedExport) : Option String :=
  renderReportWithFingerprintAt stage (ScalarTapeDump.sourceFingerprint source) exports

def reportMatches (stage : ControlDump.Stage) (source report : ByteArray)
    (exports : List CheckedExport) : Bool :=
  match renderReportAt stage source exports with
  | none => false
  | some text => decide (text.toUTF8.data = report.data)

structure ReportCertificate (stage : ControlDump.Stage) (source report : ByteArray)
    (exports : List CheckedExport) : Prop where
  exactReport : ∃ text, renderReportAt stage source exports = some text ∧ text.toUTF8.data = report.data
  execution : ∀ entry ∈ exports, ∀ args fuel, ArgsTyped entry.signature args →
    run entry.entry.program args fuel ≠ .invalid ∧
      ∀ value, run entry.entry.program args fuel = .ret value → value.ty = entry.signature.result

/-- The reported text may be established separately from byte equality, so
    an exact artifact witness can use reflexivity for the supplied bytes. -/
theorem certifyRendering (stage : ControlDump.Stage) (source report : ByteArray)
    (exports : List CheckedExport) (text : String)
    (rendered : renderReportAt stage source exports = some text)
    (exactBytes : text.toUTF8.data = report.data) :
    ReportCertificate stage source report exports := by
  refine ⟨⟨text, rendered, exactBytes⟩, ?_⟩
  intro entry _ args fuel argTypes
  refine ⟨verify_runner_not_invalid entry.signature entry.entry.program entry.contexts
    args fuel entry.checked argTypes, ?_⟩
  intro value returned
  have outcome := verify_run_typed entry.signature entry.entry.program entry.contexts
    args fuel entry.checked argTypes
  rw [returned] at outcome
  exact outcome

theorem certify (stage : ControlDump.Stage) (source report : ByteArray)
    (exports : List CheckedExport) (matched : reportMatches stage source report exports = true) :
    ReportCertificate stage source report exports := by
  cases rendered : renderReportAt stage source exports with
  | none => simp [reportMatches, rendered] at matched
  | some text =>
    exact certifyRendering stage source report exports text rendered
      (by simpa [reportMatches, rendered] using matched)

end Dewdrop.TypedDump
