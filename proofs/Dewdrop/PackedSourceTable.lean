import Dewdrop.PackedSourceName

/-!
# Declaration offsets and immutable packed names

The ordinary-symbol path of index_symbols in self_host/40_driver/module.dew walks
23-word declaration rows starting at word 2. The declaration ordinal
selects one U32 offset word after the two hash words per table bucket.
For a nonempty spelling of at most 64 bytes, it writes the current module
length to that offset word, appends the rounded zeroed word reservation,
and copies the spelling into the reservation. Empty, long, and special
entry names leave their zero offset untouched.

The model uses absolute backing addresses and logical word indices.
The allocator supplies a live U32 whole-array borrow and readable mapped
spans, copies the initialized logical prefix when relocation is needed,
and zeroes the appended word range. The source buffers and module backing
are disjoint. Source bytes are immutable, and the module does not relocate
while the packer's checked pointer is borrowed. Hash-table insertion and
other metadata writes before the offset table are separately framed.
-/

namespace Dewdrop.PackedSourceTable

open SourceWindow (Corpus Word Buffer State Reply)
open SourceNameHash (immutableByte immutableSpan)
open PackedSourceName (ModuleWords packedWordCount)

def row (ordinal : Nat) : Nat := 2 + 23 * ordinal

def ordinal (row : Nat) : Nat := (row - 2) / 23

theorem ordinal_at_row (index : Nat) : ordinal (row index) = index := by
  unfold ordinal row
  omega

theorem row_step (index : Nat) : row index + 23 = row (index + 1) := by
  unfold row
  omega

theorem rows_fit {index count : Nat} (within : index < count) :
    row index + 23 ≤ row count := by
  unfold row
  omega

def indexBase (hashBase capacity : Nat) : Nat := hashBase + 2 * capacity

def offsetSlot (hashBase capacity index : Nat) : Nat := indexBase hashBase capacity + index

theorem offsetSlots_unique {hashBase capacity left right : Nat}
    (same : offsetSlot hashBase capacity left = offsetSlot hashBase capacity right) : left = right := by
  unfold offsetSlot at same
  omega

theorem offsetSlot_from_row (hashBase capacity index : Nat) :
    offsetSlot hashBase capacity (ordinal (row index)) = offsetSlot hashBase capacity index := by
  rw [ordinal_at_row]

