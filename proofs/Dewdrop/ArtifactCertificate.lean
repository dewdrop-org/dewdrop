import Dewdrop.Artifact

namespace Dewdrop

open ScalarSource ScalarSourceText

/-- A kernel-checked statement about the bytes of a source file and its Wasm
    artifact, with an execution guarantee for every argument assignment. -/
inductive ArtifactCertificate (source wasm : ByteArray) : Prop where
  | division
      (spelling : ∃ text, ModuleSpells CheckedArtifact.declarations text ∧ text.toUTF8 = source ∧
        (exportNames CheckedArtifact.declarations).Nodup)
      (execution : ∀ entry n d top,
        CheckedArtifact.invoke wasm entry n d top = some (CheckedArtifact.expected entry n d top))
  | free (declarations : List Declaration)
      (spelling : ∃ text, ModuleSpells declarations text ∧
        (ScalarParse.freestandingPrefix ++ text).toUTF8 = source ∧ (exportNames declarations).Nodup)
      (execution : ∀ (position : Nat) (declaration : Declaration),
        declarations[position]? = some declaration → ∀ args : Env declaration.arity.val,
        MultiArtifact.invokeFree wasm declarations position args.toList =
          some (ScalarCompilation.observe (eval args declaration.body)))
  | checked (declarations : List Declaration)
      (spelling : ∃ text, ModuleSpells declarations text ∧ text.toUTF8 = source ∧
        (exportNames declarations).Nodup)
      (execution : ∀ (position : Nat) (declaration : Declaration),
        declarations[position]? = some declaration → ∀ (args : Env declaration.arity.val) (top : UInt32),
        MultiArtifact.invokeChecked wasm declarations position args.toList top =
          some (MultiArtifact.checkedExpected declaration args top))

theorem ArtifactCertificate.ofDivision (accepted : CheckedArtifact.accepts source wasm = true) :
    ArtifactCertificate source wasm := by
  obtain ⟨spelling, execution⟩ := CheckedArtifact.accepted_pair_sound accepted
  exact .division spelling execution

theorem ArtifactCertificate.ofAcceptance (accepted : Artifact.accepts source wasm = true) :
    ArtifactCertificate source wasm := by
  rcases Artifact.accepts_sound accepted with division | ⟨declarations, free⟩ | ⟨declarations, checked⟩
  · exact ofDivision division
  · obtain ⟨spelling, execution⟩ := MultiArtifact.accepted_free_pair_sound free
    exact .free declarations spelling execution
  · obtain ⟨spelling, execution⟩ := MultiArtifact.accepted_checked_pair_sound checked
    exact .checked declarations spelling execution

theorem ArtifactCertificate.ofFreeDeclarations (declarations : List Declaration)
    (spelling : (ScalarParse.freestandingPrefix ++ renderModule declarations).toUTF8 = source)
    (names : (exportNames declarations).Nodup)
    (accepted : MultiArtifact.checkFreeDeclarations wasm declarations = true) :
    ArtifactCertificate source wasm :=
  .free declarations ⟨renderModule declarations, renderModule_spells _, spelling, names⟩
    (MultiArtifact.checkFreeDeclarations_sound accepted)

theorem ArtifactCertificate.ofCheckedDeclarations (declarations : List Declaration)
    (spelling : (renderModule declarations).toUTF8 = source) (names : (exportNames declarations).Nodup)
    (accepted : MultiArtifact.checkCheckedDeclarations wasm declarations = true) :
    ArtifactCertificate source wasm :=
  .checked declarations ⟨renderModule declarations, renderModule_spells _, spelling, names⟩
    (MultiArtifact.checkCheckedDeclarations_sound accepted)

end Dewdrop
