import Dewdrop.ReferenceStorage

/-!
Aggregate region opcode 47. This models `records.dew:append_region`, the
native and Wasm service-34 argument order, and `aggregates.dew:dd_region`.
The payload model uses the bases and initialized word counts of resolved
slots. A caller supplies the live slot lookup, the mapped word-backed
storage, and correspondence between tape roots and their runtime handles.
-/
namespace Dewdrop.RegionCopy

abbrev Word := BitVec 32
abbrev ByteMemory := ReferenceStorage.Memory
abbrev StorageRef := BitVec 64

/-- `aggregate_storage` describes a root and word offset as a U64 pair. -/
def storageRef (root offset : Word) : StorageRef := offset ++ root

def storageRoot (ref : StorageRef) : Word := ref.setWidth 32

def storageOffset (ref : StorageRef) : Word := (ref >>> (32 : Nat)).setWidth 32

@[simp] theorem storageRoot_ref (root offset : Word) : storageRoot (storageRef root offset) = root :=
  BitVec.setWidth_append_eq_right

@[simp] theorem storageOffset_ref (root offset : Word) : storageOffset (storageRef root offset) = offset := by
  apply BitVec.eq_of_toNat_eq
  have rootFits := root.isLt
  have offsetFits := offset.isLt
  simp only [storageOffset, storageRef, BitVec.toNat_setWidth, BitVec.toNat_ushiftRight,
    BitVec.toNat_append_eq_mul_add, Nat.shiftRight_eq_div_pow] at *
  omega

structure Extent where
  position : Word
  origin : Word
  words : Word
  deriving DecidableEq, Repr

def Extent.fits (extent : Extent) : Prop :=
  extent.position < 512 ∧ extent.origin < 512 ∧ extent.words < 512

instance (extent : Extent) : Decidable extent.fits :=
  inferInstanceAs (Decidable (extent.position < 512 ∧ extent.origin < 512 ∧ extent.words < 512))

def Extent.pack (extent : Extent) : Word :=
  extent.position ||| (extent.origin <<< (9 : Nat)) ||| (extent.words <<< (18 : Nat))

/-- The emitted word count uses all bits above bit 17, as in both emitters.
Accepted `append_region` rows have five zero high bits. -/
def Extent.unpack (packed : Word) : Extent :=
  ⟨packed &&& 511, (packed >>> (9 : Nat)) &&& 511, packed >>> (18 : Nat)⟩

private theorem widenNine {word : Word} (fits : word < 512) : (word.setWidth 9).setWidth 32 = word := by
  apply BitVec.eq_of_toNat_eq
  simp only [BitVec.toNat_setWidth_of_le (by decide : 9 ≤ 32), BitVec.toNat_setWidth]
  exact Nat.mod_eq_of_lt fits

theorem Extent.pack_value {extent : Extent} (fits : extent.fits) :
    extent.pack.toNat = extent.position.toNat + 512 * extent.origin.toNat + 262144 * extent.words.toNat := by
  let dst := extent.position.setWidth 9
  let src := extent.origin.setWidth 9
  let count := extent.words.setWidth 9
  have grouped : extent.pack = (count ++ src ++ dst).setWidth 32 := by
    rw [BitVec.setWidth_append_append_eq_shiftLeft_setWidth_or]
    change _ = ((extent.words.setWidth 9).setWidth 32 <<< (18 : Nat)) |||
      ((extent.origin.setWidth 9).setWidth 32 <<< (9 : Nat)) ||| (extent.position.setWidth 9).setWidth 32
    rw [widenNine fits.2.2, widenNine fits.2.1, widenNine fits.1]
    unfold Extent.pack
    rw [BitVec.or_comm _ (extent.words <<< (18 : Nat)),
      BitVec.or_comm extent.position _, ← BitVec.or_assoc]
  rw [grouped, BitVec.toNat_setWidth_of_le (by decide : 27 ≤ 32)]
  have dstFits : extent.position.toNat < 512 := fits.1
  have srcFits : extent.origin.toNat < 512 := fits.2.1
  have countFits : extent.words.toNat < 512 := fits.2.2
  simp only [BitVec.toNat_append_eq_mul_add, dst, src, count, BitVec.toNat_setWidth,
    Nat.mod_eq_of_lt dstFits, Nat.mod_eq_of_lt srcFits, Nat.mod_eq_of_lt countFits]
  omega

