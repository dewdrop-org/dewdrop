import Dewdrop.ScalarTapeDump
import Dewdrop.MultiArtifact

namespace Dewdrop.ScalarPipeline

open ScalarSource ScalarSourceText ScalarTape ScalarTapeDump

/-- The exact source, tape report, and Wasm share a typed declaration at each
    export position. The tape and Wasm executions agree with source evaluation
    for every argument assignment, and Wasm restores the supplied scratch mark. -/
structure Certificate (source report wasm : ByteArray) (declarations : List Declaration)
    (checked : List CheckedExport) : Prop where
  sourceSpelling : ∃ text, ModuleSpells declarations text ∧ text.toUTF8 = source ∧
    (exportNames declarations).Nodup
  reportSpelling : (renderReport source (checked.map CheckedExport.entry)).toUTF8.data = report.data
  declarationOrder : checked.map CheckedExport.declaration = declarations
  execution : ∀ (position : Nat) (item : CheckedExport), checked[position]? = some item →
    ∀ (args : Env item.declaration.arity.val) (savedMark : UInt32),
      Ordered item.entry.tape.returnId item.entry.tape.resultId 0 [] item.entry.tape.rows ∧
      ∃ result, item.entry.tape.run args item.declaration.result = some result ∧
        eval args item.declaration.body = .ok result ∧
        MultiArtifact.invokeChecked wasm declarations position args.toList savedMark =
          some (.returned (encodeValue result) [.mark savedMark, .restore savedMark])

/-- Compose independent checks of the tape and Wasm against the same source
    declarations. Only the scalar expressions accepted by the tape checker
    contribute exports to the execution guarantee. -/
theorem checkAgainst_checked_sound {source report wasm : ByteArray}
    {declarations : List Declaration} {exports : List Export} {checked : List CheckedExport}
    (tapeAccepted : checkAgainst source report declarations exports = some checked)
    (wasmAccepted : MultiArtifact.checkCheckedDeclarations wasm declarations = true) :
    Certificate source report wasm declarations checked := by
  obtain ⟨sourceMatchesBytes, reportMatchesBytes⟩ := checkAgainst_link _ _ _ _ tapeAccepted
  have sameDeclarations := checkAgainst_declarations _ _ _ _ tapeAccepted
  rw [sameDeclarations] at sourceMatchesBytes
  have reportBytes := (reportMatches_sound source report _ reportMatchesBytes).1
  refine ⟨sourceMatches_sound source declarations sourceMatchesBytes, reportBytes, sameDeclarations, ?_⟩
  intro position item atPosition args savedMark
  have sourceAtPosition : declarations[position]? = some item.declaration := by
    rw [← sameDeclarations, List.getElem?_map, atPosition]
    rfl
  obtain ⟨result, tape, sourceEvaluation⟩ := item.sound args
  have wasmEvaluation :=
    MultiArtifact.checkCheckedDeclarations_sound wasmAccepted position item.declaration sourceAtPosition args savedMark
  rw [MultiArtifact.checkedExpected, CheckedDivisionFamily.expected, sourceEvaluation] at wasmEvaluation
  exact ⟨item.ordered, result, tape, sourceEvaluation, wasmEvaluation⟩

end Dewdrop.ScalarPipeline
