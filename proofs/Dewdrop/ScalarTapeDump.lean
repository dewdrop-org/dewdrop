import Dewdrop.ScalarParse
import Dewdrop.ScalarTape

/-!
An exact reader for the IR v1 disassembly of the straight-line scalar
fragment. Its supported envelope is one source file and an as-lifted dump
without imports or guard annotations. The source FNV-1a value checks the
header format. Correspondence depends on the parsed source and rows, rather
than on the hash alone.
-/
namespace Dewdrop.ScalarTapeDump

open ScalarSource ScalarSourceText ScalarTape

structure Export where
  name : String
  index : Nat
  tape : Tape

def arithmeticOpcode : Arithmetic → String
  | .add => "u32.add"
  | .sub => "u32.sub"
  | .mul => "u32.mul"

def comparisonOpcode : Comparison → String
  | .eq => "u32.cmp.eq"
  | .ne => "u32.cmp.ne"
  | .lt => "u32.cmp.lt_u"
  | .le => "u32.cmp.le_u"
  | .gt => "u32.cmp.gt_u"
  | .ge => "u32.cmp.ge_u"

def valueName (id : Nat) : String := "$" ++ toString id

private def renderRow (row : Row) : String :=
  let operation := match row.operation with
    | .param ordinal => "param " ++ toString ordinal
    | .literal value => "u32.const " ++ toString value.toNat
    | .truth value => "bool.const " ++ toString value
    | .binary op left right => arithmeticOpcode op ++ " " ++ valueName left ++ ", " ++ valueName right
    | .compare op left right => comparisonOpcode op ++ " " ++ valueName left ++ ", " ++ valueName right
  "  " ++ valueName row.id ++ " = " ++ operation ++ "\n"

private def renderBody (entry : Export) : String :=
  "\nfunc " ++ entry.name ++ ":\n\nblock-0:\n" ++
    String.join (entry.tape.rows.map renderRow) ++
    "  return " ++ valueName entry.tape.resultId ++ " ;; " ++ valueName entry.tape.returnId ++ "\n"

def foldFingerprint (hash : UInt64) (bytes : List UInt8) : UInt64 :=
  bytes.foldl (fun state byte => (state ^^^ byte.toUInt64) * 1099511628211) hash

theorem foldFingerprint_append (hash : UInt64) (first rest : List UInt8) :
    foldFingerprint hash (first ++ rest) = foldFingerprint (foldFingerprint hash first) rest := by
  simp [foldFingerprint, List.foldl_append]

def sourceFingerprint (source : ByteArray) : String :=
  let hash := foldFingerprint 14695981039346656037 source.data.toList
  let digits := Nat.toDigits 16 hash.toNat
  String.ofList (List.replicate (16 - digits.length) '0' ++ digits)

inductive Stage where
  | asLifted
  | preLowering

def Stage.spelling : Stage → String
  | .asLifted => "as-lifted optimizer passes disabled"
  | .preLowering => "pre-lowering"

/-- The common envelope for a report with no source imports and no guard
    annotations. The export index counts backend functions. -/
def renderEnvelopeAt (stage : Stage) (fingerprint : String) (exports : List (String × Nat))
    (defined : Nat) : String :=
  ";; Dewdrop IR v1 module-fnv1a64 " ++ fingerprint ++
    " stage " ++ stage.spelling ++ "\nimports\n\nexports\n" ++
    String.join (exports.map fun (name, index) => "  export \"" ++ name ++ "\" func " ++
      toString index ++ "\n") ++
    "\n;; Functions: 0 imported, " ++ toString defined ++ " defined\n"

def renderEnvelope (fingerprint : String) (exports : List (String × Nat)) (defined : Nat) : String :=
  renderEnvelopeAt .asLifted fingerprint exports defined

def renderReportWithFingerprint (fingerprint : String) (exports : List Export) : String :=
  renderEnvelope fingerprint (exports.map fun entry => (entry.name, entry.index)) exports.length ++
    String.join (exports.map renderBody)

def renderReport (source : ByteArray) (exports : List Export) : String :=
  renderReportWithFingerprint (sourceFingerprint source) exports

private def parseValue (token : String) : Option Nat := do
  if token.startsWith "$" then (token.drop 1).toString.toNat? else none

