import Dewdrop.CheckedWrapper
import Dewdrop.CheckedDivisionFamily
import Dewdrop.ScalarParse
import Dewdrop.ScalarValidation
import Dewdrop.WasmModule

namespace Dewdrop.MultiArtifact

open ScalarSource ScalarSourceText WasmModule

private inductive Profile where
  | freestanding
  | checked (numericTrap : Bool)

private def Profile.importArities : Profile → List Nat
  | .freestanding => []
  | .checked _ => [0, 1]

private def Profile.imports : Profile → List Bytes
  | .freestanding => []
  | .checked numericTrap => [funcImport "mark" 0, funcImport "restore" 1] ++
    (if numericTrap then [funcImport "numeric_trap" 1] else [])

private def Profile.memories : Profile → List Bytes
  | .freestanding => [[0, 1], [0, 1]]
  | .checked _ => [[1, 1, 1]]

private def Profile.memoryNames : Profile → List String
  | .freestanding => ["memory", "$application"]
  | .checked _ => ["$scratch"]

private def checkedProfile (declarations : List Declaration) : Profile :=
  .checked (declarations.any CheckedDivisionFamily.needsNumericTrap)

private def signatures (profile : Profile) (declarations : List Declaration) : List Nat :=
  (profile.importArities ++ declarations.map (·.arity.val)).eraseDups

private def prefixSections (profile : Profile) (declarations : List Declaration) : List Section :=
  let arities := signatures profile declarations
  let functions := declarations.map fun d =>
    ExportedBody.mk d.name.spelling (arities.idxOf d.arity.val) []
  let memoryExports := profile.memoryNames.zipIdx.map fun (name, index) => exportEntry name 2 index
  (scalarSections arities profile.imports profile.memories memoryExports functions).take 5

/-- Check the complete layout and function count before exposing code bodies.
    Function names and memory names share the Wasm export namespace. -/
private def extract (profile : Profile) (wasm : ByteArray) (declarations : List Declaration) :
    Option (List Bytes) :=
  if !declarations.isEmpty && decide ((exportNames declarations ++ profile.memoryNames).Nodup) then
    extractBodies wasm (prefixSections profile declarations) declarations.length
  else
    none

private def bodiesMatch (check : Declaration → Bytes → Bool) : List Declaration → List Bytes → Bool
  | [], [] => true
  | declaration :: rest, body :: tail => check declaration body && bodiesMatch check rest tail
  | _, _ => false

private theorem bodiesMatch_get (check : Declaration → Bytes → Bool)
    (declarations : List Declaration) (bodies : List Bytes) (position : Nat) (d : Declaration)
    (accepted : bodiesMatch check declarations bodies = true) (atPosition : declarations[position]? = some d) :
    ∃ body, bodies[position]? = some body ∧ check d body = true := by
  induction declarations generalizing bodies position with
  | nil => simp at atPosition
  | cons declaration rest ih =>
    cases bodies with
    | nil => simp [bodiesMatch] at accepted
    | cons body tail =>
      obtain ⟨head, following⟩ := Bool.and_eq_true_iff.mp accepted
      cases position with
      | zero =>
        simp at atPosition
        subst d
        exact ⟨body, rfl, head⟩
      | succ position =>
        exact ih tail position following atPosition

private def checkDeclarations (profile : Profile) (check : Declaration → Bytes → Bool)
    (wasm : ByteArray) (declarations : List Declaration) : Bool :=
  match extract profile wasm declarations with
  | none => false
  | some bodies => bodiesMatch check declarations bodies

private theorem checkDeclarations_sound (profile : Profile) (check : Declaration → Bytes → Bool)
    (wasm : ByteArray) (declarations : List Declaration)
    (accepted : checkDeclarations profile check wasm declarations = true) :
    ∃ bodies, extract profile wasm declarations = some bodies ∧ bodiesMatch check declarations bodies = true := by
  cases extracted : extract profile wasm declarations with
  | none => simp [checkDeclarations, extracted] at accepted
  | some bodies => exact ⟨bodies, rfl, by simpa [checkDeclarations, extracted] using accepted⟩

private def validate (parser : ByteArray → Option (List Declaration)) (profile : List Declaration → Profile)
    (check : Declaration → Bytes → Bool) (source wasm : ByteArray) : Option (List Declaration) := do
  let declarations ← parser source
  if checkDeclarations (profile declarations) check wasm declarations then some declarations else none

