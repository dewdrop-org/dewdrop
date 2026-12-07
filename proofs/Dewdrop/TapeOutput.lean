import Dewdrop.TapeCache
import Dewdrop.TapeStream
import Dewdrop.TapeWriter

/-!
Physical lookup in a loaded compiler tape. The output slot is addressed in
words, while the cache appends little-endian bytes. The first decoded row
starts at the old slot length. The runtime's separate capacity and address
mapping checks are supplied by the caller of the cache load model.
-/
namespace Dewdrop.TapeOutput

open TapeCache (Image append getWord wordBytes u32Limit)
open TapePacking (loadBytes storeBytes)
open TapeSpecial (Row)
open TapeStream (rowWords tapeWords)
open TapeWriter (Words32)

theorem tapeWords_at {rows : List Row} {index field : Nat} {row : Row}
    (selected : rows[index]? = some row) (fieldBound : field < 7) :
    (tapeWords rows)[7 * index + field]? = (rowWords row)[field]? := by
  induction rows generalizing index with
  | nil => simp at selected
  | cons head tail ih =>
    cases index with
    | zero =>
      simp only [List.getElem?_cons_zero, Option.some.injEq] at selected
      subst row
      simp only [tapeWords, List.flatMap_cons, Nat.mul_zero, Nat.zero_add]
      exact List.getElem?_append_left (by simpa [rowWords] using fieldBound)
    | succ index =>
      simp only [List.getElem?_cons_succ] at selected
      have step : 7 * (index + 1) + field = 7 + (7 * index + field) := by omega
      rw [tapeWords, List.flatMap_cons, step, List.getElem?_append_right (by simp [rowWords])]
      simpa [rowWords, tapeWords] using ih selected

theorem rowWords_fit {row : Row} (valid : Words32 row) {word : Nat}
    (present : word ∈ rowWords row) : word < 2 ^ 32 := by
  obtain ⟨op, left, right, f3, f4, f5, ty⟩ := valid
  simp only [rowWords, List.mem_cons, List.not_mem_nil, or_false] at present
  rcases present with rfl | rfl | rfl | rfl | rfl | rfl | rfl <;> assumption

private theorem storeBytes_four (value : Nat) : (storeBytes 4 value).length = 4 := rfl

private theorem wordBytes_at {words : List UInt32} {index byte : Nat} {word : UInt32}
    (selected : words[index]? = some word) (inside : byte < 4) :
    (wordBytes words)[4 * index + byte]? = (storeBytes 4 word.toNat)[byte]? := by
  induction words generalizing index with
  | nil => simp at selected
  | cons head tail ih =>
    cases index with
    | zero =>
      simp only [List.getElem?_cons_zero, Option.some.injEq] at selected
      subst word
      simp only [wordBytes, List.flatMap_cons, Nat.mul_zero, Nat.zero_add]
      exact List.getElem?_append_left (by simpa only [storeBytes_four] using inside)
    | succ index =>
      simp only [List.getElem?_cons_succ] at selected
      have step : 4 * (index + 1) + byte = 4 + (4 * index + byte) := by omega
      rw [wordBytes, List.flatMap_cons, step, List.getElem?_append_right
        (by simp only [storeBytes_four]; omega)]
      simpa only [storeBytes_four, Nat.add_sub_cancel_left, wordBytes] using ih selected

private theorem read_append_word (output : Image) {words : List UInt32} {index : Nat}
    {word : UInt32} (selected : words[index]? = some word) :
    TapeCache.read (append output words.length (wordBytes words)).memory
      (4 * (output.words + index)) 4 = storeBytes 4 word.toNat := by
  apply List.ext_getElem?
  intro byte
  by_cases inside : byte < 4
  · rw [TapeCache.read_at inside]
    have offset : 4 * (output.words + index) + byte - 4 * output.words = 4 * index + byte := by omega
    change some (TapeCache.write output.memory (4 * output.words) (wordBytes words)
      (4 * (output.words + index) + byte)) = _
    have after : ¬4 * (output.words + index) + byte < 4 * output.words := by omega
    rw [TapeCache.write, ite_eq_right after, offset, wordBytes_at selected inside]
    have storeInside : byte < (storeBytes 4 word.toNat).length := by
      simpa only [storeBytes_four] using inside
    rw [List.getElem?_eq_getElem storeInside]
    rfl
  · have beyond : 4 ≤ byte := by omega
    rw [List.getElem?_eq_none (by simpa only [TapeCache.read_length] using beyond),
      List.getElem?_eq_none (by simpa only [storeBytes_four] using beyond)]

