import Dewdrop.RecordFieldMemory
import Dewdrop.RecordScratch
import Dewdrop.RegionCopy
import Dewdrop.ScalarTapeDump

/-!
Projected aggregate returns in the checked scratch ABI. The caller allocates
the hidden result before marking argument-copy scratch. The callee marks
after the argument copies, copies its projection to the hidden destination
with opcode 47, then restores. The caller restores its argument-copy mark
and can still read the result. This covers live word-backed scratch slots
and the `dd_region` path in `control.dew:prepare_return`. The compiler also
uses direct destination forwarding and `dd_replace` for other return shapes.
The caller supplies a stable owner context and consistent, mapped backings.
-/
namespace Dewdrop.AggregateReturn

open References (SlotId Reference)
open ScratchRestore (Address PackedSlot ReleaseHook)
open ReferenceStorage (Memory)
open RegionCopy (Word)

abbrev Slots := ScratchRestore.State

structure State where
  slots : Slots
  memory : Memory

def handle (slot : SlotId) : Word := BitVec.ofNat 32 slot.val

@[simp] theorem handle_value (slot : SlotId) : (handle slot).toNat = slot.val := by
  have fits := slot.isLt
  simp [handle, Nat.mod_eq_of_lt (show slot.val < 2^32 by omega)]

/-- `slot_at` for the untagged scratch handles accepted by this fragment. -/
def resolve (state : Slots) (input : Word) : Except Nat RegionCopy.Slot :=
  if live : input.toNat < state.top.toNat ∧ input.toNat < 256 then
    let slot := state.slots ⟨input.toNat, live.2⟩
    .ok ⟨slot.base.toNat, slot.count⟩
  else .error 5

def backing (state : Slots) (slot : SlotId) : RegionCopy.Slot :=
  ⟨(state.slots slot).base.toNat, (state.slots slot).count⟩

theorem resolve_live (state : Slots) (slot : SlotId) (live : slot.val < state.top.toNat) :
    resolve state (handle slot) = .ok (backing state slot) := by
  have valid : (handle slot).toNat < state.top.toNat ∧ (handle slot).toNat < 256 :=
    by simpa using And.intro live slot.isLt
  simp only [resolve, dite_eq_left valid]
  have same : (⟨(handle slot).toNat, valid.2⟩ : SlotId) = slot := Fin.ext (handle_value slot)
  rw [same]
  rfl

theorem resolve_dead (state : Slots) (slot : SlotId) (dead : state.top.toNat ≤ slot.val) :
    resolve state (handle slot) = .error 5 := by
  simp [resolve, Nat.not_lt_of_ge dead]

structure Marks where
  caller : Word
  callee : Word

inductive Outcome where
  | returned (target : SlotId) (state : State)
  | trapped (reason : Nat) (atTrap : State)

/-- The checked callee copy occurs before either restore. The caller restore
only runs on successful callee completion. Inline payload bytes are modeled
separately from scratch metadata. -/
def returnProjection (hook : ReleaseHook) (state : State) (marks : Marks)
    (target source : SlotId) (origin words : Word) : Outcome :=
  let args : RegionCopy.RegionArgs := ⟨handle target, 0, handle source, origin, words⟩
  match RegionCopy.ddRegion RegionCopy.portableMove (resolve state.slots) state.memory args with
  | .error reason => .trapped reason state
  | .ok (_, memory) =>
    match ScratchRestore.restore hook marks.callee state.slots with
    | .trap reason atTrap => .trapped reason ⟨atTrap, memory⟩
    | .done afterCallee =>
      match ScratchRestore.restore hook marks.caller afterCallee with
      | .trap reason atTrap => .trapped reason ⟨atTrap, memory⟩
      | .done afterCaller => .returned target ⟨afterCaller, memory⟩