private theorem mask9_value (value : Word) : (value &&& 511).toNat = value.toNat % 512 := by
  rw [BitVec.toNat_and]
  exact Nat.and_two_pow_sub_one_eq_mod value.toNat 9

theorem Extent.unpack_pack {extent : Extent} (fits : extent.fits) : unpack extent.pack = extent := by
  have pos : extent.position.toNat < 512 := fits.1
  have src : extent.origin.toNat < 512 := fits.2.1
  have words : extent.words.toNat < 512 := fits.2.2
  cases extent with
  | mk position origin count =>
    simp only [unpack, mk.injEq]
    refine ⟨BitVec.eq_of_toNat_eq ?_, BitVec.eq_of_toNat_eq ?_, BitVec.eq_of_toNat_eq ?_⟩ <;>
      simp only [mask9_value, BitVec.toNat_ushiftRight, Nat.shiftRight_eq_div_pow, pack_value fits] <;>
      simp only at pos src words <;> omega

theorem Extent.packed_fits {extent : Extent} (fits : extent.fits) : extent.pack.toNat < 2^27 := by
  rw [pack_value fits]
  have pos : extent.position.toNat < 512 := fits.1
  have src : extent.origin.toNat < 512 := fits.2.1
  have words : extent.words.toNat < 512 := fits.2.2
  omega

theorem Extent.byteCount_fits {extent : Extent} {width : Nat}
    (fits : extent.fits) (widthEnough : 11 ≤ width) : 4 * extent.words.toNat < 2^width := by
  have below512 : extent.words.toNat < 512 := fits.2.2
  have limit : 2^11 ≤ 2^width := Nat.pow_le_pow_right (by decide) widthEnough
  omega

structure Row where
  opcode : Word
  target : Word
  source : Word
  demand : Word
  lastUse : Word
  home : Word
  payload : Word
  deriving DecidableEq, Repr

def Row.words (row : Row) : List Word :=
  [row.opcode, row.target, row.source, row.demand, row.lastUse, row.home, row.payload]

inductive AppendResult where
  | skipped (flags : Word)
  | invalidExtent
  | emitted (flags : Word) (row : Row)
  deriving DecidableEq, Repr

def appendRegion (flags : Word) (dst src : StorageRef) (words : Word) : AppendResult :=
  if words = 0 then .skipped flags else
  let extent : Extent := ⟨storageOffset dst, storageOffset src, words⟩
  if extent.fits then
    .emitted (flags ||| 128) ⟨47, storageRoot dst, storageRoot src, 0, 0, 0, extent.pack⟩
  else .invalidExtent

@[simp] theorem appendRegion_zero (flags : Word) (dst src : StorageRef) :
    appendRegion flags dst src 0 = .skipped flags := rfl

theorem appendRegion_bad_extent (flags dstRoot srcRoot : Word) {extent : Extent}
    (nonzero : extent.words ≠ 0) (tooLarge : ¬ extent.fits) :
    appendRegion flags (storageRef dstRoot extent.position) (storageRef srcRoot extent.origin) extent.words =
      .invalidExtent := by
  cases extent with
  | mk position origin words =>
    simpa [appendRegion, tooLarge] using (show words ≠ 0 from nonzero)

structure RegionArgs where
  target : Word
  position : Word
  source : Word
  origin : Word
  words : Word
  deriving DecidableEq, Repr

def RegionArgs.toList (args : RegionArgs) : List Word :=
  [args.target, args.position, args.source, args.origin, args.words]

structure Call where
  service : Nat
  args : RegionArgs
  deriving DecidableEq, Repr

