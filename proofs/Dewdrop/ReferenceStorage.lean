import Dewdrop.ReferenceLookup

/-!
# Checked element reference storage

Model `dd_ref_get`, `dd_ref_get64`, `dd_ref_set` and `dd_ref_set64` after
owner selection, using the slot token and index check from `ReferenceLookup`.
Each allocation has the fixed layout of its correctly typed callers.
The byte functions model the memory payload of raw loads and stores, including
only the low byte for a narrow store into a packed byte array.

The backing contract relates logical metadata to the runtime's U32 count and
capacity. The address limit is the exclusive upper bound of the available
address space (for example, a Wasm linear memory). A successful allocator
must provide a mapped span within that limit. For successful growth, the
copy/resize hook must preserve the old initialized prefix at the new base.
-/

namespace Dewdrop.ReferenceStorage

open References ReferenceLookup

inductive Layout where
  | byte
  | word
  | pair

/-- Count units in the slot are bytes for packed arrays and 32-bit words otherwise. -/
def Layout.unitBytes : Layout → Nat
  | .byte => 1
  | .word | .pair => 4

def Layout.elementUnits : Layout → Nat
  | .byte | .word => 1
  | .pair => 2

def Layout.width (layout : Layout) : Nat :=
  layout.elementUnits * layout.unitBytes

/-- The pair case is the runtime's `word_count >> 1` guard. -/
def Layout.length (layout : Layout) (count : Nat) : Nat :=
  count / layout.elementUnits

def Layout.byteCount (layout : Layout) (count : Nat) : Nat :=
  count * layout.unitBytes

def Layout.offset (layout : Layout) (index : Nat) : Nat :=
  index * layout.width

theorem Layout.offset_end_le {layout : Layout} {count index : Nat}
    (checked : index < layout.length count) :
    layout.offset index + layout.width ≤ layout.byteCount count := by
  cases layout <;>
    simp [Layout.length, Layout.offset, Layout.width, Layout.byteCount,
      Layout.elementUnits, Layout.unitBytes] at checked ⊢ <;> omega

theorem Layout.index_lt_sentinel {layout : Layout} {count index : Nat}
    (checked : index < layout.length count) (countFits : count < 2^32) :
    index < 2^32 - 1 := by
  cases layout <;> simp [Layout.length, Layout.elementUnits] at checked <;> omega

def Layout.runtimeLength (layout : Layout) (count : BitVec 32) : BitVec 32 :=
  match layout with
  | .byte | .word => count
  | .pair => count >>> (1 : Nat)

theorem Layout.runtimeLength_toNat (layout : Layout) (count : BitVec 32) :
    (layout.runtimeLength count).toNat = layout.length count.toNat := by
  cases layout <;>
    simp [Layout.runtimeLength, Layout.length, Layout.elementUnits, Nat.shiftRight_eq_div_pow]

/-- The specialized Linux accessors shift the widened index directly. -/
def Layout.runtimeOffset (layout : Layout) (index : BitVec 32) : BitVec 64 :=
  match layout with
  | .byte => index.setWidth 64
  | .word => index.setWidth 64 <<< (2 : Nat)
  | .pair => index.setWidth 64 <<< (3 : Nat)

theorem Layout.runtimeOffset_toNat (layout : Layout) (index : BitVec 32) :
    (layout.runtimeOffset index).toNat = layout.offset index.toNat := by
  have fits := index.isLt
  cases layout <;>
    simp [Layout.runtimeOffset, Layout.offset, Layout.width, Layout.elementUnits,
      Layout.unitBytes, Nat.shiftLeft_eq,
      Nat.mod_eq_of_lt (show index.toNat < 2^64 by omega),
      Nat.mod_eq_of_lt (show index.toNat * 4 < 2^64 by omega),
      Nat.mod_eq_of_lt (show index.toNat * 8 < 2^64 by omega)]

/-- The portable accessors apply `element_offset` before `slot_word`.
The bounds check prevents the intermediate U32 shift from wrapping. -/
def Layout.portableOffset (layout : Layout) (index : BitVec 32) : BitVec 64 :=
  match layout with
  | .byte => index.setWidth 64
  | .word => index.setWidth 64 <<< (2 : Nat)
  | .pair => ((index <<< (1 : Nat)).setWidth 64) <<< (2 : Nat)

