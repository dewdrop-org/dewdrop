import Dewdrop.LexerScalarSource
import Dewdrop.ScalarTapeDump
import Dewdrop.AxiomAudit

/-!
Translation validation for the straight-line scalar subset of checked Dew.
The complete lexer and typed token parser see the original source, including
layout. The report reader checks the fingerprint of those same bytes and
reconstructs the full as-lifted disassembly. The tape and checked Wasm
validators then check the same ordered typed declarations. The fingerprint
is a report-format check, while the semantic checks establish correspondence.
`check` reads report rows directly. `checkAgainst` accepts untrusted row
candidates and independently checks their exact disassembly bytes.
-/
namespace Dewdrop.LexerScalarPipeline

open ScalarSource ScalarSourceText ScalarTape ScalarTapeDump

private def matchExports : List Declaration → List Export → Option (List CheckedExport)
  | [], [] => some []
  | declaration :: declarations, entry :: entries => do
    if checked : entry.name = declaration.name.spelling ∧ entry.tape.matches declaration.body = true then
      return ⟨declaration, entry, checked.1, checked.2⟩ :: (← matchExports declarations entries)
    else none
  | _, _ => none

private theorem matchExports_order {declarations : List Declaration} {exports : List Export}
    {checked : List CheckedExport} (accepted : matchExports declarations exports = some checked) :
    checked.map CheckedExport.declaration = declarations ∧ checked.map CheckedExport.entry = exports := by
  induction declarations generalizing exports checked with
  | nil => cases exports <;> simp_all [matchExports]
  | cons declaration rest ih =>
    cases exports with
    | nil => simp [matchExports] at accepted
    | cons entry entries =>
      unfold matchExports at accepted
      split at accepted
      · rename_i matched
        cases next : matchExports rest entries with
        | none => simp [next] at accepted
        | some tail =>
          have equal : ⟨declaration, entry, matched.1, matched.2⟩ :: tail = checked := by
            simpa [next] using accepted
          subst checked
          obtain ⟨sourceOrder, reportOrder⟩ := ih next
          simp [sourceOrder, reportOrder]
      · contradiction

private def checkEntries (wasm : ByteArray) (declarations : List Declaration) (exports : List Export) :
    Option (List CheckedExport) :=
  if MultiArtifact.checkCheckedDeclarations wasm declarations then matchExports declarations exports else none

private def checkParsed (source report wasm : ByteArray) (declarations : List Declaration) :
    Option (List CheckedExport) := do
  let exports ← readReport source report
  checkEntries wasm declarations exports

def check (source report wasm : ByteArray) : Option (List CheckedExport) := do
  let declarations ← LexerScalarSource.parse false source
  checkParsed source report wasm declarations

/-- Run the artifact checks against proposed rows and typed declarations.
`checkAgainst` obtains declarations from the original source. -/
def checkAgainstParsed (source report wasm : ByteArray) (declarations : List Declaration)
    (exports : List Export) : Option (List CheckedExport) :=
  if reportMatches source report exports then checkEntries wasm declarations exports else none

def checkAgainst (source report wasm : ByteArray) (exports : List Export) : Option (List CheckedExport) := do
  let declarations ← LexerScalarSource.parse false source
  checkAgainstParsed source report wasm declarations exports

theorem checkAgainstParsed_exactReport {source report wasm : ByteArray} {declarations : List Declaration}
    {exports : List Export} (matched : reportMatches source report exports = true) :
    checkAgainstParsed source report wasm declarations exports = checkEntries wasm declarations exports := by
  simp [checkAgainstParsed, matched]

private theorem entries_checked {wasm : ByteArray} {declarations : List Declaration} {exports : List Export}
    {checked : List CheckedExport} (accepted : checkEntries wasm declarations exports = some checked) :
    checked.map CheckedExport.declaration = declarations ∧ checked.map CheckedExport.entry = exports ∧
    MultiArtifact.checkCheckedDeclarations wasm declarations = true := by
  unfold checkEntries at accepted
  split at accepted
  · rename_i wasmValid
    obtain ⟨sourceOrder, reportOrder⟩ := matchExports_order accepted
    exact ⟨sourceOrder, reportOrder, wasmValid⟩
  · contradiction

private theorem checked_inputs {source report wasm : ByteArray} {checked : List CheckedExport}
    (accepted : check source report wasm = some checked) :
    LexerScalarSource.parse false source = some (checked.map CheckedExport.declaration) ∧
    readReport source report = some (checked.map CheckedExport.entry) ∧
    MultiArtifact.checkCheckedDeclarations wasm (checked.map CheckedExport.declaration) = true := by
  cases parsed : LexerScalarSource.parse false source with
  | none => simp [check, parsed] at accepted
  | some declarations =>
    cases read : readReport source report with
    | none => simp [check, checkParsed, parsed, read] at accepted
    | some exports =>
      have acceptedEntries : checkEntries wasm declarations exports = some checked := by
        simpa [check, checkParsed, parsed, read] using accepted
      obtain ⟨sourceOrder, reportOrder, wasmValid⟩ := entries_checked acceptedEntries
      simp only [sourceOrder, reportOrder, wasmValid, and_self]