/-- The native and Wasm opcode 47 paths have the same service and arguments.
`readRoot` supplies a runtime handle for each evaluated tape root. -/
def lowerRegion (readRoot : Word → Word) (row : Row) : Option Call :=
  if row.opcode = 47 then
    let extent := Extent.unpack row.payload
    some ⟨34, ⟨readRoot row.target, extent.position, readRoot row.source, extent.origin, extent.words⟩⟩
  else none

theorem appendRegion_lowers (flags dstRoot srcRoot : Word) (readRoot : Word → Word) {extent : Extent}
    (nonzero : extent.words ≠ 0) (fits : extent.fits) :
    ∃ row, appendRegion flags (storageRef dstRoot extent.position) (storageRef srcRoot extent.origin) extent.words =
        .emitted (flags ||| 128) row ∧
      row.words = [47, dstRoot, srcRoot, 0, 0, 0, extent.pack] ∧
      lowerRegion readRoot row =
        some ⟨34, ⟨readRoot dstRoot, extent.position, readRoot srcRoot, extent.origin, extent.words⟩⟩ := by
  have decoded := Extent.unpack_pack fits
  cases extent with
  | mk position origin words =>
    refine ⟨⟨47, dstRoot, srcRoot, 0, 0, 0, (Extent.mk position origin words).pack⟩, ?_, rfl, ?_⟩
    · simpa [appendRegion, fits] using (show words ≠ 0 from nonzero)
    · simp [lowerRegion, decoded]

section Move

open ReferenceStorage (copyPrefix)

private theorem snapshot_inside (memory : ByteMemory) {source target count index : Nat}
    (inside : index < count) : copyPrefix memory source target count (target + index) = memory (source + index) :=
  ReferenceStorage.copyPrefix_preserves memory source target count index inside

theorem snapshot_outside (memory : ByteMemory) {source target count address : Nat}
    (outside : address < target ∨ target + count ≤ address) :
    copyPrefix memory source target count address = memory address := by
  have notInside : ¬ (target ≤ address ∧ address < target + count) := by omega
  simp [copyPrefix, notInside]

/-- A raw load captures a complete chunk before its matching store. Forward
chunks execute from low addresses to high addresses. -/
def copyForward (memory : ByteMemory) (source target : Nat) : List Nat → ByteMemory
  | [] => memory
  | width :: rest =>
    copyForward (copyPrefix memory source target width) (source + width) (target + width) rest

/-- The same chunk boundaries, executed from high addresses to low addresses. -/
def copyBackward (memory : ByteMemory) (source target : Nat) : List Nat → ByteMemory
  | [] => memory
  | width :: rest =>
    copyPrefix (copyBackward memory (source + width) (target + width) rest) source target width

theorem copyForward_sound (memory : ByteMemory) (source target : Nat) (chunks : List Nat)
    (safe : target ≤ source ∨ source + chunks.sum ≤ target) :
    copyForward memory source target chunks = copyPrefix memory source target chunks.sum := by
  induction chunks generalizing memory source target with
  | nil =>
    funext address
    exact (snapshot_outside memory (source := source) (target := target) (count := 0) (by omega)).symm
  | cons width rest ih =>
    simp only [copyForward, List.sum_cons] at safe ⊢
    have nextSafe : target + width ≤ source + width ∨ source + width + rest.sum ≤ target + width := by omega
    rw [ih _ _ _ nextSafe]
    funext address
    by_cases first : target ≤ address ∧ address < target + width
    · rw [snapshot_outside _ (Or.inl first.2)]
      have all : target ≤ address ∧ address < target + (width + rest.sum) := by omega
      simp [copyPrefix, first, all]
    · by_cases later : target + width ≤ address ∧ address < target + (width + rest.sum)
      · have laterBounds : target + width ≤ address ∧ address < target + width + rest.sum := by omega
        have all : target ≤ address ∧ address < target + (width + rest.sum) := by omega
        simp only [copyPrefix, laterBounds, all, true_and, ite_true]
        have sourceOut : ¬ (target ≤ source + width + (address - (target + width)) ∧
            source + width + (address - (target + width)) < target + width) := by omega
        rw [ite_eq_right sourceOut, show source + width + (address - (target + width)) =
          source + (address - target) by omega]
      · have laterBounds : ¬ (target + width ≤ address ∧ address < target + width + rest.sum) := by omega
        have all : ¬ (target ≤ address ∧ address < target + (width + rest.sum)) := by omega
        simp [copyPrefix, first, laterBounds, all]

