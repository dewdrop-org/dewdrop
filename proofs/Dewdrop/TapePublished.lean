import Dewdrop.TapeStream
import Dewdrop.TapeCache

/-!
A retained body published through its declaration's offset word can be
loaded back into a distinct output slot. The production-order mixed codec
supplies the byte stream and the decoded seven-word rows. Reservation,
interleaved declaration metadata, and output publication use TapeCache.

The source rows are the initialized input of the writer. For an actual
save, the caller supplies a separate input slot and allocated storage.
The successful reserve and address-mapping contracts are provided by
TapeCache. Live records must be disjoint from the declaration offset word
being updated. The final payload byte-count check is separate from the
worst-case reservation in words.
-/

namespace Dewdrop.TapePublished

open TapeSpecial (Bytes Row)
open TapeWriter (Words32)
open TapeCache (Image Index Body)

def bodyFor (result : Nat) (rows : List Row) (payload : Bytes) : Body :=
  ⟨result, 7 * rows.length, payload⟩

def normalizedWords (rows : List Row) : List UInt32 :=
  (TapeStream.tapeWords (TapeStream.normalizeRows true rows)).map UInt32.ofNat

@[simp] theorem normalizedWords_length (rows : List Row) :
    (normalizedWords rows).length = 7 * rows.length := by
  simp [normalizedWords]

theorem canonicalRow_fits (first : Bool) (row : Row) (valid : Words32 row) :
    Words32 (TapeWriter.canonicalRow first row) := by
  unfold TapeWriter.canonicalRow
  split
  · refine ⟨valid.op, ?_, ?_, ?_, ?_, ?_, ?_⟩ <;> change 0 < 2^32 <;> decide
  · exact valid

theorem canonicalRows_fit (first : Bool) (rows : List Row)
    (valid : ∀ row ∈ rows, Words32 row) :
    ∀ row ∈ TapeStream.normalizeRows first rows, Words32 row := by
  induction rows generalizing first with
  | nil => simp [TapeStream.normalizeRows, TapeWriter.canonicalRows]
  | cons head tail ih =>
    intro row present
    rcases List.mem_cons.mp present with equal | later
    · subst row
      exact canonicalRow_fits first head (valid head (by simp))
    · exact ih false (fun row member => valid row (List.mem_cons_of_mem _ member)) row later

private theorem tapeWords_fit (rows : List Row) (valid : ∀ row ∈ rows, Words32 row) :
    ∀ word ∈ TapeStream.tapeWords rows, word < 2^32 := by
  intro word present
  obtain ⟨row, member, field⟩ := List.mem_flatMap.mp present
  obtain ⟨op, left, right, f3, f4, f5, ty⟩ := valid row member
  simp only [TapeStream.rowWords, List.mem_cons, List.not_mem_nil, or_false] at field
  rcases field with rfl | rfl | rfl | rfl | rfl | rfl | rfl <;> assumption

theorem normalizedWords_exact (rows : List Row) (valid : ∀ row ∈ rows, Words32 row) :
    (normalizedWords rows).map UInt32.toNat =
      TapeStream.tapeWords (TapeStream.normalizeRows true rows) := by
  unfold normalizedWords
  rw [List.map_map]
  calc
    _ = List.map id _ := List.map_congr_left fun word member =>
      UInt32.toNat_ofNat_of_lt' (tapeWords_fit _ (canonicalRows_fit true rows valid) word member)
    _ = _ := List.map_id _

/-- The cache loads exactly one complete stream. The decoder returns the
number of consumed bytes for the physical loader's extent check. -/
def decode : TapeCache.Decoder := fun header bytes => do
  let (rows, rest) ← TapeStream.decodeRows true 0 (header.count / 7) bytes
  if rest.isEmpty then
    some ((TapeStream.tapeWords rows).map UInt32.ofNat, bytes.length)
  else none