theorem Layout.portableOffset_eq_runtimeOffset (layout : Layout) (index count : BitVec 32)
    (checked : index < layout.runtimeLength count) :
    layout.portableOffset index = layout.runtimeOffset index := by
  cases layout with
  | byte | word => rfl
  | pair =>
    apply BitVec.eq_of_toNat_eq
    rw [Layout.runtimeOffset_toNat]
    have checkedNat : index.toNat < count.toNat / 2 := by
      change index.toNat < (Layout.runtimeLength .pair count).toNat at checked
      simpa [Layout.runtimeLength_toNat, Layout.length, Layout.elementUnits] using checked
    have countFits := count.isLt
    have shiftFits : index.toNat * 2 < 2^32 := by omega
    simp [Layout.portableOffset, Layout.offset, Layout.width, Layout.elementUnits,
      Layout.unitBytes, Nat.shiftLeft_eq,
      Nat.mod_eq_of_lt shiftFits, Nat.mod_eq_of_lt (show index.toNat * 2 * 4 < 2^64 by omega)]
    omega

/-- Refinement of a live slot's count (offset 0), capacity (offset 12) and data pointer
(offset 16). `limit` bounds the actual mapped backing span. -/
structure Backing (layout : Layout) (storage : Storage) (limit : Nat) where
  count : Nat
  capacity : Nat
  logicalLength : storage.length = layout.length count
  countLeCapacity : count ≤ capacity
  capacityFits : capacity < 2^32
  mapped : storage.base + layout.byteCount capacity ≤ limit

theorem Backing.count_fits {layout : Layout} {storage : Storage} {limit : Nat}
    (backing : Backing layout storage limit) : backing.count < 2^32 :=
  Nat.lt_of_le_of_lt backing.countLeCapacity backing.capacityFits

/-- Start of the byte interval touched by a scalar dereference. -/
def address (layout : Layout) (loc : Location) : Nat :=
  loc.base + layout.offset loc.index

/-- The whole scalar access is inside the initialized backing prefix and inside
the allocation. This also covers an odd runtime word count for pair arrays. -/
theorem lookup_access_in_bounds {c : Context} {r : Reference} {loc : Location}
    {storage : Storage} {layout : Layout} {limit : Nat}
    (valid : lookup c r = some loc) (live : (c.slots r.slot).storage = some storage)
    (backing : Backing layout storage limit) :
    loc.index < 2^32 - 1 ∧
      storage.base ≤ address layout loc ∧
      address layout loc + layout.width ≤ storage.base + layout.byteCount backing.count ∧
      storage.base + layout.byteCount backing.count ≤
        storage.base + layout.byteCount backing.capacity ∧
      storage.base + layout.byteCount backing.capacity ≤ limit := by
  rw [lookup_eq_resolve] at valid
  obtain ⟨found, stored, _, _, checked, rfl⟩ := Slot.resolve_checks valid
  rw [live] at stored
  cases stored
  rw [backing.logicalLength] at checked
  have ends := Layout.offset_end_le checked
  exact ⟨Layout.index_lt_sentinel checked backing.count_fits, Nat.le_add_right _ _,
    by change storage.base + layout.offset r.index + layout.width ≤ _
       omega,
    Nat.add_le_add_left (Nat.mul_le_mul_right _ backing.countLeCapacity) _, backing.mapped⟩