theorem copyBackward_sound (memory : ByteMemory) (source target : Nat) (chunks : List Nat)
    (safe : source ≤ target) :
    copyBackward memory source target chunks = copyPrefix memory source target chunks.sum := by
  induction chunks generalizing memory source target with
  | nil =>
    funext address
    exact (snapshot_outside memory (source := source) (target := target) (count := 0) (by omega)).symm
  | cons width rest ih =>
    simp only [copyBackward, List.sum_cons]
    rw [ih _ _ _ (by omega)]
    funext address
    by_cases first : target ≤ address ∧ address < target + width
    · have all : target ≤ address ∧ address < target + (width + rest.sum) := by omega
      simp only [copyPrefix, first, all, true_and, ite_true]
      have sourceOut : ¬ (target + width ≤ source + (address - target) ∧
          source + (address - target) < target + width + rest.sum) := by omega
      rw [ite_eq_right sourceOut]
    · by_cases later : target + width ≤ address ∧ address < target + (width + rest.sum)
      · have laterBounds : target + width ≤ address ∧ address < target + width + rest.sum := by omega
        have all : target ≤ address ∧ address < target + (width + rest.sum) := by omega
        rw [copyPrefix, ite_eq_right first]
        simp [copyPrefix, laterBounds, all, show source + width + (address - (target + width)) =
          source + (address - target) by omega]
      · have laterBounds : ¬ (target + width ≤ address ∧ address < target + width + rest.sum) := by omega
        have all : ¬ (target ≤ address ∧ address < target + (width + rest.sum)) := by omega
        simp [copyPrefix, first, laterBounds, all]

private def eightByteChunks (count : Nat) : List Nat := List.replicate (count / 8) 8

private def singleBytes (count : Nat) : List Nat := List.replicate (count % 8) 1

/-- Portable `native_memory.dew:memmove` uses eight-byte loads/stores
(unrolled in groups of eight) and one-byte remainder loads/stores. A
backward move handles the remainder at the lowest addresses. -/
def portableMove (memory : ByteMemory) (source target count : Nat) : ByteMemory :=
  if target ≤ source then copyForward memory source target (eightByteChunks count ++ singleBytes count)
  else copyBackward memory source target (singleBytes count ++ eightByteChunks count)

theorem portableMove_sound (memory : ByteMemory) (source target count : Nat) :
    portableMove memory source target count = copyPrefix memory source target count := by
  have chunks : (eightByteChunks count ++ singleBytes count).sum = count := by
    simp [eightByteChunks, singleBytes, List.sum_append]
    omega
  have reverseChunks : (singleBytes count ++ eightByteChunks count).sum = count := by
    simpa only [List.sum_append, Nat.add_comm] using chunks
  by_cases forward : target ≤ source
  · rw [portableMove, ite_eq_left forward, copyForward_sound _ _ _ _ (.inl forward), chunks]
  · rw [portableMove, ite_eq_right forward, copyBackward_sound _ _ _ _ (by omega), reverseChunks]

/-- `dd_os_memmove` uses a backward copy exactly for overlap on the right.
Its unsigned comparison also handles an address on the left, since the
wrapped difference is at least the count inside a mapped source span. -/
theorem x86_backward_iff (target source count : BitVec 64)
    (sourceMapped : source.toNat + count.toNat ≤ 2^64) :
    (target ≠ source ∧ target - source < count) ↔
      source.toNat < target.toNat ∧ target.toNat < source.toNat + count.toNat := by
  by_cases order : source ≤ target
  · have naturalOrder : source.toNat ≤ target.toNat := order
    simp only [Ne, ← BitVec.toNat_inj, BitVec.lt_def, BitVec.toNat_sub_of_le order]
    omega
  · have wraps : target < source := BitVec.lt_def.mpr (by
      have naturalOrder : ¬source.toNat ≤ target.toNat := order
      omega)
    have naturalOrder : target.toNat < source.toNat := wraps
    simp only [BitVec.lt_def, BitVec.toNat_sub_of_lt wraps]
    omega