theorem decode_packed {rows : List Row} (packed : TapeStream.Packed true 0 rows) (result : Nat) :
    let body := bodyFor result rows packed.bytes
    decode body.header body.payload = some (normalizedWords rows, packed.bytes.length) := by
  have count : (7 * rows.length) / 7 = rows.length := by omega
  have restored : TapeStream.decodeRows true 0 rows.length packed.bytes =
      some (TapeStream.normalizeRows true rows, []) := by
    simpa only [TapeStream.decodeRows, List.append_nil] using packed.stream.decodeRows []
  simp [decode, bodyFor, TapeCache.Body.header, count, restored, normalizedWords]

theorem bodyFor_wire (result : Nat) (rows : List Row) (payload : Bytes) :
    (bodyFor result rows payload).wire = TapeStream.recordBytes result (7 * rows.length) payload := by
  simp only [bodyFor, TapeCache.Body.wire, TapeCache.Body.header, TapeCache.Header.encode,
    TapeCache.padding, TapeStream.recordBytes, TapeStream.Header.encode, TapeStream.padding,
    TapeStream.bodyWords, List.append_assoc]

theorem bodyFor_valid {rows : List Row} (packed : TapeStream.Packed true 0 rows) (result : Nat)
    (nonempty : rows ≠ []) (resultFits : result < TapeCache.u32Limit)
    (countFits : 7 * rows.length < TapeCache.u32Limit) (bytesFit : packed.bytes.length < TapeCache.u32Limit) :
    (bodyFor result rows packed.bytes).Valid := by
  have count : (7 * rows.length) / 7 = rows.length := by omega
  have positive := List.length_pos_iff.mpr nonempty
  refine ⟨⟨resultFits, countFits, bytesFit⟩, by change 0 < 7 * rows.length; omega,
    by change (7 * rows.length) % 7 = 0; omega, ?_, ?_⟩
  · simpa only [bodyFor, TapeCache.worstBytes, TapeCache.strideWords, count] using packed.byteBound
  · simpa only [bodyFor, count] using packed.rowDensity

def loadDeclared (cache : Image) (decl : Nat) (output : Image) : Option TapeCache.LoadResult := do
  let start ← TapeCache.getWord cache (TapeCache.indexWord decl)
  TapeCache.load decode cache start output

theorem loadDeclared_packed {cache output : Image} {index : Index} {decl start result : Nat}
    {rows : List Row} (packed : TapeStream.Packed true 0 rows)
    (sound : index.Sound cache)
    (found : index decl = some ⟨start, bodyFor result rows packed.bytes⟩)
    (distinct : cache.slot ≠ output.slot) (room : output.words + 7 * rows.length < TapeCache.u32Limit) :
    loadDeclared cache decl output =
      some ⟨result, start + (bodyFor result rows packed.bytes).words,
        TapeCache.append output (7 * rows.length) (TapeCache.wordBytes (normalizedWords rows))⟩ :=
  TapeCache.Index.load sound found distinct room (decode_packed packed result)
    (normalizedWords_length rows)

def publishedIndex (index : Index) (start decl : Nat) (body : Body) : Index :=
  index.set decl (some ⟨start, body⟩)