theorem rangeWrite_nested (state : Slots) (marks : Marks)
    (ordered : marks.caller.toNat ≤ marks.callee.toNat)
    (calleeLive : marks.callee.toNat ≤ state.top.toNat) :
    (state.rangeWrite marks.callee).rangeWrite marks.caller = state.rangeWrite marks.caller := by
  change ScratchRestore.State.mk marks.caller _ = ScratchRestore.State.mk marks.caller _
  congr
  funext slot
  by_cases calleeSlot : marks.callee.toNat ≤ slot.val ∧ slot.val < state.top.toNat
  · have callerSlot : marks.caller.toNat ≤ slot.val ∧ slot.val < state.top.toNat := by omega
    have outsideCallerPop : ¬ slot.val < marks.callee.toNat := by omega
    simp [ScratchRestore.State.rangeWrite, calleeSlot, callerSlot, outsideCallerPop]
  · have same : (marks.caller.toNat ≤ slot.val ∧ slot.val < marks.callee.toNat) =
        (marks.caller.toNat ≤ slot.val ∧ slot.val < state.top.toNat) := by
      apply propext
      omega
    simp [ScratchRestore.State.rangeWrite, calleeSlot, same]

theorem restore_nested (hook : ReleaseHook) (state : Slots) (marks : Marks)
    (bounded : state.top.toNat ≤ 256) (ordered : marks.caller.toNat ≤ marks.callee.toNat)
    (calleeLive : marks.callee.toNat ≤ state.top.toNat)
    (releasable : state.ReadyToRelease hook marks.caller.toNat) :
    ScratchRestore.restore hook marks.callee state = .done (state.rangeWrite marks.callee) ∧
    ScratchRestore.restore hook marks.caller (state.rangeWrite marks.callee) = .done (state.rangeWrite marks.caller) := by
  have calleeReleases : state.ReadyToRelease hook marks.callee.toNat := by
    intro slot bounds
    exact releasable slot (by omega)
  have callerReleases : (state.rangeWrite marks.callee).ReadyToRelease hook marks.caller.toNat := by
    intro slot bounds
    change marks.caller.toNat ≤ slot.val ∧ slot.val < marks.callee.toNat at bounds
    rw [ScratchRestore.caller_slot_unchanged state marks.callee slot bounds.2]
    exact releasable slot (by omega)
  refine ⟨ScratchRestore.restore_success bounded calleeLive calleeReleases, ?_⟩
  rw [ScratchRestore.restore_success (by change marks.callee.toNat ≤ 256; omega) ordered callerReleases,
    rangeWrite_nested state marks ordered calleeLive]

private theorem projection_copied (state : State) (target source : SlotId) (origin words : Word)
    (targetLive : target.val < state.slots.top.toNat) (sourceLive : source.val < state.slots.top.toNat)
    (room : words.toNat ≤ (state.slots.slots target).count.toNat)
    (fits : origin.toNat + words.toNat ≤ (state.slots.slots source).count.toNat) :
    RegionCopy.ddRegion RegionCopy.portableMove (resolve state.slots) state.memory
        ⟨handle target, 0, handle source, origin, words⟩ =
      .ok (0, ReferenceStorage.copyPrefix state.memory ((backing state.slots source).address origin)
        (state.slots.slots target).base.toNat (4 * words.toNat)) := by
  have good := RegionCopy.ddRegion_success RegionCopy.portableMove_snapshot (resolve state.slots) state.memory
    ⟨handle target, 0, handle source, origin, words⟩ (resolve_live state.slots target targetLive)
    (resolve_live state.slots source sourceLive) (by simpa [backing] using room) fits
  simpa [RegionCopy.Slot.address, backing] using good

