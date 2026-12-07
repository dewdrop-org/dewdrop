import Dewdrop.TapeCompaction
import Dewdrop.TapeStream
import Dewdrop.TapeCache
import Dewdrop.TapeCompactionEntry
import Dewdrop.TapePublished
import Dewdrop.TapeOutput
import Dewdrop.TapePositions
import Dewdrop.TapePins
import Dewdrop.TapeFixup

/-! Compose row compaction, wire serialization, routine cache publication
and indexed reading. A retained definition can be fetched using its remapped
operand address even after an unrelated routine is appended to the cache. -/
namespace Dewdrop.TapeRetention

open TapeSpecial (Row)
open TapeCompaction
open TapeWriter (ValidRow)

private theorem fifth_le (p : Plan) (r : Row) : (fixRow p r).f5 ≤ r.f5 := by
  simp only [fixRow]
  split
  · have bounded := relocate_le p (r.f5 % 2^31)
    omega
  · exact fixField_le _ _ _ _

theorem valid_fixed {r : Row} (p : Plan) (valid : ValidRow r) : ValidRow (fixRow p r) := by
  refine ⟨⟨valid.op, Nat.lt_of_le_of_lt (fixField_le _ _ _ _) valid.left,
    Nat.lt_of_le_of_lt (fixField_le _ _ _ _) valid.right,
    Nat.lt_of_le_of_lt (fixField_le _ _ _ _) valid.f3,
    Nat.lt_of_le_of_lt (fixField_le _ _ _ _) valid.f4,
    Nat.lt_of_le_of_lt (fifth_le p r) valid.f5,
    Nat.lt_of_le_of_lt (fixField_le _ _ _ _) valid.ty⟩, ?_, ?_⟩
  · intro op
    exact Nat.lt_of_le_of_lt (Nat.add_le_add_right (fixField_le _ _ _ _) _) (valid.jumpBias op)
  · intro op
    exact Nat.lt_of_le_of_lt (Nat.add_le_add_right (fixField_le _ _ _ _) _) (valid.phiBias op)

theorem valid_header {r : Row} (p : Plan) (v : ValidRow r) : ValidRow (fixHeader p r) :=
  ⟨⟨v.op, Nat.lt_of_le_of_lt (relocate_le _ _) v.left, Nat.lt_of_le_of_lt (relocate_le _ _) v.right,
    Nat.lt_of_le_of_lt (relocate_le _ _) v.f3, Nat.lt_of_le_of_lt (relocate_le _ _) v.f4,
    Nat.lt_of_le_of_lt (relocate_le _ _) v.f5, v.ty⟩,
    fun h => Nat.lt_of_le_of_lt (Nat.add_le_add_right (relocate_le _ _) _) (v.jumpBias h),
    fun h => Nat.lt_of_le_of_lt (Nat.add_le_add_right (relocate_le _ _) _) (v.phiBias h)⟩

def sourceTape (header : Row) (p : Plan) := fixHeader p header :: compact p

theorem valid_compacted {header : Row} {p : Plan} (valid : ∀ r ∈ header :: original p, ValidRow r) :
    ∀ r ∈ sourceTape header p, ValidRow r := by
  intro r member
  rcases List.mem_cons.mp member with head | tail
  · subst r; exact valid_header p (valid _ (by simp))
  · obtain ⟨piece, inside, rfl⟩ := List.mem_map.mp tail
    apply valid_fixed
    cases piece with
    | keep copied => exact valid copied (by simp [original]; exact Or.inr ⟨_, inside, by simp [Piece.source]⟩)
    | gap extra =>
      change ValidRow (TapeSpecial.emptyRow 59)
      exact ⟨⟨by decide, by decide, by decide, by decide, by decide, by decide, by decide⟩,
        by decide, by decide⟩

/-- Read the declaration's actual word-index field before loading the
header and payload. Row positions in the destination refer to this body. -/
def lookupRows (image : TapeCache.Image) (decl position : Nat) : Option TapeStream.Record := do
  let start ← TapeCache.getWord image (TapeCache.indexWord decl)
  let (header, payload) ← TapeCache.readRecord image start position
  let (rows, tail) ← TapeStream.decodeRows true 0 (header.count / 7) payload
  guard tail.isEmpty
  return ⟨header.result, header.count, header.bytes, rows⟩

