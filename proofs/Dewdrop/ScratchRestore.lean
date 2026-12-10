import Dewdrop.ReferenceStorage

/-!
# Scratch restore over packed metadata

Model both dd_restore variants in runtime/checked/aggregates.dew after
selection of the checked owner. Slots represent the six fixed-width fields
within each 32-byte record at context offset 512. Restoration writes the
decremented U32 top, clears the slot's live token, then releases mapped backing
and zeros its pointer and extent. Inline backing keeps its pointer and extent.

The checked_release_scratch hook receives the original address, extent and
count. Its contract is that it leaves top and slot fields alone, and a
successful reply surrenders the backing to the allocator. Page and cache
state are external.
-/

namespace Dewdrop.ScratchRestore

open References ReferenceEncoding ReferenceLookup
open ReferenceStorage (Layout)

abbrev Address := BitVec 64

structure PackedSlot where
  count : Word
  flags : Word
  token : Word
  capacity : Word
  base : Address
  extent : Address

structure State where
  top : Word
  slots : SlotId → PackedSlot

abbrev ReleaseHook := Address → Address → Word → Bool

def slotOffset (slot : SlotId) : Nat := 512 + slot.val * 32

theorem slotOffset_in_context (slot : SlotId) :
    512 ≤ slotOffset slot ∧ slotOffset slot + 32 ≤ 8704 := by
  have fits := slot.isLt
  unfold slotOffset
  omega

theorem slotOffset_disjoint {a b : SlotId} (ordered : a.val < b.val) :
    slotOffset a + 32 ≤ slotOffset b := by
  unfold slotOffset
  omega