/-- The normal projected return retains the destination's actual metadata
and the copied value. The field reads use the original source snapshot,
including when offsets overlap. The intermediate callee/argument handles
are dead and their reference tokens are rejected. -/
theorem return_projection (hook : ReleaseHook) (state : State) (marks : Marks)
    (target source : SlotId) (origin words : Word)
    (targetOlder : target.val < marks.caller.toNat) (sourceLive : source.val < state.slots.top.toNat)
    (bounded : state.slots.top.toNat ≤ 256) (ordered : marks.caller.toNat ≤ marks.callee.toNat)
    (calleeLive : marks.callee.toNat ≤ state.slots.top.toNat)
    (releasable : state.slots.ReadyToRelease hook marks.caller.toNat)
    (whole : words = (state.slots.slots target).count)
    (fits : origin.toNat + words.toNat ≤ (state.slots.slots source).count.toNat) :
    ∃ after, returnProjection hook state marks target source origin words = .returned target after ∧
      after.slots.top = marks.caller ∧
      (∀ older, older.val < marks.caller.toNat → after.slots.slots older = state.slots.slots older) ∧
      resolve after.slots (handle target) = .ok (backing state.slots target) ∧
      (∀ index < words.toNat,
        RecordFieldMemory.getField after.memory (backing after.slots target).base index =
          RecordFieldMemory.getField state.memory ((backing state.slots source).address origin) index) ∧
      (∀ address, address < (backing state.slots target).base ∨
        (backing state.slots target).base + 4 * words.toNat ≤ address → after.memory address = state.memory address) ∧
      (∀ temp, marks.caller.toNat ≤ temp.val → resolve after.slots (handle temp) = .error 5) ∧
      ∀ layout (ref : Reference), marks.caller.toNat ≤ ref.slot.val → ref.slot.val < state.slots.top.toNat →
        ScratchRestore.rawLookup after.slots layout ref = none := by
  have targetLive : target.val < state.slots.top.toNat := by omega
  have copied := projection_copied state target source origin words targetLive sourceLive
    (by simp [whole]) fits
  obtain ⟨first, second⟩ := restore_nested hook state.slots marks bounded ordered calleeLive releasable
  let afterSlots := state.slots.rangeWrite marks.caller
  let afterMemory := ReferenceStorage.copyPrefix state.memory ((backing state.slots source).address origin)
    (backing state.slots target).base (4 * words.toNat)
  have targetSame : backing afterSlots target = backing state.slots target := by
    simp [afterSlots, backing, ScratchRestore.caller_slot_unchanged _ _ _ targetOlder]
  refine ⟨⟨afterSlots, afterMemory⟩, ?_, rfl, ?_, ?_, ?_, ?_, ?_, ?_⟩
  · rw [returnProjection, copied]
    simp only [first, second]
    rfl
  · exact fun older olderLive => ScratchRestore.caller_slot_unchanged _ _ older olderLive
  · rw [resolve_live afterSlots target targetOlder, targetSame]
  · intro index inside
    change RecordFieldMemory.getField afterMemory (backing afterSlots target).base index = _
    rw [targetSame]
    have word := RegionCopy.snapshot_word state.memory (source := (backing state.slots source).address origin)
      (target := (backing state.slots target).base) inside
    exact congrArg (fun payload => UInt32.ofBitVec (RecordStorage.decodeWord payload)) word
  · exact fun _ outside => RegionCopy.snapshot_outside state.memory outside
  · exact fun temp dead => resolve_dead afterSlots temp dead
  · exact fun layout ref lo hi => ScratchRestore.restored_raw_lookup_rejects _ _ layout ref ⟨lo, hi⟩

theorem return_projection_bounds_trap (hook : ReleaseHook) (state : State) (marks : Marks)
    (target source : SlotId) (origin words : Word)
    (targetLive : target.val < state.slots.top.toNat) (sourceLive : source.val < state.slots.top.toNat)
    (bad : (state.slots.slots target).count.toNat < words.toNat ∨
      (state.slots.slots source).count.toNat < origin.toNat + words.toNat) :
    returnProjection hook state marks target source origin words = .trapped 10 state := by
  have rejected := RegionCopy.ddRegion_bounds_error RegionCopy.portableMove (resolve state.slots) state.memory
    ⟨handle target, 0, handle source, origin, words⟩ (resolve_live state.slots target targetLive)
    (resolve_live state.slots source sourceLive) (by simpa [backing] using bad)
  rw [returnProjection, rejected]

theorem return_projection_callee_trap (hook : ReleaseHook) (state : State) (marks : Marks)
    (target source : SlotId) (origin words : Word) {reason : Nat} {trapped : Slots}
    (targetLive : target.val < state.slots.top.toNat) (sourceLive : source.val < state.slots.top.toNat)
    (room : words.toNat ≤ (state.slots.slots target).count.toNat)
    (fits : origin.toNat + words.toNat ≤ (state.slots.slots source).count.toNat)
    (failed : ScratchRestore.restore hook marks.callee state.slots = .trap reason trapped) :
    returnProjection hook state marks target source origin words = .trapped reason
      ⟨trapped, ReferenceStorage.copyPrefix state.memory ((backing state.slots source).address origin)
        (backing state.slots target).base (4 * words.toNat)⟩ := by
  rw [returnProjection, projection_copied state target source origin words targetLive sourceLive room fits, failed]
  rfl

