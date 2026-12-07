import Dewdrop.TapeWriter

/-!
The stream layer of retained tapes in `runtime/driver/tape.dew`. Chunk
dispatch consumes one row or a run. The position supplied to a chunk is a
word offset relative to the start of the decoded tape, independent of the
output slot's initial length. The first-row flag applies only at offset
zero of the stream. The record loader restricts decoding to the header's
declared byte extent, then skips word padding.

The decoder uses natural numbers for byte values and offsets. Its physical
interpretation assumes elements are bytes and the runtime's checked slots,
adequate storage, and supported integer bounds.
-/
namespace Dewdrop.TapeStream

open TapeSpecial (Bytes Row)
open TapePacking (storeBytes loadBytes loadBytes_storeBytes)

abbrev Decoder := Bool → Nat → Nat → Bytes → Option (List Row × Bytes)

/-- After parsing, the retained representation needs only the opcode of
these metadata rows. A nonempty tombstone payload is kept. -/
abbrev normalizeRow : Row → Row := TapeWriter.canonicalRow false

abbrev normalizeRows := TapeWriter.canonicalRows

@[simp] theorem normalizeRows_length (firstRow : Bool) (rows : List Row) :
    (normalizeRows firstRow rows).length = rows.length := by
  induction rows generalizing firstRow with
  | nil => rfl
  | cons head tail ih => simp [TapeWriter.canonicalRows, ih]

theorem normalizeRows_append {left right : List Row} (firstRow : Bool) (nonempty : left ≠ []) :
    normalizeRows firstRow (left ++ right) =
      normalizeRows firstRow left ++ normalizeRows false right := by
  cases left with
  | nil => contradiction
  | cons row rest =>
    change TapeWriter.canonicalRow firstRow row :: normalizeRows false (rest ++ right) =
      TapeWriter.canonicalRow firstRow row :: (normalizeRows false rest ++ normalizeRows false right)
    simp only [TapeWriter.canonicalRows_false, List.map_append]

/-- Row fuel is consumed once per dispatch. Moving past a run advances the
relative cursor by seven words for every reconstructed row. -/
def decodeSteps (chunk : Decoder) : Nat → Bool → Nat → Nat → Bytes → Option (List Row × Bytes)
  | 0, _, _, remaining, bytes => if remaining = 0 then some ([], bytes) else none
  | fuel + 1, firstRow, pos, remaining, bytes =>
    if remaining = 0 then some ([], bytes) else
    match chunk firstRow pos remaining bytes with
    | none => none
    | some (head, suffix) =>
      if head.length = 0 ∨ remaining < head.length then none else
      match decodeSteps chunk fuel false (pos + 7 * head.length) (remaining - head.length) suffix with
      | none => none
      | some (rest, tail) => some (head ++ rest, tail)

def decodeRowsWith (chunk : Decoder) : Decoder :=
  fun firstRow pos remaining bytes => decodeSteps chunk remaining firstRow pos remaining bytes

def decodeRows : Decoder := decodeRowsWith TapeDispatch.decodeChunk

theorem decodeSteps_length {chunk : Decoder} {fuel : Nat} {firstRow : Bool} {pos remaining : Nat}
    {bytes tail : Bytes} {rows : List Row}
    (decoded : decodeSteps chunk fuel firstRow pos remaining bytes = some (rows, tail)) :
    rows.length = remaining := by
  induction fuel generalizing firstRow pos remaining bytes rows tail with
  | zero => by_cases empty : remaining = 0 <;> simp_all [decodeSteps]
  | succ fuel ih =>
    by_cases empty : remaining = 0
    · simp_all [decodeSteps]
    · cases wire : chunk firstRow pos remaining bytes with
      | none => simp [decodeSteps, empty, wire] at decoded
      | some pair =>
        obtain ⟨head, suffix⟩ := pair
        by_cases bad : head.length = 0 ∨ remaining < head.length
        · simp only [decodeSteps, empty, wire, bad, ↓reduceIte] at decoded
          contradiction
        · cases rest : decodeSteps chunk fuel false (pos + 7 * head.length) (remaining - head.length) suffix with
          | none =>
            simp only [decodeSteps, empty, wire, bad, ↓reduceIte, rest] at decoded
            contradiction
          | some pair =>
            obtain ⟨right, remainder⟩ := pair
            have count := ih rest
            have bound : head.length ≤ remaining := Nat.le_of_not_gt (fun tooLarge => bad (Or.inr tooLarge))
            simp only [decodeSteps, empty, wire, bad, ↓reduceIte, rest,
              Option.some.injEq, Prod.mk.injEq] at decoded
            rw [← decoded.1, List.length_append, count, Nat.add_sub_of_le bound]

