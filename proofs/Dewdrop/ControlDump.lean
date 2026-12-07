import Dewdrop.ControlTape
import Dewdrop.ScalarTapeDump

/-!
An exact byte check for a scalar control report of a single Dew source file.
Every defined function in this profile is a named export. The report has no
source imports or guard annotations. Ordinary guard rows are part of the body
if the disassembler emits them without annotations.

The source fingerprint checks the report header. Semantic correspondence to
source requires a separate proof about the supplied control program. The
renderer keeps the report order, which can move definitions to block 0 while
retaining their original numeric row IDs.
-/

namespace Dewdrop.ControlDump

open ControlTape ScalarTapeDump

abbrev Stage := ScalarTapeDump.Stage

structure Export where
  name : String
  index : Nat
  program : Program
  terminatorIds : List Nat

private def blockName (id : Nat) : String := "block-" ++ toString id

private def binOpcode (booleanOperands : Bool) : BinOp → String
  | .add => arithmeticOpcode .add
  | .sub => arithmeticOpcode .sub
  | .mul => arithmeticOpcode .mul
  | .divU => "u32.div_u"
  | .remU => "u32.rem_u"
  | .and => "u32.and"
  | .or => "u32.or"
  | .xor => "u32.xor"
  | .shl => "u32.shl"
  | .shrU => "u32.shr_u"
  | .eq => if booleanOperands then "bool.cmp.eq" else comparisonOpcode .eq
  | .ne => if booleanOperands then "bool.cmp.ne" else comparisonOpcode .ne
  | .ltU => comparisonOpcode .lt
  | .leU => comparisonOpcode .le
  | .gtU => comparisonOpcode .gt
  | .geU => comparisonOpcode .ge

private def assign (dst : Nat) (operation : String) : String :=
  "  " ++ valueName dst ++ " = " ++ operation ++ "\n"

private def renderInstruction (booleanRows : List Nat) : Instr → String
  | .param dst parameter => assign dst ("param " ++ toString parameter)
  | .const dst (.u32 value) => assign dst ("u32.const " ++ toString value.toNat)
  | .const dst (.bool value) => assign dst ("bool.const " ++ toString value)
  | .bin dst op left right =>
    assign dst (binOpcode (booleanRows.contains dst) op ++ " " ++ valueName left ++ ", " ++ valueName right)
  | .eqz dst src =>
    let opcode := if booleanRows.contains dst then "bool.cmp.eqz " else "u32.cmp.eqz "
    assign dst (opcode ++ valueName src)
  | .select dst condition yes no =>
    assign dst ("select " ++ valueName condition ++ ", " ++ valueName yes ++ ", " ++ valueName no)
  | .guardZero src => "  guard.zero " ++ valueName src ++ "\n"
  | .guardTrue src => "  guard.true " ++ valueName src ++ "\n"

private def trapName : Nat → Option String
  | 0 => some "division_by_zero"
  | 1 => some "division_overflow"
  | 2 => some "null_dereference"
  | 3 => some "index_out_of_bounds"
  | 4 => some "assertion_failed"
  | _ => none

private def renderTerm : Term → Option String
  | .jump edge =>
    some ("jump " ++ blockName edge.target ++ String.join (edge.args.map (", " ++ valueName ·)))
  | .branch condition ⟨yes, []⟩ ⟨no, []⟩ =>
    some ("branch " ++ valueName condition ++ ", " ++ blockName yes ++ ", " ++ blockName no)
  | .branch .. => none
  | .ret value => some ("return " ++ valueName value)
  | .trap reason => (trapName reason).map ("trap " ++ ·)

private def renderBlock (booleanRows : List Nat) (block : Block) (row : Nat) : Option String := do
  let params := match block.params with
    | [] => ""
    | _ => " (" ++ String.intercalate ", " (block.params.map valueName) ++ ")"
  let terminator ← renderTerm block.terminator
  return "\n" ++ blockName block.id ++ ":" ++ params ++ "\n" ++
    String.join (block.body.map (renderInstruction booleanRows)) ++ "  " ++ terminator ++ " ;; " ++ valueName row ++ "\n"

private def plainName (name : String) : Bool :=
  match name.toList with
  | [] => false
  | first :: rest =>
    (first.isAlpha || first == '_') && rest.all (fun character => character.isAlphanum || character == '_')