theorem slotOffset_eq_runtime (slot : SlotId) :
    (512#64 + ((BitVec.ofNat 32 slot.val).setWidth 64 <<< (5 : Nat))).toNat =
      slotOffset slot := by
  have fits := slot.isLt
  simp only [BitVec.toNat_add, BitVec.toNat_shiftLeft, BitVec.toNat_setWidth,
    BitVec.toNat_ofNat, Nat.shiftLeft_eq, slotOffset]
  omega

namespace PackedSlot

def cleared (slot : PackedSlot) : PackedSlot := { slot with token := 0 }

def restored (slot : PackedSlot) : PackedSlot :=
  if slot.extent = 0 then slot.cleared
  else { slot.cleared with base := 0, extent := 0 }

def canRelease (hook : ReleaseHook) (slot : PackedSlot) : Prop :=
  slot.extent ≠ 0 → hook slot.base slot.extent slot.count = true

theorem restored_fields (slot : PackedSlot) :
    slot.restored.token = 0 ∧ slot.restored.extent = 0 ∧
      slot.restored.base = (if slot.extent = 0 then slot.base else 0) ∧
      slot.restored.count = slot.count ∧ slot.restored.flags = slot.flags ∧
      slot.restored.capacity = slot.capacity := by
  by_cases inline : slot.extent = 0#64 <;> simp [restored, cleared, inline]

def generation (slot : PackedSlot) : Generation :=
  ⟨min (slot.flags &&& 16777215#32).toNat 16777214, by omega⟩

def observed (slot : PackedSlot) : Bool := (slot.flags &&& 1073741824#32) != 0

/-- Top determines whether an allocation is live. Inline words can remain
present after release. The layout converts runtime counts to logical lengths. -/
def project (slot : PackedSlot) (live : Bool) (layout : Layout) : Slot :=
  ⟨slot.generation, slot.observed,
    if live then some ⟨slot.base.toNat, layout.length slot.count.toNat⟩ else none⟩

theorem restored_project (slot : PackedSlot) (layout : Layout) :
    slot.restored.project false layout = (slot.project true layout).release := by
  obtain ⟨_, _, _, _, flags, _⟩ := slot.restored_fields
  simp [project, generation, observed, flags, Slot.release]

end PackedSlot

inductive Outcome where
  | done (next : State)
  | trap (code : Nat) (atTrap : State)

namespace State

def update (s : State) (slot : SlotId) (data : PackedSlot) : State :=
  { s with slots := fun i => if i = slot then data else s.slots i }

def rangeWrite (s : State) (mark : Word) : State :=
  ⟨mark, fun i => if mark.toNat ≤ i.val ∧ i.val < s.top.toNat then
    (s.slots i).restored else s.slots i⟩

def project (s : State) (layout : SlotId → Layout) : Context :=
  ⟨s.top.toNat, fun i => (s.slots i).project (decide (i.val < s.top.toNat)) (layout i)⟩

def ReadyToRelease (hook : ReleaseHook) (s : State) (mark : Nat) : Prop :=
  ∀ i : SlotId, mark ≤ i.val ∧ i.val < s.top.toNat → (s.slots i).canRelease hook

/-- All slots at or above top have already surrendered any mapped backing. -/
def InactiveBackingClear (s : State) : Prop :=
  ∀ i : SlotId, s.top.toNat ≤ i.val → (s.slots i).extent = 0

/-- Agreement between the raw token word and the reference lookup model. -/
def TokenConsistent (s : State) (layout : SlotId → Layout) : Prop :=
  ∀ i : SlotId, (s.slots i).token = storedToken ((s.project layout).slots i) i

end State

/-- One loop body. The trap snapshot includes the top and token stores which
precede the release call, while the base and extent are cleared after success. -/
def pop (hook : ReleaseHook) (s : State) (slot : SlotId) : Outcome :=
  let old := s.slots slot
  let cleared := { s.update slot old.cleared with top := s.top - 1#32 }
  if old.extent = 0 then .done cleared
  else if hook old.base old.extent old.count then
    .done (cleared.update slot old.restored)
  else .trap 1 cleared

theorem pop_success {hook : ReleaseHook} {s : State} {slot : SlotId}
    (canRelease : (s.slots slot).canRelease hook) :
    pop hook s slot = .done { s.update slot (s.slots slot).restored with top := s.top - 1#32 } := by
  by_cases inline : (s.slots slot).extent = 0
  · simp [pop, PackedSlot.restored, inline]
  · simp only [pop, ite_eq_right inline, canRelease inline, ↓reduceIte]
    congr 1
    simp only [State.update]
    congr 1
    funext i
    by_cases same : i = slot <;> simp [same]

theorem pop_release_trap {hook : ReleaseHook} {s : State} {slot : SlotId}
    (mapped : (s.slots slot).extent ≠ 0)
    (failed : hook (s.slots slot).base (s.slots slot).extent (s.slots slot).count = false) :
    pop hook s slot = .trap 1
      { s.update slot (s.slots slot).cleared with top := s.top - 1#32 } := by
  simp only [pop, ite_eq_right mapped, failed, Bool.false_eq_true, ↓reduceIte]

private theorem decrement_toNat {top : Word} (positive : 0 < top.toNat) :
    (top - 1#32).toNat = top.toNat - 1 := by
  rw [BitVec.toNat_sub]
  have fits := top.isLt
  change (2^32 - 1 + top.toNat) % 2^32 = top.toNat - 1
  omega

/-- Fuel is the exact number of iterations for a valid mark. The within
guard keeps the array model total on inconsistent input. -/
def loop (hook : ReleaseHook) : Nat → State → Outcome
  | 0, s => .done s
  | fuel + 1, s =>
    if within : 0 < s.top.toNat ∧ s.top.toNat ≤ 256 then
      let slot : SlotId := ⟨s.top.toNat - 1, by omega⟩
      match pop hook s slot with
      | .done next => loop hook fuel next
      | .trap code state => .trap code state
    else .trap 6 s

def restore (hook : ReleaseHook) (mark : Word) (s : State) : Outcome :=
  if mark = s.top then .done s
  else if s.top.toNat < mark.toNat then .trap 6 s
  else loop hook (s.top.toNat - mark.toNat) s

theorem restore_same_top (hook : ReleaseHook) (s : State) :
    restore hook s.top s = .done s := by
  simp [restore]

theorem restore_invalid_mark (hook : ReleaseHook) (mark : Word) (s : State)
    (invalid : s.top.toNat < mark.toNat) : restore hook mark s = .trap 6 s := by
  have different : mark ≠ s.top := by
    intro same
    rw [same] at invalid
    exact (Nat.lt_irrefl _ invalid)
  simp only [restore, ite_eq_right different, ite_eq_left invalid]

private theorem loop_success (hook : ReleaseHook) (iterations : Nat) (s : State)
    (bounded : s.top.toNat ≤ 256) (enough : iterations ≤ s.top.toNat)
    (releases : s.ReadyToRelease hook (s.top.toNat - iterations)) :
    loop hook iterations s =
      .done (s.rangeWrite (BitVec.ofNat 32 (s.top.toNat - iterations))) := by
  induction iterations generalizing s with
  | zero =>
    have topWord : BitVec.ofNat 32 (s.top.toNat - 0) = s.top := by simp
    rw [loop, topWord]
    congr 1
    cases s with
    | mk top slots =>
      simp [State.rangeWrite, show ∀ i : SlotId, ¬(top.toNat ≤ i.val ∧ i.val < top.toNat)
        from fun _ h => Nat.not_lt_of_ge h.1 h.2]
  | succ fuel ih =>
    have within : 0 < s.top.toNat ∧ s.top.toNat ≤ 256 := ⟨by omega, bounded⟩
    let slot : SlotId := ⟨s.top.toNat - 1, by omega⟩
    have slotVal : slot.val = s.top.toNat - 1 := rfl
    have popReady := releases slot (by rw [slotVal]; omega)
    let next := { s.update slot (s.slots slot).restored with top := s.top - 1#32 }
    have nextTop : next.top.toNat = s.top.toNat - 1 := decrement_toNat within.1
    have sameMark : next.top.toNat - fuel = s.top.toNat - (fuel + 1) := by omega
    have restReady : next.ReadyToRelease hook (next.top.toNat - fuel) := by
      intro i inside
      have different : i ≠ slot := by
        intro eq
        have hi := inside.2
        rw [nextTop, eq, slotVal] at hi
        exact (Nat.lt_irrefl _ hi)
      change ((s.update slot (s.slots slot).restored).slots i).canRelease hook
      simp only [State.update, ite_eq_right different]
      apply releases i
      rw [sameMark, nextTop] at inside
      omega
    rw [loop, dite_eq_left within]
    change (match pop hook s slot with
      | .done next => loop hook fuel next
      | .trap code state => .trap code state) = _
    rw [pop_success popReady]
    change loop hook fuel next = _
    rw [ih next (by omega) (by omega) restReady, sameMark]
    congr 1
    let mark := BitVec.ofNat 32 (s.top.toNat - (fuel + 1))
    have markToNat : mark.toNat = s.top.toNat - (fuel + 1) := Nat.mod_eq_of_lt (by omega)
    change next.rangeWrite mark = s.rangeWrite mark
    unfold State.rangeWrite
    congr 1
    funext i
    by_cases same : i = slot
    · subst i
      have before : mark.toNat ≤ slot.val ∧ slot.val < s.top.toNat := by omega
      have past : ¬(mark.toNat ≤ slot.val ∧ slot.val < next.top.toNat) := by omega
      rw [ite_eq_right past, ite_eq_left before]
      simp [next, State.update]
    · have sameRange : (mark.toNat ≤ i.val ∧ i.val < next.top.toNat) =
          (mark.toNat ≤ i.val ∧ i.val < s.top.toNat) := by
        have differentVal : i.val ≠ slot.val := fun sameVal => same (Fin.ext sameVal)
        apply propext
        omega
      simp only [sameRange]
      simp [next, State.update, same]

/-- With a bounded top and a valid mark, the loop visits exactly the slots
from original top minus one down to the mark. -/
theorem restore_success {hook : ReleaseHook} {mark : Word} {s : State}
    (bounded : s.top.toNat ≤ 256) (valid : mark.toNat ≤ s.top.toNat)
    (releases : s.ReadyToRelease hook mark.toNat) :
    restore hook mark s = .done (s.rangeWrite mark) := by
  have sameMark : s.top.toNat - (s.top.toNat - mark.toNat) = mark.toNat := by omega
  have exactReleases : s.ReadyToRelease hook (s.top.toNat - (s.top.toNat - mark.toNat)) := by
    rw [sameMark]
    exact releases
  have written := loop_success hook (s.top.toNat - mark.toNat) s bounded (by omega) exactReleases
  have markWord : BitVec.ofNat 32 mark.toNat = mark :=
    BitVec.eq_of_toNat_eq (Nat.mod_eq_of_lt mark.isLt)
  rw [sameMark, markWord] at written
  by_cases equal : mark = s.top
  · subst mark
    rw [Nat.sub_self] at written
    simpa only [restore_same_top, loop] using written
  · simp only [restore, ite_eq_right equal, ite_eq_right (Nat.not_lt_of_ge valid)]
    exact written

theorem caller_slot_unchanged (s : State) (mark : Word) (slot : SlotId)
    (caller : slot.val < mark.toNat) : (s.rangeWrite mark).slots slot = s.slots slot := by
  simp [State.rangeWrite, Nat.not_le_of_lt caller]

theorem popped_slot_written (s : State) (mark : Word) (slot : SlotId)
    (popped : mark.toNat ≤ slot.val ∧ slot.val < s.top.toNat) :
    (s.rangeWrite mark).slots slot = (s.slots slot).restored := by
  simp [State.rangeWrite, popped]

theorem inactive_backing_preserved {s : State} {mark : Word}
    (before : s.InactiveBackingClear) : (s.rangeWrite mark).InactiveBackingClear := by
  intro slot above
  change mark.toNat ≤ slot.val at above
  by_cases wasActive : slot.val < s.top.toNat
  · rw [popped_slot_written s mark slot ⟨above, wasActive⟩]
    exact (s.slots slot).restored_fields.2.1
  · simpa [State.rangeWrite, wasActive] using before slot (Nat.le_of_not_gt wasActive)

/-- The successful return exposes the final top and the two sides of the
caller/callee split directly on the packed state. -/
theorem restore_metadata_effects {hook : ReleaseHook} {mark : Word} {s next : State}
    (bounded : s.top.toNat ≤ 256) (valid : mark.toNat ≤ s.top.toNat)
    (releases : s.ReadyToRelease hook mark.toNat) (done : restore hook mark s = .done next) :
    next.top = mark ∧
      (∀ i : SlotId, i.val < mark.toNat → next.slots i = s.slots i) ∧
      (∀ i : SlotId, mark.toNat ≤ i.val ∧ i.val < s.top.toNat →
        (next.slots i).token = 0 ∧ (next.slots i).extent = 0 ∧
        (next.slots i).base = (if (s.slots i).extent = 0 then (s.slots i).base else 0) ∧
        (next.slots i).count = (s.slots i).count ∧
        (next.slots i).flags = (s.slots i).flags ∧
        (next.slots i).capacity = (s.slots i).capacity) ∧
      (s.InactiveBackingClear → next.InactiveBackingClear) := by
  rw [restore_success bounded valid releases] at done
  cases done
  refine ⟨rfl, caller_slot_unchanged s mark, ?_, inactive_backing_preserved⟩
  intro i popped
  rw [popped_slot_written s mark i popped]
  exact (s.slots i).restored_fields

/-- Pointwise packed writes and the top store refine one abstract restore. -/
theorem project_rangeWrite (s : State) (mark : Word) (layout : SlotId → Layout)
    (valid : mark.toNat ≤ s.top.toNat) :
    (s.rangeWrite mark).project layout = (s.project layout).restore mark.toNat := by
  simp only [State.project, Context.restore, State.rangeWrite]
  congr 1
  funext i
  by_cases popped : mark.toNat ≤ i.val ∧ i.val < s.top.toNat
  · have dead := Nat.not_lt_of_ge popped.1
    simp only [popped, dead, decide_false, decide_true]
    exact (s.slots i).restored_project (layout i)
  · have sameLive : (i.val < mark.toNat) = (i.val < s.top.toNat) := by
      apply propext
      omega
    simp only [popped, ↓reduceIte, sameLive]

theorem restore_refines {hook : ReleaseHook} {mark : Word} {s next : State}
    (bounded : s.top.toNat ≤ 256) (valid : mark.toNat ≤ s.top.toNat)
    (releases : s.ReadyToRelease hook mark.toNat) (done : restore hook mark s = .done next)
    (layout : SlotId → Layout) :
    next.project layout = (s.project layout).restore mark.toNat := by
  rw [restore_success bounded valid releases] at done
  cases done
  exact project_rangeWrite s mark layout valid

theorem token_consistency_preserved {s : State} {mark : Word} {layout : SlotId → Layout}
    (valid : mark.toNat ≤ s.top.toNat) (before : s.TokenConsistent layout) :
    (s.rangeWrite mark).TokenConsistent layout := by
  intro slot
  rw [project_rangeWrite s mark layout valid]
  change ((s.rangeWrite mark).slots slot).token =
    storedToken (if mark.toNat ≤ slot.val ∧ slot.val < s.top.toNat then
      ((s.project layout).slots slot).release else (s.project layout).slots slot) slot
  by_cases popped : mark.toNat ≤ slot.val ∧ slot.val < s.top.toNat
  · rw [popped_slot_written s mark slot popped]
    rw [(s.slots slot).restored_fields.1]
    simp [popped, storedToken, Slot.release]
  · simpa [State.rangeWrite, popped] using before slot

/-- Raw lookup reads the token and count. The runtime does not need another
top test because a released slot's token is already zero. -/
def rawLookup (s : State) (layout : SlotId → Layout) (r : Reference) : Option Location :=
  let raw := s.slots r.slot
  if raw.token = slotToken r.generation r.slot ∧
      r.index < (layout r.slot).length raw.count.toNat then
    some ⟨raw.base.toNat, r.index⟩
  else none

private theorem slotToken_nonzero (generation : Generation) (slot : SlotId) :
    slotToken generation slot ≠ 0 := by
  apply cleared_token_rejects
  · change (BitVec.ofNat 32 generation.val).toNat ≤ 16777214
    have gbound := generation.isLt
    rw [show (BitVec.ofNat 32 generation.val).toNat = generation.val from Nat.mod_eq_of_lt (by omega)]
    omega
  · change (BitVec.ofNat 32 slot.val).toNat < 256
    have bound := slot.isLt
    rw [show (BitVec.ofNat 32 slot.val).toNat = slot.val from Nat.mod_eq_of_lt (by omega)]
    exact bound

theorem rawLookup_eq_lookup {s : State} {layout : SlotId → Layout}
    (consistent : s.TokenConsistent layout) (r : Reference) :
    rawLookup s layout r = lookup (s.project layout) r := by
  have tokenEq := consistent r.slot
  have cleared : 0#32 ≠ slotToken r.generation r.slot :=
    Ne.symm (slotToken_nonzero r.generation r.slot)
  by_cases live : r.slot.val < s.top.toNat
  · simp only [rawLookup, tokenEq, lookup, State.project, PackedSlot.project, live,
      decide_true, ↓reduceIte, Option.bind_some]
    split <;> simp_all
  · simp [rawLookup, tokenEq, lookup, State.project, PackedSlot.project, live, storedToken, cleared]

theorem restored_raw_lookup_rejects (s : State) (mark : Word) (layout : SlotId → Layout)
    (r : Reference) (popped : mark.toNat ≤ r.slot.val ∧ r.slot.val < s.top.toNat) :
    rawLookup (s.rangeWrite mark) layout r = none := by
  have cleared : 0#32 ≠ slotToken r.generation r.slot :=
    Ne.symm (slotToken_nonzero r.generation r.slot)
  simp [rawLookup, popped_slot_written s mark r.slot popped,
    (s.slots r.slot).restored_fields.1, cleared]

theorem restored_raw_lookup_preserves_caller (s : State) (mark : Word)
    (layout : SlotId → Layout) (r : Reference) (caller : r.slot.val < mark.toNat) :
    rawLookup (s.rangeWrite mark) layout r = rawLookup s layout r := by
  simp [rawLookup, caller_slot_unchanged s mark r.slot caller]

/-- After the raw loop succeeds, the existing lifetime theorem applies to
every later abstract history with token-consistent final metadata. -/
theorem restored_raw_lookup_stays_stale {hook : ReleaseHook} {mark : Word}
    {s restored next : State} {layout : SlotId → Layout} {r : Reference} {loc : Location}
    (bounded : s.top.toNat ≤ 256) (valid : mark.toNat ≤ s.top.toNat)
    (releases : s.ReadyToRelease hook mark.toNat)
    (done : restore hook mark s = .done restored)
    (initialTokens : s.TokenConsistent layout) (finalTokens : next.TokenConsistent layout)
    (lookedUp : rawLookup s layout r = some loc)
    (popped : mark.toNat ≤ r.slot.val ∧ r.slot.val < s.top.toNat)
    (later : Context.History (restored.project layout) (next.project layout)) :
    rawLookup next layout r = none := by
  rw [rawLookup_eq_lookup initialTokens] at lookedUp
  rw [rawLookup_eq_lookup finalTokens]
  rw [restore_refines bounded valid releases done layout] at later
  exact restored_lookup_stays_stale lookedUp popped later

end Dewdrop.ScratchRestore