theorem decodeRowsWith_length {chunk : Decoder} {firstRow : Bool} {pos remaining : Nat}
    {bytes tail : Bytes} {rows : List Row}
    (decoded : decodeRowsWith chunk firstRow pos remaining bytes = some (rows, tail)) :
    rows.length = remaining := decodeSteps_length decoded

/-- A concrete writer choice must reconstruct exactly its consumed source
prefix and leave arbitrary following bytes untouched. This contract is
shared by generic rows, specialized rows, and runs. -/
inductive Stream (chunk : Decoder) : Bool → Nat → List Row → Bytes → Prop where
  | nil (firstRow : Bool) (pos : Nat) : Stream chunk firstRow pos [] []
  | cons {firstRow pos head rest bytes tail}
      (nonempty : head ≠ [])
      (oneChunk : ∀ suffix, chunk firstRow pos (head.length + rest.length) (bytes ++ suffix) =
        some (normalizeRows firstRow head, suffix))
      (later : Stream chunk false (pos + 7 * head.length) rest tail) :
      Stream chunk firstRow pos (head ++ rest) (bytes ++ tail)

theorem Stream.decodeSteps {chunk : Decoder} {firstRow : Bool} {pos : Nat}
    {rows : List Row} {bytes : Bytes} (packed : Stream chunk firstRow pos rows bytes) :
    ∀ fuel, rows.length ≤ fuel → ∀ suffix,
      TapeStream.decodeSteps chunk fuel firstRow pos rows.length (bytes ++ suffix) =
        some (normalizeRows firstRow rows, suffix) := by
  induction packed with
  | nil firstRow pos =>
    intro fuel _ suffix
    cases fuel <;> simp [TapeStream.decodeSteps, TapeWriter.canonicalRows]
  | @cons firstRow pos head rest bytes tail nonempty oneChunk later ih =>
    intro fuel enough suffix
    have positive : 0 < head.length := List.length_pos_iff.mpr nonempty
    have rowsPositive : head.length + rest.length ≠ 0 := by omega
    cases fuel with
    | zero => simp only [List.length_append] at enough; omega
    | succ fuel =>
      have restFits : rest.length ≤ fuel := by simp at enough; omega
      have good : ¬(head.length = 0 ∨ head.length + rest.length < head.length) := by omega
      simp only [List.length_append, List.append_assoc, TapeStream.decodeSteps, rowsPositive, ↓reduceIte,
        oneChunk, normalizeRows_length, good, Nat.add_sub_cancel_left, ih fuel restFits,
        normalizeRows_append firstRow nonempty]

theorem Stream.decodeRows {chunk : Decoder} {firstRow : Bool} {pos : Nat}
    {rows : List Row} {bytes : Bytes} (packed : Stream chunk firstRow pos rows bytes) (suffix : Bytes) :
    decodeRowsWith chunk firstRow pos rows.length (bytes ++ suffix) =
      some (normalizeRows firstRow rows, suffix) :=
  packed.decodeSteps _ (Nat.le_refl _) suffix

structure Packed (firstRow : Bool) (pos : Nat) (rows : List Row) where
  bytes : Bytes
  stream : Stream TapeDispatch.decodeChunk firstRow pos rows bytes
  rowDensity : rows.length ≤ 85 * bytes.length
  byteBound : bytes.length ≤ 31 * rows.length
  octets : ∀ byte ∈ bytes, byte < 256