theorem return_projection_caller_trap (hook : ReleaseHook) (state : State) (marks : Marks)
    (target source : SlotId) (origin words : Word) {afterCallee trapped : Slots} {reason : Nat}
    (targetLive : target.val < state.slots.top.toNat) (sourceLive : source.val < state.slots.top.toNat)
    (room : words.toNat ≤ (state.slots.slots target).count.toNat)
    (fits : origin.toNat + words.toNat ≤ (state.slots.slots source).count.toNat)
    (calleeReturned : ScratchRestore.restore hook marks.callee state.slots = .done afterCallee)
    (failed : ScratchRestore.restore hook marks.caller afterCallee = .trap reason trapped) :
    returnProjection hook state marks target source origin words = .trapped reason
      ⟨trapped, ReferenceStorage.copyPrefix state.memory ((backing state.slots source).address origin)
        (backing state.slots target).base (4 * words.toNat)⟩ := by
  rw [returnProjection, projection_copied state target source origin words targetLive sourceLive room fits]
  simp only [calleeReturned, failed]
  rfl

section Allocation

private theorem allocated_shape {state next : Slots} {context : Address} {words : RecordWasm.InlineWords}
    (accepted : RecordScratch.allocate state context words = some (.allocated next)) :
    ∃ room : state.top.toNat < 256,
      next.top.toNat = state.top.toNat + 1 ∧
      (next.slots (RecordScratch.localSlot state room)).count = words.val.toBitVec ∧
      ∀ older : SlotId, older.val < state.top.toNat → next.slots older = state.slots older := by
  by_cases room : state.top.toNat < 256
  · by_cases retired : RecordScratch.exhausted (state.slots (RecordScratch.localSlot state room))
    · simp [RecordScratch.allocate, room, retired] at accepted
    · obtain ⟨result, equal, _, length, top⟩ := RecordScratch.allocate_inline_slot state context words room retired
      rw [equal] at accepted
      cases accepted
      refine ⟨room, top, length, ?_⟩
      intro older earlier
      have distinct : older ≠ RecordScratch.localSlot state room := fun same => by
        simp [same, RecordScratch.localSlot] at earlier
      rw [RecordScratch.allocate, dite_eq_left room, ite_eq_right retired] at equal
      cases equal
      change (if older = RecordScratch.localSlot state room then _ else state.slots older) = state.slots older
      rw [ite_eq_right distinct]
  · simp [RecordScratch.allocate, room] at accepted

inductive Reserved where
  | ready (slots : Slots)
  | trapped (reason : Nat) (atTrap : Slots)

/-- Reserve the successive fresh scratch slots used for argument copies
or callee locals. Their initialization and body stores are separate payload
operations. A later allocation trap retains the earlier allocations. -/
def reserveSlots (context : Address) : List RecordWasm.InlineWords → Slots → Option Reserved
  | [], slots => some (.ready slots)
  | words :: rest, slots => do
    match ← RecordScratch.allocate slots context words with
    | .trapped reason => return .trapped reason slots
    | .allocated next => reserveSlots context rest next

theorem reserve_ready {context : Address} {counts : List RecordWasm.InlineWords} {prior after : Slots}
    (accepted : reserveSlots context counts prior = some (.ready after)) :
    after.top.toNat = prior.top.toNat + counts.length ∧
      (prior.top.toNat ≤ 256 → after.top.toNat ≤ 256) ∧
      ∀ slot : SlotId, slot.val < prior.top.toNat → after.slots slot = prior.slots slot := by
  induction counts generalizing prior with
  | nil =>
    have equal : prior = after := by simpa [reserveSlots] using accepted
    subst after
    simp
  | cons words rest ih =>
    cases allocated : RecordScratch.allocate prior context words with
    | none => simp [reserveSlots, allocated] at accepted
    | some allocation =>
      cases allocation with
      | trapped reason => simp [reserveSlots, allocated] at accepted
      | allocated next =>
        have continued : reserveSlots context rest next = some (.ready after) := by
          simpa [reserveSlots, allocated] using accepted
        obtain ⟨room, nextTop, _, old⟩ := allocated_shape allocated
        obtain ⟨endTop, bounded, preserved⟩ := ih continued
        refine ⟨?_, fun _ => bounded (by omega), fun slot older => ?_⟩
        · simp only [List.length_cons]
          omega
        · exact (preserved slot (by omega)).trans (old slot older)

