import Dewdrop.RecordArtifact
import Dewdrop.ScratchTrace

/-! Scratch metadata for one inline `dd_object` allocation, composed with the
    existing packed `dd_restore` loop. The caller provides a valid, selected,
    stable owner context. Its inactive slot has zero extent and token.
    RecordWasm interprets the field words, which do not affect this metadata. -/
namespace Dewdrop.RecordScratch

open ScalarSource References ScratchRestore ReferenceEncoding

def localSlot (s : State) (room : s.top.toNat < 256) : SlotId := ⟨s.top.toNat, room⟩

/-- Data base actually installed by `dd_object` for this inline scratch slot. -/
def inlineBase (context : Address) (slot : SlotId) : Address :=
  if slot.val < 64 then context + 16896 + (BitVec.ofNat 64 slot.val <<< (10 : Nat))
  else context + 82432 + (BitVec.ofNat 64 (slot.val - 64) <<< (5 : Nat))

/-- The `invalidate_slot_references` overflow check on a reused slot. -/
def exhausted (slot : PackedSlot) : Prop := slot.observed = true ∧ slot.generation = maxGeneration

instance (slot : PackedSlot) : Decidable (exhausted slot) := by unfold exhausted; infer_instance

private def allocatedSlot (old : PackedSlot) (context : Address) (slot : SlotId)
    (words : RecordWasm.InlineWords) : PackedSlot :=
  let generation := old.flags &&& 16777215#32
  { count := words.val.toBitVec
    flags := if old.observed then generation + 1 else generation
    token := if old.observed then 0 else old.token
    capacity := if slot.val < 64 then 256 else 8
    base := inlineBase context slot
    extent := old.extent }

private def installed (s : State) (context : Address) (room : s.top.toNat < 256)
    (words : RecordWasm.InlineWords) : State :=
  let slot := localSlot s room
  { (s.update slot (allocatedSlot (s.slots slot) context slot words)) with top := s.top + 1 }

inductive Allocation where
  | allocated (next : State)
  | trapped (code : Nat)

def allocate (s : State) (context : Address) (words : RecordWasm.InlineWords) : Option Allocation :=
  if room : s.top.toNat < 256 then
    if exhausted (s.slots (localSlot s room)) then some (.trapped 0)
    else some (.allocated (installed s context room words))
  else if s.top.toNat = 256 then some (.trapped 7) else none

inductive Outcome where
  | returned (value : UInt32) (after : State)
  | trapped (code : Nat) (atTrap : State)

/-- Replay the lifecycle certified by the decoded instructions. A rejected
    allocation halts before the get/set instructions or the restore call. -/
def replayFrame (hook : ReleaseHook) (s : State) (context : Address) (frame : RecordWasm.FrameResult) :
    Option Outcome := do
  let .finished marked ← ScratchTrace.replay hook s [.mark (ScratchTrace.markValue s)] | none
  match ← allocate marked context frame.words with
  | .trapped code => return .trapped code marked
  | .allocated live =>
    match ← ScratchTrace.replay hook live [.restore (ScratchTrace.markValue s)] with
    | .finished after => return .returned frame.value after
    | .restoreTrap code atTrap => return .trapped code atTrap
    | .checkedTrap _ => none

/-- Resolve and execute a decoded checked record export against its runtime
    context, using the allocation size from the Wasm body's successful phase. -/
def invoke (wasm : ByteArray) (module : RecordSource.Module) (position : Nat) (args : List UInt32)
    (hook : ReleaseHook) (s : State) (context : Address) : Option Outcome := do
  let frame ← RecordArtifact.inspectFrame wasm module position args
  replayFrame hook s context frame

private theorem installed_top (s : State) (context : Address) (room : s.top.toNat < 256)
    (words : RecordWasm.InlineWords) : (installed s context room words).top.toNat = s.top.toNat + 1 := by
  simp only [installed, BitVec.toNat_add]
  change (s.top.toNat + 1) % 2^32 = s.top.toNat + 1
  exact Nat.mod_eq_of_lt (by omega)

/-- The checked allocation installs its decoded word count and its inline
address in the very slot that the restore will pop. -/
theorem allocate_inline_slot (s : State) (context : Address) (words : RecordWasm.InlineWords)
    (room : s.top.toNat < 256) (available : ¬ exhausted (s.slots (localSlot s room))) :
    ∃ live, allocate s context words = some (.allocated live) ∧
      (live.slots (localSlot s room)).base = inlineBase context (localSlot s room) ∧
      (live.slots (localSlot s room)).count = words.val.toBitVec ∧
      live.top.toNat = s.top.toNat + 1 := by
  refine ⟨installed s context room words, ?_, ?_, ?_, installed_top s context room words⟩
  · simp [allocate, room, available]
  · simp [installed, State.update, allocatedSlot]
  · simp [installed, State.update, allocatedSlot]

private theorem installed_older (s : State) (context : Address) (room : s.top.toNat < 256)
    (words : RecordWasm.InlineWords) (i : SlotId) (older : i.val < s.top.toNat) :
    (installed s context room words).slots i = s.slots i := by
  have different : i ≠ localSlot s room := by
    intro same
    subst i
    exact (Nat.lt_irrefl _ older)
  simp [installed, State.update, different]

private theorem installed_releases (hook : ReleaseHook) (s : State) (context : Address)
    (room : s.top.toNat < 256) (words : RecordWasm.InlineWords)
    (inline : (s.slots (localSlot s room)).extent = 0) :
    (installed s context room words).ReadyToRelease hook s.top.toNat := by
  intro i popped
  have afterTop := installed_top s context room words
  have same : i = localSlot s room := Fin.ext (by
    change i.val = s.top.toNat
    rw [afterTop] at popped
    omega)
  subst i
  simp [PackedSlot.canRelease, installed, State.update, allocatedSlot, inline]