theorem Packed.bytesPositive {firstRow : Bool} {pos : Nat} {rows : List Row}
    (packed : Packed firstRow pos rows) (nonempty : rows ≠ []) : 0 < packed.bytes.length := by
  have positive := List.length_pos_iff.mpr nonempty
  have density := packed.rowDensity
  omega

/-- Repeat the writer's production-order chunk selection, consuming the
selected number of rows and updating the relative word position. -/
def packRows (firstRow : Bool) (pos : Nat) (rows : List Row)
    (initial : firstRow = true → pos = 0) (later : firstRow = false → 7 ≤ pos)
    (capacity : pos + 7 * rows.length + 7 < 2 ^ 32)
    (valid : ∀ row ∈ rows, TapeWriter.ValidRow row) : Packed firstRow pos rows := by
  match rows with
  | [] => exact ⟨[], .nil _ _, by simp, by simp, by simp⟩
  | head :: tail =>
    have offset : TapeWriter.Position firstRow pos := ⟨initial, later, by simp at capacity; omega⟩
    let chunk := TapeWriter.writeChunk firstRow pos head tail offset (valid head (by simp))
    let taken := (head :: tail).take chunk.count
    let rest := (head :: tail).drop chunk.count
    have positive := chunk.positive
    have available := chunk.available
    have splitRows : taken ++ rest = head :: tail := List.take_append_drop _ _
    have takeCount : taken.length = chunk.count := by
      rw [show taken = (head :: tail).take chunk.count by rfl, List.length_take, Nat.min_eq_left available]
    have restCount : rest.length = (head :: tail).length - chunk.count := List.length_drop
    have smaller : rest.length < (head :: tail).length := by omega
    have restCapacity : pos + 7 * chunk.count + 7 * rest.length + 7 < 2 ^ 32 := by omega
    have restValid : ∀ row ∈ rest, TapeWriter.ValidRow row :=
      fun row mem => valid row (List.mem_of_mem_drop mem)
    let packed := packRows false (pos + 7 * chunk.count) rest (by simp) (by omega)
      restCapacity restValid
    have step : ∀ suffix, TapeDispatch.decodeChunk firstRow pos (taken.length + rest.length)
        (chunk.bytes ++ suffix) = some (normalizeRows firstRow taken, suffix) := by
      intro suffix
      rw [← List.length_append, splitRows]
      exact chunk.decodes suffix
    have nonempty : taken ≠ [] := List.length_pos_iff.mp (by omega)
    have restStream : Stream TapeDispatch.decodeChunk false (pos + 7 * taken.length) rest packed.bytes := by
      rw [takeCount]
      exact packed.stream
    have totalCount : chunk.count + rest.length = (head :: tail).length := by
      simpa only [List.length_append, takeCount] using congrArg List.length splitRows
    refine ⟨chunk.bytes ++ packed.bytes, splitRows ▸ Stream.cons nonempty step restStream, ?_, ?_, ?_⟩
    · rw [List.length_append, ← totalCount, Nat.mul_add]
      exact Nat.add_le_add chunk.rowDensity packed.rowDensity
    · rw [List.length_append, ← totalCount, Nat.mul_add]
      exact Nat.add_le_add chunk.byteBound packed.byteBound
    · intro byte present
      rcases List.mem_append.mp present with chunkByte | restByte
      · exact chunk.octets byte chunkByte
      · exact packed.octets byte restByte
termination_by rows.length
decreasing_by exact smaller

theorem packRows_roundTrip (firstRow : Bool) (pos : Nat) (rows : List Row)
    (initial : firstRow = true → pos = 0) (later : firstRow = false → 7 ≤ pos)
    (capacity : pos + 7 * rows.length + 7 < 2 ^ 32)
    (valid : ∀ row ∈ rows, TapeWriter.ValidRow row) (suffix : Bytes) :
    decodeRows firstRow pos rows.length
        ((packRows firstRow pos rows initial later capacity valid).bytes ++ suffix) =
      some (normalizeRows firstRow rows, suffix) :=
  (packRows firstRow pos rows initial later capacity valid).stream.decodeRows suffix