private theorem validate_sound (parser : ByteArray → Option (List Declaration)) (profile : List Declaration → Profile)
    (check : Declaration → Bytes → Bool) (source wasm : ByteArray) (declarations : List Declaration)
    (accepted : validate parser profile check source wasm = some declarations) :
    parser source = some declarations ∧ checkDeclarations (profile declarations) check wasm declarations = true := by
  cases parsed : parser source with
  | none => simp [validate, parsed] at accepted
  | some proposed =>
    by_cases valid : checkDeclarations (profile proposed) check wasm proposed = true
    · have same : proposed = declarations := by simpa [validate, parsed, valid] using accepted
      subst declarations
      exact ⟨rfl, valid⟩
    · simp [validate, parsed, valid] at accepted

private def bodyAt (profile : Profile) (wasm : ByteArray) (declarations : List Declaration)
    (position arity : Nat) : Option Bytes := do
  let d ← declarations[position]?
  if d.arity.val = arity then
    let bodies ← extract profile wasm declarations
    bodies[position]?
  else
    none

private theorem bodyAt_sound (profile : Profile) (check : Declaration → Bytes → Bool)
    (wasm : ByteArray) (declarations : List Declaration) (bodies : List Bytes)
    (position : Nat) (d : Declaration) (extracted : extract profile wasm declarations = some bodies)
    (accepted : bodiesMatch check declarations bodies = true) (atPosition : declarations[position]? = some d) :
    ∃ body, bodyAt profile wasm declarations position d.arity.val = some body ∧ check d body = true := by
  obtain ⟨body, present, valid⟩ := bodiesMatch_get check declarations bodies position d accepted atPosition
  exact ⟨body, by simp [bodyAt, atPosition, extracted, present], valid⟩

private def checkFree (declaration : Declaration) (body : Bytes) : Bool :=
  ScalarValidation.validOptimizedBody declaration.body (body.map UInt8.ofNat)

private def checkWrapped (declaration : Declaration) (body : Bytes) : Bool :=
  match CheckedWrapper.decodeMiddle declaration.arity.val body with
  | some code => ScalarValidation.validOptimizedCode declaration.body code
  | none => false

private def checkChecked (declaration : Declaration) (body : Bytes) : Bool :=
  CheckedDivisionFamily.checkBody declaration body ||
    (!CheckedDivisionFamily.needsNumericTrap declaration && checkWrapped declaration body)

/-- Check the freestanding Wasm module for a supplied typed declaration list. -/
def checkFreeDeclarations (wasm : ByteArray) (declarations : List Declaration) : Bool :=
  checkDeclarations .freestanding checkFree wasm declarations

/-- Check the supported checked Wasm module for a supplied typed declaration list. -/
def checkCheckedDeclarations (wasm : ByteArray) (declarations : List Declaration) : Bool :=
  checkDeclarations (checkedProfile declarations) checkChecked wasm declarations

/-- Validate all exports from freestanding source against a complete Wasm module. -/
def validateFree (source wasm : ByteArray) : Option (List Declaration) :=
  validate ScalarParse.parseFreestanding (fun _ => .freestanding) checkFree source wasm

/-- Validate checked scratch wrappers and the supported unsigned division
    bodies. The exact import layout includes `numeric_trap` when required by a
    declaration. -/
def validateChecked (source wasm : ByteArray) : Option (List Declaration) :=
  validate ScalarParse.parseModule checkedProfile checkChecked source wasm

/-- Run the body of the export at the given zero-based position, after checking
    the artifact's export bindings and verifying the argument count. -/
def invokeFree (wasm : ByteArray) (declarations : List Declaration)
    (position : Nat) (args : List UInt32) : Option (WasmScalar.Result UInt32) := do
  let body ← bodyAt .freestanding wasm declarations position args.length
  return WasmScalar.runBody args none (body.map UInt8.ofNat)

/-- Run the checked body at the given zero-based export position. The validated
    Wasm export section fixes the corresponding source position. -/
def invokeChecked (wasm : ByteArray) (declarations : List Declaration) (position : Nat)
    (args : List UInt32) (scratchTop : UInt32) : Option ProductionWasm.Outcome := do
  let declaration ← declarations[position]?
  let body ← bodyAt (checkedProfile declarations) wasm declarations position args.length
  if CheckedDivisionFamily.checkBody declaration body then
    CheckedDivisionFamily.invokeBody body args scratchTop
  else if CheckedDivisionFamily.needsNumericTrap declaration then
    none
  else
    CheckedWrapper.executeBody body args scratchTop

/-- Checked execution records restoration on return. A source trap in an
    explicit checked division records the numeric trap reason instead. -/
def checkedExpected (d : Declaration) (args : Env d.arity.val) (scratchTop : UInt32) :
    ProductionWasm.Outcome :=
  CheckedDivisionFamily.expected d args scratchTop