def asBody (result : Nat) (rows : List Row) (bytes : TapeSpecial.Bytes) : TapeCache.Body :=
  ⟨result, 7 * rows.length, bytes⟩

theorem indexed_decode {image : TapeCache.Image} {index : TapeCache.Index}
    (sound : index.Sound image) {decl start position result : Nat} {rows : List Row}
    {bytes : TapeSpecial.Bytes}
    (location : index decl = some ⟨start, asBody result rows bytes⟩)
    (stream : TapeStream.Stream TapeDispatch.decodeChunk true 0 rows bytes)
    (room : position + 7 * rows.length < TapeCache.u32Limit) :
    lookupRows image decl position =
      some ⟨result, 7 * rows.length, bytes.length, TapeStream.normalizeRows true rows⟩ := by
  obtain ⟨word, body⟩ := TapeCache.Index.lookup sound location room
  change TapeCache.getWord image (TapeCache.indexWord decl) = some start at word
  change TapeCache.readRecord image start position = some ((asBody result rows bytes).header, bytes) at body
  have decoded : TapeStream.decodeRows true 0 rows.length bytes =
      some (TapeStream.normalizeRows true rows, []) := by simpa [TapeStream.decodeRows] using stream.decodeRows []
  simp [lookupRows, word, body, asBody, TapeCache.Body.header, decoded, guard]

def pack {header : Row} {p : Plan} (reserve : 7 * (sourceTape header p).length + 7 < 2^32)
    (valid : ∀ r ∈ header :: original p, ValidRow r) :
    TapeStream.Packed true 0 (sourceTape header p) :=
  TapeStream.packRows true 0 (sourceTape header p) (by simp) (by simp)
    (by simpa using reserve) (valid_compacted valid)

/-- Canonicalization treats the header separately. The definition at each
relocated body address remains in its own output slot. -/
theorem normalized_fetch {p : Plan} (header : Row) {i : Nat} {r : Row}
    (fetch : (compact p)[dest p i]? = some (fixRow p r)) :
    (TapeStream.normalizeRows true (sourceTape header p))[dest p i + 1]? =
      some (TapeStream.normalizeRow (fixRow p r)) := by
  simpa [TapeStream.normalizeRows, TapeStream.normalizeRow, TapeWriter.canonicalRows, sourceTape,
    TapeWriter.canonicalRows_false, List.getElem?_map] using congrArg (Option.map TapeStream.normalizeRow) fetch

/-- A use of an original row address reaches that definition in the
decoded routine, including the format's canonicalization of parser rows. -/
theorem retained_use {header r : Row} {result i : Nat} {rows : List Row}
    (read : rows[i]? = some r) (used : address i ∈ inputDemands header result rows)
    (image : TapeCache.Image) (index : TapeCache.Index) (decl start position : Nat)
    (sound : index.Sound image)
    (reserve : 7 * (sourceTape header (build header result rows)).length + 7 < 2^32)
    (valid : ∀ r ∈ header :: rows, ValidRow r)
    (location : let p := build header result rows
     let packed := pack reserve (by simpa [build_source] using valid)
     index decl = some ⟨start, asBody (relocate p result) (sourceTape header p) packed.bytes⟩)
    (room : position + 7 * (sourceTape header (build header result rows)).length < TapeCache.u32Limit) :
    let p := build header result rows
    ∃ record, lookupRows image decl position = some record ∧ record.result = relocate p result ∧
      relocate p (address i) = address (dest p i) ∧
      record.rows[dest p i + 1]? = some (TapeStream.normalizeRow (fixRow p r)) := by
  let p := build header result rows
  let packed := pack reserve (by simpa [build_source] using valid)
  have lookup := indexed_decode sound location packed.stream room
  have ⟨addressEq, rowEq⟩ := build_fetch read used
  refine ⟨_, lookup, rfl, addressEq, ?_⟩
  exact normalized_fetch header rowEq

/-- The compacted tape still occupies its original word buffer. Its active
body ends at the returned count; later words are excluded from the save. -/
structure StoredTape where
  memory : TapeCompactionCopy.Memory
  bodyRows : Nat
  result : Nat

def StoredTape.rows (stored : StoredTape) : List Row :=
  TapeCompactionCopy.readRow stored.memory 0 :: TapeCompactionCopy.readRows stored.memory 0 stored.bodyRows

