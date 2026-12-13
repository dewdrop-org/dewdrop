import Dewdrop.RecordLayout
import Dewdrop.NativeSpillMemory
import Dewdrop.RegionCopy

/-! Byte semantics of the checked record path in self_host/10_frontend/records.dew.
After type resolution and field lookup, store_inline_field writes one
32-bit word or writes low (op 9) and high (op 10) at adjacent slots.
load_inline_words reads those slots and pair_inline_field joins them (op 11).
This is the logical backing memory effect of the emitted rows, independent
of forwarding or scalar replacement. It assumes a valid, live backing and
excludes boxed-field allocation, permission checks, and native ABI layouts. -/
namespace Dewdrop.RecordStorage

open RecordLayout (Word Field Layout Entry)
open ReferenceStorage (Memory Payload)
open NativeSpill (Width)

def scalarKind (effectiveType : Word) : Width :=
  if RecordLayout.wide effectiveType then .wide else .narrow

def floatStorage (effectiveType : Word) : Word :=
  if effectiveType = 8 then 1 else if effectiveType = 9 then 3 else effectiveType

theorem floatStorage_kind (effectiveType : Word) :
    scalarKind (floatStorage effectiveType) = scalarKind effectiveType := by
  by_cases f32 : effectiveType = 8
  · subst effectiveType
    decide
  · by_cases f64 : effectiveType = 9
    · subst effectiveType
      decide
    · simp only [floatStorage, f32, f64, ite_false]

def scalarWords : Width → Nat
  | .narrow => 1
  | .wide => 2

theorem scalarKind_words (effectiveType : Word) :
    scalarWords (scalarKind effectiveType) = RecordLayout.scalarWidth effectiveType := by
  unfold scalarKind RecordLayout.scalarWidth
  split <;> rfl

theorem scalar_bytes (width : Width) : width.bytes = 4 * scalarWords width := by cases width <;> rfl

abbrev Value : Width → Type
  | .narrow => Word
  | .wide => BitVec 64

def lowWord (value : BitVec 64) : Word := value.extractLsb' 0 32

def highWord (value : BitVec 64) : Word := value.extractLsb' 32 32

/-- Op 11 places its first input in the low half. -/
def pairInline (low high : Word) : Value .wide := high ++ low

theorem split_pair (low high : Word) :
    lowWord (pairInline low high) = low ∧ highWord (pairInline low high) = high := by
  exact ⟨BitVec.extractLsb'_append_eq_right, BitVec.extractLsb'_append_eq_left⟩

theorem pair_split (value : Value .wide) : pairInline (lowWord value) (highWord value) = value :=
  BitVec.extractLsb'_append_extractLsb'

def encodeWord (word : Word) : Payload .word := fun index =>
  word.extractLsb' (8 * index.val) 8

def decodeWord (bytes : Payload .word) : Word :=
  let wordBytes : Fin 4 → BitVec 8 := bytes
  NativeSpillMemory.assemble4 (wordBytes 0) (wordBytes 1) (wordBytes 2) (wordBytes 3)

theorem decode_encode_word (word : Word) : decodeWord (encodeWord word) = word := by
  change NativeSpillMemory.assemble4 (word.extractLsb' 0 8) (word.extractLsb' 8 8)
    (word.extractLsb' 16 8) (word.extractLsb' 24 8) = word
  unfold NativeSpillMemory.assemble4
  rw [BitVec.extractLsb'_append_extractLsb'_eq_extractLsb' (x := word)
        (start₁ := 16) (len₁ := 8) (len₂ := 8) (start₂ := 24) rfl,
      BitVec.extractLsb'_append_extractLsb'_eq_extractLsb' (x := word)
        (start₁ := 8) (len₁ := 8) (len₂ := 16) (start₂ := 16) rfl,
      BitVec.extractLsb'_append_extractLsb'_eq_extractLsb' (x := word)
        (start₁ := 0) (len₁ := 8) (len₂ := 24) (start₂ := 8) rfl]
  simp

def loadWord (memory : Memory) (address : Nat) : Word :=
  decodeWord (ReferenceStorage.load memory address .word)