private def parseOperands (left right : String) : Option (Nat × Nat) := do
  if !left.endsWith "," then none else
    return (← parseValue (left.dropEnd 1).toString, ← parseValue right)

private def parseOperation : List String → Option Op
  | ["param", ordinal] => return .param (← ordinal.toNat?)
  | ["u32.const", token] => do
    let value ← token.toNat?
    if value < UInt32.size then some (.literal (UInt32.ofNat value)) else none
  | ["bool.const", "true"] => some (.truth true)
  | ["bool.const", "false"] => some (.truth false)
  | [opcode, lhs, rhs] => do
    let (left, right) ← parseOperands lhs rhs
    let arithmetics : List Arithmetic := [.add, .sub, .mul]
    let comparisons : List Comparison := [.eq, .ne, .lt, .le, .gt, .ge]
    if let some op := arithmetics.find? (fun op => arithmeticOpcode op == opcode) then
      return .binary op left right
    let op ← comparisons.find? (fun op => comparisonOpcode op == opcode)
    return .compare op left right
  | _ => none

private def parseBody : List String → Option (Tape × List String)
  | [] => none
  | line :: rest => do
    match line.splitOn " " with
    | ["", "", "return", result, ";;", instruction] =>
      pure (⟨[], ← parseValue instruction, ← parseValue result⟩, rest)
    | "" :: "" :: label :: "=" :: operands =>
      let row := ⟨← parseValue label, ← parseOperation operands⟩
      let (tape, remaining) ← parseBody rest
      pure ({ tape with rows := row :: tape.rows }, remaining)
    | _ => none

private def parseExport (line : String) : Option (String × Nat) := do
  match line.splitOn " " with
  | ["", "", "export", quoted, "func", index] =>
    if quoted.length < 2 || !quoted.startsWith "\"" || !quoted.endsWith "\"" then none else
      return (((quoted.drop 1).toString.dropEnd 1).toString, ← index.toNat?)
  | _ => none

private def parseFunctions : List (String × Nat) → List String → Option (List Export)
  | [], [""] => some []
  | (name, index) :: tail, "" :: label :: "" :: "block-0:" :: body => do
    if label != "func " ++ name ++ ":" then none else
      let (tape, rest) ← parseBody body
      return ⟨name, index, tape⟩ :: (← parseFunctions tail rest)
  | _, _ => none

private def candidate (report : ByteArray) : Option (List Export) := do
  let content ← String.fromUTF8? report
  let _ :: "imports" :: "" :: "exports" :: lines := content.splitOn "\n" | none
  let (exportLines, remainder) := lines.span (fun line => !line.isEmpty)
  let "" :: _ :: body := remainder | none
  parseFunctions (← exportLines.mapM parseExport) body

/-- Exact bytes of one as-lifted report, with distinct export indices. -/
def reportMatches (source report : ByteArray) (exports : List Export) : Bool :=
  decide ((renderReport source exports).toUTF8.data = report.data) &&
    decide ((exports.map (·.index)).Nodup)

theorem reportMatches_sound (source report : ByteArray) (exports : List Export)
    (matched : reportMatches source report exports = true) :
    (renderReport source exports).toUTF8.data = report.data ∧ (exports.map (·.index)).Nodup := by
  simpa only [reportMatches, Bool.and_eq_true, decide_eq_true_eq] using matched

/-- Read the whole report, including the source fingerprint and export table.
    Re-rendering the parsed rows checks canonical spelling and rejects any
    unconsumed bytes. -/
def readReport (source report : ByteArray) : Option (List Export) := do
  let exports ← candidate report
  if reportMatches source report exports then some exports else none

theorem readReport_sound (source report : ByteArray) {exports : List Export}
    (read : readReport source report = some exports) :
    (renderReport source exports).toUTF8.data = report.data ∧ (exports.map (·.index)).Nodup := by
  unfold readReport at read
  cases parsed : candidate report with
  | none => simp [parsed] at read
  | some candidateExports =>
    simp only [parsed] at read
    change (if reportMatches source report candidateExports then some candidateExports else none) =
      some exports at read
    split at read
    · rename_i exactReport
      simpa [Option.some.inj read] using reportMatches_sound source report candidateExports exactReport
    · cases read

structure CheckedExport where
  declaration : Declaration
  entry : Export
  nameMatches : entry.name = declaration.name.spelling
  bodyMatches : entry.tape.matches declaration.body = true