/-- Successful publication followed by physical load, including the two
committed prefixes and the U64 result of the runtime entry point. -/
structure Exact (cache output : Image) (index : Index) (decl : Nat)
    (body : Body) (words : List UInt32) : Prop where
  indexSound :
    (publishedIndex index cache.words decl body).Sound (TapeCache.publish cache decl body)
  storedOffset :
    TapeCache.getWord (TapeCache.publish cache decl body) (TapeCache.indexWord decl) = some cache.words
  storedRecord : TapeCache.RecordAt (TapeCache.publish cache decl body) cache.words body
  storedOctets : ∀ byte ∈ body.wire, byte < 256
  preservedCachePrefix : ∀ byte, byte < 4 * cache.words →
    (byte < 4 * TapeCache.indexWord decl ∨ 4 * (TapeCache.indexWord decl + 1) ≤ byte) →
    (TapeCache.publish cache decl body).memory byte = cache.memory byte
  preservedEarlier : ∀ earlier location, earlier ≠ decl → index earlier = some location →
    TapeCache.getWord (TapeCache.publish cache decl body) (TapeCache.indexWord earlier) =
      some location.start ∧
    TapeCache.RecordAt (TapeCache.publish cache decl body) location.start location.body
  exactCacheLength : (TapeCache.publish cache decl body).words = cache.words + body.words
  load : loadDeclared (TapeCache.publish cache decl body) decl output =
    some ⟨body.result, cache.words + body.words,
      TapeCache.append output body.count (TapeCache.wordBytes words)⟩
  exactOutputLength :
    (TapeCache.append output body.count (TapeCache.wordBytes words)).words = output.words + words.length
  preservedOutputPrefix : ∀ byte, byte < 4 * output.words →
    (TapeCache.append output body.count (TapeCache.wordBytes words)).memory byte = output.memory byte
  exactOutputBytes :
    TapeCache.read (TapeCache.append output body.count (TapeCache.wordBytes words)).memory
      (4 * output.words) (4 * words.length) = TapeCache.wordBytes words
  packedReturn :
    (TapeCache.packedReturn body.result (cache.words + body.words)).toNat =
      (cache.words + body.words) * TapeCache.u32Limit + body.result

theorem publish_load {rows : List Row} (packed : TapeStream.Packed true 0 rows)
    (cache output : Image) (index : Index) (decl result : Nat)
    (known : index.Sound cache) (field : TapeCache.indexWord decl < cache.words)
    (apart : ∀ earlier location, earlier ≠ decl → index earlier = some location →
      TapeCache.indexWord decl + 1 ≤ location.start ∨
        location.start + location.body.words ≤ TapeCache.indexWord decl)
    (distinct : cache.slot ≠ output.slot)
    (nonempty : rows ≠ []) (resultFits : result < TapeCache.u32Limit)
    (bytesFit : packed.bytes.length < TapeCache.u32Limit)
    (reserve : cache.words + 3 + (31 * rows.length + 3) / 4 < TapeCache.u32Limit)
    (outputFits : output.words + 7 * rows.length < TapeCache.u32Limit) :
    Exact cache output index decl (bodyFor result rows packed.bytes) (normalizedWords rows) := by
  let body := bodyFor result rows packed.bytes
  have count : (7 * rows.length) / 7 = rows.length := by omega
  have reserved : cache.words + TapeCache.cacheWords (TapeCache.worstBytes body.count) <
      TapeCache.u32Limit := by
    simp only [body, bodyFor, TapeCache.cacheWords, TapeCache.worstBytes, TapeCache.strideWords, count]
    omega
  have valid := bodyFor_valid packed result nonempty resultFits (by omega) bytesFit
  have sound : (publishedIndex index cache.words decl body).Sound (TapeCache.publish cache decl body) :=
    TapeCache.Index.publish known valid field reserved apart
  have found : publishedIndex index cache.words decl body decl = some ⟨cache.words, body⟩ := by
    simp [publishedIndex, TapeCache.Index.set]
  have current := sound decl ⟨cache.words, body⟩ found
  have same : (TapeCache.publish cache decl body).slot ≠ output.slot := distinct
  have wordCount : (normalizedWords rows).length = body.count := normalizedWords_length rows
  have readBack := loadDeclared_packed packed sound found same outputFits
  have octets : ∀ byte ∈ body.wire, byte < 256 := by
    change ∀ byte ∈ (bodyFor result rows packed.bytes).wire, byte < 256
    rw [bodyFor_wire]
    exact TapeStream.recordBytes_octets _ _ packed.octets
  have appended := TapeCache.load_appends_prefix output (normalizedWords rows)
  rw [wordCount] at appended
  refine ⟨sound, current.2.2.1, current.2.2.2.2, octets, ?_, ?_, rfl, readBack, ?_, appended.2.1, ?_, ?_⟩
  · intro byte present disjoint
    change TapeCache.write (TapeCache.write cache.memory (4 * cache.words) body.wire)
        (4 * TapeCache.indexWord decl) (TapePacking.storeBytes 4 cache.words) byte = _
    have oneWord : (TapePacking.storeBytes 4 cache.words).length = 4 := by
      simp [TapePacking.storeBytes]
    rw [TapeCache.write_outside (by rw [oneWord]; omega), TapeCache.write_outside (.inl present)]
  · intro earlier location different prior
    have unchanged : publishedIndex index cache.words decl body earlier = some location := by
      simp [publishedIndex, TapeCache.Index.set, different, prior]
    have retained := sound earlier location unchanged
    exact ⟨retained.2.2.1, retained.2.2.2.2⟩
  · rw [wordCount]
    exact appended.1
  · rw [wordCount]
    exact appended.2.2
  · have fits := (TapeCache.save_fits valid reserved).1
    exact TapeCache.packedReturn_exact resultFits fits

