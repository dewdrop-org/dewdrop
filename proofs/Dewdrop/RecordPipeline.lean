import Dewdrop.RecordArtifact
import Dewdrop.RecordFieldMemory
import Dewdrop.RecordScratch
import Dewdrop.RecordSSA
import Dewdrop.RecordStorage

/-! A per-artifact refinement check for two compiler stages and the emitted
Wasm, using the same typed source, byte spelling, export position and inputs.
The calls below use the checked scratch-runtime contracts of the two models. -/
namespace Dewdrop.RecordPipeline

open ScalarSource

def check (source lifted optimized wasm : ByteArray) (program : RecordSource.Module)
    (before after : List RecordSSA.Export) : Bool :=
  RecordSSA.checkPair source lifted .asLifted program before &&
  RecordSSA.checkPair source optimized .preLowering program after &&
  RecordArtifact.checkWasm wasm program

/-- All fields of this source fragment resolve to checked U32, type code 1. -/
def scalarField : RecordLayout.Field := ⟨1, .scalar 1⟩

private theorem scalar_width : scalarField.width = 1 := by decide

private def entries (first count : Nat) : List RecordLayout.Entry :=
  (List.range' first count).map (fun offset => ⟨scalarField, offset⟩)

private theorem layout_words (n first : Nat) (fits : first+n ≤ 256) :
    RecordLayout.layoutFrom first (List.replicate n scalarField) =
      some ⟨entries first n, first+n⟩ := by
  induction n generalizing first with
  | zero => simp [RecordLayout.layoutFrom, entries]
  | succ n ih =>
    have head : ¬256 < first+1 := by omega
    have bounded : first+1+n ≤ 256 := by omega
    simp [List.replicate_succ, RecordLayout.layoutFrom, scalar_width, head, ih _ bounded,
      entries, List.range'_succ, Nat.add_assoc, Nat.add_comm 1 n]

/-- The SSA validator obtains its object width from the checked source
schema. The production-shaped layout gives that same width and places each
declared field exactly at the zero-based offset used by loads and stores. -/
theorem schema_layout {source : List UInt8} {program : RecordSource.Module}
    (checked : RecordSource.checkModule source program = true) :
    let n := (RecordSSA.Layout.ofSchema program.schema).words
    ∃ layout, RecordLayout.checkedRecord (List.replicate n scalarField) = some layout ∧
      layout.words = n ∧ ∀ i < n, layout.entries[i]? = some ⟨scalarField,i⟩ := by
  let n := program.schema.fields.length
  have small : n ≤ 256 := Nat.le_trans (RecordSource.checked_schema_length checked) (by decide)
  refine ⟨⟨entries 0 n,n⟩, ?_, rfl, ?_⟩
  · change RecordLayout.checkedRecord (List.replicate n scalarField) = _
    simp only [RecordLayout.checkedRecord, List.length_replicate, ite_eq_left small, RecordLayout.layout]
    simpa only [Nat.zero_add] using layout_words n 0 (by omega)
  · intro i h
    change i < n at h
    have atIndex : (List.range' 0 n)[i]? = some i := by
      simpa only [Nat.one_mul, Nat.zero_add] using List.getElem?_range' (s := 0) (step := 1) h
    simp [entries, atIndex]

theorem sound {source lifted optimized wasm : ByteArray} {program : RecordSource.Module}
    {before after : List RecordSSA.Export}
    (accepted : check source lifted optimized wasm program before after = true) :
    (∃ text, RecordSource.ModuleSpells program text ∧ source.data.toList = text.toUTF8.data.toList) ∧
    (RecordSSA.renderReport source .asLifted before).toUTF8.data = lifted.data ∧
    (RecordSSA.renderReport source .preLowering after).toUTF8.data = optimized.data ∧
    ∀ position (fn : RecordSource.Function program.schema), program.functions[position]? = some fn →
      ∃ early late, before[position]? = some early ∧ after[position]? = some late ∧
        early.name = fn.name.spelling ∧ late.name = fn.name.spelling ∧
        ∀ (args : Env fn.arity.val) (top : Nat),
          top + early.tape.scratchSlots ≤ 256 → top + late.tape.scratchSlots ≤ 256 → top < 256 →
          let value := RecordSource.eval fn args
          RecordSSA.invoke program before position args.toList top = some ⟨value, top⟩ ∧
          RecordSSA.invoke program after position args.toList top = some ⟨value, top⟩ ∧
          RecordArtifact.invoke wasm program position args.toList top = some ⟨value, top⟩ := by
  obtain ⟨⟨beforeOK, afterOK⟩, wasmOK⟩ := Bool.and_eq_true_iff.mp accepted |>.imp_left Bool.and_eq_true_iff.mp
  obtain ⟨spelling, liftedBytes, early⟩ := RecordSSA.checkPair_sound beforeOK
  obtain ⟨_, optimizedBytes, late⟩ := RecordSSA.checkPair_sound afterOK
  refine ⟨spelling, liftedBytes, optimizedBytes, fun position fn present => ?_⟩
  obtain ⟨first, fromFirst, firstName, firstRun⟩ := early position fn present
  obtain ⟨last, fromLast, lastName, lastRun⟩ := late position fn present
  exact ⟨first, last, fromFirst, fromLast, firstName, lastName, fun args top room₁ room₂ roomWasm =>
    ⟨firstRun args top room₁, lastRun args top room₂,
      RecordArtifact.checkWasm_sound wasmOK position fn present args top roomWasm⟩⟩

/-- A mapped inline scratch region ends before the arena at offset 88576.
Its Wasm address fits without wrapping the installed U64 base calculation. -/
theorem inline_backing (context : ScratchRestore.Address) (slot : References.SlotId) (limit : Nat)
    (mapped : context.toNat + 88576 ≤ limit) (wasmLimit : limit ≤ 2^32) :
    (RecordScratch.inlineBase context slot).toNat = RecordSSA.inlineBase context.toNat slot.val ∧
    (RecordScratch.inlineBase context slot).toNat + 32 ≤ limit := by
  have slotFits := slot.isLt
  by_cases early : slot.val < 64
  · simp only [RecordScratch.inlineBase, RecordSSA.inlineBase, early, ite_true, BitVec.toNat_add,
      BitVec.toNat_shiftLeft, Nat.shiftLeft_eq, BitVec.toNat_ofNat]
    change ((context.toNat + 16896) % 2^64 + (slot.val % 2^64 * 1024) % 2^64) % 2^64 =
        context.toNat + 16896 + 1024 * slot.val ∧
      ((context.toNat + 16896) % 2^64 + (slot.val % 2^64 * 1024) % 2^64) % 2^64 + 32 ≤ limit
    omega
  · simp only [RecordScratch.inlineBase, RecordSSA.inlineBase, early, ite_false, BitVec.toNat_add,
      BitVec.toNat_shiftLeft, Nat.shiftLeft_eq, BitVec.toNat_ofNat]
    change ((context.toNat + 82432) % 2^64 + ((slot.val - 64) % 2^64 * 32) % 2^64) % 2^64 =
        context.toNat + 82432 + 32 * (slot.val - 64) ∧
      ((context.toNat + 82432) % 2^64 + ((slot.val - 64) % 2^64 * 32) % 2^64) % 2^64 + 32 ≤ limit
    omega

/-- Both SSA reports and the actual Wasm export agree with the checked
source. The physical payload execution and scratch metadata replay use the
same decoded frame, allocation size and installed inline base. The caller
supplies its valid, selected, stable checked context and mapped memory. -/
def RuntimeCorrect (source lifted optimized wasm : ByteArray) (program : RecordSource.Module)
    (before after : List RecordSSA.Export) : Prop :=
    (∃ text, RecordSource.ModuleSpells program text ∧ source.data.toList = text.toUTF8.data.toList) ∧
    (RecordSSA.renderReport source .asLifted before).toUTF8.data = lifted.data ∧
    (RecordSSA.renderReport source .preLowering after).toUTF8.data = optimized.data ∧
    ∀ position (fn : RecordSource.Function program.schema), program.functions[position]? = some fn →
      ∃ early late, before[position]? = some early ∧ after[position]? = some late ∧
        early.name = fn.name.spelling ∧ late.name = fn.name.spelling ∧
        ∀ (args : Env fn.arity.val) (hook : ScratchRestore.ReleaseHook) (state : ScratchRestore.State)
          (context : ScratchRestore.Address) (memory : ReferenceStorage.Memory) (limit : Nat),
          context.toNat + 88576 ≤ limit → limit ≤ 2^32 →
          state.top.toNat + early.tape.scratchSlots ≤ 256 → state.top.toNat + late.tape.scratchSlots ≤ 256 →
          ∀ (room : state.top.toNat < 256),
          let slot := RecordScratch.localSlot state room
          (state.slots slot).extent = 0 → ¬ RecordScratch.exhausted (state.slots slot) →
          let value := RecordSource.eval fn args
          ∃ bodies body frame live memoryAfter stateAfter,
            RecordArtifact.extract wasm program = some bodies ∧ bodies[position]? = some body ∧
            RecordArtifact.inspectFrame wasm program position args.toList = some frame ∧
            RecordWasm.executeBodyFrame body args.toList = some frame ∧ frame.value = value ∧
            RecordScratch.allocate state context frame.words = some (.allocated live) ∧
            (live.slots slot).base = RecordScratch.inlineBase context slot ∧
            (live.slots slot).count = frame.words.val.toBitVec ∧
            (live.slots slot).base.toNat + 4 * frame.words.val.toNat ≤ limit ∧
            RecordFieldMemory.executeBodyBytes (live.slots slot).base.toNat memory body args.toList =
              some (frame, memoryAfter) ∧
            RecordScratch.replayFrame hook state context frame = some (.returned value stateAfter) ∧
            RecordScratch.invoke wasm program position args.toList hook state context = some (.returned value stateAfter) ∧
            RecordScratch.Restored state stateAfter ∧
            RecordSSA.invoke program before position args.toList state.top.toNat = some ⟨value, state.top.toNat⟩ ∧
            RecordSSA.invoke program after position args.toList state.top.toNat = some ⟨value, state.top.toNat⟩

theorem runtime_sound {source lifted optimized wasm : ByteArray} {program : RecordSource.Module}
    {before after : List RecordSSA.Export}
    (accepted : check source lifted optimized wasm program before after = true) :
    RuntimeCorrect source lifted optimized wasm program before after := by
  have wasmOK : RecordArtifact.checkWasm wasm program = true := (Bool.and_eq_true_iff.mp accepted).2
  obtain ⟨spelling, liftedBytes, optimizedBytes, allExports⟩ := sound accepted
  refine ⟨spelling, liftedBytes, optimizedBytes, ?_⟩
  intro position fn selected
  obtain ⟨early, late, first, last, firstName, lastName, compare⟩ := allExports position fn selected
  refine ⟨early, late, first, last, firstName, lastName, ?_⟩
  intro args hook state context memory limit mapped wasmLimit earlyRoom lateRoom room slot inline available
  obtain ⟨frame, inspected, value⟩ := RecordArtifact.checkWasm_inspectFrame wasmOK position fn selected args
  cases extracted : RecordArtifact.extract wasm program with
  | none => simp [RecordArtifact.inspectFrame, selected, extracted] at inspected
  | some bodies =>
    cases bodyAt : bodies[position]? with
    | none => simp [RecordArtifact.inspectFrame, selected, extracted, bodyAt] at inspected
    | some body =>
      have decoded : RecordWasm.executeBodyFrame body args.toList = some frame := by
        simpa [RecordArtifact.inspectFrame, selected, extracted, bodyAt] using inspected
      obtain ⟨live, allocated, base, count, _⟩ :=
        RecordScratch.allocate_inline_slot state context frame.words room available
      have slotMapped := (inline_backing context (RecordScratch.localSlot state room) limit mapped wasmLimit).2
      have countBound := frame.words.property.2
      have payloadMapped : (live.slots slot).base.toNat +
          4 * frame.words.val.toNat ≤ limit := by rw [base]; omega
      obtain ⟨memoryAfter, concrete⟩ := RecordFieldMemory.successful_body_has_bytes
        (live.slots slot).base.toNat memory body args.toList decoded
      obtain ⟨stateAfter, replayed, restored⟩ :=
        RecordScratch.replay_returns hook state context frame room inline available
      have replay : RecordScratch.replayFrame hook state context frame =
          some (.returned (RecordSource.eval fn args) stateAfter) := by simpa only [value] using replayed
      have invokes : RecordScratch.invoke wasm program position args.toList hook state context =
          some (.returned (RecordSource.eval fn args) stateAfter) := by
        simp [RecordScratch.invoke, inspected, replay]
      obtain ⟨earlyRun, lateRun, _⟩ := compare args state.top.toNat earlyRoom lateRoom room
      exact ⟨bodies, body, frame, live, memoryAfter, stateAfter, rfl, bodyAt, inspected, decoded, value,
        allocated, base, count, payloadMapped, concrete, replay, invokes, restored, earlyRun, lateRun⟩

end Dewdrop.RecordPipeline