theorem CheckedExport.ordered (checked : CheckedExport) :
    Ordered checked.entry.tape.returnId checked.entry.tape.resultId 0 [] checked.entry.tape.rows :=
  checked.entry.tape.matches_ordered checked.declaration.body checked.bodyMatches

theorem CheckedExport.sound (checked : CheckedExport) (args : Env checked.declaration.arity.val) :
    ∃ result, checked.entry.tape.run args checked.declaration.result = some result ∧
      ScalarSource.eval args checked.declaration.body = .ok result :=
  checked.entry.tape.matches_sound checked.declaration.body checked.bodyMatches args

private def checkExports : List Declaration → List Export → Option (List CheckedExport)
  | [], [] => some []
  | declaration :: declarations, entry :: entries => do
    if nameMatches : entry.name = declaration.name.spelling then
      if bodyMatches : entry.tape.matches declaration.body = true then
        return ⟨declaration, entry, nameMatches, bodyMatches⟩ :: (← checkExports declarations entries)
      else none
    else none
  | _, _ => none

private theorem checkExports_link (declarations : List Declaration) (exports : List Export)
    {checked : List CheckedExport} (success : checkExports declarations exports = some checked) :
    checked.map CheckedExport.declaration = declarations ∧ checked.map CheckedExport.entry = exports := by
  induction declarations generalizing checked exports with
  | nil =>
    cases exports <;> simp [checkExports] at success
    subst checked
    simp
  | cons declaration rest ih =>
    cases exports with
    | nil => simp [checkExports] at success
    | cons entry entries =>
      by_cases nameMatches : entry.name = declaration.name.spelling <;>
        by_cases bodyMatches : entry.tape.matches declaration.body = true <;>
        simp [checkExports, nameMatches, bodyMatches] at success
      cases restChecked : checkExports rest entries with
      | none => simp [restChecked] at success
      | some checkedRest =>
        have same : ⟨declaration, entry, nameMatches, bodyMatches⟩ :: checkedRest = checked := by
          simpa [restChecked] using success
        subst checked
        have linked := ih entries restChecked
        simp [linked.1, linked.2]

/-- Pair every source declaration with its reported exported tape. -/
def checkModule (source report : ByteArray) : Option (List CheckedExport) := do
  let declarations ← ScalarParse.parseModule source
  let exports ← readReport source report
  checkExports declarations exports

theorem checkModule_link (source report : ByteArray) {checked : List CheckedExport}
    (success : checkModule source report = some checked) :
    ScalarParse.parseModule source = some (checked.map CheckedExport.declaration) ∧
      readReport source report = some (checked.map CheckedExport.entry) := by
  cases parsed : ScalarParse.parseModule source with
  | none => simp [checkModule, parsed] at success
  | some declarations =>
    cases read : readReport source report with
    | none => simp [checkModule, parsed, read] at success
    | some exports =>
      have linked := checkExports_link declarations exports (by
        simpa [checkModule, parsed, read] using success)
      simp [linked.1, linked.2]

/-- Check externally supplied candidates against all bytes of the source and
    the emitted report. The candidates are untrusted. -/
def checkAgainst (source report : ByteArray) (declarations : List Declaration) (exports : List Export) :
    Option (List CheckedExport) :=
  if sourceMatches source declarations && reportMatches source report exports then
    checkExports declarations exports
  else none

theorem checkAgainst_declarations (source report : ByteArray) (declarations : List Declaration)
    (exports : List Export) {checked : List CheckedExport}
    (success : checkAgainst source report declarations exports = some checked) :
    checked.map CheckedExport.declaration = declarations := by
  unfold checkAgainst at success
  split at success
  · exact (checkExports_link declarations exports success).1
  · cases success

theorem checkAgainst_link (source report : ByteArray) (declarations : List Declaration)
    (exports : List Export) {checked : List CheckedExport}
    (success : checkAgainst source report declarations exports = some checked) :
    sourceMatches source (checked.map CheckedExport.declaration) = true ∧
      reportMatches source report (checked.map CheckedExport.entry) = true := by
  unfold checkAgainst at success
  split at success
  · rename_i matched
    have linked := checkExports_link declarations exports success
    rw [linked.1, linked.2]
    exact Bool.and_eq_true_iff.mp matched
  · cases success

end Dewdrop.ScalarTapeDump