def renderFunctionRows (booleanRows : List Nat) (entry : Export) : Option String := do
  let blocks := entry.program.blocks
  let first :: _ := blocks | none
  if entry.program.entry != 0 || !first.params.isEmpty || !plainName entry.name ||
      blocks.map (·.id) != List.range blocks.length || entry.terminatorIds.length != blocks.length then
    none
  else
    let bodies ← (blocks.zip entry.terminatorIds).mapM fun (block, row) => renderBlock booleanRows block row
    return "\nfunc " ++ entry.name ++ ":\n" ++ String.join bodies

/-- Render report comparisons with Boolean prefixes at the supplied row IDs.
    The typed report checker derives these IDs from the checked operand types. -/
def renderReportWithFingerprintAtRows (stage : Stage) (fingerprint : String)
    (annotated : List (Export × List Nat)) : Option String := do
  let exports := annotated.map Prod.fst
  if exports.isEmpty || !decide ((exports.map (·.index)).Nodup ∧ (exports.map (·.name)).Nodup) then
    none
  else
    let bodies ← annotated.mapM fun (entry, booleanRows) => renderFunctionRows booleanRows entry
    let header := renderEnvelopeAt stage fingerprint (exports.map fun entry => (entry.name, entry.index)) exports.length
    return header ++ String.join bodies

/-- Assemble independently checked function renderings into the exact report. -/
theorem renderReportWithFingerprintAtRows_of_bodies (stage : Stage) (fingerprint : String)
    (annotated : List (Export × List Nat)) (bodies : List String) (nonempty : annotated ≠ [])
    (indices : (annotated.map (·.1.index)).Nodup) (names : (annotated.map (·.1.name)).Nodup)
    (rendered : annotated.mapM (fun (entry, booleanRows) => renderFunctionRows booleanRows entry) =
      some bodies) :
    renderReportWithFingerprintAtRows stage fingerprint annotated =
      some (renderEnvelopeAt stage fingerprint (annotated.map fun pair => (pair.1.name, pair.1.index))
        annotated.length ++ String.join bodies) := by
  simp [renderReportWithFingerprintAtRows, List.isEmpty_iff, nonempty, indices, names, List.map_map,
    Function.comp_def, rendered]

/-- Render only programs representable by the supported report format. A branch
    with edge arguments cannot be represented by a `branch` line. -/
def renderReportWithFingerprintAt (stage : Stage) (fingerprint : String)
    (exports : List Export) : Option String :=
  renderReportWithFingerprintAtRows stage fingerprint (exports.map fun entry => (entry, []))

def renderReportWithFingerprint (fingerprint : String) (exports : List Export) : Option String :=
  renderReportWithFingerprintAt .asLifted fingerprint exports

def renderReportAt (stage : Stage) (source : ByteArray) (exports : List Export) : Option String :=
  renderReportWithFingerprintAt stage (sourceFingerprint source) exports

def renderReport (source : ByteArray) (exports : List Export) : Option String :=
  renderReportWithFingerprint (sourceFingerprint source) exports

/-- Check a complete report against the supplied stage and source. -/
def reportMatchesAt (stage : Stage) (source report : ByteArray) (exports : List Export) : Bool :=
  match renderReportAt stage source exports with
  | none => false
  | some text => decide (text.toUTF8.data = report.data)

theorem reportMatchesAt_sound (stage : Stage) (source report : ByteArray) (exports : List Export)
    (accepted : reportMatchesAt stage source report exports = true) :
    ∃ text, renderReportAt stage source exports = some text ∧ text.toUTF8.data = report.data := by
  cases rendered : renderReportAt stage source exports with
  | none => simp [reportMatchesAt, rendered] at accepted
  | some text => exact ⟨text, rfl, by simpa [reportMatchesAt, rendered] using accepted⟩

/-- Match every byte of a report, including its source fingerprint, export
    indices, block headers, guard rows, and terminator IDs. -/
def reportMatches (source report : ByteArray) (exports : List Export) : Bool :=
  match renderReport source exports with
  | none => false
  | some text => decide (text.toUTF8.data = report.data)

theorem reportMatches_sound (source report : ByteArray) (exports : List Export)
    (accepted : reportMatches source report exports = true) :
    ∃ text, renderReport source exports = some text ∧ text.toUTF8.data = report.data :=
  reportMatchesAt_sound .asLifted source report exports accepted

end Dewdrop.ControlDump
