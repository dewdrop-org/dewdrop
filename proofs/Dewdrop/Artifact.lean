import Dewdrop.CheckedArtifact
import Dewdrop.MultiArtifact

namespace Dewdrop.Artifact

open WasmModule

inductive Profile where
  | free | checked | division
  deriving DecidableEq, Repr

/-- The import count selects candidate layouts before source elaboration.
Three imports can match either the fixed division fixture or the generic checked
profile. The corresponding validator checks the complete header and bindings. -/
def profile (wasm : ByteArray) : Option Profile := do
  let raw := wasm.data.toList.map UInt8.toNat
  if raw.take 8 != magic then none else
    let 1 :: types := raw.drop 8 | none
    let (_, 2 :: imports) ← takePayload types | none
    let (payload, _) ← takePayload imports
    let (count, _) ← readSize 5 payload
    match count with
    | 0 => some .free
    | 2 => some .checked
    | 3 => some .division
    | _ => none

def accepts (source wasm : ByteArray) : Bool :=
  match profile wasm with
  | some .division =>
    CheckedArtifact.accepts source wasm || (MultiArtifact.validateChecked source wasm).isSome
  | some .free => (MultiArtifact.validateFree source wasm).isSome
  | some .checked => (MultiArtifact.validateChecked source wasm).isSome
  | none => false

theorem accepts_sound {source wasm : ByteArray} (ok : accepts source wasm = true) :
    CheckedArtifact.accepts source wasm = true ∨
    (∃ ds, MultiArtifact.validateFree source wasm = some ds) ∨
    (∃ ds, MultiArtifact.validateChecked source wasm = some ds) := by
  cases p : profile wasm with
  | none => simp [accepts, p] at ok
  | some mode =>
    cases mode with
    | free => exact .inr (.inl (by simpa [accepts, p, Option.isSome_iff_exists] using ok))
    | checked => exact .inr (.inr (by simpa [accepts, p, Option.isSome_iff_exists] using ok))
    | division =>
      have accepted : CheckedArtifact.accepts source wasm = true ∨
          (∃ ds, MultiArtifact.validateChecked source wasm = some ds) := by
        simpa [accepts, p, Bool.or_eq_true, Option.isSome_iff_exists] using ok
      exact accepted.elim Or.inl (fun generic => .inr (.inr generic))

end Dewdrop.Artifact