def storeWord (memory : Memory) (address : Nat) (word : Word) : Memory :=
  ReferenceStorage.store memory address .word (encodeWord word)

theorem storeWord_byte (memory : Memory) (address : Nat) (word : Word) (index : Fin 4) :
    storeWord memory address word (address + index.val) = word.extractLsb' (8 * index.val) 8 :=
  congrFun (ReferenceStorage.load_store_same memory address .word (encodeWord word)) index

theorem loadWord_storeWord (memory : Memory) (address : Nat) (word : Word) :
    loadWord (storeWord memory address word) address = word := by
  simp only [loadWord, storeWord, ReferenceStorage.load_store_same, decode_encode_word]

theorem storeWord_outside (memory : Memory) (address : Nat) (word : Word) {pos : Nat}
    (outside : pos < address ∨ address + 4 ≤ pos) :
    storeWord memory address word pos = memory pos :=
  ReferenceStorage.store_unchanged_outside _ _ _ _ _ outside

theorem loadWord_congr {before after : Memory} {sourceAddress targetAddress : Nat}
    (same : ∀ byte < 4, after (targetAddress + byte) = before (sourceAddress + byte)) :
    loadWord after targetAddress = loadWord before sourceAddress := by
  apply congrArg decodeWord
  funext byte
  exact same byte.val byte.isLt

theorem loadWord_storeWord_other (memory : Memory) (sourceAddress targetAddress : Nat) (word : Word)
    (apart : sourceAddress + 4 ≤ targetAddress ∨ targetAddress + 4 ≤ sourceAddress) :
    loadWord (storeWord memory targetAddress word) sourceAddress = loadWord memory sourceAddress := by
  apply loadWord_congr
  intro byte inside
  exact storeWord_outside _ _ _ (by omega)

def readInline (memory : Memory) (address : Nat) : (width : Width) → Value width
  | .narrow => loadWord memory address
  | .wide => pairInline (loadWord memory address) (loadWord memory (address + 4))

def writeInline (memory : Memory) (address : Nat) : (width : Width) → Value width → Memory
  | .narrow, value => storeWord memory address value
  | .wide, value =>
    storeWord (storeWord memory address (lowWord value)) (address + 4) (highWord value)

theorem stored_wide_words (memory : Memory) (address : Nat) (value : Value .wide) :
    loadWord (writeInline memory address .wide value) address = lowWord value ∧
      loadWord (writeInline memory address .wide value) (address + 4) = highWord value := by
  simp only [writeInline, loadWord_storeWord_other _ address (address + 4) _ (.inl (Nat.le_refl _)),
    loadWord_storeWord, and_self]

theorem read_after_write (memory : Memory) (address : Nat) (width : Width) (value : Value width) :
    readInline (writeInline memory address width value) address width = value := by
  cases width with
  | narrow => exact loadWord_storeWord memory address value
  | wide =>
    obtain ⟨low, high⟩ := stored_wide_words memory address value
    simp only [readInline, low, high, pair_split]

theorem write_outside (memory : Memory) (address : Nat) (width : Width) (value : Value width)
    {pos : Nat} (outside : pos < address ∨ address + width.bytes ≤ pos) :
    writeInline memory address width value pos = memory pos := by
  cases width with
  | narrow => exact storeWord_outside memory address value outside
  | wide =>
    change pos < address ∨ address + 8 ≤ pos at outside
    change storeWord (storeWord memory address (lowWord value)) (address + 4) (highWord value) pos = _
    rw [storeWord_outside _ (address + 4) _ (by omega), storeWord_outside _ address _ (by omega)]

/-- Two byte spans with identical contents decode to the same scalar bits,
even when the spans have different base addresses. -/
theorem read_congr {before after : Memory} {sourceAddress targetAddress : Nat} (width : Width)
    (same : ∀ byte < width.bytes, after (targetAddress + byte) = before (sourceAddress + byte)) :
    readInline after targetAddress width = readInline before sourceAddress width := by
  cases width with
  | narrow => exact loadWord_congr same
  | wide =>
    have low : loadWord after targetAddress = loadWord before sourceAddress :=
      loadWord_congr fun byte bound => same byte (by change byte < 8; omega)
    have high : loadWord after (targetAddress + 4) = loadWord before (sourceAddress + 4) := by
      apply loadWord_congr
      intro byte bound
      simpa only [Nat.add_assoc] using same (4 + byte) (by change 4 + byte < 8; omega)
    simp only [readInline, low, high]