/-- Start a retained tape at relative row zero. The cache reservation
and in-tape biased links give the chunk writer's arithmetic bounds. -/
def packTape (rows : List Row) (start : Nat)
    (reserved : start + 3 + (31 * rows.length + 3) / 4 < 2 ^ 32)
    (words : ∀ row ∈ rows, TapeWriter.Words32 row)
    (jump : ∀ row ∈ rows, row.op = 23 → row.right < 7 * rows.length)
    (phi : ∀ row ∈ rows, row.op = 38 → row.left < 7 * rows.length) : Packed true 0 rows :=
  packRows true 0 rows (by simp) (by simp)
    (by have := TapeWriter.reserved_tape_fits rows.length start reserved; omega)
    (fun row mem =>
      TapeWriter.ValidRow.ofReservation row rows.length start (words row mem) reserved
        (jump row mem) (phi row mem))

structure Header where
  result : Nat
  wordCount : Nat
  byteCount : Nat
  deriving DecidableEq, Repr

structure Record where
  result : Nat
  wordCount : Nat
  byteCount : Nat
  rows : List Row
  deriving DecidableEq, Repr

def bodyWords (byteCount : Nat) : Nat := (byteCount + 3) / 4

def Record.cacheWords (record : Record) : Nat := 3 + bodyWords record.byteCount

def Header.encode (header : Header) : Bytes :=
  storeBytes 4 header.result ++ storeBytes 4 header.wordCount ++ storeBytes 4 header.byteCount

def decodeHeader (bytes : Bytes) : Option (Header × Bytes) :=
  match loadBytes 4 bytes with
  | none => none
  | some (result, rest) =>
    match loadBytes 4 rest with
    | none => none
    | some (wordCount, rest) =>
      match loadBytes 4 rest with
      | none => none
      | some (byteCount, rest) => some (⟨result, wordCount, byteCount⟩, rest)

theorem header_roundTrip (header : Header) (suffix : Bytes)
    (resultFits : header.result < 256 ^ 4) (wordFits : header.wordCount < 256 ^ 4)
    (byteFits : header.byteCount < 256 ^ 4) :
    decodeHeader (header.encode ++ suffix) = some (header, suffix) := by
  simp only [Header.encode, List.append_assoc, decodeHeader,
    loadBytes_storeBytes _ _ _ resultFits, loadBytes_storeBytes _ _ _ wordFits,
    loadBytes_storeBytes _ _ _ byteFits]

/-- Loader checks include a complete padded byte extent, a positive whole
row count, and the maximum expansion ratio (255 rows in three bytes). -/
def Header.fits (header : Header) (available : Nat) : Prop :=
  header.wordCount ≠ 0 ∧ header.wordCount % 7 = 0 ∧
    header.wordCount / 7 ≤ header.byteCount * 85 ∧ 4 * bodyWords header.byteCount ≤ available

instance (header : Header) (available : Nat) : Decidable (header.fits available) :=
  inferInstanceAs (Decidable (_ ∧ _ ∧ _ ∧ _))

def padding (bytes : Bytes) : Bytes :=
  List.replicate (4 * bodyWords bytes.length - bytes.length) 0

theorem padded_length (bytes : Bytes) : (bytes ++ padding bytes).length = 4 * bodyWords bytes.length := by
  simp only [List.length_append, padding, List.length_replicate]
  unfold bodyWords
  omega

def recordBytes (result wordCount : Nat) (body : Bytes) : Bytes :=
  (Header.mk result wordCount body.length).encode ++ (body ++ padding body)

theorem Header.encode_length (header : Header) : header.encode.length = 12 := by
  simp [Header.encode, TapePacking.storeBytes]