/-- A word observation consists of the four original bytes at its index,
including when source and destination designate the same allocation. -/
theorem snapshot_word (memory : ByteMemory) {source target count index : Nat} (inside : index < count) :
    ReferenceStorage.load (copyPrefix memory source target (4 * count)) (target + 4 * index) .word =
      ReferenceStorage.load memory (source + 4 * index) .word := by
  funext lane
  have laneFits : lane.val < 4 := lane.isLt
  have indexFits : 4 * index + lane.val < 4 * count := by omega
  simpa [ReferenceStorage.load, Nat.add_assoc] using
    snapshot_inside memory (source := source) (target := target) indexFits

end Move

/-- `dd_region` reads the named live slot's initialized length and data
pointer. Slots may resolve to the same word backing. -/
structure Slot where
  base : Nat
  words : Word
  deriving DecidableEq, Repr

abbrev Slots := Word → Except Nat Slot

def wordBytes (words : Word) : BitVec 64 := words.setWidth 64 <<< (2 : Nat)

@[simp] theorem wordBytes_value (words : Word) : (wordBytes words).toNat = 4 * words.toNat := by
  have fits := words.isLt
  simp only [wordBytes, BitVec.toNat_shiftLeft, Nat.shiftLeft_eq, BitVec.toNat_setWidth_of_le (by decide : 32 ≤ 64)]
  omega

def Slot.address (slot : Slot) (offset : Word) : Nat := slot.base + (wordBytes offset).toNat

def Slot.mapped (slot : Slot) (limit : Nat) : Prop := slot.address slot.words ≤ limit

/-- The source code tests each offset before the corresponding U32
subtraction. An end at the initialized length is valid. -/
def spanFits (offset words length : Word) : Bool := offset ≤ length && words ≤ length - offset

theorem spanFits_iff (offset words length : Word) :
    spanFits offset words length = true ↔ offset.toNat + words.toNat ≤ length.toNat := by
  by_cases starts : offset ≤ length
  · have startsNat : offset.toNat ≤ length.toNat := starts
    simp only [spanFits, Bool.and_eq_true_iff, decide_eq_true_eq, starts, true_and, BitVec.le_def,
      BitVec.toNat_sub_of_le starts]
    omega
  · have startsNat : ¬offset.toNat ≤ length.toNat := starts
    simp only [spanFits, Bool.and_eq_true_iff, decide_eq_true_eq, starts, false_and, false_iff]
    omega

theorem Slot.span_mapped {slot : Slot} {offset words : Word} {limit : Nat}
    (valid : spanFits offset words slot.words = true) (mapped : slot.mapped limit) :
    slot.address offset + (wordBytes words).toNat ≤ limit := by
  have available := (spanFits_iff ..).mp valid
  unfold Slot.mapped at mapped
  simp [Slot.address] at mapped ⊢
  omega