theorem reserve_full {context : Address} {prior : Slots} (words : RecordWasm.InlineWords)
    (later : List RecordWasm.InlineWords) (full : prior.top.toNat = 256) :
    reserveSlots context (words :: later) prior = some (.trapped 7 prior) := by
  simp [reserveSlots, RecordScratch.allocate, full]

/-- The successful result allocation, argument copies and callee locals
establish the two restore boundaries using the actual packed scratch tops.
The result retains its own count and slot metadata throughout allocation. -/
theorem allocation_order {context : Address} {initial withResult atEntry withTemps : Slots}
    {resultWords : RecordWasm.InlineWords} {args locals : List RecordWasm.InlineWords}
    (resultAllocated : RecordScratch.allocate initial context resultWords = some (.allocated withResult))
    (argsAllocated : reserveSlots context args withResult = some (.ready atEntry))
    (localsAllocated : reserveSlots context locals atEntry = some (.ready withTemps)) :
    ∃ target : SlotId, target.val = initial.top.toNat ∧ target.val < withResult.top.toNat ∧
      atEntry.top.toNat = withResult.top.toNat + args.length ∧
      withTemps.top.toNat = atEntry.top.toNat + locals.length ∧ withTemps.top.toNat ≤ 256 ∧
      withTemps.slots target = withResult.slots target ∧
      (withTemps.slots target).count = resultWords.val.toBitVec := by
  obtain ⟨room, resultTop, length, _⟩ := allocated_shape resultAllocated
  obtain ⟨entryTop, entryBound, entryOlder⟩ := reserve_ready argsAllocated
  obtain ⟨tempsTop, tempsBound, tempsOlder⟩ := reserve_ready localsAllocated
  let target := RecordScratch.localSlot initial room
  have targetIndex : target.val = initial.top.toNat := rfl
  have older : target.val < withResult.top.toNat := by omega
  have same := (tempsOlder target (by omega)).trans (entryOlder target older)
  exact ⟨target, targetIndex, older, entryTop, tempsTop, tempsBound (entryBound (by omega)), same,
    congrArg PackedSlot.count same |>.trans length⟩

end Allocation

/-- A projected result survives the scopes established by the real
allocation operations. The caller can observe every copied word through
the original destination handle after both returns. -/
theorem allocated_projection_returns (hook : ReleaseHook) (context : Address) (memory : Memory)
    {initial withResult atEntry withTemps : Slots} (resultWords : RecordWasm.InlineWords)
    (args locals : List RecordWasm.InlineWords) (source : SlotId) (origin : Word)
    (resultAllocated : RecordScratch.allocate initial context resultWords = some (.allocated withResult))
    (argsAllocated : reserveSlots context args withResult = some (.ready atEntry))
    (localsAllocated : reserveSlots context locals atEntry = some (.ready withTemps))
    (sourceLive : source.val < withTemps.top.toNat)
    (fits : origin.toNat + resultWords.val.toNat ≤ (withTemps.slots source).count.toNat)
    (releasable : withTemps.ReadyToRelease hook withResult.top.toNat) :
    ∃ target after, target.val = initial.top.toNat ∧
      returnProjection hook ⟨withTemps, memory⟩ ⟨withResult.top, atEntry.top⟩ target source origin
        resultWords.val.toBitVec = .returned target after ∧
      after.slots.top = withResult.top ∧ after.slots.slots target = withResult.slots target ∧
      resolve after.slots (handle target) = .ok (backing withResult target) ∧
      (∀ index < resultWords.val.toNat,
        RecordFieldMemory.getField after.memory (backing withResult target).base index =
          RecordFieldMemory.getField memory ((backing withTemps source).address origin) index) ∧
      (∀ temp, withResult.top.toNat ≤ temp.val → resolve after.slots (handle temp) = .error 5) := by
  obtain ⟨target, number, older, calleeTop, tempTop, bounded, metaStable, count⟩ :=
    allocation_order resultAllocated argsAllocated localsAllocated
  obtain ⟨after, done, mark, saved, resolves, field, _, dead, _⟩ :=
    return_projection hook ⟨withTemps, memory⟩ ⟨withResult.top, atEntry.top⟩ target source origin
      resultWords.val.toBitVec older sourceLive bounded (by dsimp; omega) (by dsimp; omega)
      releasable count.symm fits
  have targetStable := (saved target older).trans metaStable
  refine ⟨target, after, number, done, mark, targetStable, ?_, ?_, dead⟩
  · simpa only [backing, metaStable] using resolves
  · intro index inside
    simpa only [backing, targetStable] using field index inside