theorem recordBytes_length (result wordCount : Nat) (body : Bytes) :
    (recordBytes result wordCount body).length = 4 * (3 + bodyWords body.length) := by
  unfold recordBytes
  rw [List.length_append, Header.encode_length, padded_length]
  omega

private theorem storeBytes_octets (width word byte : Nat) (present : byte ∈ storeBytes width word) :
    byte < 256 := by
  induction width generalizing word with
  | zero => simp [TapePacking.storeBytes] at present
  | succ width ih =>
    simp only [TapePacking.storeBytes, List.mem_cons] at present
    rcases present with rfl | rest
    · exact Nat.mod_lt _ (by decide)
    · exact ih _ rest

theorem recordBytes_octets (result wordCount : Nat) {body : Bytes}
    (bodyOctets : ∀ byte ∈ body, byte < 256)
    (byte : Nat) (present : byte ∈ recordBytes result wordCount body) : byte < 256 := by
  simp only [recordBytes, Header.encode, List.mem_append] at present
  rcases present with ((resultByte | wordByte) | sizeByte) | bodyByte | paddingByte
  · exact storeBytes_octets _ _ _ resultByte
  · exact storeBytes_octets _ _ _ wordByte
  · exact storeBytes_octets _ _ _ sizeByte
  · exact bodyOctets _ bodyByte
  · have zero := List.eq_of_mem_replicate (by exact paddingByte)
    omega

/-- Interpret one record and return trailing compressed bytes after its
padding. Row decoding cannot use the padding or later records as input. -/
def decodeRecordWith (chunk : Decoder) (bytes : Bytes) : Option (Record × Bytes) :=
  match decodeHeader bytes with
  | none => none
  | some (header, payload) =>
    if header.fits payload.length then
      match decodeRowsWith chunk true 0 (header.wordCount / 7) (payload.take header.byteCount) with
      | some (rows, []) =>
        some (⟨header.result, header.wordCount, header.byteCount, rows⟩,
          payload.drop (4 * bodyWords header.byteCount))
      | _ => none
    else none

def decodeRecord := decodeRecordWith TapeDispatch.decodeChunk

theorem decodeRecordWith_body_substream {chunk : Decoder} {input : Bytes} {record : Record} {tail : Bytes}
    (decoded : decodeRecordWith chunk input = some (record, tail)) :
    ∃ header payload,
      decodeHeader input = some (header, payload) ∧ header.fits payload.length ∧
      decodeRowsWith chunk true 0 (header.wordCount / 7) (payload.take header.byteCount) =
        some (record.rows, []) ∧ record.wordCount = header.wordCount ∧
      tail = payload.drop (4 * bodyWords header.byteCount) := by
  unfold decodeRecordWith at decoded
  cases read : decodeHeader input with
  | none => simp [read] at decoded
  | some data =>
    obtain ⟨header, payload⟩ := data
    by_cases fits : header.fits payload.length
    · cases body : decodeRowsWith chunk true 0 (header.wordCount / 7) (payload.take header.byteCount) with
      | none => simp [read, fits, body] at decoded
      | some data =>
        obtain ⟨rows, remainder⟩ := data
        cases remainder with
        | nil =>
          simp [read, fits, body] at decoded
          obtain ⟨rfl, rfl⟩ := decoded
          exact ⟨header, payload, rfl, fits, body, rfl, rfl⟩
        | cons => simp [read, fits, body] at decoded
    · simp [read, fits] at decoded

theorem decodeRecordWith_wordCount {chunk : Decoder} {input : Bytes} {record : Record} {tail : Bytes}
    (decoded : decodeRecordWith chunk input = some (record, tail)) :
    record.wordCount = 7 * record.rows.length := by
  obtain ⟨header, payload, _, fits, body, count, _⟩ := decodeRecordWith_body_substream decoded
  have readRows := decodeRowsWith_length body
  have aligned := fits.2.1
  omega