/-- The capped builder and probe use the same U32 row-to-slot calculation.
The representability assumptions are the allocated table's extent. -/
theorem offsetSlot_word_exact {hashBase capacity index : Nat}
    (rowFits : row index < 2^32) (slotFits : offsetSlot hashBase capacity index < 2^32) :
    let packedOffsets := BitVec.ofNat 32 hashBase + (BitVec.ofNat 32 capacity <<< (1 : Nat))
    let declaration := BitVec.ofNat 32 (row index)
    (packedOffsets + ((declaration - 2#32) / 23#32)).toNat =
      offsetSlot hashBase capacity index := by
  have tableFits : hashBase + 2 * capacity + index < 2^32 := slotFits
  have rowSub : (BitVec.ofNat 32 (row index) - 2#32).toNat = 23 * index := by
    rw [BitVec.toNat_sub]
    have rowNat : (BitVec.ofNat 32 (row index)).toNat = row index := Nat.mod_eq_of_lt rowFits
    rw [rowNat]
    change ((2^32 - 2 + row index) % 2^32) = _
    unfold row at *
    omega
  have indexNat : ((BitVec.ofNat 32 (row index) - 2#32) / 23#32).toNat = index := by
    rw [BitVec.toNat_udiv, rowSub]
    change 23 * index / 23 = index
    omega
  have offsetNat :
      (BitVec.ofNat 32 hashBase + (BitVec.ofNat 32 capacity <<< (1 : Nat))).toNat =
        indexBase hashBase capacity := by
    rw [BitVec.toNat_add, BitVec.toNat_shiftLeft, Nat.shiftLeft_eq]
    change (hashBase % 2^32 + (capacity % 2^32 * 2) % 2^32) % 2^32 = _
    rw [Nat.mod_eq_of_lt (by omega : hashBase < 2^32),
      Nat.mod_eq_of_lt (by omega : capacity < 2^32),
      Nat.mod_eq_of_lt (by omega : capacity * 2 < 2^32),
      Nat.mod_eq_of_lt (by omega : hashBase + capacity * 2 < 2^32)]
    unfold indexBase
    omega
  dsimp only
  rw [BitVec.toNat_add, offsetNat, indexNat]
  exact Nat.mod_eq_of_lt slotFits

structure Decl where
  first : Word
  stop : Word
  special : Bool

def Decl.count (decl : Decl) : Word := decl.stop - decl.first

def Decl.Eligible (decl : Decl) : Prop :=
  decl.special = false ∧ 0 < decl.count.toNat ∧ decl.count.toNat ≤ 64

instance (decl : Decl) : Decidable decl.Eligible := by unfold Decl.Eligible; infer_instance

def Decl.Valid (decl : Decl) (sources : Corpus) : Prop :=
  decl.first ≤ decl.stop ∧ decl.stop.toNat ≤ sources.lastStop

theorem Decl.span_fits {decl : Decl} {sources : Corpus} (valid : decl.Valid sources) :
    decl.first.toNat + decl.count.toNat ≤ sources.lastStop := by
  have before : decl.first.toNat ≤ decl.stop.toNat := valid.1
  have lo := decl.first.isLt
  have hi := decl.stop.isLt
  have stop := valid.2
  rw [Decl.count, BitVec.toNat_sub]
  omega

structure Image where
  base : Nat
  words : Nat
  memory : Buffer

def Image.byteAt (image : Image) (offset : Nat) : UInt8 :=
  image.memory (image.base + offset)

def Image.wordAt (image : Image) (word : Nat) : Word :=
  BitVec.ofNat 32 (SourceNameEqual.loadLE image.byteAt (4 * word) 4)

def Image.view (image : Image) : ModuleWords :=
  ⟨image.base, BitVec.ofNat 32 image.words, true⟩

theorem Image.view_length {image : Image} (fits : image.words < 2^32) :
    image.view.length.toNat = image.words := Nat.mod_eq_of_lt fits

def Image.spelling (image : Image) (word : Nat) : Buffer :=
  fun i => image.byteAt (4 * word + i)

def wordBytes (word : Word) : Buffer :=
  fun i => UInt8.ofNat (word.toNat / 256^i)

private theorem wordBytes_load (word : Word) : SourceNameEqual.loadLE (wordBytes word) 0 4 = word.toNat := by
  have fits := word.isLt
  simp only [SourceNameEqual.loadLE, wordBytes, Nat.zero_add, Nat.one_add,
    Nat.pow_zero, Nat.pow_one, Nat.div_one]
  change word.toNat % 256 + 256 * (word.toNat / 256 % 256 + 256 *
    (word.toNat / 65536 % 256 + 256 * (word.toNat / 16777216 % 256 + 256 * 0))) = word.toNat
  omega

def writeWord (image : Image) (index : Nat) (value : Word) : Image :=
  { image with memory := SourceWindow.writeRange image.memory (image.base + 4 * index) 4 (wordBytes value) }

private theorem writeWord_bytes_eq (image : Image) (index : Nat) (value : Word) (byte : Nat)
    (inWord : byte < 4) : (writeWord image index value).byteAt (4 * index + byte) = wordBytes value byte := by
  have written : image.base + 4 * index ≤ image.base + (4 * index + byte) ∧
      image.base + (4 * index + byte) < image.base + 4 * index + 4 := by omega
  have atByte : image.base + (4 * index + byte) - (image.base + 4 * index) = byte := by omega
  simp [Image.byteAt, writeWord, SourceWindow.writeRange, written, atByte]

theorem writeWord_read_same (image : Image) (index : Nat) (value : Word) :
    (writeWord image index value).wordAt index = value := by
  have bits := (SourceNameEqual.loadLE_eq_iff (writeWord image index value).byteAt
    (wordBytes value) (4 * index) 0 4).mpr (by
      intro i valid
      simpa only [Nat.zero_add] using writeWord_bytes_eq image index value i valid)
  rw [Image.wordAt, bits, wordBytes_load]
  exact BitVec.eq_of_toNat_eq (Nat.mod_eq_of_lt value.isLt)

theorem writeWord_byte_unchanged {image : Image} {index offset : Nat} (value : Word)
    (outside : offset < 4 * index ∨ 4 * index + 4 ≤ offset) :
    (writeWord image index value).byteAt offset = image.byteAt offset := by
  have notWritten : ¬(image.base + 4 * index ≤ image.base + offset ∧
      image.base + offset < image.base + 4 * index + 4) := by omega
  unfold Image.byteAt writeWord SourceWindow.writeRange
  dsimp only
  rw [ite_eq_right notWritten]

theorem writeWord_other_word {image : Image} {index other : Nat} (value : Word)
    (separate : other ≠ index) : (writeWord image index value).wordAt other = image.wordAt other := by
  have bits := (SourceNameEqual.loadLE_eq_iff
    (writeWord image index value).byteAt image.byteAt (4 * other) (4 * other) 4).mpr (by
      intro i valid
      exact writeWord_byte_unchanged value (by omega))
  simp only [Image.wordAt, bits]

/-- Contract of successful append_zero_words for a word-backed module.
The new base is unrestricted. The old logical bytes survive and every
new byte in the reservation starts at zero. -/
structure Appended (before after : Image) (words : Nat) : Prop where
  length : after.words = before.words + words
  wordFits : after.words < 2^32
  copied : ∀ i, i < 4 * before.words → after.byteAt i = before.byteAt i
  cleared : ∀ i, 4 * before.words ≤ i → i < 4 * after.words → after.byteAt i = 0

theorem Appended.old_word {before after : Image} {words index : Nat}
    (grew : Appended before after words) (active : index < before.words) :
    after.wordAt index = before.wordAt index := by
  have equal := (SourceNameEqual.loadLE_eq_iff after.byteAt before.byteAt
    (4 * index) (4 * index) 4).mpr (fun i valid => grew.copied _ (by omega))
  simp only [Image.wordAt, equal]

theorem Appended.new_word_zero {before after : Image} {words index : Nat}
    (grew : Appended before after words) (fresh : before.words ≤ index) (within : index < after.words) :
    after.wordAt index = 0 := by
  have equal := (SourceNameEqual.loadLE_eq_iff after.byteAt (fun _ => 0)
    (4 * index) 0 4).mpr (fun i valid => grew.cleared _ (by omega) (by omega))
  rw [Image.wordAt, equal]
  rfl

/-- Store only the source bytes that packName wrote into the reservation. -/
def commitName (image : Image) (word : Nat) (count : Word) (data : Buffer) : Image :=
  { image with memory := SourceWindow.writeRange image.memory (image.base + 4 * word) count.toNat data }

theorem commitName_copied (image : Image) (word : Nat) (count : Word) (data : Buffer)
    {offset : Nat} (inName : offset < count.toNat) :
    (commitName image word count data).spelling word offset = data offset := by
  have written : image.base + 4 * word ≤ image.base + (4 * word + offset) ∧
      image.base + (4 * word + offset) < image.base + 4 * word + count.toNat := by omega
  have atByte : image.base + (4 * word + offset) - (image.base + 4 * word) = offset := by omega
  simp [Image.spelling, Image.byteAt, commitName, SourceWindow.writeRange, written, atByte]

theorem commitName_byte_unchanged (image : Image) (word : Nat) (count : Word) (data : Buffer)
    {offset : Nat} (outside : offset < 4 * word ∨ 4 * word + count.toNat ≤ offset) :
    (commitName image word count data).byteAt offset = image.byteAt offset := by
  have notWritten : ¬(image.base + 4 * word ≤ image.base + offset ∧
      image.base + offset < image.base + 4 * word + count.toNat) := by omega
  unfold Image.byteAt commitName SourceWindow.writeRange
  dsimp only
  rw [ite_eq_right notWritten]

theorem commitName_before_word (image : Image) (word : Nat) (count : Word) (data : Buffer)
    {index : Nat} (before : index < word) :
    (commitName image word count data).wordAt index = image.wordAt index := by
  have same := (SourceNameEqual.loadLE_eq_iff (commitName image word count data).byteAt
    image.byteAt (4 * index) (4 * index) 4).mpr (fun i valid =>
      commitName_byte_unchanged image word count data (.inl (by omega)))
  simp only [Image.wordAt, same]

structure Layout where
  hashBase : Nat
  capacity : Nat
  count : Nat
  payloadStart : Nat

def Layout.tableBase (layout : Layout) : Nat := indexBase layout.hashBase layout.capacity

def Layout.slot (layout : Layout) (i : Nat) : Nat := offsetSlot layout.hashBase layout.capacity i

def Layout.Separated (layout : Layout) : Prop :=
  row layout.count + layout.capacity ≤ layout.hashBase ∧
    layout.tableBase + layout.count ≤ layout.payloadStart

theorem Layout.slot_range {layout : Layout} {index : Nat}
    (separated : layout.Separated) (inTable : index < layout.count) :
    layout.tableBase ≤ layout.slot index ∧ layout.slot index < layout.payloadStart := by
  have extent := separated.2
  change layout.tableBase ≤ layout.tableBase + index ∧
    layout.tableBase + index < layout.payloadStart
  omega

/-- The ordinary insertion writes a symbol row and two hash words below
the offset table. Its bounded bucket is relative to the declaration end. -/
theorem Layout.insertion_below_table {layout : Layout} {bucket : Nat}
    (separated : layout.Separated) (inHash : bucket < layout.capacity) :
    row layout.count + bucket < layout.tableBase ∧
      layout.hashBase + 2 * bucket + 1 < layout.tableBase := by
  have bound := separated.1
  unfold Layout.tableBase indexBase
  omega

def EntrySound (sources : Corpus) (layout : Layout) (image : Image) (i : Nat)
    (decl : Decl) : Prop :=
  if decl.Eligible then
    let word := (image.wordAt (layout.slot i)).toNat
    layout.payloadStart ≤ word ∧ word + (packedWordCount decl.count).toNat ≤ image.words ∧
      ∀ byte, byte < decl.count.toNat →
        image.spelling word byte = immutableByte sources (decl.first.toNat + byte)
  else image.wordAt (layout.slot i) = 0

structure Sound (sources : Corpus) (layout : Layout) (decls : Fin layout.count → Decl)
    (cursor : Nat) (image : Image) : Prop where
  separated : layout.Separated
  tail : layout.payloadStart ≤ image.words
  wordFits : image.words < 2^32
  cursorFits : cursor ≤ layout.count
  done : ∀ i : Fin layout.count, i.val < cursor → EntrySound sources layout image i (decls i)
  pending : ∀ i : Fin layout.count, cursor ≤ i.val → image.wordAt (layout.slot i) = 0

theorem Sound.slot_word_exact {sources : Corpus} {layout : Layout} {decls : Fin layout.count → Decl}
    {cursor : Nat} {image : Image} (sound : Sound sources layout decls cursor image)
    (i : Fin layout.count) :
    let table := BitVec.ofNat 32 layout.hashBase + (BitVec.ofNat 32 layout.capacity <<< (1 : Nat))
    let declaration := BitVec.ofNat 32 (row i)
    (table + ((declaration - 2#32) / 23#32)).toNat = layout.slot i := by
  have declTable := sound.separated.1
  have offsetTable := sound.separated.2
  have slots := layout.slot_range sound.separated i.isLt
  have rows := rows_fit i.isLt
  have length := sound.tail
  have fits := sound.wordFits
  have afterHashes : layout.hashBase ≤ layout.tableBase := by
    unfold Layout.tableBase indexBase
    omega
  exact offsetSlot_word_exact (by omega) (by change layout.slot i < 2^32; omega)

/-- Old table words and old payload bytes determine all prior entries.
The physical base may change and the logical image may grow. -/
theorem EntrySound.preserved {sources : Corpus} {layout : Layout} {before after : Image}
    {i : Nat} {decl : Decl} (sound : EntrySound sources layout before i decl)
    (slot : after.wordAt (layout.slot i) = before.wordAt (layout.slot i))
    (length : before.words ≤ after.words)
    (oldBytes : ∀ byte, 4 * layout.payloadStart ≤ byte → byte < 4 * before.words →
      after.byteAt byte = before.byteAt byte) : EntrySound sources layout after i decl := by
  unfold EntrySound at sound ⊢
  by_cases eligible : decl.Eligible
  · simp only [ite_eq_left eligible] at sound ⊢
    rw [slot]
    exact ⟨sound.1, Nat.le_trans sound.2.1 length, fun byte within => by
      have reserve := (PackedSourceName.packedWordCount_bounds decl.count).1
      have start := sound.1
      have stop := sound.2.1
      exact (oldBytes _ (by omega) (by omega)).trans (sound.2.2 byte within)⟩
  · simp only [ite_eq_right eligible] at sound ⊢
    exact slot.trans sound

/-- After zeroing the offsets, index_symbols appends the binding tables
and records their bases in metadata below the offset table. -/
inductive InitialGrowth (tableBase : Nat) (initial : Image) : Image → Prop where
  | start : InitialGrowth tableBase initial initial
  | append {before after : Image} {words : Nat} (history : InitialGrowth tableBase initial before)
      (growth : Appended before after words) : InitialGrowth tableBase initial after
  | metadata {before : Image} {word : Nat} (history : InitialGrowth tableBase initial before)
      (below : word < tableBase) (value : Word) :
      InitialGrowth tableBase initial (writeWord before word value)

theorem InitialGrowth.preserves {tableBase : Nat} {initial after : Image}
    (history : InitialGrowth tableBase initial after) (fits : initial.words < 2^32) :
    initial.words ≤ after.words ∧ after.words < 2^32 ∧
      ∀ word, tableBase ≤ word → word < initial.words → after.wordAt word = initial.wordAt word := by
  induction history with
  | start => exact ⟨Nat.le_refl _, fits, fun _ _ _ => rfl⟩
  | append _ growth ih =>
    have length := growth.length
    exact ⟨by omega, growth.wordFits, fun word lower upper =>
      (growth.old_word (Nat.lt_of_lt_of_le upper ih.1)).trans (ih.2.2 word lower upper)⟩
  | metadata _ below value ih =>
    exact ⟨ih.1, ih.2.1, fun word lower upper =>
      (writeWord_other_word value (by omega)).trans (ih.2.2 word lower upper)⟩

/-- The modeled loop begins after one zero word per declaration and the
intervening binding metadata have been appended. -/
theorem Sound.initialize {sources : Corpus} {layout : Layout} {decls : Fin layout.count → Decl}
    {before offsets initial : Image}
    (separated : layout.Separated) (base : before.words = layout.tableBase)
    (allocated : Appended before offsets layout.count)
    (bindings : InitialGrowth layout.tableBase offsets initial) (tail : initial.words = layout.payloadStart) :
    Sound sources layout decls 0 initial := by
  have preserved := bindings.preserves allocated.wordFits
  refine ⟨separated, by omega, preserved.2.1, Nat.zero_le _, by simp, ?_⟩
  intro i _
  have inOffsets : before.words ≤ layout.slot i ∧ layout.slot i < offsets.words := by
    have finish := allocated.length
    have bound := i.isLt
    change before.words ≤ layout.tableBase + i.val ∧ layout.tableBase + i.val < offsets.words
    omega
  have lower := (layout.slot_range separated i.isLt).1
  exact (preserved.2.2 _ lower inOffsets.2).trans (allocated.new_word_zero inOffsets.1 inOffsets.2)

/-- This frame permits symbol and hash table stores, including before a
skipped name. It also covers any other metadata writes below the table. -/
theorem Sound.write_before_table {sources : Corpus} {layout : Layout} {decls : Fin layout.count → Decl}
    {cursor : Nat} {image : Image} {word : Nat} (sound : Sound sources layout decls cursor image)
    (before : word < layout.tableBase) (value : Word) :
    Sound sources layout decls cursor (writeWord image word value) := by
  have slots : ∀ i : Fin layout.count,
      (writeWord image word value).wordAt (layout.slot i) = image.wordAt (layout.slot i) := by
    intro i
    have bounds := layout.slot_range sound.separated i.isLt
    exact writeWord_other_word value (by omega)
  refine ⟨sound.separated, sound.tail, sound.wordFits, sound.cursorFits, ?_, ?_⟩
  · intro i prior
    apply (sound.done i prior).preserved (slots i) (Nat.le_refl _)
    intro byte inTail _
    have separation := sound.separated.2
    exact writeWord_byte_unchanged value (.inr (by omega))
  · intro i pending
    exact (slots i).trans (sound.pending i pending)

/-- The production loop either leaves its pending word zero or stamps it
with the old logical length, appends a reservation, and writes the name.
Allocator relocation is represented by an arbitrary new base in Appended. -/
inductive Step (sources : Corpus) (layout : Layout) (i : Fin layout.count) (decl : Decl) :
    Image → Image → Prop where
  | skip (image : Image) (skipped : ¬decl.Eligible) : Step sources layout i decl image image
  | pack (before grown : Image) (copied : Buffer) (eligible : decl.Eligible)
      (grew : Appended (writeWord before (layout.slot i) (BitVec.ofNat 32 before.words))
        grown (packedWordCount decl.count).toNat)
      (exactBytes : ∀ byte, byte < decl.count.toNat →
        copied byte = immutableByte sources (decl.first.toNat + byte)) :
      Step sources layout i decl before (commitName grown before.words decl.count copied)

theorem pack_updates_offset {layout : Layout} {decl : Decl} {i : Fin layout.count}
    {before grown : Image} (copied : Buffer) (active : layout.slot i < before.words)
    (growth : Appended (writeWord before (layout.slot i) (BitVec.ofNat 32 before.words))
      grown (packedWordCount decl.count).toNat) :
    (commitName grown before.words decl.count copied).wordAt (layout.slot i) =
      BitVec.ofNat 32 before.words := by
  rw [commitName_before_word grown before.words decl.count copied active,
    growth.old_word (show layout.slot i < _ from active), writeWord_read_same]

theorem Step.preserves {sources : Corpus} {layout : Layout} {decl : Decl}
    {i : Fin layout.count} {before after : Image} (step : Step sources layout i decl before after)
    (separated : layout.Separated) (tail : layout.payloadStart ≤ before.words) :
    before.words ≤ after.words ∧
      (∀ j : Fin layout.count, j ≠ i → after.wordAt (layout.slot j) = before.wordAt (layout.slot j)) ∧
      (∀ byte, 4 * layout.payloadStart ≤ byte → byte < 4 * before.words →
        after.byteAt byte = before.byteAt byte) := by
  cases step with
  | skip _ => exact ⟨Nat.le_refl _, fun _ _ => rfl, fun _ _ _ => rfl⟩
  | pack grown copied _ grew _ =>
    let stamp := BitVec.ofNat 32 before.words
    have length : grown.words = before.words + (packedWordCount decl.count).toNat := grew.length
    refine ⟨by change before.words ≤ grown.words; omega, ?_, ?_⟩
    · intro j distinct
      have bounds := layout.slot_range separated j.isLt
      have inOld : layout.slot j < before.words := by omega
      exact (commitName_before_word grown before.words decl.count copied inOld).trans
        ((grew.old_word (show layout.slot j < (writeWord before (layout.slot i) stamp).words from inOld)).trans
          (writeWord_other_word stamp (fun same => distinct (Fin.ext (offsetSlots_unique same)))))
    · intro byte inTail old
      have bounds := layout.slot_range separated i.isLt
      exact (commitName_byte_unchanged grown before.words decl.count copied (.inl old)).trans
        ((grew.copied byte old).trans (writeWord_byte_unchanged stamp (.inr (by omega))))

theorem Step.sound {sources : Corpus} {layout : Layout} {decls : Fin layout.count → Decl}
    {i : Fin layout.count} {before after : Image} (step : Step sources layout i (decls i) before after)
    (sound : Sound sources layout decls i.val before) :
    Sound sources layout decls (i.val + 1) after := by
  obtain ⟨lengthMono, other, oldBytes⟩ := step.preserves sound.separated sound.tail
  cases step with
  | skip skipped =>
    refine ⟨sound.separated, sound.tail, sound.wordFits, i.isLt, ?_, ?_⟩
    · intro j done
      by_cases same : j = i
      · subst j
        unfold EntrySound
        rw [ite_eq_right skipped]
        exact sound.pending i (Nat.le_refl _)
      · have distinct : j.val ≠ i.val := fun sameVal => same (Fin.ext sameVal)
        exact sound.done j (by omega)
    · intro j pending
      exact sound.pending j (by omega)
  | pack grown copied eligible grew exactBytes =>
    let decl := decls i
    let result := commitName grown before.words decl.count copied
    have stampExact : (BitVec.ofNat 32 before.words).toNat = before.words := Nat.mod_eq_of_lt sound.wordFits
    have length : grown.words = before.words + (packedWordCount decl.count).toNat := grew.length
    have ownSlot : result.wordAt (layout.slot i) = BitVec.ofNat 32 before.words := by
      have bounds := layout.slot_range sound.separated i.isLt
      have tail := sound.tail
      exact pack_updates_offset copied (by omega) grew
    refine ⟨sound.separated, Nat.le_trans sound.tail lengthMono, grew.wordFits, i.isLt, ?_, ?_⟩
    · intro j done
      by_cases same : j = i
      · subst j
        change EntrySound sources layout result i decl
        unfold EntrySound
        rw [ite_eq_left eligible, ownSlot, stampExact]
        exact ⟨sound.tail, by change _ ≤ grown.words; omega, fun byte within =>
          (commitName_copied grown before.words decl.count copied within).trans (exactBytes byte within)⟩
      · have distinct : j.val ≠ i.val := fun sameVal => same (Fin.ext sameVal)
        exact (sound.done j (by omega)).preserved (other j same) lengthMono oldBytes
    · intro j pending
      have distinct : j ≠ i := by
        intro same
        subst j
        omega
      exact (other j distinct).trans (sound.pending j (by omega))

/-- Finite successful index construction, with framed metadata writes
permitted between declarations. The duplicate-diagnostic exit is outside
the successful continuation modeled here. -/
inductive Build (sources : Corpus) (layout : Layout) (decls : Fin layout.count → Decl) :
    Nat → Image → Prop where
  | initial {image : Image} (sound : Sound sources layout decls 0 image) : Build sources layout decls 0 image
  | metadata {cursor : Nat} {image : Image} {word : Nat} (history : Build sources layout decls cursor image)
      (before : word < layout.tableBase) (value : Word) :
      Build sources layout decls cursor (writeWord image word value)
  | next {before after : Image} {i : Fin layout.count}
      (history : Build sources layout decls i.val before) (step : Step sources layout i (decls i) before after) :
      Build sources layout decls (i.val + 1) after

theorem Build.sound {sources : Corpus} {layout : Layout} {decls : Fin layout.count → Decl}
    {cursor : Nat} {image : Image} (history : Build sources layout decls cursor image) :
    Sound sources layout decls cursor image := by
  induction history with
  | initial sound => exact sound
  | metadata _ before value ih => exact ih.write_before_table before value
  | next _ step ih => exact step.sound ih

theorem Build.finished {sources : Corpus} {layout : Layout} {decls : Fin layout.count → Decl}
    {image : Image} (history : Build sources layout decls layout.count image) :
    ∀ i : Fin layout.count, EntrySound sources layout image i (decls i) :=
  fun i => history.sound.done i i.isLt

/-- The production caller reserves (bytes+3)>>2 words at the length it
stamps in the offset table. The modeled driver fills exactly that name
prefix in the freshly mapped image. -/
theorem Step.from_packName {sources : Corpus} {layout : Layout} {i : Fin layout.count}
    {decl : Decl} {before grown : Image} {windows : State} {replies : List Reply}
    (eligible : decl.Eligible) (oldFits : before.words < 2^32)
    (growth : Appended (writeWord before (layout.slot i) (BitVec.ofNat 32 before.words))
      grown (((decl.count + 3#32) >>> (2 : Nat)).toNat))
    (valid : decl.Valid sources)
    (ready : PackedSourceName.ScanPlan sources decl.first.toNat decl.count.toNat
      (fun _ _ => true) 0 windows replies)
    (wellFormed : sources.WellFormed) (windowSound : windows.Sound sources) :
    ∃ result, PackedSourceName.packName sources grown.view (BitVec.ofNat 32 before.words)
        decl.first decl.count windows replies (grown.spelling before.words) = some result ∧
      result.windows.Sound sources ∧
      Step sources layout i decl before (commitName grown before.words decl.count result.data) ∧
      (∀ byte, decl.count.toNat ≤ byte →
        result.data byte = grown.spelling before.words byte) := by
  rw [PackedSourceName.capped_reservation_agrees eligible.2.2] at growth
  have oldLength : (BitVec.ofNat 32 before.words).toNat = before.words := Nat.mod_eq_of_lt oldFits
  have newLength := Image.view_length growth.wordFits
  have reserved : (BitVec.ofNat 32 before.words).toNat + (packedWordCount decl.count).toNat ≤
      grown.view.length.toNat := by
    rw [oldLength, newLength]
    exact Nat.le_of_eq growth.length.symm
  obtain ⟨result, ran, finalSound, bytes, padding⟩ :=
    PackedSourceName.packName_exact (PackedSourceName.checkedView_reserved rfl reserved)
      ready wellFormed windowSound (Decl.span_fits valid)
  exact ⟨result, ran, finalSound, .pack before grown result.data eligible growth bytes, padding⟩

theorem Sound.reopen {sources : Corpus} {layout : Layout} {decls : Fin layout.count → Decl}
    {cursor : Nat} {image : Image} {i : Fin layout.count} (sound : Sound sources layout decls cursor image)
    (processed : i.val < cursor) (eligible : (decls i).Eligible) :
    let offset := image.wordAt (layout.slot i)
    PackedSourceName.checkedView image.view offset (decls i).count =
      some (PackedSourceName.wordAddress image.view offset) ∧
      ∀ byte, byte < (decls i).count.toNat → image.spelling offset.toNat byte =
        immutableByte sources ((decls i).first.toNat + byte) := by
  have entry := sound.done i processed
  rw [EntrySound, ite_eq_left eligible] at entry
  have length := Image.view_length sound.wordFits
  exact ⟨PackedSourceName.checkedView_reserved rfl (by rw [length]; exact entry.2.1), entry.2.2⟩

theorem Sound.reopen_address {sources : Corpus} {layout : Layout} {decls : Fin layout.count → Decl}
    {cursor addressWidth : Nat} {image : Image} {i : Fin layout.count}
    (sound : Sound sources layout decls cursor image) (processed : i.val < cursor)
    (eligible : (decls i).Eligible) (mapped : image.base + 4 * image.words ≤ 2^addressWidth)
    (widthFits : addressWidth ≤ 64) :
    let offset := image.wordAt (layout.slot i)
    image.base + 4 * offset.toNat + (decls i).count.toNat ≤ 2^addressWidth ∧
      ((PackedSourceName.wordAddress image.view offset).setWidth addressWidth).toNat =
        image.base + 4 * offset.toNat := by
  have reopened := sound.reopen processed eligible
  exact PackedSourceName.checkedView_address reopened.1 eligible.2.1
    (by change image.base + 4 * image.view.length.toNat ≤ _; rwa [Image.view_length sound.wordFits]) widthFits

theorem Sound.skipped_offset {sources : Corpus} {layout : Layout} {decls : Fin layout.count → Decl}
    {cursor : Nat} {image : Image} {i : Fin layout.count} (sound : Sound sources layout decls cursor image)
    (skipped : (decls i).special = true ∨ (decls i).count = 0 ∨ 64 < (decls i).count.toNat) :
    image.wordAt (layout.slot i) = 0 := by
  by_cases already : i.val < cursor
  · have noPack : ¬(decls i).Eligible := by
      intro eligible
      rcases skipped with special | empty | long
      · have ordinary := eligible.1
        rw [special] at ordinary
        cases ordinary
      · have positive := eligible.2.1
        rw [empty] at positive
        exact (show ¬0 < (0 : Word).toNat from by decide) positive
      · have bounded := eligible.2.2
        omega
    have entry := sound.done i already
    simpa only [EntrySound, ite_eq_right noPack] using entry
  · exact sound.pending i (by omega)

/-- A processed ordinary declaration can be compared through its actual
offset slot. The short path reads the preserved prefix, and the long path
uses exact source comparison without consulting packed storage. -/
theorem Sound.probe_exact {sources : Corpus} {layout : Layout} {decls : Fin layout.count → Decl}
    {cursor : Nat} {image : Image} {i : Fin layout.count} {query queryStop : Word}
    {windows : State} {replies : List Reply}
    (table : Sound sources layout decls cursor image) (processed : i.val < cursor)
    (ordinary : (decls i).special = false) (valid : (decls i).Valid sources)
    (queryOrdered : query ≤ queryStop) (queryFits : queryStop.toNat ≤ sources.lastStop)
    (wellFormed : sources.WellFormed) (windowSound : windows.Sound sources)
    (longReady : queryStop - query = (decls i).count → 64 < (decls i).count.toNat →
      SourceNameEqual.SpanPlan sources query.toNat (decls i).first.toNat (decls i).count.toNat 0 windows replies)
    (shortReady : queryStop - query = (decls i).count → (decls i).count ≠ 0 →
      query ≠ (decls i).first → (decls i).count.toNat ≤ 64 →
      PackedSourceName.CompareReady sources query (decls i).count
        (image.spelling (image.wordAt (layout.slot i)).toNat) windows replies) :
    ∃ result, PackedSourceName.cappedNameEqual sources image.view (image.wordAt (layout.slot i))
      query queryStop (decls i).first (decls i).stop windows replies
      (image.spelling (image.wordAt (layout.slot i)).toNat) = some result ∧
      result.state.Sound sources ∧
      (result.equal = true ↔
        immutableSpan sources query.toNat queryStop.toNat =
          immutableSpan sources (decls i).first.toNat (decls i).stop.toNat) := by
  apply PackedSourceName.cappedNameEqual_exact _ wellFormed windowSound queryOrdered valid.1 queryFits valid.2
  refine ⟨longReady, ?_⟩
  intro same nonzero distinct capped
  have positive : 0 < (decls i).count.toNat := by
    rcases Nat.eq_zero_or_pos (decls i).count.toNat with zero | positive
    · exact False.elim (nonzero (BitVec.eq_of_toNat_eq zero))
    · exact positive
  have reopened := table.reopen (i := i) processed ⟨ordinary, positive, capped⟩
  exact ⟨_, reopened.1, shortReady same nonzero distinct capped, reopened.2⟩

end Dewdrop.PackedSourceTable
