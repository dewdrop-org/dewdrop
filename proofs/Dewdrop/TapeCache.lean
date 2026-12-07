import Dewdrop.TapeSpecial

/-!
# Retained tape cache framing

The portable cache ABI is ds_compiler_save_tape/load_tape in
runtime/driver/tape.dew. The x86 compiler hot path has the same three
U32 header fields and publishes the same word extent. Its reservation
guard admits only worst-case payloads representable in the byte field.
The portable writer checks the actual encoded byte count.

The checked runtime supplies live word-backed borrows, separate input
and output storage, and successful growth that preserves the initialized
logical prefix across relocation. Capacity and mapped absolute addresses
are explicit contracts. A retained body has a live offset until its last
reader. Native and Wasm emission may reuse storage after that point.

The framing model accepts a successful row decoder contract. The per-row
semantics, including canonicalized parser metadata, belong to the row
codec. Recovery still requires provenance that the offset identifies a
live saved record.
-/

namespace Dewdrop.TapeCache

open TapePacking (storeBytes loadBytes)

abbrev Bytes := List Nat
abbrev Memory := Nat → Nat

def u32Limit : Nat := 2^32
def headerWords : Nat := 3
def strideWords : Nat := 7
def cacheWords (bytes : Nat) : Nat := 3 + (bytes + 3) / 4
def padding (bytes : Nat) : Nat := 4 * ((bytes + 3) / 4) - bytes
def worstBytes (count : Nat) : Nat := 31 * (count / strideWords)

theorem cacheWords_exact (bytes : Nat) : 4 * cacheWords bytes = 12 + bytes + padding bytes := by
  unfold cacheWords padding
  omega

theorem padding_bounds (bytes : Nat) : padding bytes < 4 := by
  unfold padding
  omega

theorem cacheWords_mono {left right : Nat} (le : left ≤ right) : cacheWords left ≤ cacheWords right := by
  unfold cacheWords
  omega

theorem cacheWords_fits {bytes : Nat} (fits : bytes < u32Limit) : cacheWords bytes < u32Limit := by
  unfold cacheWords u32Limit at *
  omega