/-- Frame a successfully encoded mixed stream. The input is its whole
normalized tape, including the first row. The suffix begins at the next
cache word after the emitted record. -/
theorem Stream.decodeRecord {chunk : Decoder} {rows : List Row} {bytes : Bytes}
    (packed : Stream chunk true 0 rows bytes) (result : Nat) (suffix : Bytes)
    (nonempty : rows ≠ []) (resultFits : result < 256 ^ 4) (wordFits : 7 * rows.length < 256 ^ 4)
    (byteFits : bytes.length < 256 ^ 4) (density : rows.length ≤ bytes.length * 85) :
    decodeRecordWith chunk (recordBytes result (7 * rows.length) bytes ++ suffix) =
      some (⟨result, 7 * rows.length, bytes.length, normalizeRows true rows⟩, suffix) := by
  let header : Header := ⟨result, 7 * rows.length, bytes.length⟩
  let padded := bytes ++ padding bytes
  have positive : 0 < rows.length := List.length_pos_iff.mpr nonempty
  have count : header.wordCount / 7 = rows.length := by change (7 * rows.length) / 7 = _; omega
  have fits : header.fits (padded ++ suffix).length := by
    unfold Header.fits
    rw [count, List.length_append]
    have paddedFits : padded.length = 4 * bodyWords header.byteCount := padded_length bytes
    rw [paddedFits]
    change 7 * rows.length ≠ 0 ∧ (7 * rows.length) % 7 = 0 ∧
      rows.length ≤ bytes.length * 85 ∧ _
    exact ⟨by omega, by omega, density, Nat.le_add_right _ _⟩
  have body : (padded ++ suffix).take header.byteCount = bytes := by simp [padded, header, List.append_assoc]
  have tail : (padded ++ suffix).drop (4 * bodyWords header.byteCount) = suffix := by
    have paddedFits : padded.length = 4 * bodyWords header.byteCount := padded_length bytes
    rw [← paddedFits]
    exact List.drop_left
  have stream : decodeRowsWith chunk true 0 rows.length bytes = some (normalizeRows true rows, []) :=
    by simpa using packed.decodeRows []
  change decodeRecordWith chunk (header.encode ++ padded ++ suffix) = _
  rw [List.append_assoc, decodeRecordWith, header_roundTrip header _ resultFits wordFits byteFits]
  simp only [fits, ↓reduceIte, count, body, stream, tail]
  rfl

theorem Packed.decodeRecord {rows : List Row} (packed : Packed true 0 rows) (result : Nat)
    (suffix : Bytes) (nonempty : rows ≠ []) (resultFits : result < 256 ^ 4)
    (wordFits : 7 * rows.length < 256 ^ 4) (byteFits : packed.bytes.length < 256 ^ 4) :
    TapeStream.decodeRecord (recordBytes result (7 * rows.length) packed.bytes ++ suffix) =
      some (⟨result, 7 * rows.length, packed.bytes.length, normalizeRows true rows⟩, suffix) :=
  packed.stream.decodeRecord result suffix nonempty resultFits wordFits byteFits
    (by simpa only [Nat.mul_comm] using packed.rowDensity)

private def validRowFields (row : Row) : Prop :=
  row.op < 2 ^ 32 ∧ row.left < 2 ^ 32 ∧ row.right < 2 ^ 32 ∧ row.f3 < 2 ^ 32 ∧
    row.f4 < 2 ^ 32 ∧ row.f5 < 2 ^ 32 ∧ row.ty < 2 ^ 32 ∧
    (row.op = 23 → row.right + 32768 < 2 ^ 32) ∧ (row.op = 38 → row.left + 32768 < 2 ^ 32)

private instance (row : Row) : Decidable (validRowFields row) := by
  unfold validRowFields
  infer_instance