/-- Bounds also justify the U64 pointer addition and the narrowing to a
32-bit Wasm memory operand when the caller supplies a 32-bit mapped limit.
For empty regions the start may be one past the end, so this lemma uses a
nonzero count, as guaranteed by `append_region`. -/
theorem Slot.address_exact {slot : Slot} {offset words : Word} {limit width : Nat}
    (valid : spanFits offset words slot.words = true) (mapped : slot.mapped limit)
    (nonzero : words ≠ 0) (fitsWidth : limit ≤ 2^width) (widthLe : width ≤ 64)
    (countFits : 4 * words.toNat < 2^width) :
    let pointer := BitVec.ofNat 64 slot.base + wordBytes offset
    (pointer.setWidth width).toNat = slot.address offset ∧
      ((wordBytes words).setWidth width).toNat = 4 * words.toNat := by
  have endpoint := Slot.span_mapped valid mapped
  have countNonzero : words.toNat ≠ 0 := fun h => nonzero (BitVec.eq_of_toNat_eq h)
  have addressLt : slot.address offset < 2^width := by
    rw [wordBytes_value] at endpoint
    omega
  have limit64 : 2^width ≤ 2^64 := Nat.pow_le_pow_right (by decide) widthLe
  have sumFits : slot.address offset < 2^64 := by omega
  have baseFits : slot.base < 2^64 := by
    unfold Slot.address at addressLt
    omega
  constructor
  · simp only [BitVec.toNat_setWidth, BitVec.toNat_add, BitVec.toNat_ofNat, Nat.mod_eq_of_lt baseFits]
    change slot.address offset % 2^64 % 2^width = slot.address offset
    rw [Nat.mod_eq_of_lt sumFits, Nat.mod_eq_of_lt addressLt]
  · rw [BitVec.toNat_setWidth, wordBytes_value, Nat.mod_eq_of_lt countFits]

abbrev Move := ByteMemory → Nat → Nat → Nat → ByteMemory

/-- Contract for a bulk byte-move backend. The portable raw loop satisfies
it directly. Wasm supplies `memory.copy`. The native platform assembly
is represented by its snapshot effect on mapped spans. -/
def Move.Snapshot (move : Move) : Prop :=
  ∀ memory source target count, move memory source target count =
    ReferenceStorage.copyPrefix memory source target count

theorem portableMove_snapshot : Move.Snapshot portableMove := portableMove_sound

/-- Payload semantics of `dd_region`, with slot lookup traps preserved in
target-then-source order and range failure reported as trap 10. Metadata is
passed read-only and success returns zero. -/
def ddRegion (move : Move) (slots : Slots) (memory : ByteMemory) (args : RegionArgs) :
    Except Nat (Word × ByteMemory) :=
  match slots args.target with
  | .error reason => .error reason
  | .ok target =>
    match slots args.source with
    | .error reason => .error reason
    | .ok source =>
      if spanFits args.position args.words target.words && spanFits args.origin args.words source.words then
        .ok (0, move memory (source.address args.origin) (target.address args.position) (wordBytes args.words).toNat)
      else .error 10

theorem ddRegion_destination_error (move : Move) (slots : Slots) (memory : ByteMemory) (args : RegionArgs)
    {reason : Nat} (bad : slots args.target = .error reason) :
    ddRegion move slots memory args = .error reason := by
  simp [ddRegion, bad]

theorem ddRegion_source_error (move : Move) (slots : Slots) (memory : ByteMemory) (args : RegionArgs)
    {target : Slot} {reason : Nat}
    (targetResolved : slots args.target = .ok target) (bad : slots args.source = .error reason) :
    ddRegion move slots memory args = .error reason := by
  simp [ddRegion, targetResolved, bad]

theorem ddRegion_bounds_error (move : Move) (slots : Slots) (memory : ByteMemory) (args : RegionArgs)
    {target source : Slot} (targetResolved : slots args.target = .ok target)
    (sourceResolved : slots args.source = .ok source)
    (bad : target.words.toNat < args.position.toNat + args.words.toNat ∨
      source.words.toNat < args.origin.toNat + args.words.toNat) :
    ddRegion move slots memory args = .error 10 := by
  have unsuccessful : (spanFits args.position args.words target.words &&
      spanFits args.origin args.words source.words) = false := by
    rw [Bool.and_eq_false_iff]
    rcases bad with dst | src
    · left
      by_cases yes : spanFits args.position args.words target.words = true
      · exact (Nat.not_lt_of_ge ((spanFits_iff ..).mp yes) dst).elim
      · simpa using yes
    · right
      by_cases yes : spanFits args.origin args.words source.words = true
      · exact (Nat.not_lt_of_ge ((spanFits_iff ..).mp yes) src).elim
      · simpa using yes
  simp only [ddRegion, targetResolved, sourceResolved, unsuccessful, Bool.false_eq_true, ite_false]