/-- A successful element lookup gives the exact fixed-width runtime address.
`addressWidth = 64` describes the checked native addition and `addressWidth = 32`
also discharges the narrowing at Wasm raw memory operations. -/
theorem lookup_runtime_address {c : Context} {r : Reference} {loc : Location}
    {storage : Storage} {layout : Layout} {limit addressWidth : Nat}
    (valid : lookup c r = some loc) (live : (c.slots r.slot).storage = some storage)
    (backing : Backing layout storage limit) (fitsAddress : limit ≤ 2^addressWidth)
    (widthLe : addressWidth ≤ 64) :
    let index := BitVec.ofNat 32 loc.index
    let count := BitVec.ofNat 32 backing.count
    let start := BitVec.ofNat 64 loc.base + layout.runtimeOffset index
    index < layout.runtimeLength count ∧
      (start.setWidth addressWidth).toNat = address layout loc := by
  obtain ⟨indexFits, _, inPrefix, prefixFits, mapped⟩ :=
    lookup_access_in_bounds valid live backing
  have widthPositive : 0 < layout.width := by
    cases layout <;> decide
  have addressFits : address layout loc < 2^addressWidth := by omega
  have baseFits : loc.base < 2^addressWidth := by
    unfold address at addressFits
    omega
  have bound := Nat.pow_le_pow_right (show 0 < 2 by decide) widthLe
  have indexWord : (BitVec.ofNat 32 loc.index).toNat = loc.index :=
    Nat.mod_eq_of_lt (by omega)
  have countWord : (BitVec.ofNat 32 backing.count).toNat = backing.count :=
    Nat.mod_eq_of_lt backing.count_fits
  have resolved := (lookup_eq_resolve c r) ▸ valid
  obtain ⟨found, stored, _, _, checked, location⟩ := Slot.resolve_checks resolved
  rw [live] at stored
  cases stored
  constructor
  · change (BitVec.ofNat 32 loc.index).toNat <
      (layout.runtimeLength (BitVec.ofNat 32 backing.count)).toNat
    rw [Layout.runtimeLength_toNat, countWord, indexWord, location, ← backing.logicalLength]
    exact checked
  · simp only [BitVec.toNat_setWidth, BitVec.toNat_add, Layout.runtimeOffset_toNat, indexWord]
    rw [show (BitVec.ofNat 64 loc.base).toNat = loc.base from Nat.mod_eq_of_lt (by omega)]
    change (address layout loc % 2^64) % 2^addressWidth = address layout loc
    rw [Nat.mod_eq_of_lt (by omega : address layout loc < 2^64), Nat.mod_eq_of_lt addressFits]

abbrev Byte := BitVec 8
abbrev Memory := Nat → Byte

/-- Packed bytes in address order. The platform loads and stores interpret these
bytes in little-endian order. The byte-array load zero-extends its single byte. -/
abbrev Payload (layout : Layout) := Fin layout.width → Byte

def load (memory : Memory) (start : Nat) (layout : Layout) : Payload layout :=
  fun i => memory (start + i.val)

def store (memory : Memory) (start : Nat) (layout : Layout) (value : Payload layout) :
    Memory :=
  fun pos =>
    if inside : start ≤ pos ∧ pos < start + layout.width then
      value ⟨pos - start, by omega⟩
    else memory pos

def read (c : Context) (memory : Memory) (r : Reference) (layout : Layout) :
    Option (Payload layout) :=
  (lookup c r).map fun loc => load memory (address layout loc) layout

/-- Failure models a trap before the raw store. On success the operation has
only a byte-memory effect, so the context metadata is unchanged. -/
def write (c : Context) (memory : Memory) (r : Reference) (layout : Layout)
    (value : Payload layout) : Option Memory :=
  (lookup c r).map fun loc => store memory (address layout loc) layout value

theorem load_store_same (memory : Memory) (start : Nat) (layout : Layout)
    (value : Payload layout) :
    load (store memory start layout value) start layout = value := by
  funext i
  have fits : start ≤ start + i.val ∧ start + i.val < start + layout.width :=
    ⟨Nat.le_add_right _ _, Nat.add_lt_add_left i.isLt _⟩
  simp [load, store, fits]

theorem store_unchanged_outside (memory : Memory) (start : Nat) (layout : Layout)
    (value : Payload layout) (pos : Nat) (outside : pos < start ∨ start + layout.width ≤ pos) :
    store memory start layout value pos = memory pos := by
  have excluded : ¬(start ≤ pos ∧ pos < start + layout.width) := by omega
  simp [store, excluded]

theorem load_store_disjoint {memory : Memory} {source target : Nat} {reading writing : Layout}
    {value : Payload writing}
    (separate : source + reading.width ≤ target ∨ target + writing.width ≤ source) :
    load (store memory target writing value) source reading = load memory source reading := by
  funext i
  have fits := i.isLt
  exact store_unchanged_outside _ _ _ _ _ (by omega)

theorem read_after_write_same {c : Context} {memory updated : Memory} {r : Reference}
    {layout : Layout} {value : Payload layout}
    (written : write c memory r layout value = some updated) :
    read c updated r layout = some value := by
  cases h : lookup c r with
  | none => simp [write, h] at written
  | some loc =>
    simp [write, h] at written
    subst updated
    simp [read, h, load_store_same]