private theorem validRows_of_check {rows : List Row}
    (checked : rows.all (fun row => decide (validRowFields row)) = true) :
    ∀ row ∈ rows, TapeWriter.ValidRow row := by
  intro row present
  have fields := of_decide_eq_true (List.all_eq_true.mp checked row present)
  obtain ⟨op, left, right, f3, f4, f5, ty, jump, phi⟩ := fields
  exact ⟨⟨op, left, right, f3, f4, f5, ty⟩, jump, phi⟩

private def packReserved (start : Nat) (rows : List Row)
    (reserved : start + 3 + (31 * rows.length + 3) / 4 < 2 ^ 32)
    (checked : rows.all (fun row => decide (validRowFields row)) = true) : Packed true 0 rows :=
  packRows true 0 rows (by simp) (by simp)
    (by have := TapeWriter.reserved_tape_fits rows.length start reserved; omega)
    (validRows_of_check checked)

/-- Emit a complete retained record, with its little-endian header and
zero padding, after checking the word reservation and U32 header fields.
The source rows must satisfy the preconditions for the biased encodings. -/
def packRecord (start result : Nat) (rows : List Row) : Option Bytes :=
  if accepted : rows ≠ [] ∧ result < 256 ^ 4 ∧
      start + 3 + (31 * rows.length + 3) / 4 < 2 ^ 32 ∧
      rows.all (fun row => decide (validRowFields row)) = true then
    let packed := packReserved start rows accepted.2.2.1 accepted.2.2.2
    if packed.bytes.length < 256 ^ 4 then
      some (recordBytes result (7 * rows.length) packed.bytes)
    else none
  else none

theorem packRecord_sound {start result : Nat} {rows : List Row} {bytes : Bytes}
    (encoded : packRecord start result rows = some bytes) : ∃ packed : Packed true 0 rows,
    bytes = recordBytes result (7 * rows.length) packed.bytes ∧
    ∀ suffix, decodeRecord (bytes ++ suffix) =
      some (⟨result, 7 * rows.length, packed.bytes.length, normalizeRows true rows⟩, suffix) := by
  unfold packRecord at encoded
  split at encoded
  next accepted =>
    dsimp only at encoded
    split at encoded
    next byteFits =>
      let packed := packReserved start rows accepted.2.2.1 accepted.2.2.2
      have wordFits : 7 * rows.length < 256 ^ 4 := by
        have := TapeWriter.reserved_tape_fits rows.length start accepted.2.2.1
        omega
      have exactBytes : bytes = recordBytes result (7 * rows.length) packed.bytes :=
        (Option.some.inj encoded).symm
      refine ⟨packed, exactBytes, fun suffix => ?_⟩
      rw [exactBytes]
      exact packed.decodeRecord result suffix accepted.1 accepted.2.1 wordFits byteFits
    next => contradiction
  next => contradiction

/-- The checked record writer emits the frame of the concrete stream
writer once the reservation, source rows, and final byte count fit. -/
theorem packRecord_complete (start result : Nat) (rows : List Row) (nonempty : rows ≠ [])
    (resultFits : result < 256 ^ 4)
    (reserved : start + 3 + (31 * rows.length + 3) / 4 < 2 ^ 32)
    (capacity : 0 + 7 * rows.length + 7 < 2 ^ 32)
    (valid : ∀ row ∈ rows, TapeWriter.ValidRow row)
    (byteFits : (packRows true 0 rows (by simp) (by simp) capacity valid).bytes.length < 256 ^ 4) :
    packRecord start result rows = some (recordBytes result (7 * rows.length)
      (packRows true 0 rows (by simp) (by simp) capacity valid).bytes) := by
  have checked : rows.all (fun row => decide (validRowFields row)) = true := by
    apply List.all_eq_true.mpr
    intro row member
    have fields := valid row member
    exact decide_eq_true ⟨fields.op, fields.left, fields.right, fields.f3, fields.f4,
      fields.f5, fields.ty, fields.jumpBias, fields.phiBias⟩
  have accepted := And.intro nonempty (And.intro resultFits (And.intro reserved checked))
  rw [packRecord, dite_eq_left accepted]
  let packed := packRows true 0 rows (by simp) (by simp) capacity valid
  change (if packed.bytes.length < 256 ^ 4 then
    some (recordBytes result (7 * rows.length) packed.bytes) else none) = _
  exact ite_eq_left byteFits