private def finalizeSelected (mem : TapeCompactionCopy.Memory) (count result : Nat)
    (offsets : TapePositions.Table) : Option Plan → StoredTape
  | none => ⟨mem, count, result⟩
  | some p =>
    let copied := TapeCompactionCopy.copyPlan ⟨mem, 0, 0⟩ p
    let table := TapePositions.table offsets p
    let get := fun w => (TapePositions.lookup table (address count) w).getD 0
    ⟨TapeFixup.rewriteTape get p.length copied.memory, p.length, get result⟩

/-- Operational compaction after the pin pass, including early exits. The
offset-table fallback is unreachable for a table of the specified size. -/
def finalizeWords (mem : TapeCompactionCopy.Memory) (count result : Nat) (offsets : TapePositions.Table) :
    StoredTape :=
  finalizeSelected mem count result offsets (TapeCompactionEntry.activePlan (TapeCompactionCopy.readRow mem 0)
    result (TapeCompactionCopy.readRows mem 0 count))

/-- The relocation table, seven-word forward copies and subsequent in-place
field stores produce the exact rows and result consumed by the writer. -/
theorem finalizeWords_exact (mem : TapeCompactionCopy.Memory) (count result : Nat)
    (offsets : TapePositions.Table) (allocated : offsets.size = address count / 7) :
    let head := TapeCompactionCopy.readRow mem 0
    let rows := TapeCompactionCopy.readRows mem 0 count
    let out := TapeCompactionEntry.execute head result rows
    let stored := finalizeWords mem count result offsets
    stored.rows = out.header :: out.rows ∧ stored.result = out.result ∧ address stored.bodyRows = out.endWord := by
  let head := TapeCompactionCopy.readRow mem 0
  let rows := TapeCompactionCopy.readRows mem 0 count
  have rowCount : rows.length = count := by simp [rows, TapeCompactionCopy.readRows]
  cases active : TapeCompactionEntry.activePlan head result rows with
  | none =>
    dsimp only [head, rows] at active rowCount
    simp only [finalizeWords, finalizeSelected, TapeCompactionEntry.execute, StoredTape.rows, active, rowCount, and_self]
  | some p =>
    have chosen := TapeCompactionEntry.activePlan_eq active
    let copied := TapeCompactionCopy.copyPlan ⟨mem, 0, 0⟩ p
    let get := fun word => (TapePositions.lookup (TapePositions.table offsets p) (address count) word).getD 0
    have originalSize : (original p).length = count := by simpa only [chosen, build_source] using rowCount
    have reads : ∀ w, get w = relocate p w := by
      intro w
      have found := TapePositions.lookup_relocate (positions := offsets) (plan := p)
        (by simpa only [originalSize] using allocated) w
      simpa only [get, originalSize, Option.getD_some] using
        congrArg (fun value => value.getD 0) found
    have copiedRight := TapeCompactionCopy.build_copy_correct mem head result rows
      (TapeCompactionCopy.readRows_source mem 0 count)
    rw [← chosen] at copiedRight
    have copiedRows : TapeCompactionCopy.RowsAt copied.memory 0 (p.map Piece.out) := by
      rw [← copiedRight.1]
      exact TapeCompactionCopy.readRows_source _ _ _
    have fixed := TapeFixup.rewriteTape_correct get reads copiedRight.2.1 copiedRows
    dsimp only [head, rows] at active
    simp only [finalizeWords, active, finalizeSelected, TapeCompactionEntry.execute, StoredTape.rows]
    exact ⟨by rw [fixed.1, fixed.2], reads result, trivial⟩

theorem finalizeWords_packRecord (mem : TapeCompactionCopy.Memory) (count result start : Nat)
    (offsets : TapePositions.Table) (allocated : offsets.size = address count / 7) :
    let out := TapeCompactionEntry.execute (TapeCompactionCopy.readRow mem 0) result
      (TapeCompactionCopy.readRows mem 0 count)
    let stored := finalizeWords mem count result offsets
    TapeStream.packRecord start stored.result stored.rows = TapeStream.packRecord start out.result (out.header :: out.rows) := by
  obtain ⟨sameRows, sameResult, _⟩ := finalizeWords_exact mem count result offsets allocated
  dsimp only
  rw [sameRows, sameResult]