theorem read_after_other_write (memory : Memory) (sourceAddress targetAddress : Nat) (reading writing : Width)
    (value : Value writing)
    (apart : sourceAddress + reading.bytes ≤ targetAddress ∨ targetAddress + writing.bytes ≤ sourceAddress) :
    readInline (writeInline memory targetAddress writing value) sourceAddress reading = readInline memory sourceAddress reading := by
  apply read_congr
  intro byte inside
  exact write_outside _ _ _ _ (by omega)

/-- An offset and initialized width in words, relative to one live backing. -/
structure Span (capacity : Nat) where
  offset : Nat
  count : Nat
  fits : offset + count ≤ capacity

def Span.address (base : Nat) (span : Span capacity) : Nat := base + 4 * span.offset

def Span.nest (outer : Span capacity) (inner : Span childWords) (fits : childWords ≤ outer.count) :
    Span capacity :=
  ⟨outer.offset + inner.offset, inner.count, by
    have room := inner.fits
    have backing := outer.fits
    omega⟩

def Span.separate (first second : Span capacity) : Prop :=
  first.offset + first.count ≤ second.offset ∨ second.offset + second.count ≤ first.offset

theorem Span.nest_separate {first second : Span capacity} (apart : first.separate second)
    (one : Span leftWords) (two : Span rightWords)
    (leftFits : leftWords ≤ first.count) (rightFits : rightWords ≤ second.count) :
    (first.nest one leftFits).separate (second.nest two rightFits) := by
  have oneFits := one.fits
  have twoFits := two.fits
  simp only [Span.nest, Span.separate] at *
  omega

def entryAt (result : Layout) (ordinal : Fin result.entries.length) : Entry :=
  result.entries[ordinal.val]

/-- The layout ordinal is the constructor/projection's declaration ordinal,
regardless of how many words previous fields occupy. -/
theorem declaration_at {fields : List Field} {result : Layout}
    (accepted : RecordLayout.layout fields = some result) (ordinal : Fin result.entries.length) :
    fields[ordinal.val]? = some (entryAt result ordinal).field := by
  have order := (RecordLayout.layout_bounds (Nat.zero_le 256) accepted).2.2.1
  have same := congrArg (fun entries : List Field => entries[ordinal.val]?) order
  rw [List.getElem?_map, List.getElem?_eq_getElem ordinal.isLt] at same
  exact same.symm

def fieldSpan {fields : List Field} {result : Layout}
    (accepted : RecordLayout.layout fields = some result) (ordinal : Fin result.entries.length) :
    Span result.words :=
  let entry := entryAt result ordinal
  ⟨RecordLayout.slotOffset entry.slot, entry.field.width,
    (RecordLayout.decoded_bounds accepted (List.getElem_mem ordinal.isLt)).2.2.1⟩

theorem field_offset {fields : List Field} {result : Layout}
    (accepted : RecordLayout.layout fields = some result) (ordinal : Fin result.entries.length) :
    (fieldSpan accepted ordinal).offset = (entryAt result ordinal).offset :=
  (RecordLayout.decoded_bounds accepted (List.getElem_mem ordinal.isLt)).1

theorem field_separate {fields : List Field} {result : Layout}
    (accepted : RecordLayout.layout fields = some result) {first second : Fin result.entries.length}
    (different : first ≠ second) :
    (fieldSpan accepted first).separate (fieldSpan accepted second) := by
  have differentValue : first.val ≠ second.val := fun same => different (Fin.ext same)
  have ordered := (RecordLayout.layout_bounds (Nat.zero_le 256) accepted).2.2.2.2
  have pair := List.pairwise_iff_getElem.mp ordered
  unfold Span.separate
  rw [field_offset, field_offset]
  rcases Nat.lt_or_gt_of_ne differentValue with firstEarlier | secondEarlier
  · exact .inl (pair _ _ first.isLt second.isLt firstEarlier)
  · exact .inr (pair _ _ second.isLt first.isLt secondEarlier)