/-- Publishing another routine preserves the earlier routine's result,
next cache offset, and exact output image for the same destination prefix.
`publish_load` establishes `publication` using disjointness of the new
declaration's offset word from all other live records. -/
theorem Exact.loadEarlier {cache output earlierOutput : Image} {index : Index} {decl : Nat}
    {body : Body} {words : List UInt32} (publication : Exact cache output index decl body words)
    (known : index.Sound cache) {earlier start result : Nat} {rows : List Row}
    (packed : TapeStream.Packed true 0 rows) (different : earlier ≠ decl)
    (found : index earlier = some ⟨start, bodyFor result rows packed.bytes⟩)
    (distinct : cache.slot ≠ earlierOutput.slot)
    (room : earlierOutput.words + 7 * rows.length < TapeCache.u32Limit) :
    let expected : TapeCache.LoadResult :=
      ⟨result, start + (bodyFor result rows packed.bytes).words,
        TapeCache.append earlierOutput (7 * rows.length) (TapeCache.wordBytes (normalizedWords rows))⟩
    loadDeclared cache earlier earlierOutput = some expected ∧
      loadDeclared (TapeCache.publish cache decl body) earlier earlierOutput = some expected := by
  have stillFound : publishedIndex index cache.words decl body earlier =
      some ⟨start, bodyFor result rows packed.bytes⟩ := by
    simpa only [publishedIndex, TapeCache.Index.set, ite_eq_right different] using found
  exact ⟨loadDeclared_packed packed known found distinct room,
    loadDeclared_packed packed publication.indexSound stillFound distinct room⟩

/-- Instantiate the lifecycle theorem with the production-order selector
starting at the cache's actual word length. The real source supplies U32
words and in-tape links for the two signed-bias codec branches. -/
theorem publish_load_source (cache output : Image) (index : Index) (decl result : Nat) (rows : List Row)
    (known : index.Sound cache) (field : TapeCache.indexWord decl < cache.words)
    (apart : ∀ earlier location, earlier ≠ decl → index earlier = some location →
      TapeCache.indexWord decl + 1 ≤ location.start ∨
        location.start + location.body.words ≤ TapeCache.indexWord decl)
    (distinct : cache.slot ≠ output.slot) (nonempty : rows ≠ [])
    (resultFits : result < TapeCache.u32Limit)
    (reserve : cache.words + 3 + (31 * rows.length + 3) / 4 < TapeCache.u32Limit)
    (sourceWords : ∀ row ∈ rows, Words32 row)
    (jump : ∀ row ∈ rows, row.op = 23 → row.right < 7 * rows.length)
    (phi : ∀ row ∈ rows, row.op = 38 → row.left < 7 * rows.length)
    (bytesFit : (TapeStream.packTape rows cache.words reserve sourceWords jump phi).bytes.length <
      TapeCache.u32Limit)
    (outputFits : output.words + 7 * rows.length < TapeCache.u32Limit) :
    let packed := TapeStream.packTape rows cache.words reserve sourceWords jump phi
    Exact cache output index decl (bodyFor result rows packed.bytes) (normalizedWords rows) :=
  publish_load _ cache output index decl result known field apart distinct nonempty resultFits bytesFit
    reserve outputFits

end Dewdrop.TapePublished