/-- Construct the pin array, run the entry checks, and read that array when
deciding which runs to collapse. The same storage then holds the new offsets. -/
def finalizeTape (mem : TapeCompactionCopy.Memory) (count result : Nat) : StoredTape :=
  let header := TapeCompactionCopy.readRow mem 0
  let rows := TapeCompactionCopy.readRows mem 0 count
  if TapeCompactionEntry.earlyBypass header rows then ⟨mem, count, result⟩
  else if TapeCompactionEntry.preflight 0 rows < 5 then ⟨mem, count, result⟩
  else
    let pins := TapePins.pins header result rows
    let candidate := planRows (TapePins.pinned pins) rows.length 0 rows
    let selected := if address candidate.length = address rows.length then none else some candidate
    finalizeSelected mem count result (pins.map UInt32.toNat) selected

theorem finalizeTape_eq (mem : TapeCompactionCopy.Memory) (count result : Nat) :
    let header := TapeCompactionCopy.readRow mem 0
    let rows := TapeCompactionCopy.readRows mem 0 count
    finalizeTape mem count result = finalizeWords mem count result ((TapePins.pins header result rows).map UInt32.toNat) := by
  simp only [finalizeTape, TapePins.planRows_pins_eq_build, finalizeWords, TapeCompactionEntry.activePlan]
  split
  · rfl
  · split <;> rfl

theorem finalizeTape_packRecord (mem : TapeCompactionCopy.Memory) (count result start : Nat) :
    let stored := finalizeTape mem count result
    let out := TapeCompactionEntry.execute (TapeCompactionCopy.readRow mem 0) result
      (TapeCompactionCopy.readRows mem 0 count)
    TapeStream.packRecord start stored.result stored.rows =
      TapeStream.packRecord start out.result (out.header :: out.rows) := by
  dsimp only
  rw [finalizeTape_eq]
  apply finalizeWords_packRecord
  simp only [Array.size_map, TapePins.pins_size, TapeCompactionCopy.readRows, List.length_map, List.length_range]

/-- Bounds for the writer follow from the physical cache word reservation. -/
def packReserved {header : Row} {p : Plan} (start : Nat)
    (reserved : start + 3 + (31 * (sourceTape header p).length + 3) / 4 < TapeCache.u32Limit)
    (valid : ∀ row ∈ header :: original p, ValidRow row) : TapeStream.Packed true 0 (sourceTape header p) :=
  pack (by have := TapeWriter.reserved_tape_fits (sourceTape header p).length start reserved; omega) valid