theorem ddRegion_success {move : Move} (snapshot : move.Snapshot) (slots : Slots)
    (memory : ByteMemory) (args : RegionArgs) {target source : Slot}
    (targetResolved : slots args.target = .ok target) (sourceResolved : slots args.source = .ok source)
    (targetFits : args.position.toNat + args.words.toNat ≤ target.words.toNat)
    (sourceFits : args.origin.toNat + args.words.toNat ≤ source.words.toNat) :
    ddRegion move slots memory args = .ok (0, ReferenceStorage.copyPrefix memory
      (source.address args.origin) (target.address args.position) (4 * args.words.toNat)) := by
  have a := (spanFits_iff ..).mpr targetFits
  have b := (spanFits_iff ..).mpr sourceFits
  have moved := snapshot memory (source.address args.origin) (target.address args.position) (4 * args.words.toNat)
  simp [ddRegion, targetResolved, sourceResolved, a, b, moved]

/-- An emitted region invokes the checked service with precisely the two
resolved roots and the three original word fields. Each destination byte
comes from the original source snapshot after the checked bounds succeed. -/
theorem appendRegion_executes {move : Move} (snapshot : move.Snapshot) (flags dstRoot srcRoot : Word)
    (readRoot : Word → Word) (slots : Slots) (memory : ByteMemory) {extent : Extent} {target source : Slot}
    (nonzero : extent.words ≠ 0) (fits : extent.fits)
    (targetResolved : slots (readRoot dstRoot) = .ok target)
    (sourceResolved : slots (readRoot srcRoot) = .ok source)
    (targetFits : extent.position.toNat + extent.words.toNat ≤ target.words.toNat)
    (sourceFits : extent.origin.toNat + extent.words.toNat ≤ source.words.toNat) :
    ∃ row call, appendRegion flags (storageRef dstRoot extent.position) (storageRef srcRoot extent.origin) extent.words =
        .emitted (flags ||| 128) row ∧
      lowerRegion readRoot row = some call ∧ call.service = 34 ∧
      ddRegion move slots memory call.args = .ok (0, ReferenceStorage.copyPrefix memory
        (source.address extent.origin) (target.address extent.position) (4 * extent.words.toNat)) := by
  obtain ⟨row, appended, _, lowered⟩ := appendRegion_lowers flags dstRoot srcRoot readRoot nonzero fits
  exact ⟨row, _, appended, lowered, rfl,
    ddRegion_success snapshot slots memory _ targetResolved sourceResolved targetFits sourceFits⟩

section CompilerCopyWords

/-- The range checks in `ds_compiler_copy_words`, after the borrowed source
and destination slots are resolved. An output range can extend the output.
The service requests growth when its checked end exceeds the old length. -/
def compilerCopyEnd (output input : Slot) (first start count : Word) : Except Nat Word :=
  if first > output.words || first > 4294967295 - count then .error 16 else
  if spanFits start count input.words then .ok (first + count) else .error 17

def compilerCopyLength (output : Slot) (finish : Word) : Word :=
  if output.words < finish then finish else output.words