theorem cacheWords_machine {bytes : BitVec 64} (fits : bytes.toNat < u32Limit) :
    (3#64 + ((bytes + 3#64) >>> (2 : Nat))).toNat = cacheWords bytes.toNat := by
  rw [BitVec.toNat_add, BitVec.toNat_ushiftRight, Nat.shiftRight_eq_div_pow, BitVec.toNat_add]
  change (3 + (bytes.toNat + 3) % 2^64 / 4) % 2^64 = _
  unfold cacheWords u32Limit at *
  rw [Nat.mod_eq_of_lt (by omega : bytes.toNat + 3 < 2^64),
    Nat.mod_eq_of_lt (by omega)]

/-- The x86 MOVL comparison succeeds exactly when the worst-case
reservation has no high bits, before it acquires raw backing addresses. -/
theorem fast_save_guard {count : Nat} (countFits : count < u32Limit) :
    ((BitVec.ofNat 64 (worstBytes count)).setWidth 32).setWidth 64 =
      BitVec.ofNat 64 (worstBytes count) ↔ worstBytes count < u32Limit := by
  have mulFits : worstBytes count < 2^64 := by
    unfold worstBytes strideWords u32Limit at *
    omega
  rw [← BitVec.toNat_inj, BitVec.toNat_setWidth, BitVec.toNat_setWidth, BitVec.toNat_ofNat,
    Nat.mod_eq_of_lt mulFits]
  unfold u32Limit
  rw [Nat.mod_eq_of_lt (Nat.lt_trans (Nat.mod_lt _ (by decide : 0 < 2^32)) (by decide : 2^32 < 2^64))]
  constructor
  · intro same
    rw [← same]
    exact Nat.mod_lt _ (by decide)
  · exact Nat.mod_eq_of_lt

theorem fast_payload_fits {count bytes : Nat} (countFits : count < u32Limit)
    (guard : ((BitVec.ofNat 64 (worstBytes count)).setWidth 32).setWidth 64 =
      BitVec.ofNat 64 (worstBytes count)) (written : bytes ≤ worstBytes count) :
    bytes < u32Limit :=
  Nat.lt_of_le_of_lt written ((fast_save_guard countFits).mp guard)

/-- After the assembly has checked that seven times the reciprocal
quotient reconstructs the input count, IMUL takes the actual row count. -/
theorem fast_save_guard_after_row_check {count : Nat} (countFits : count < u32Limit)
    (rowCheck : 7 * TapeSpecial.div7Magic count = count) :
    ((BitVec.ofNat 64 (31 * TapeSpecial.div7Magic count)).setWidth 32).setWidth 64 =
      BitVec.ofNat 64 (31 * TapeSpecial.div7Magic count) ↔ worstBytes count < u32Limit := by
  have quotient : TapeSpecial.div7Magic count = count / 7 := by omega
  rw [quotient]
  exact fast_save_guard countFits

/-- A word reservation can fit even though its byte reservation exceeds
the header field. This arithmetic example involves no allocated memory. -/
theorem word_capacity_alone : ∃ count, count < u32Limit ∧
    cacheWords (worstBytes count) < u32Limit ∧ u32Limit ≤ worstBytes count := by
  refine ⟨7 * 150000000, ?_, ?_, ?_⟩ <;> decide

def read (memory : Memory) (start length : Nat) : Bytes :=
  (List.range length).map fun i => memory (start + i)

def write (memory : Memory) (start : Nat) (bytes : Bytes) : Memory :=
  fun i => if i < start then memory i else (bytes[i - start]?).getD (memory i)

theorem read_length (memory : Memory) (start length : Nat) :
    (read memory start length).length = length := by
  simp [read]

theorem read_at {memory : Memory} {start length i : Nat} (inside : i < length) :
    (read memory start length)[i]? = some (memory (start + i)) := by
  simp [read, List.getElem?_range inside]

theorem read_congr {left right : Memory} {start length : Nat}
    (same : ∀ i, i < length → left (start + i) = right (start + i)) :
    read left start length = read right start length := by
  ext i
  by_cases inside : i < length
  · rw [read_at inside, read_at inside, same i inside]
  · have outside : length ≤ i := by omega
    rw [List.getElem?_eq_none (by simpa only [read_length] using outside),
      List.getElem?_eq_none (by simpa only [read_length] using outside)]

theorem read_written (memory : Memory) (start : Nat) (bytes : Bytes) :
    read (write memory start bytes) start bytes.length = bytes := by
  ext i
  by_cases inside : i < bytes.length
  · rw [read_at inside, List.getElem?_eq_getElem inside]
    simp only [write, show ¬ start + i < start by omega, ite_false, Nat.add_sub_cancel_left,
      List.getElem?_eq_getElem inside, Option.getD_some]
  · have outside : bytes.length ≤ i := by omega
    rw [List.getElem?_eq_none (by simpa only [read_length] using outside), List.getElem?_eq_none outside]

theorem write_outside {memory : Memory} {start i : Nat} {bytes : Bytes}
    (outside : i < start ∨ start + bytes.length ≤ i) :
    write memory start bytes i = memory i := by
  rcases outside with before | after
  · simp [write, before]
  · have past : bytes.length ≤ i - start := by omega
    rw [write, List.getElem?_eq_none past]
    simp

theorem read_after_disjoint_write (memory : Memory) {start length writeAt : Nat} (bytes : Bytes)
    (apart : start + length ≤ writeAt ∨ writeAt + bytes.length ≤ start) :
    read (write memory writeAt bytes) start length = read memory start length := by
  apply read_congr
  intro i inside
  exact write_outside (by omega)

theorem read_prefix {memory : Memory} {start count size : Nat} (fits : count ≤ size) :
    read memory start count = (read memory start size).take count := by
  ext i
  by_cases inside : i < count
  · rw [read_at inside, List.getElem?_take, ite_eq_left inside, read_at (by omega : i < size)]
  · have outside : count ≤ i := by omega
    rw [List.getElem?_eq_none (by simpa only [read_length] using outside), List.getElem?_take, ite_eq_right inside]

theorem read_subrange {memory : Memory} {start offset count size : Nat}
    (fits : offset + count ≤ size) :
    read memory (start + offset) count = ((read memory start size).drop offset).take count := by
  ext i
  by_cases inside : i < count
  · rw [read_at inside, List.getElem?_take, ite_eq_left inside, List.getElem?_drop,
      read_at (by omega : offset + i < size)]
    simp only [Nat.add_assoc]
  · have outside : count ≤ i := by omega
    rw [List.getElem?_eq_none (by simpa only [read_length] using outside), List.getElem?_take, ite_eq_right inside]

private theorem storeBytes_length (width value : Nat) : (storeBytes width value).length = width := by
  induction width generalizing value with
  | zero => rfl
  | succ width ih => simp [storeBytes, ih]

structure Header where
  result : Nat
  count : Nat
  bytes : Nat
  deriving DecidableEq, Repr

def Header.Fits (header : Header) : Prop :=
  header.result < u32Limit ∧ header.count < u32Limit ∧ header.bytes < u32Limit

def Header.encode (header : Header) : Bytes :=
  storeBytes 4 header.result ++ storeBytes 4 header.count ++ storeBytes 4 header.bytes

def decodeHeader (data : Bytes) : Option Header := do
  let (result, tail) ← loadBytes 4 data
  let (count, tail) ← loadBytes 4 tail
  let (bytes, _) ← loadBytes 4 tail
  return ⟨result, count, bytes⟩

theorem Header.encode_length (header : Header) : header.encode.length = 12 := by
  simp [Header.encode, storeBytes_length]

theorem decodeHeader_encode {header : Header} (fits : header.Fits) :
    decodeHeader header.encode = some header := by
  rcases header with ⟨result, count, bytes⟩
  obtain ⟨resultFits, countFits, bytesFit⟩ := fits
  simp only [decodeHeader, Header.encode, List.append_assoc]
  rw [TapePacking.loadBytes_storeBytes 4 result _ resultFits]
  change (do
    let (c, tail) ← loadBytes 4 (storeBytes 4 count ++ storeBytes 4 bytes)
    let (b, _) ← loadBytes 4 tail
    pure (Header.mk result c b)) = some ⟨result, count, bytes⟩
  rw [TapePacking.loadBytes_storeBytes 4 count _ countFits]
  have last := TapePacking.loadBytes_storeBytes 4 bytes [] bytesFit
  simp only [List.append_nil] at last
  change (do
    let (b, _) ← loadBytes 4 (storeBytes 4 bytes)
    pure (Header.mk result count b)) = some ⟨result, count, bytes⟩
  rw [last]
  rfl

structure Body where
  result : Nat
  count : Nat
  payload : Bytes
  deriving DecidableEq, Repr

def Body.header (body : Body) : Header := ⟨body.result, body.count, body.payload.length⟩
def Body.words (body : Body) : Nat := cacheWords body.payload.length
def Body.wire (body : Body) : Bytes :=
  body.header.encode ++ body.payload ++ List.replicate (padding body.payload.length) 0

structure Body.Valid (body : Body) : Prop where
  headerFits : body.header.Fits
  nonempty : 0 < body.count
  aligned : body.count % 7 = 0
  upper : body.payload.length ≤ worstBytes body.count
  lower : body.count / 7 ≤ 85 * body.payload.length

theorem Body.wire_length (body : Body) : body.wire.length = 4 * body.words := by
  simp only [Body.wire, Body.words, List.length_append, Header.encode_length, List.length_replicate,
    cacheWords_exact]

theorem Body.wire_header (body : Body) : body.wire.take 12 = body.header.encode := by
  rw [Body.wire, List.append_assoc, List.take_append, Header.encode_length]
  simp [← Header.encode_length body.header]

theorem Body.wire_payload (body : Body) : (body.wire.drop 12).take body.payload.length = body.payload := by
  rw [Body.wire, List.append_assoc, ← Header.encode_length body.header, List.drop_left, List.take_left]

/-- Logical coordinates survive a successful allocator move. The physical
mapping contract supplies bytes at those coordinates for the valid view. -/
structure Image where
  slot : Nat
  words : Nat
  memory : Memory

/-- The successful reserve contract preserves the slot identity and
the initialized prefix even if the allocator returns a new base. -/
structure Image.SamePrefix (before after : Image) : Prop where
  slot : after.slot = before.slot
  words : after.words = before.words
  bytes : ∀ byte, byte < 4 * before.words → after.memory byte = before.memory byte

def append (image : Image) (words : Nat) (bytes : Bytes) : Image :=
  ⟨image.slot, image.words + words, write image.memory (4 * image.words) bytes⟩

def save (image : Image) (body : Body) : Image := append image body.words body.wire

def Header.canLoad (header : Header) (length start position : Nat) : Prop :=
  cacheWords header.bytes ≤ length - start ∧ position + header.count < u32Limit ∧
    0 < header.count ∧ header.count % 7 = 0 ∧ header.count / 7 ≤ 85 * header.bytes

instance (header : Header) (length start position : Nat) :
    Decidable (header.canLoad length start position) := by unfold Header.canLoad; infer_instance

theorem initial_check_equiv (start length : Nat) :
    (start ≤ length ∧ 3 ≤ length - start) ↔ start + 3 ≤ length := by omega

theorem output_check_equiv {position count : Nat} (positionFits : position < u32Limit) :
    count ≤ (u32Limit - 1) - position ↔ position + count < u32Limit := by
  unfold u32Limit at *
  omega

def readRecord (image : Image) (start position : Nat) : Option (Header × Bytes) :=
  if start + 3 ≤ image.words then do
    let header ← decodeHeader (read image.memory (4 * start) 12)
    if header.canLoad image.words start position then
      some (header, read image.memory (4 * start + 12) header.bytes)
    else none
  else none

theorem readRecord_bounds {image : Image} {start position : Nat} {header : Header} {payload : Bytes}
    (ok : readRecord image start position = some (header, payload)) :
    start + 3 ≤ image.words ∧ start + cacheWords header.bytes ≤ image.words ∧
      4 * start + 12 + header.bytes ≤ 4 * image.words ∧
      header.canLoad image.words start position ∧
      payload = read image.memory (4 * start + 12) header.bytes := by
  unfold readRecord at ok
  split at ok
  · rename_i within
    cases parsed : decodeHeader (read image.memory (4 * start) 12) with
    | none => simp [parsed] at ok
    | some parsedHeader =>
      rw [parsed] at ok
      change (if parsedHeader.canLoad image.words start position then
        some (parsedHeader, read image.memory (4 * start + 12) parsedHeader.bytes) else none) = _ at ok
      split at ok
      · rename_i checked
        obtain ⟨rfl, rfl⟩ := Prod.mk.inj (Option.some.inj ok)
        have fit := checked.1
        have wire := cacheWords_exact parsedHeader.bytes
        exact ⟨within, by omega, by omega, checked, rfl⟩
      · cases ok
  · cases ok

/-- At a permitted save, the worst reservation fits in U32 words. The
writer needs only the chosen payload and its final zero padding. -/
theorem save_fits {image : Image} {body : Body} (valid : body.Valid)
    (reservation : image.words + cacheWords (worstBytes body.count) < u32Limit) :
    (save image body).words < u32Limit ∧
      4 * image.words + body.wire.length ≤ 4 * (image.words + cacheWords (worstBytes body.count)) := by
  have bound := cacheWords_mono valid.upper
  rw [Body.wire_length]
  change image.words + body.words < u32Limit ∧ _
  unfold Body.words
  omega

structure RecordAt (image : Image) (start : Nat) (body : Body) : Prop where
  extent : start + body.words ≤ image.words
  exactBytes : read image.memory (4 * start) body.wire.length = body.wire

theorem save_record (image : Image) (body : Body) : RecordAt (save image body) image.words body :=
  ⟨Nat.le_refl _, read_written image.memory (4 * image.words) body.wire⟩

theorem RecordAt.reads_back {image : Image} {start : Nat} {body : Body} {position : Nat}
    (record : RecordAt image start body) (valid : body.Valid)
    (dest : position + body.count < u32Limit) :
    readRecord image start position = some (body.header, body.payload) := by
  have extent := record.extent
  unfold Body.words cacheWords at extent
  have header_room : start + 3 ≤ image.words := by omega
  have header : read image.memory (4 * start) 12 = body.header.encode := by
    rw [read_prefix (size := body.wire.length) (by rw [Body.wire_length]; unfold Body.words cacheWords; omega)]
    rw [record.exactBytes, Body.wire_header]
  have payload : read image.memory (4 * start + 12) body.payload.length = body.payload := by
    rw [read_subrange (size := body.wire.length) (by rw [Body.wire_length]; unfold Body.words; rw [cacheWords_exact]; omega)]
    rw [record.exactBytes, Body.wire_payload]
  have checks : body.header.canLoad image.words start position := by
    have words : cacheWords body.payload.length ≤ image.words - start := by
      unfold cacheWords
      omega
    exact ⟨words, dest, valid.nonempty, valid.aligned, valid.lower⟩
  rw [readRecord, ite_eq_left header_room, header, decodeHeader_encode valid.headerFits]
  change (if body.header.canLoad image.words start position then
    some (body.header, read image.memory (4 * start + 12) body.payload.length) else none) = _
  rw [ite_eq_left checks, payload]

theorem RecordAt.append {image : Image} {start : Nat} {body : Body}
    (record : RecordAt image start body) (words : Nat) (bytes : Bytes) :
    RecordAt (TapeCache.append image words bytes) start body := by
  refine ⟨Nat.le_trans record.extent (Nat.le_add_right _ _), ?_⟩
  have extent := record.extent
  rw [TapeCache.append, read_after_disjoint_write image.memory bytes (.inl (by
    rw [body.wire_length]; omega)), record.exactBytes]

theorem RecordAt.relocate {before after : Image} {start : Nat} {body : Body}
    (record : RecordAt before start body) (move : before.SamePrefix after) :
    RecordAt after start body := by
  have extent := record.extent
  refine ⟨by simpa only [move.words] using extent, ?_⟩
  calc
    read after.memory (4 * start) body.wire.length =
        read before.memory (4 * start) body.wire.length := by
      apply read_congr
      intro offset inside
      rw [body.wire_length] at inside
      exact move.bytes _ (by omega)
    _ = body.wire := record.exactBytes

def indexWord (declaration : Nat) : Nat := declaration + 11

def getWord (image : Image) (index : Nat) : Option Nat :=
  (loadBytes 4 (read image.memory (4 * index) 4)).map Prod.fst

def setWord (image : Image) (index value : Nat) : Image :=
  { image with memory := write image.memory (4 * index) (storeBytes 4 value) }

theorem getWord_set_same (image : Image) (index value : Nat) (fits : value < u32Limit) :
    getWord (setWord image index value) index = some value := by
  have readBack := read_written image.memory (4 * index) (storeBytes 4 value)
  rw [storeBytes_length] at readBack
  change (loadBytes 4 (read (write image.memory (4 * index) (storeBytes 4 value)) (4 * index) 4)).map
    Prod.fst = _
  rw [readBack]
  have decoded := TapePacking.loadBytes_storeBytes 4 value [] fits
  simp only [List.append_nil] at decoded
  rw [decoded]
  rfl

theorem getWord_set_other (image : Image) {index other : Nat} (value : Nat) (apart : index ≠ other) :
    getWord (setWord image index value) other = getWord image other := by
  have same := read_after_disjoint_write image.memory (start := 4 * other) (length := 4)
    (writeAt := 4 * index) (storeBytes 4 value) (by rw [storeBytes_length]; omega)
  unfold getWord setWord
  rw [same]

theorem getWord_append (image : Image) (words : Nat) (bytes : Bytes) {index : Nat}
    (old : index < image.words) :
    getWord (append image words bytes) index = getWord image index := by
  unfold getWord append
  rw [read_after_disjoint_write image.memory bytes (.inl (by omega))]

theorem RecordAt.setWord {image : Image} {start index : Nat} {body : Body}
    (record : RecordAt image start body) (value : Nat)
    (apart : index + 1 ≤ start ∨ start + body.words ≤ index) :
    RecordAt (TapeCache.setWord image index value) start body := by
  refine ⟨record.extent, ?_⟩
  unfold TapeCache.setWord
  rw [read_after_disjoint_write image.memory (storeBytes 4 value) (by
    rw [body.wire_length, storeBytes_length]; omega), record.exactBytes]

structure Location where
  start : Nat
  body : Body

abbrev Index := Nat → Option Location

def Index.set (index : Index) (decl : Nat) (location : Option Location) : Index :=
  fun other => if other = decl then location else index other

def Index.Sound (index : Index) (image : Image) : Prop :=
  ∀ decl location, index decl = some location →
    indexWord decl < image.words ∧ 0 < location.start ∧
    getWord image (indexWord decl) = some location.start ∧ location.body.Valid ∧
    RecordAt image location.start location.body

def publish (image : Image) (decl : Nat) (body : Body) : Image :=
  setWord (save image body) (indexWord decl) image.words

/-- Index publication can replace the same routine's earlier entry. The
field being written is separate from every other live payload, including
when declarations and payloads are interleaved in the module array. -/
theorem Index.publish {index : Index} {image : Image} (sound : index.Sound image)
    {decl : Nat} {body : Body} (valid : body.Valid) (field : indexWord decl < image.words)
    (reserve : image.words + cacheWords (worstBytes body.count) < u32Limit)
    (separate : ∀ other location, other ≠ decl → index other = some location →
      indexWord decl + 1 ≤ location.start ∨ location.start + location.body.words ≤ indexWord decl) :
    (index.set decl (some ⟨image.words, body⟩)).Sound (publish image decl body) := by
  intro other location checked
  by_cases same : other = decl
  · subst other
    have here : ⟨image.words, body⟩ = location := by simpa [Index.set] using checked
    subst location
    have positive : 0 < image.words := by omega
    have fits : image.words < u32Limit := by omega
    refine ⟨?_, positive, getWord_set_same _ _ _ fits, valid, ?_⟩
    · change indexWord decl < image.words + body.words
      omega
    · exact (save_record image body).setWord image.words (.inl (by omega))
  · have existing : index other = some location := by simpa only [Index.set, ite_eq_right same] using checked
    obtain ⟨oldField, validStart, oldIndex, validBody, oldRecord⟩ := sound other location existing
    have distinct : indexWord decl ≠ indexWord other := by
      unfold indexWord
      omega
    refine ⟨?_, validStart, ?_, validBody, ?_⟩
    · change indexWord other < image.words + body.words
      omega
    · rw [TapeCache.publish, getWord_set_other _ _ distinct, save, getWord_append _ _ _ oldField, oldIndex]
    · exact (oldRecord.append body.words body.wire).setWord image.words (separate other location same existing)

theorem Index.lookup {index : Index} {image : Image} (sound : index.Sound image)
    {decl : Nat} {location : Location} (found : index decl = some location)
    {position : Nat} (dest : position + location.body.count < u32Limit) :
    getWord image (indexWord decl) = some location.start ∧
    readRecord image location.start position = some (location.body.header, location.body.payload) := by
  obtain ⟨_, _, offset, valid, record⟩ := sound decl location found
  exact ⟨offset, record.reads_back valid dest⟩

theorem Index.retire {index : Index} {image : Image} (sound : index.Sound image) (decl : Nat) :
    (index.set decl none).Sound image := by
  intro other location selected
  by_cases same : other = decl
  · simp [Index.set, same] at selected
  · exact sound other location (by simpa [Index.set, same] using selected)

/-- Declaration metadata may be appended between saves without invalidating
already published bodies or their offset words. -/
theorem Index.appendMetadata {index : Index} {image : Image} (sound : index.Sound image)
    (words : Nat) (bytes : Bytes) : index.Sound (TapeCache.append image words bytes) := by
  intro decl location found
  obtain ⟨field, positive, stored, valid, live⟩ := sound decl location found
  exact ⟨Nat.lt_of_lt_of_le field (Nat.le_add_right _ _), positive,
    (getWord_append image words bytes field).trans stored, valid, live.append words bytes⟩

theorem Index.relocate {index : Index} {before after : Image} (sound : index.Sound before)
    (move : before.SamePrefix after) : index.Sound after := by
  intro decl location found
  obtain ⟨field, positive, stored, valid, live⟩ := sound decl location found
  have sameWord : read after.memory (4 * indexWord decl) 4 =
      read before.memory (4 * indexWord decl) 4 :=
    read_congr (fun offset inside => move.bytes _ (by omega))
  have sameOffset : getWord after (indexWord decl) = getWord before (indexWord decl) := by
    simp only [getWord, sameWord]
  exact ⟨by simpa only [move.words] using field, positive, sameOffset.trans stored,
    valid, live.relocate move⟩

theorem saved_records_separated {image : Image} {start : Nat} {before : Body}
    (record : RecordAt image start before) :
    4 * start + before.wire.length ≤ 4 * image.words := by
  rw [before.wire_length]
  have bound := record.extent
  omega

def wordBytes (words : List UInt32) : Bytes :=
  words.flatMap fun word => storeBytes 4 word.toNat

theorem wordBytes_length (words : List UInt32) : (wordBytes words).length = 4 * words.length := by
  induction words with
  | nil => rfl
  | cons head tail ih =>
    rw [wordBytes, List.flatMap_cons, List.length_append, storeBytes_length, List.length_cons]
    change 4 + (wordBytes tail).length = _
    rw [ih]
    omega

/-- The codec supplies decoded U32 words and its consumed byte count.
Raw writes during a failing attempt remain outside the published prefix. -/
abbrev Decoder := Header → Bytes → Option (List UInt32 × Nat)

structure LoadResult where
  result : Nat
  next : Nat
  output : Image

def load (decode : Decoder) (cache : Image) (start : Nat) (output : Image) : Option LoadResult :=
  if cache.slot = output.slot then none else do
    let (header, payload) ← readRecord cache start output.words
    let (words, consumed) ← decode header payload
    if words.length = header.count ∧ consumed = header.bytes then
      some ⟨header.result, start + cacheWords header.bytes, append output header.count (wordBytes words)⟩
    else none

theorem self_load_rejected (decode : Decoder) (cache output : Image) (start : Nat)
    (same : cache.slot = output.slot) : load decode cache start output = none := by
  rw [load, ite_eq_left same]

theorem short_header_rejected (image : Image) {start position : Nat}
    (short : image.words < start + 3) :
    readRecord image start position = none := by
  rw [readRecord, ite_eq_right (Nat.not_le_of_gt short)]

theorem load_reads_exact {decode : Decoder} {cache output : Image} {start : Nat}
    {body : Body} {words : List UInt32} (record : RecordAt cache start body) (valid : body.Valid)
    (separate : cache.slot ≠ output.slot) (destFits : output.words + body.count < u32Limit)
    (decoded : decode body.header body.payload = some (words, body.payload.length))
    (exactCount : words.length = body.count) :
    load decode cache start output =
      some ⟨body.result, start + body.words, append output body.count (wordBytes words)⟩ := by
  rw [load, ite_eq_right separate, record.reads_back valid destFits]
  change (do
    let (out, consumed) ← decode body.header body.payload
    if out.length = body.count ∧ consumed = body.payload.length then
      some (LoadResult.mk body.result (start + body.words) (append output body.count (wordBytes out)))
    else none) = _
  rw [decoded]
  change (if words.length = body.count ∧ body.payload.length = body.payload.length then _ else none) = _
  rw [ite_eq_left ⟨exactCount, rfl⟩]

theorem Index.load {decode : Decoder} {index : Index} {cache output : Image}
    (sound : index.Sound cache) {decl : Nat} {location : Location} (found : index decl = some location)
    {words : List UInt32} (separate : cache.slot ≠ output.slot)
    (destFits : output.words + location.body.count < u32Limit)
    (decoded : decode location.body.header location.body.payload = some (words, location.body.payload.length))
    (exactCount : words.length = location.body.count) :
    (do
      let start ← getWord cache (indexWord decl)
      load decode cache start output) =
      some ⟨location.body.result, location.start + location.body.words,
        append output location.body.count (wordBytes words)⟩ := by
  obtain ⟨_, _, offset, valid, record⟩ := sound decl location found
  rw [offset]
  exact load_reads_exact record valid separate destFits decoded exactCount

theorem load_appends_prefix (output : Image) (words : List UInt32) :
    let loaded := append output words.length (wordBytes words)
    loaded.words = output.words + words.length ∧
      (∀ i, i < 4 * output.words → loaded.memory i = output.memory i) ∧
      read loaded.memory (4 * output.words) (4 * words.length) = wordBytes words := by
  refine ⟨rfl, fun _ prior => write_outside (.inl prior), ?_⟩
  have reconstructed := read_written output.memory (4 * output.words) (wordBytes words)
  rw [wordBytes_length] at reconstructed
  exact reconstructed

/-- The U64 ABI places the result in the low U32 and the next record
index in the high U32, even when the destination tape already has words. -/
def packedReturn (result next : Nat) : BitVec 64 :=
  BitVec.ofNat 32 next ++ BitVec.ofNat 32 result

theorem packedReturn_exact {result next : Nat} (r : result < u32Limit) (n : next < u32Limit) :
    (packedReturn result next).toNat = next * u32Limit + result := by
  unfold u32Limit at r n ⊢
  rw [packedReturn, BitVec.toNat_append, BitVec.toNat_ofNat, BitVec.toNat_ofNat,
    Nat.mod_eq_of_lt r, Nat.mod_eq_of_lt n, ← Nat.shiftLeft_add_eq_or_of_lt r, Nat.shiftLeft_eq]

/-- Check the maximum extent of a speculative word load in the scalar
short-row branch, starting immediately after its tag byte. -/
theorem short_scalar_read_bounds {first limit left right : Nat} (available : 10 ≤ limit - first)
    (leftWidth : left ≤ 4) (rightWidth : right ≤ 4) :
    first + 1 + 4 ≤ limit ∧ first + 1 + left + 4 ≤ limit ∧
      first + 1 + left + right + 1 ≤ limit := by omega

/-- The short generic branch reads four bytes at each of three field
starts and then conditionally reads field 3 and always reads the type. -/
theorem short_generic_read_bounds {first limit a b c d : Nat} (available : 14 ≤ limit - first)
    (aWidth : a ≤ 4) (bWidth : b ≤ 4) (cWidth : c ≤ 4) (dWidth : d ≤ 1) :
    first + 4 ≤ limit ∧ first + a + 4 ≤ limit ∧ first + a + b + 4 ≤ limit ∧
      first + a + b + c + d + 1 ≤ limit := by omega

theorem run_write_bounds {dest stop count : Nat} (nonempty : 0 < count) (fit : 28 * count ≤ stop - dest) :
    dest < dest + 28 * count ∧ dest + 28 * count ≤ stop := by omega

theorem physical_load_bounds {base width length start bytes : Nat}
    (mapped : base + 4 * length ≤ 2^width) (within : start + cacheWords bytes ≤ length) :
    base + 4 * start + 12 + bytes ≤ 2^width := by
  have extent := cacheWords_exact bytes
  omega

end Dewdrop.TapeCache