section Fixture

def fixtureSource : String := r#"struct Pair { left: U32; right: U32 }
struct Box { tag: U32; item: Pair }

fn project(value: Box) -> Pair {
    value.item
}

pub fn main() -> U32 {
    let initial = Pair::{ left: 40; right: 2; };
    let value = Box::{ tag: 1; item: initial; };
    let returned = project(value);
    returned.left + returned.right
}
"#

def fixtureReport (stage : ScalarTapeDump.Stage) (fingerprint : String) : String :=
  ScalarTapeDump.renderEnvelopeAt stage fingerprint [("main", 8)] 2 ++ r#"
func project:

block-0:
  $1 = param 0
  $3 = param 1
"# ++ (match stage with
  | .asLifted => "  $4 = object.slice $1, offset 1\n"
  | .preLowering => "") ++ r#"  object.region $3, $1, dst 0 src 1 words 2
  return $3 ;; $6

func main:

block-0:
  $4 = u32.const 40
  $5 = u32.const 2
  $12 = u32.const 1
  $1 = object.alloc Pair words 2
  object.store $1, $4, offset 0
  object.store $1, $5, offset 1
  $9 = object.alloc Box words 3
  object.store $9, $12, offset 0
  object.region $9, $1, dst 1 src 0 words 2
  $17 = object.alloc Pair words 2
  $19 = scratch.mark
  $20 = object.copy $9
  $21 = call.direct project, $20, $17
  scratch.restore $19
  $24 = u32.object.load $17, offset 0
  $25 = u32.object.load $17, offset 1
  $26 = u32.add $24, $25
  return $26 ;; $27
"#

private def initialFixture : Slots := ⟨0, fun _ => ⟨0, 0, 0, 0, 0, 0⟩⟩

private def pairWords : RecordWasm.InlineWords := ⟨2, by decide⟩

private def boxWords : RecordWasm.InlineWords := ⟨3, by decide⟩

private def fixtureHook : ReleaseHook := fun _ _ _ => false

private def fixtureObject (state : State) (words : RecordWasm.InlineWords) : Option State := do
  let .allocated next ← RecordScratch.allocate state.slots 4096 words | none
  let base := (next.slots (Fin.ofNat 256 state.slots.top.toNat)).base.toNat
  return ⟨next, RecordFieldMemory.zeroFields state.memory base words.val.toNat⟩

/-- Replay the operations identified by the exact fixture report. `dd_copy`
uses a new inline slot, with a snapshot of the three source words. The
callee itself allocates no locals, so its restore is the identity here. -/
def fixtureRun : Option (UInt32 × Nat) := do
  let pair ← fixtureObject ⟨initialFixture, fun _ => 0⟩ pairWords
  let first := RecordFieldMemory.setField pair.memory (backing pair.slots 0).base 0 40
  let pair := { pair with memory := RecordFieldMemory.setField first (backing pair.slots 0).base 1 2 }
  let box ← fixtureObject pair boxWords
  let tagged := RecordFieldMemory.setField box.memory (backing box.slots 1).base 0 1
  let .ok (_, assembled) := RegionCopy.ddRegion RegionCopy.portableMove (resolve box.slots) tagged
    ⟨handle 1, 1, handle 0, 0, 2⟩ | none
  let result ← fixtureObject ⟨box.slots, assembled⟩ pairWords
  let argument ← fixtureObject result boxWords
  let copied := ReferenceStorage.copyPrefix argument.memory (backing argument.slots 1).base
    (backing argument.slots 3).base 12
  let .returned handle after := returnProjection fixtureHook ⟨argument.slots, copied⟩
    ⟨result.slots.top, argument.slots.top⟩ 2 3 1 2 | none
  let .ok object := resolve after.slots (AggregateReturn.handle handle) | none
  let left := RecordFieldMemory.getField after.memory object.base 0
  let right := RecordFieldMemory.getField after.memory object.base 1
  let .done restored := ScratchRestore.restore fixtureHook 0 after.slots | none
  return (left + right, restored.top.toNat)

theorem fixture_returns : fixtureRun = some (42, 0) := by decide +kernel

end Fixture

end Dewdrop.AggregateReturn