theorem compilerCopyEnd_correct (output input : Slot) (first start count finish : Word) :
    compilerCopyEnd output input first start count = .ok finish ↔
      first.toNat ≤ output.words.toNat ∧ first.toNat + count.toNat < 2^32 ∧
      start.toNat + count.toNat ≤ input.words.toNat ∧ finish.toNat = first.toNat + count.toNat := by
  have countFits := count.isLt
  have limitValue : (4294967295 : Word).toNat = 4294967295 := rfl
  have countLe : count ≤ (4294967295 : Word) := BitVec.le_def.mpr (by rw [limitValue]; omega)
  have dstCheck : (first > output.words || first > 4294967295 - count) = false ↔
      first.toNat ≤ output.words.toNat ∧ first.toNat + count.toNat < 2^32 := by
    simp only [Bool.or_eq_false_iff, decide_eq_false_iff_not, BitVec.lt_def, BitVec.toNat_sub_of_le countLe, limitValue]
    omega
  by_cases badDestination : (first > output.words || first > 4294967295 - count) = false
  · obtain ⟨startFits, endFits⟩ := dstCheck.mp badDestination
    have srcCheck := spanFits_iff start count input.words
    by_cases sourceFits : spanFits start count input.words = true
    · have present := srcCheck.mp sourceFits
      simp only [compilerCopyEnd, badDestination, sourceFits, Bool.false_eq_true, ite_false, ite_true, Except.ok.injEq]
      rw [← BitVec.toNat_inj, BitVec.toNat_add_of_lt endFits]
      simp [startFits, endFits, present, eq_comm]
    · have failed := fun h => sourceFits (srcCheck.mpr h)
      simp only [compilerCopyEnd, badDestination, Bool.false_eq_true, ite_false, ite_eq_right sourceFits,
        reduceCtorEq, false_iff]
      exact fun h => failed h.2.2.1
  · have failed := fun h => badDestination (dstCheck.mpr h)
    have bad : (first > output.words || first > 4294967295 - count) = true := by
      cases branch : (first > output.words || first > 4294967295 - count) with
      | false => exact (badDestination branch).elim
      | true => rfl
    simp only [compilerCopyEnd, bad, ite_true, reduceCtorEq, false_iff]
    exact fun h => failed ⟨h.1, h.2.1⟩

theorem compilerCopyLength_correct (output input : Slot) (first start count finish : Word)
    (checked : compilerCopyEnd output input first start count = .ok finish) :
    (compilerCopyLength output finish).toNat = max output.words.toNat (first.toNat + count.toNat) := by
  have endValue := ((compilerCopyEnd_correct output input first start count finish).mp checked).2.2.2
  by_cases grows : output.words < finish
  · have lengthLe : output.words.toNat ≤ first.toNat + count.toNat := by
      obtain h := BitVec.lt_def.mp grows
      omega
    rw [compilerCopyLength, ite_eq_left grows, Nat.max_eq_right lengthLe, endValue]
  · have lengthLe : first.toNat + count.toNat ≤ output.words.toNat := by
      have oldLengthFits : ¬ (output.words.toNat < finish.toNat) := grows
      omega
    rw [compilerCopyLength, ite_eq_right grows, Nat.max_eq_left lengthLe]

/-- `ds_compiler_copy_words` reloads both data pointers after growth. The
allocator must preserve the initialized source prefix at the reloaded
pointer, also when the source and output are the same resized slot. After
that step the copy takes its bytes from the old prefix and modifies only
the requested output span of the post-growth memory. -/
theorem compilerCopy_payload {move : Move} (snapshot : move.Snapshot)
    (before grown : ByteMemory) (oldInput newInput newOutput output : Slot)
    (first start count : Word) {finish : Word}
    (checked : compilerCopyEnd output oldInput first start count = .ok finish)
    (preserved : ReferenceStorage.PreservesPrefix before grown oldInput.base newInput.base
      (4 * oldInput.words.toNat)) :
    let after := move grown (newInput.address start) (newOutput.address first) (wordBytes count).toNat
    (∀ index, index < 4 * count.toNat → after (newOutput.address first + index) =
      before (oldInput.address start + index)) ∧
    (∀ address, address < newOutput.address first ∨ newOutput.address first + 4 * count.toNat ≤ address →
      after address = grown address) := by
  have sourceSafe := ((compilerCopyEnd_correct output oldInput first start count finish).mp checked).2.2.1
  dsimp only
  rw [snapshot, wordBytes_value]
  constructor
  · intro index copied
    rw [snapshot_inside grown copied]
    have initialized : 4 * start.toNat + index < 4 * oldInput.words.toNat := by omega
    simpa [Slot.address, Nat.add_assoc] using preserved _ initialized
  · intro address outside
    exact snapshot_outside grown outside

end CompilerCopyWords

end Dewdrop.RegionCopy