theorem getWord_append_words (output : Image) {words : List UInt32} {index : Nat} {word : UInt32}
    (selected : words[index]? = some word) :
    getWord (append output words.length (wordBytes words)) (output.words + index) = some word.toNat := by
  unfold getWord
  rw [read_append_word output selected]
  have decoded := TapePacking.loadBytes_storeBytes 4 word.toNat [] (UInt32.toNat_lt_size word)
  simp only [List.append_nil] at decoded
  rw [decoded]
  rfl

/-- Reading an appended row uses its seven-word stride, independent of the
old output length. Decoded U32 field bounds make conversion lossless. -/
theorem getWord_append_row_field (output : Image) {rows : List Row}
    (wordBounds : ∀ row ∈ rows, Words32 row) {i field : Nat} {row : Row}
    (selected : rows[i]? = some row) (fieldBound : field < 7) :
    getWord (append output (7 * rows.length) (wordBytes ((tapeWords rows).map UInt32.ofNat)))
      (output.words + 7 * i + field) = (rowWords row)[field]? := by
  have inside : field < (rowWords row).length := by simpa [rowWords] using fieldBound
  let value := (rowWords row)[field]
  have fieldAt : (rowWords row)[field]? = some value := List.getElem?_eq_getElem inside
  have wordAt : (tapeWords rows)[7 * i + field]? = some value :=
    (tapeWords_at selected fieldBound).trans fieldAt
  have mapped : ((tapeWords rows).map UInt32.ofNat)[7 * i + field]? =
      some (UInt32.ofNat value) := by simp only [List.getElem?_map, wordAt, Option.map_some]
  have read := getWord_append_words output mapped
  have exact : (UInt32.ofNat value).toNat = value :=
    UInt32.toNat_ofNat_of_lt' (rowWords_fit (wordBounds row (List.mem_of_getElem? selected))
      (List.mem_of_getElem? fieldAt))
  rw [exact] at read
  rw [fieldAt, Nat.add_assoc]
  simpa only [List.length_map, TapeStream.tapeWords_length] using read

/-- Appending decoded rows leaves the original committed words and bytes
unchanged. This is the in-place effect after any successful reserve move. -/
theorem append_preserves_prefix (output : Image) (rows : List Row) :
    let loaded := append output (7 * rows.length) (wordBytes ((tapeWords rows).map UInt32.ofNat))
    (∀ index < output.words, getWord loaded index = getWord output index) ∧
      (∀ byte < 4 * output.words, loaded.memory byte = output.memory byte) := by
  constructor
  · intro index old
    exact TapeCache.getWord_append _ _ _ old
  · intro byte old
    exact TapeCache.write_outside (.inl old)

theorem field_index_in_output (output : Image) {rows : List Row} {i field : Nat} {row : Row}
    (selected : rows[i]? = some row) (fieldBound : field < 7) :
    output.words + 7 * i + field <
      (append output (7 * rows.length) (wordBytes ((tapeWords rows).map UInt32.ofNat))).words := by
  obtain ⟨position, _⟩ := List.getElem?_eq_some_iff.mp selected
  change output.words + 7 * i + field < output.words + 7 * rows.length
  omega

/-- The actual U32 output cursor check also bounds every selected word index,
so indexing the published tape uses the same natural offset. -/
theorem field_index_u32 (output : Image) {rows : List Row} {i field : Nat} {row : Row}
    (selected : rows[i]? = some row) (fieldBound : field < 7)
    (cursorFits : output.words + 7 * rows.length < u32Limit) :
    (UInt32.ofNat (output.words + 7 * i + field)).toNat = output.words + 7 * i + field := by
  exact UInt32.toNat_ofNat_of_lt'
    (Nat.lt_trans (field_index_in_output output selected fieldBound) cursorFits)

end Dewdrop.TapeOutput