structure ScalarRef (capacity : Nat) (width : Width) where
  span : Span capacity
  widthExact : span.count = scalarWords width

def ScalarRef.within (outer : Span capacity) (inner : ScalarRef childWords width)
    (fits : childWords ≤ outer.count) : ScalarRef capacity width :=
  ⟨outer.nest inner.span fits, inner.widthExact⟩

/-- A resolved scalar projection. This selects the width of the effective
type, including thin scalar representations, rather than the declared type. -/
def scalarField {fields : List Field} {result : Layout}
    (accepted : RecordLayout.layout fields = some result) (index : Fin result.entries.length)
    {effective : Word} (scalar : (entryAt result index).field.repr = .scalar effective) :
    ScalarRef result.words (scalarKind effective) :=
  ⟨fieldSpan accepted index, by
    change (entryAt result index).field.width = scalarWords (scalarKind effective)
    simp [Field.width, scalar, RecordLayout.Representation.width, scalarKind_words]⟩

/-- The child's layout has the width recorded by the parent's flattened
field. The projected address is the sum of the two decoded offsets. -/
def nestedScalar {parentFields childFields : List Field} {parent child : Layout}
    (parentOk : RecordLayout.layout parentFields = some parent)
    (childOk : RecordLayout.layout childFields = some child)
    (outer : Fin parent.entries.length) (inner : Fin child.entries.length)
    {effective : Word} {snapshots : Bool}
    (flattened : (entryAt parent outer).field.repr = .flattened child.words snapshots)
    (scalar : (entryAt child inner).field.repr = .scalar effective) :
    ScalarRef parent.words (scalarKind effective) :=
  (scalarField childOk inner scalar).within (fieldSpan parentOk outer) (by
    change child.words ≤ (entryAt parent outer).field.width
    simp [Field.width, flattened, RecordLayout.Representation.width])

theorem nested_offset {parentFields childFields : List Field} {parent child : Layout}
    (parentOk : RecordLayout.layout parentFields = some parent)
    (childOk : RecordLayout.layout childFields = some child)
    (outer : Fin parent.entries.length) (inner : Fin child.entries.length)
    {effective : Word} {snapshots : Bool}
    (flattened : (entryAt parent outer).field.repr = .flattened child.words snapshots)
    (scalar : (entryAt child inner).field.repr = .scalar effective) :
    (nestedScalar parentOk childOk outer inner flattened scalar).span.offset =
      (entryAt parent outer).offset + (entryAt child inner).offset := by
  change (fieldSpan parentOk outer).offset + (fieldSpan childOk inner).offset = _
  rw [field_offset, field_offset]

def ScalarRef.load (reference : ScalarRef capacity width) (memory : Memory) (base : Nat) : Value width :=
  readInline memory (reference.span.address base) width

def ScalarRef.store (reference : ScalarRef capacity width) (memory : Memory) (base : Nat)
    (value : Value width) : Memory := writeInline memory (reference.span.address base) width value

/-- This includes the second word of a wide field and all of its bytes. -/
theorem ScalarRef.byte_in_backing (reference : ScalarRef capacity width) (base : Nat)
    {byte : Nat} (inside : byte < width.bytes) :
    base ≤ reference.span.address base + byte ∧
      reference.span.address base + byte < base + 4 * capacity := by
  have extent := reference.span.fits
  rw [scalar_bytes, ← reference.widthExact] at inside
  unfold Span.address
  omega

/-- The U32 slot arithmetic used by the checked tape is exact on the scalar's
first slot and on the second slot for a wide scalar. -/
theorem ScalarRef.word_index (reference : ScalarRef capacity width) (bounded : capacity ≤ 256)
    {index : Nat} (inside : index < scalarWords width) :
    (BitVec.ofNat 32 reference.span.offset + BitVec.ofNat 32 index).toNat =
      reference.span.offset + index ∧ reference.span.offset + index < capacity := by
  have extent := reference.span.fits
  have same := reference.widthExact
  refine ⟨(RecordLayout.wordStep_exact (by omega) (by omega)).1, by omega⟩