theorem read_after_write_disjoint {c : Context} {memory updated : Memory}
    {reader writer : Reference} {source target : Location} {reading writing : Layout}
    {value : Payload writing}
    (readerValid : lookup c reader = some source) (writerValid : lookup c writer = some target)
    (written : write c memory writer writing value = some updated)
    (separate : address reading source + reading.width ≤ address writing target ∨
      address writing target + writing.width ≤ address reading source) :
    read c updated reader reading = read c memory reader reading := by
  simp [write, writerValid] at written
  subst updated
  simp [read, readerValid, load_store_disjoint separate]

private theorem offset_order {layout : Layout} {i j : Nat} (ordered : i < j) :
    layout.offset i + layout.width ≤ layout.offset j := by
  rw [Layout.offset, Layout.offset, ← Nat.add_one_mul]
  exact Nat.mul_le_mul_right _ ordered

/-- References to distinct elements of the same live allocation access disjoint
bytes, including when each element occupies two backing words. -/
theorem read_after_write_other_index {c : Context} {memory updated : Memory}
    {reader writer : Reference} {source target : Location} {layout : Layout}
    {value : Payload layout}
    (readerValid : lookup c reader = some source) (writerValid : lookup c writer = some target)
    (written : write c memory writer layout value = some updated)
    (sameSlot : reader.slot = writer.slot) (different : reader.index ≠ writer.index) :
    read c updated reader layout = read c memory reader layout := by
  have readerResolved := (lookup_eq_resolve c reader) ▸ readerValid
  have writerResolved := (lookup_eq_resolve c writer) ▸ writerValid
  obtain ⟨sourceStorage, sourceLive, _, _, _, rfl⟩ := Slot.resolve_checks readerResolved
  obtain ⟨targetStorage, targetLive, _, _, _, rfl⟩ := Slot.resolve_checks writerResolved
  rw [sameSlot, targetLive] at sourceLive
  cases sourceLive
  apply read_after_write_disjoint readerValid writerValid written
  rcases Nat.lt_or_gt_of_ne different with before | after
  · have ordered := offset_order (layout := layout) before
    left
    unfold address
    dsimp
    omega
  · have ordered := offset_order (layout := layout) after
    right
    unfold address
    dsimp
    omega

/-- Distinct live allocations are noninterfering whenever the backing allocator
provides separated spans. The two allocations can use different layouts. -/
theorem read_after_write_separate_backings {c : Context} {memory updated : Memory}
    {reader writer : Reference} {source target : Location} {reading writing : Layout}
    {sourceStorage targetStorage : Storage} {limit : Nat} {value : Payload writing}
    (readerValid : lookup c reader = some source) (writerValid : lookup c writer = some target)
    (sourceLive : (c.slots reader.slot).storage = some sourceStorage)
    (targetLive : (c.slots writer.slot).storage = some targetStorage)
    (sourceBacking : Backing reading sourceStorage limit)
    (targetBacking : Backing writing targetStorage limit)
    (written : write c memory writer writing value = some updated)
    (separate :
      sourceStorage.base + reading.byteCount sourceBacking.capacity ≤ targetStorage.base ∨
      targetStorage.base + writing.byteCount targetBacking.capacity ≤ sourceStorage.base) :
    read c updated reader reading = read c memory reader reading := by
  obtain ⟨_, sourceStarts, sourceEnds, sourceCapacity, _⟩ :=
    lookup_access_in_bounds readerValid sourceLive sourceBacking
  obtain ⟨_, targetStarts, targetEnds, targetCapacity, _⟩ :=
    lookup_access_in_bounds writerValid targetLive targetBacking
  apply read_after_write_disjoint readerValid writerValid written
  omega

/-- The memory effect required of a successful copy or resize. Bytes elsewhere
may change, for example when the old backing is reclaimed or new bytes are appended. -/
def PreservesPrefix (before after : Memory) (source target count : Nat) : Prop :=
  ∀ i, i < count → after (target + i) = before (source + i)

/-- The snapshot copy effect on bytes, with the source read before any write.
Native callers must also supply the nonoverlap required by `memcpy`. -/
def copyPrefix (memory : Memory) (source target count : Nat) : Memory :=
  fun pos =>
    if target ≤ pos ∧ pos < target + count then memory (source + (pos - target))
    else memory pos