structure Restored (before after : State) : Prop where
  top : after.top = before.top
  older : ∀ i : SlotId, i.val < before.top.toNat → after.slots i = before.slots i
  handleDead : ¬ before.top.toNat < after.top.toNat
  token : ∀ slot : SlotId, slot.val = before.top.toNat → (after.slots slot).token = 0
  stale : ∀ layout (ref : Reference), ref.slot.val = before.top.toNat → rawLookup after layout ref = none

/-- The successful inline allocation needs no backing release hook. Restore
    actually pops its slot, preserves older metadata, and clears its token. -/
theorem replay_returns (hook : ReleaseHook) (s : State) (context : Address)
    (frame : RecordWasm.FrameResult) (room : s.top.toNat < 256)
    (inline : (s.slots (localSlot s room)).extent = 0)
    (available : ¬ exhausted (s.slots (localSlot s room))) :
    ∃ after, replayFrame hook s context frame = some (.returned frame.value after) ∧ Restored s after := by
  let live := installed s context room frame.words
  let after := live.rangeWrite s.top
  have topLive : live.top.toNat = s.top.toNat + 1 := installed_top ..
  have bounded : live.top.toNat ≤ 256 := by omega
  have valid : s.top.toNat ≤ live.top.toNat := by omega
  have releases : live.ReadyToRelease hook s.top.toNat :=
    installed_releases hook s context room frame.words inline
  have restored : restore hook s.top live = .done after := restore_success bounded valid releases
  refine ⟨after, ?_, ⟨rfl, ?_, ?_, ?_, ?_⟩⟩
  · simp [replayFrame, ScratchTrace.replay, allocate, room, available, live, ScratchTrace.markValue, restored]
  · intro i older
    exact (caller_slot_unchanged live s.top i older).trans (installed_older s context room frame.words i older)
  · exact Nat.lt_irrefl _
  · intro slot same
    have popped : s.top.toNat ≤ slot.val ∧ slot.val < live.top.toNat := by omega
    rw [popped_slot_written live s.top slot popped]
    exact (live.slots slot).restored_fields.1
  · intro layout ref same
    exact restored_raw_lookup_rejects live s.top layout ref (by omega)

/-- Full slot table traps before writing any slot metadata. -/
theorem replay_full (hook : ReleaseHook) (s : State) (context : Address)
    (frame : RecordWasm.FrameResult) (full : s.top.toNat = 256) :
    replayFrame hook s context frame = some (.trapped 7 s) := by
  simp [replayFrame, ScratchTrace.replay, allocate, full]

/-- Reusing an observed maximal-generation slot traps before changing top,
    slot flags or the old token. -/
theorem replay_exhausted (hook : ReleaseHook) (s : State) (context : Address)
    (frame : RecordWasm.FrameResult) (room : s.top.toNat < 256)
    (retired : exhausted (s.slots (localSlot s room))) :
    replayFrame hook s context frame = some (.trapped 0 s) := by
  simp [replayFrame, ScratchTrace.replay, allocate, room, retired]

theorem checked_returns {wasm : ByteArray} {module : RecordSource.Module}
    (accepted : RecordArtifact.checkWasm wasm module = true) (position : Nat)
    (fn : RecordSource.Function module.schema) (selected : module.functions[position]? = some fn)
    (args : Env fn.arity.val) (hook : ReleaseHook) (s : State) (context : Address)
    (room : s.top.toNat < 256) (inline : (s.slots (localSlot s room)).extent = 0)
    (available : ¬ exhausted (s.slots (localSlot s room))) :
    ∃ after, invoke wasm module position args.toList hook s context =
      some (.returned (RecordSource.eval fn args) after) ∧ Restored s after := by
  obtain ⟨frame, decoded, value⟩ := RecordArtifact.checkWasm_inspectFrame accepted position fn selected args
  obtain ⟨after, replayed, restored⟩ := replay_returns hook s context frame room inline available
  exact ⟨after, by simp [invoke, decoded, replayed, value], restored⟩

theorem checked_full {wasm : ByteArray} {module : RecordSource.Module}
    (accepted : RecordArtifact.checkWasm wasm module = true) (position : Nat)
    (fn : RecordSource.Function module.schema) (selected : module.functions[position]? = some fn)
    (args : Env fn.arity.val) (hook : ReleaseHook) (s : State) (context : Address)
    (full : s.top.toNat = 256) :
    invoke wasm module position args.toList hook s context = some (.trapped 7 s) := by
  obtain ⟨frame, decoded, _⟩ := RecordArtifact.checkWasm_inspectFrame accepted position fn selected args
  simp [invoke, decoded, replay_full hook s context frame full]

theorem checked_exhausted {wasm : ByteArray} {module : RecordSource.Module}
    (accepted : RecordArtifact.checkWasm wasm module = true) (position : Nat)
    (fn : RecordSource.Function module.schema) (selected : module.functions[position]? = some fn)
    (args : Env fn.arity.val) (hook : ReleaseHook) (s : State) (context : Address)
    (room : s.top.toNat < 256) (retired : exhausted (s.slots (localSlot s room))) :
    invoke wasm module position args.toList hook s context = some (.trapped 0 s) := by
  obtain ⟨frame, decoded, _⟩ := RecordArtifact.checkWasm_inspectFrame accepted position fn selected args
  simp [invoke, decoded, replay_exhausted hook s context frame room retired]

end Dewdrop.RecordScratch