theorem ScalarRef.reload (reference : ScalarRef capacity width) (memory : Memory) (base : Nat)
    (value : Value width) : reference.load (reference.store memory base value) base = value :=
  read_after_write memory (reference.span.address base) width value

theorem ScalarRef.store_preserves_span (writer : ScalarRef capacity width)
    (other : Span capacity) (memory : Memory) (base : Nat) (value : Value width)
    (apart : other.separate writer.span) {byte : Nat} (inside : byte < 4 * other.count) :
    writer.store memory base value (other.address base + byte) = memory (other.address base + byte) := by
  unfold ScalarRef.store
  apply write_outside
  rw [scalar_bytes, ← writer.widthExact]
  unfold Span.address Span.separate at *
  omega

theorem ScalarRef.load_after_other_store (reader : ScalarRef capacity reading)
    (writer : ScalarRef capacity writing) (memory : Memory) (base : Nat) (value : Value writing)
    (apart : reader.span.separate writer.span) :
    reader.load (writer.store memory base value) base = reader.load memory base := by
  unfold ScalarRef.load
  apply read_congr
  intro byte inside
  rw [scalar_bytes, ← reader.widthExact] at inside
  exact writer.store_preserves_span reader.span memory base value apart inside

theorem different_scalar_fields {fields : List Field} {result : Layout}
    (accepted : RecordLayout.layout fields = some result) {first second : Fin result.entries.length}
    (different : first ≠ second) {readType writeType : Word}
    (reading : (entryAt result first).field.repr = .scalar readType)
    (writing : (entryAt result second).field.repr = .scalar writeType)
    (memory : Memory) (base : Nat) (value : Value (scalarKind writeType)) :
    let reader := scalarField accepted first reading
    let writer := scalarField accepted second writing
    reader.load (writer.store memory base value) base = reader.load memory base :=
  ScalarRef.load_after_other_store _ _ memory base value (field_separate accepted different)

/-- The backing memory effect after a checked op 47 region copy. Source and
destination can overlap because the portable move has snapshot semantics. -/
def copySpan (memory : Memory) (sourceBase targetBase : Nat)
    (source : Span sourceCapacity) (target : Span targetCapacity)
    (_sameWidth : source.count = target.count) : Memory :=
  RegionCopy.portableMove memory (source.address sourceBase) (target.address targetBase) (4 * target.count)

theorem copied_nested_scalar (memory : Memory) (sourceBase targetBase : Nat)
    (source : Span sourceCapacity) (target : Span targetCapacity)
    (sameWidth : source.count = target.count) (reader : ScalarRef childWords width)
    (sourceFits : childWords ≤ source.count) (targetFits : childWords ≤ target.count) :
    (reader.within target targetFits).load (copySpan memory sourceBase targetBase source target sameWidth)
        targetBase = (reader.within source sourceFits).load memory sourceBase := by
  unfold ScalarRef.load
  apply read_congr
  unfold copySpan
  rw [RegionCopy.portableMove_sound]
  intro byte inside
  have room := reader.span.fits
  rw [scalar_bytes, ← reader.widthExact] at inside
  have bound : 4 * reader.span.offset + byte < 4 * target.count := by omega
  have copied := ReferenceStorage.copyPrefix_preserves memory
    (source.address sourceBase) (target.address targetBase) (4 * target.count) _ bound
  simpa only [Span.address, ScalarRef.within, Span.nest, Nat.mul_add, Nat.add_assoc] using copied

theorem copy_preserves_span (memory : Memory) (sourceBase targetBase : Nat)
    (source : Span sourceCapacity) (target other : Span targetCapacity)
    (sameWidth : source.count = target.count) (apart : other.separate target)
    {byte : Nat} (inside : byte < 4 * other.count) :
    copySpan memory sourceBase targetBase source target sameWidth (other.address targetBase + byte) =
      memory (other.address targetBase + byte) := by
  rw [copySpan, RegionCopy.portableMove_sound]
  apply RegionCopy.snapshot_outside
  unfold Span.address Span.separate at *
  omega

end Dewdrop.RecordStorage