def rowWords (row : Row) : List Nat :=
  [row.op, row.left, row.right, row.f3, row.f4, row.f5, row.ty]

def tapeWords (rows : List Row) : List Nat := rows.flatMap rowWords

@[simp] theorem tapeWords_length (rows : List Row) : (tapeWords rows).length = 7 * rows.length := by
  induction rows with
  | nil => rfl
  | cons row rows ih => simp [tapeWords, rowWords] at ih ⊢; omega

structure Loaded where
  result : Nat
  nextCache : Nat
  nextOutput : Nat
  words : List Nat
  deriving DecidableEq, Repr

/-- The loader reads a word-indexed record and appends its decoded words
to a distinct output slot. The output cursor does not affect row-relative
decoding. -/
def loadRecordAt (start : Nat) (cache : Bytes) (output : List Nat) : Option Loaded :=
  if cache.length % 4 = 0 ∧ cache.length / 4 < 256 ^ 4 ∧ start ≤ cache.length / 4 then
    match decodeRecord (cache.drop (4 * start)) with
    | none => none
    | some (record, _) =>
      if output.length + record.wordCount < 256 ^ 4 then
        some ⟨record.result, start + record.cacheWords, output.length + record.wordCount,
          output ++ tapeWords record.rows⟩
      else none
  else none

theorem Stream.loadRecordAt {rows : List Row} {bytes : Bytes}
    (packed : Stream TapeDispatch.decodeChunk true 0 rows bytes) (result start : Nat)
    (earlier suffix : Bytes) (output : List Nat)
    (prefixSize : earlier.length = 4 * start) (aligned : suffix.length % 4 = 0)
    (cacheFits : start + 3 + bodyWords bytes.length + suffix.length / 4 < 256 ^ 4)
    (outputFits : output.length + 7 * rows.length < 256 ^ 4)
    (nonempty : rows ≠ []) (resultFits : result < 256 ^ 4)
    (byteFits : bytes.length < 256 ^ 4) (density : rows.length ≤ bytes.length * 85) :
    loadRecordAt start (earlier ++ recordBytes result (7 * rows.length) bytes ++ suffix) output =
      some ⟨result, start + 3 + bodyWords bytes.length, output.length + 7 * rows.length,
        output ++ tapeWords (normalizeRows true rows)⟩ := by
  let frame := recordBytes result (7 * rows.length) bytes
  have frameSize : frame.length = 4 * (3 + bodyWords bytes.length) := recordBytes_length _ _ _
  have length : (earlier ++ frame ++ suffix).length = 4 * start + (4 * (3 + bodyWords bytes.length)) +
      suffix.length := by simp [prefixSize, frameSize, Nat.add_assoc]
  have guard : (earlier ++ frame ++ suffix).length % 4 = 0 ∧
      (earlier ++ frame ++ suffix).length / 4 < 256 ^ 4 ∧
      start ≤ (earlier ++ frame ++ suffix).length / 4 := by rw [length]; omega
  have offset : (earlier ++ frame ++ suffix).drop (4 * start) = frame ++ suffix := by
    rw [← prefixSize, List.append_assoc]
    exact List.drop_left
  have wordFits : 7 * rows.length < 256 ^ 4 := by omega
  have decoded : TapeStream.decodeRecord (frame ++ suffix) =
      some (⟨result, 7 * rows.length, bytes.length, normalizeRows true rows⟩, suffix) :=
    packed.decodeRecord result suffix nonempty resultFits wordFits byteFits density
  change TapeStream.loadRecordAt start (earlier ++ frame ++ suffix) output = _
  simp only [TapeStream.loadRecordAt, guard, ↓reduceIte, offset, decoded, outputFits, Record.cacheWords,
    Nat.add_assoc, and_self]

end Dewdrop.TapeStream