structure Certificate (source report wasm : ByteArray) (checked : List CheckedExport) : Prop where
  parsed : LexerScalarSource.parse false source = some (checked.map CheckedExport.declaration)
  sourceSpans : ∃ spans, LexerComplete.Covers (LexerScalarSource.sourceBytes source) source.size 0 spans ∧
    LexerScalarSource.layoutAllowed (LexerScalarSource.sourceBytes source) spans = true ∧
    LexerScalarSource.ParsedModule false (spans.map (Lexer.tokenBytes (LexerScalarSource.sourceBytes source)))
      (checked.map CheckedExport.declaration)
  reported : (renderReport source (checked.map CheckedExport.entry)).toUTF8.data = report.data
  distinctReportIndices : (checked.map (fun item => item.entry.index)).Nodup
  execution : ∀ (position : Nat) (item : CheckedExport), checked[position]? = some item →
    ∀ (args : Env item.declaration.arity.val) (savedMark : UInt32),
      Ordered item.entry.tape.returnId item.entry.tape.resultId 0 [] item.entry.tape.rows ∧
      ∃ result, item.entry.tape.run args item.declaration.result = some result ∧
        eval args item.declaration.body = .ok result ∧
        MultiArtifact.invokeChecked wasm (checked.map CheckedExport.declaration) position args.toList savedMark =
          some (.returned (encodeValue result) [.mark savedMark, .restore savedMark])

private theorem certify {source report wasm : ByteArray} {checked : List CheckedExport}
    (parsed : LexerScalarSource.parse false source = some (checked.map CheckedExport.declaration))
    (reportBytes : (renderReport source (checked.map CheckedExport.entry)).toUTF8.data = report.data)
    (indices : ((checked.map CheckedExport.entry).map (·.index)).Nodup)
    (wasmValid : MultiArtifact.checkCheckedDeclarations wasm (checked.map CheckedExport.declaration) = true) :
    Certificate source report wasm checked := by
  refine ⟨parsed, LexerScalarSource.parse_source_spans parsed, reportBytes,
    by simpa only [List.map_map, Function.comp_def] using indices, ?_⟩
  intro position item atPosition args savedMark
  have sourceAtPosition : (checked.map CheckedExport.declaration)[position]? = some item.declaration := by
    rw [List.getElem?_map, atPosition]
    rfl
  obtain ⟨result, tape, sourceEvaluation⟩ := item.sound args
  have wasmEvaluation := MultiArtifact.checkCheckedDeclarations_sound wasmValid position item.declaration
    sourceAtPosition args savedMark
  rw [MultiArtifact.checkedExpected, CheckedDivisionFamily.expected, sourceEvaluation] at wasmEvaluation
  exact ⟨item.ordered, result, tape, sourceEvaluation, wasmEvaluation⟩

/-- One successful check binds the typed source, SSA report, and checked Wasm
execution by export order and name. -/
theorem sound {source report wasm : ByteArray} {checked : List CheckedExport}
    (accepted : check source report wasm = some checked) : Certificate source report wasm checked := by
  obtain ⟨parsed, reportRead, wasmValid⟩ := checked_inputs accepted
  obtain ⟨reportBytes, indices⟩ := readReport_sound source report reportRead
  exact certify parsed reportBytes indices wasmValid

theorem against_sound {source report wasm : ByteArray} {exports : List Export} {checked : List CheckedExport}
    (accepted : checkAgainst source report wasm exports = some checked) : Certificate source report wasm checked := by
  cases parsed : LexerScalarSource.parse false source with
  | none => simp [checkAgainst, parsed] at accepted
  | some declarations =>
    by_cases reportValid : reportMatches source report exports = true
    · have acceptedEntries : checkEntries wasm declarations exports = some checked := by
        simpa [checkAgainst, parsed, checkAgainstParsed, reportValid] using accepted
      obtain ⟨sourceOrder, reportOrder, wasmValid⟩ := entries_checked acceptedEntries
      rw [← reportOrder] at reportValid
      obtain ⟨reportBytes, indices⟩ := reportMatches_sound source report _ reportValid
      rw [← sourceOrder] at parsed wasmValid
      exact certify parsed reportBytes indices wasmValid
    · simp [checkAgainst, parsed, checkAgainstParsed, reportValid] at accepted

end Dewdrop.LexerScalarPipeline

#audit_dewdrop_proofs Dewdrop.LexerScalarPipeline