theorem copyPrefix_preserves (memory : Memory) (source target count : Nat) :
    PreservesPrefix memory (copyPrefix memory source target count) source target count := by
  intro i fits
  have copied : target ≤ target + i ∧ target + i < target + count := by omega
  simp [copyPrefix, copied]

theorem preservesPrefix_after_append {before after : Memory} {source target count : Nat}
    {layout : Layout} (value : Payload layout)
    (copied : PreservesPrefix before after source target count) :
    PreservesPrefix before (store after (target + count) layout value) source target count := by
  intro i fits
  rw [store_unchanged_outside _ _ _ _ _ (Or.inl (Nat.add_lt_add_left fits _))]
  exact copied i fits

/-- Growth may relocate the allocation. Once the old initialized bytes are
preserved at the new base, the same live reference still reads the same payload. -/
theorem read_after_growth {c : Context} {r : Reference} {loc : Location} {before after : Storage}
    {oldMemory newMemory : Memory} {layout : Layout} {limit : Nat}
    (valid : lookup c r = some loc) (live : (c.slots r.slot).storage = some before)
    (backing : Backing layout before limit) (grows : before.length ≤ after.length)
    (copied : PreservesPrefix oldMemory newMemory before.base after.base
      (layout.byteCount backing.count)) :
    read (c.update r.slot { c.slots r.slot with storage := some after }) newMemory r layout =
      read c oldMemory r layout := by
  have resolved := (lookup_eq_resolve c r) ▸ valid
  have newLookup := Context.resolves_after_growth resolved live grows
  rw [← lookup_eq_resolve] at newLookup
  obtain ⟨found, stored, _, _, checked, rfl⟩ := Slot.resolve_checks resolved
  rw [live] at stored
  cases stored
  rw [backing.logicalLength] at checked
  have fits := Layout.offset_end_le checked
  simp only [read, newLookup, valid, Option.map_some, Option.some.injEq]
  funext i
  have inside : layout.offset r.index + i.val < layout.byteCount backing.count := by
    have part := i.isLt
    omega
  simpa [load, address, Nat.add_assoc] using copied _ inside

/-- A push appends its payload immediately after the old count in backing units.
Even if the resize relocated it, this write leaves old element reads intact. -/
theorem read_after_growth_and_append {c : Context} {r : Reference} {loc : Location}
    {before after : Storage} {oldMemory newMemory : Memory} {layout : Layout} {limit : Nat}
    (valid : lookup c r = some loc) (live : (c.slots r.slot).storage = some before)
    (backing : Backing layout before limit) (grows : before.length ≤ after.length)
    (copied : PreservesPrefix oldMemory newMemory before.base after.base
      (layout.byteCount backing.count)) (value : Payload layout) :
    read (c.update r.slot { c.slots r.slot with storage := some after })
      (store newMemory (after.base + layout.byteCount backing.count) layout value) r layout =
      read c oldMemory r layout :=
  read_after_growth valid live backing grows (preservesPrefix_after_append value copied)

theorem write_rejects_invalid {c : Context} {r : Reference} (memory : Memory)
    (layout : Layout) (value : Payload layout) (invalid : lookup c r = none) :
    write c memory r layout value = none := by
  simp [write, invalid]

/-- A reference retired by unwinding still traps before any write after later
operations, including reuse of its former slot. -/
theorem restored_reference_cannot_write {c next : Context} {r : Reference} {loc : Location}
    {mark : Nat} (valid : lookup c r = some loc)
    (released : mark ≤ r.slot.val ∧ r.slot.val < c.top)
    (later : Context.History (c.restore mark) next)
    (memory : Memory) (layout : Layout) (value : Payload layout) :
    write next memory r layout value = none :=
  write_rejects_invalid memory layout value (restored_lookup_stays_stale valid released later)

/-- Replacing an observed array's identity likewise prevents any later write
through a reference to the old contents. -/
theorem replaced_reference_cannot_write {c next : Context} {r : Reference} {loc : Location}
    {storage : Storage} {replacement : Slot} (valid : lookup c r = some loc)
    (renewed : (c.slots r.slot).renew storage = some replacement)
    (later : Context.History (c.update r.slot replacement) next)
    (memory : Memory) (layout : Layout) (value : Payload layout) :
    write next memory r layout value = none := by
  apply write_rejects_invalid
  rw [lookup_eq_resolve] at valid ⊢
  exact Context.replaced_reference_stays_stale valid renewed later

end Dewdrop.ReferenceStorage