/-- Run the entry-selected compaction plan, publish the encoded routine, and
read a field in the physical destination image using the *relocated source
address*. This applies to each declared link and every one of the seven fields.
The word read is the corresponding canonical field of the defining row. -/
theorem published_operand
    (input : TapeCompactionCopy.Memory) (cache output : TapeCache.Image) (index : TapeCache.Index) (decl : Nat)
    {header r : Row} {rows : List Row} {result i slot : Nat}
    (sourceHeader : TapeCompactionCopy.readRow input 0 = header)
    (sourceBody : TapeCompactionCopy.readRows input 0 rows.length = rows)
    (read : rows[i]? = some r) (used : address i ∈ inputDemands header result rows)
    (fieldBound : slot < 7) (valid : ∀ row ∈ header :: rows, ValidRow row)
    (known : index.Sound cache) (field : TapeCache.indexWord decl < cache.words)
    (apart : ∀ earlier location, earlier ≠ decl → index earlier = some location →
      TapeCache.indexWord decl + 1 ≤ location.start ∨
        location.start + location.body.words ≤ TapeCache.indexWord decl)
    (distinct : cache.slot ≠ output.slot) (inputFits : address rows.length < TapeCache.u32Limit)
    (resultFits : result < TapeCache.u32Limit)
    (reserve : let p := TapeCompactionEntry.plan header result rows
      cache.words + 3 + (31 * (sourceTape header p).length + 3) / 4 < TapeCache.u32Limit)
    (bytesFit :
      let packed := packReserved cache.words reserve (by simpa [TapeCompactionEntry.plan_source] using valid)
      packed.bytes.length < TapeCache.u32Limit)
    (room : let p := TapeCompactionEntry.plan header result rows
      output.words + 7 * (sourceTape header p).length < TapeCache.u32Limit) :
    let p := TapeCompactionEntry.plan header result rows
    let packed := packReserved cache.words reserve (by simpa [TapeCompactionEntry.plan_source] using valid)
    let finalized := TapeCompactionEntry.execute header result rows
    let body := TapePublished.bodyFor finalized.result (finalized.header :: finalized.rows) packed.bytes
    let stored := finalizeTape input rows.length result
    ∃ loaded, TapeStream.packRecord cache.words stored.result stored.rows = some body.wire ∧
      TapeCache.RecordAt (TapeCache.publish cache decl body) cache.words body ∧
      TapePublished.loadDeclared (TapeCache.publish cache decl body) decl output = some loaded ∧
      loaded.result = finalized.result ∧ loaded.next = cache.words + body.words ∧
      finalized.endWord ≤ address rows.length ∧ finalized.endWord < TapeCache.u32Limit ∧
      output.words + relocate p (address i) + slot < loaded.output.words ∧
      loaded.output.words < TapeCache.u32Limit ∧
      TapeCache.getWord loaded.output (output.words + relocate p (address i) + slot) =
        (TapeStream.rowWords (TapeStream.normalizeRow (fixRow p r)))[slot]? := by
  rw [TapeCompactionEntry.execute_plan header result rows (fun row inside =>
    (valid row (List.mem_cons_of_mem _ inside)).f5)]
  let p := TapeCompactionEntry.plan header result rows
  have ok : ∀ row ∈ header :: original p, ValidRow row := by
    simpa [p, TapeCompactionEntry.plan_source] using valid
  let tape := sourceTape header p
  let packed := packReserved cache.words reserve ok
  have hintFits : ∀ row ∈ rows, row.f5 < 2^32 := fun row inside =>
    (valid row (List.mem_cons_of_mem _ inside)).f5
  have rawWire := finalizeTape_packRecord input rows.length result cache.words
  dsimp only at rawWire
  rw [sourceHeader, sourceBody, TapeCompactionEntry.execute_plan header result rows hintFits] at rawWire
  have capacity : 0 + 7 * tape.length + 7 < 2^32 := by
    have := TapeWriter.reserved_tape_fits tape.length cache.words reserve
    omega
  have wire := TapeStream.packRecord_complete cache.words (relocate p result) tape
    (by simp [tape, sourceTape]) (Nat.lt_of_le_of_lt (relocate_le _ _) resultFits)
    reserve capacity (valid_compacted ok) bytesFit
  have published := TapePublished.publish_load packed cache output index decl (relocate p result)
    known field apart distinct (by simp [sourceTape])
    (Nat.lt_of_le_of_lt (relocate_le _ _) resultFits) bytesFit reserve room
  obtain ⟨addressEq, rowEq⟩ := TapeCompactionEntry.plan_fetch read used
  have bound : ∀ row ∈ TapeStream.normalizeRows true tape, TapeWriter.Words32 row :=
    TapePublished.canonicalRows_fit true tape fun row inside => (valid_compacted ok row inside).toWords32
  have physical := TapeOutput.getWord_append_row_field output bound (normalized_fetch header rowEq) fieldBound
  have inside := TapeOutput.field_index_in_output output (normalized_fetch header rowEq) fieldBound
  refine ⟨_, ?_, published.storedRecord, published.load, rfl, rfl, TapeCompactionEntry.plan_end_le ..,
    TapeCompactionEntry.plan_end_fits inputFits, ?_, room, ?_⟩
  · rw [TapePublished.bodyFor_wire]
    exact rawWire.trans wire
  · change output.words + relocate p (address i) + slot < output.words + 7 * tape.length
    rw [addressEq]
    simpa only [TapeCache.append, TapeStream.normalizeRows_length, address, Nat.mul_comm 7] using inside
  change TapeCache.getWord
    (TapeCache.append output (7 * tape.length) (TapeCache.wordBytes (TapePublished.normalizedWords tape)))
    (output.words + relocate p (address i) + slot) = _
  rw [addressEq]
  simpa only [TapeStream.normalizeRows_length, TapePublished.normalizedWords, address, Nat.mul_comm 7]
    using physical

end Dewdrop.TapeRetention