theorem checkFreeDeclarations_sound {wasm : ByteArray} {declarations : List Declaration}
    (accepted : checkFreeDeclarations wasm declarations = true) :
    ∀ (position : Nat) (d : Declaration), declarations[position]? = some d →
      ∀ args : Env d.arity.val, invokeFree wasm declarations position args.toList =
        some (ScalarCompilation.observe (eval args d.body)) := by
  obtain ⟨bodies, extracted, valid⟩ := checkDeclarations_sound .freestanding checkFree wasm declarations accepted
  intro position d atPosition args
  obtain ⟨body, selected, bodyValid⟩ :=
    bodyAt_sound .freestanding checkFree wasm declarations bodies position d extracted valid atPosition
  have evaluated := ScalarValidation.validOptimizedBody_sound args d.body (body.map UInt8.ofNat) bodyValid
  simp [invokeFree, selected, evaluated]

theorem checkCheckedDeclarations_sound {wasm : ByteArray} {declarations : List Declaration}
    (accepted : checkCheckedDeclarations wasm declarations = true) :
    ∀ (position : Nat) (d : Declaration), declarations[position]? = some d →
      ∀ (args : Env d.arity.val) (scratchTop : UInt32),
        invokeChecked wasm declarations position args.toList scratchTop =
          some (checkedExpected d args scratchTop) := by
  obtain ⟨bodies, extracted, valid⟩ :=
    checkDeclarations_sound (checkedProfile declarations) checkChecked wasm declarations accepted
  intro position d atPosition args scratchTop
  obtain ⟨body, selected, bodyValid⟩ :=
    bodyAt_sound (checkedProfile declarations) checkChecked wasm declarations bodies position d extracted valid atPosition
  by_cases division : CheckedDivisionFamily.checkBody d body = true
  · have executed := CheckedDivisionFamily.checkBody_sound d body args scratchTop division
    simpa [invokeChecked, atPosition, selected, division, checkedExpected] using executed
  · have wrapped : CheckedDivisionFamily.needsNumericTrap d = false ∧ checkWrapped d body = true := by
      simpa [checkChecked, division] using bodyValid
    cases decoded : CheckedWrapper.decodeMiddle d.arity.val body with
    | none => simp [checkWrapped, decoded] at wrapped
    | some code =>
      have codeValid : ScalarValidation.validOptimizedCode d.body code = true := by
        simpa [checkWrapped, decoded] using wrapped.2
      have evaluated := ScalarValidation.validOptimizedCode_sound args d.body code codeValid
      have acceptedCode : CheckedWrapper.decodeMiddle args.toList.length body = some code := by simpa using decoded
      have executed := CheckedWrapper.executeBody_of_decodeMiddle args.toList body code scratchTop acceptedCode
      rw [checkedExpected, CheckedDivisionFamily.expected_without_numeric d args scratchTop wrapped.1]
      simp [invokeChecked, atPosition, selected, division, wrapped.1, executed, evaluated]

theorem accepted_free_pair_sound {source wasm : ByteArray} {declarations : List Declaration}
    (accepted : validateFree source wasm = some declarations) :
    (∃ text, ModuleSpells declarations text ∧ (ScalarParse.freestandingPrefix ++ text).toUTF8 = source ∧
      (exportNames declarations).Nodup) ∧
    (∀ (position : Nat) (d : Declaration), declarations[position]? = some d →
      ∀ args : Env d.arity.val, invokeFree wasm declarations position args.toList =
        some (ScalarCompilation.observe (eval args d.body))) := by
  obtain ⟨parsed, checked⟩ :=
    validate_sound ScalarParse.parseFreestanding (fun _ => .freestanding) checkFree source wasm declarations accepted
  exact ⟨ScalarParse.parseFreestanding_sound parsed, checkFreeDeclarations_sound checked⟩

theorem accepted_checked_pair_sound {source wasm : ByteArray} {declarations : List Declaration}
    (accepted : validateChecked source wasm = some declarations) :
    (∃ text, ModuleSpells declarations text ∧ text.toUTF8 = source ∧ (exportNames declarations).Nodup) ∧
    (∀ (position : Nat) (d : Declaration), declarations[position]? = some d →
      ∀ (args : Env d.arity.val) (scratchTop : UInt32),
        invokeChecked wasm declarations position args.toList scratchTop =
          some (checkedExpected d args scratchTop)) := by
  obtain ⟨parsed, checked⟩ :=
    validate_sound ScalarParse.parseModule checkedProfile checkChecked source wasm declarations accepted
  exact ⟨sourceMatches_sound source declarations (ScalarParse.parseModule_sound parsed),
    checkCheckedDeclarations_sound checked⟩

end Dewdrop.MultiArtifact
