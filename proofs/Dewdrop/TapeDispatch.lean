import Dewdrop.TapeSpecial

/-!
# Retained tape row dispatch

The reader follows the branch order in `ds_compiler_load_tape` after reading the
three cache header words. The numeric input cells represent bytes below 256.
Positions count U32 words relative to the beginning of this tape. The caller
supplies whether this is its first row and the remaining output row budget.

The production short generic fast paths use the same two-bit field widths as
the checked generic reader. Here both paths use the bounded field reader and
consume only the width-tagged payload. Pointer loads, output stores, and the
cache header are outside this dispatcher.
-/

namespace Dewdrop.TapeDispatch

open TapePacking TapeSpecial

inductive ChunkKind where
  | delta | argument | small | marker | run | generic
  deriving DecidableEq, Repr

def markerPrefix (low : Nat) : Prop :=
  low < 4 ∨ (7 ≤ low ∧ low ≤ 39 ∧ low % 4 = 3)

instance (low : Nat) : Decidable (markerPrefix low) := by unfold markerPrefix; infer_instance

private def runPrefix (low : Nat) (tail : Bytes) : Prop :=
  (low = 128 ∨ low = 129) ∧ tail.head? = some 128

private instance (low : Nat) (tail : Bytes) : Decidable (runPrefix low tail) := by
  unfold runPrefix
  infer_instance

/-- The escape is itself routed to the generic tag reader, which checks the
next low byte and high byte as in the production decoder. Reserved delta or
run prefixes never fall through if their payload is malformed. -/
def dispatch (firstRow : Bool) : Bytes → Option ChunkKind
  | [] => none
  | low :: tail =>
    if deltaPrefix firstRow low then
      if low = 255 then some .generic else some .delta
    else if low = 127 ∨ argumentPrefix low then some .argument
    else if smallPrefix low then some .small
    else if markerPrefix low then some .marker
    else if runPrefix low tail then some .run
    else some .generic

def rowOfWords (words : List UInt32) : Row :=
  ⟨(words[0]?.getD 0).toNat, (words[1]?.getD 0).toNat, (words[2]?.getD 0).toNat,
    (words[3]?.getD 0).toNat, (words[4]?.getD 0).toNat, (words[5]?.getD 0).toNat,
    (words[6]?.getD 0).toNat⟩

def wordsOfRow (row : Row) : List UInt32 :=
  [UInt32.ofNat row.op, UInt32.ofNat row.left, UInt32.ofNat row.right, UInt32.ofNat row.f3,
   UInt32.ofNat row.f4, UInt32.ofNat row.f5, UInt32.ofNat row.ty]

theorem rowOfWords_wordsOfRow (row : Row)
    (fits : ∀ field ∈ [row.op, row.left, row.right, row.f3, row.f4, row.f5, row.ty], field < 2^32) :
    rowOfWords (wordsOfRow row) = row := by
  rcases row with ⟨op, left, right, f3, f4, f5, ty⟩
  simp only [List.mem_cons, List.not_mem_nil, or_false] at fits
  simp [rowOfWords, wordsOfRow, Nat.mod_eq_of_lt, fits]

def genericWidths : Nat → Nat → List Nat
  | 0, _ => []
  | count + 1, tag => fieldWidth (tag % 4) :: genericWidths count (tag / 4)

theorem unpackFields_widths (count tag : Nat) (bytes : Bytes) :
    unpackFields count tag bytes =
      (readPayload (genericWidths count tag) bytes).map
        fun (values, suffix) => (values.map UInt32.ofNat, suffix) := by
  induction count generalizing tag bytes with
  | zero => rfl
  | succ count ih =>
    cases loaded : loadBytes (fieldWidth (tag % 4)) bytes with
    | none => simp [unpackFields, genericWidths, readPayload, loaded]
    | some field =>
      obtain ⟨value, remaining⟩ := field
      cases payload : readPayload (genericWidths count (tag / 4)) remaining with
      | none => simp [unpackFields, genericWidths, readPayload, loaded, ih, payload]
      | some result =>
        obtain ⟨values, suffix⟩ := result
        simp [unpackFields, genericWidths, readPayload, loaded, ih, payload]

/-- The widths extracted by the production decoder's general short-tag fast
path before it reads the type byte. -/
def shortWidths (packed : Nat) : List Nat :=
  [fieldWidth (packed % 4), fieldWidth (packed / 4 % 4), fieldWidth (packed / 16 % 4),
    packed / 64 % 2, 0, 0, 1]

private theorem short_width_table : ∀ packed : Fin 124,
    genericWidths 7 (packed.val ^^^ 4096) = shortWidths packed.val := by decide

theorem short_generic_widths {low : Nat} (lower : 4 ≤ low) (upper : low < 128) :
    genericWidths 7 ((low - 4) ^^^ 4096) = shortWidths (low - 4) :=
  short_width_table ⟨low - 4, by omega⟩

/-- The production scalar fast path uses the same short tag, with a one-byte
opcode and two variable-width operands. -/
def scalarWidths (packed : Nat) : List Nat :=
  [1, fieldWidth (packed / 4 % 4), fieldWidth (packed / 16 % 4), 0, 0, 0, 1]

private theorem scalar_width_table : ∀ offset : Fin 16,
    genericWidths 7 ((4 * offset.val + 1) ^^^ 4096) = scalarWidths (4 * offset.val + 1) := by decide

theorem short_scalar_widths {low : Nat} (lower : 4 ≤ low) (upper : low ≤ 65) (scalarTag : low % 4 = 1) :
    genericWidths 7 ((low - 4) ^^^ 4096) = scalarWidths (low - 4) := by
  let offset : Fin 16 := ⟨(low - 5) / 4, by omega⟩
  have packed : low - 4 = 4 * offset.val + 1 := by change low - 4 = 4 * ((low - 5) / 4) + 1; omega
  rw [packed, scalar_width_table offset]

theorem runtime_width_table (kind : Fin 4) :
    ((0x4210 >>> (kind.val * 4)) &&& 15) = fieldWidth kind.val := by
  have all : ∀ kind : Fin 4, ((0x4210 >>> (kind.val * 4)) &&& 15) = fieldWidth kind.val := by decide
  exact all kind

/-- A four-byte little-endian fast-path load, masked to the selected width,
    yields the field the bounded reader consumes. The lookahead bytes after
    that width stay in the returned suffix. -/
theorem masked_word_read (width byte0 byte1 byte2 byte3 : Nat) (tail : Bytes)
    (fits : width ≤ 4) (b0 : byte0 < 256) (b1 : byte1 < 256)
    (b2 : byte2 < 256) (b3 : byte3 < 256) :
    let bytes := byte0 :: byte1 :: byte2 :: byte3 :: tail
    let word := byte0 + 256 * (byte1 + 256 * (byte2 + 256 * byte3))
    loadBytes width bytes = some (word &&& (2^(width * 8) - 1), bytes.drop width) := by
  dsimp only
  rw [Nat.and_two_pow_sub_one_eq_mod]
  have supported : width = 0 ∨ width = 1 ∨ width = 2 ∨ width = 3 ∨ width = 4 := by omega
  rcases supported with rfl | rfl | rfl | rfl | rfl <;>
    simp [loadBytes, Option.pure_def] <;> omega

private theorem loadBytes_cursor {width value : Nat} {bytes suffix : Bytes}
    (read : loadBytes width bytes = some (value, suffix)) :
    suffix <:+ bytes ∧ bytes.length = width + suffix.length := by
  induction width generalizing bytes value suffix with
  | zero =>
    simp [loadBytes] at read
    obtain ⟨_, rfl⟩ := read
    simp
  | succ width ih =>
    cases bytes with
    | nil => simp [loadBytes] at read
    | cons low tail =>
      cases loaded : loadBytes width tail with
      | none => simp [loadBytes, loaded] at read
      | some field =>
        obtain ⟨high, remaining⟩ := field
        simp [loadBytes, loaded] at read
        obtain ⟨_, rfl⟩ := read
        obtain ⟨⟨consumed, rfl⟩, length⟩ := ih loaded
        constructor
        · exact ⟨low :: consumed, rfl⟩
        · simp only [List.length_cons]
          omega

theorem readPayload_cursor {widths fields : List Nat} {bytes suffix : Bytes}
    (read : readPayload widths bytes = some (fields, suffix)) :
    suffix <:+ bytes ∧ bytes.length = widths.sum + suffix.length := by
  induction widths generalizing bytes fields suffix with
  | nil =>
    simp [readPayload] at read
    obtain ⟨_, rfl⟩ := read
    simp
  | cons width widths ih =>
    cases loaded : loadBytes width bytes with
    | none => simp [readPayload, loaded] at read
    | some field =>
      obtain ⟨value, remaining⟩ := field
      cases payload : readPayload widths remaining with
      | none => simp [readPayload, loaded, payload] at read
      | some result =>
        obtain ⟨rest, unread⟩ := result
        simp [readPayload, loaded, payload] at read
        obtain ⟨_, rfl⟩ := read
        obtain ⟨fieldSuffix, fieldLength⟩ := loadBytes_cursor loaded
        obtain ⟨payloadSuffix, payloadLength⟩ := ih payload
        refine ⟨payloadSuffix.trans fieldSuffix, ?_⟩
        simp only [List.sum_cons]
        omega

theorem readPayload_truncated {widths : List Nat} {bytes : Bytes}
    (short : bytes.length < widths.sum) : readPayload widths bytes = none := by
  cases read : readPayload widths bytes with
  | none => rfl
  | some result =>
    obtain ⟨fields, suffix⟩ := result
    have length := (readPayload_cursor read).2
    omega

private theorem longTag_cursor {low tag : Nat} {bytes payload : Bytes}
    (decoded : (match bytes with
      | high :: rest => if high < 128 then some (low % 128 + high * 128, rest) else none
      | [] => none) = some (tag, payload)) :
    ∃ high, bytes = high :: payload := by
  cases bytes with
  | nil => cases decoded
  | cons high rest =>
    simp only at decoded
    split at decoded
    · cases decoded
      exact ⟨high, rfl⟩
    · contradiction

/-- A decoded width tag consumes one initial byte for a compact tag, two for
    an unescaped long tag, or three for the escape and its required long tag. -/
theorem genericTag_cursor {firstRow : Bool} {bytes payload : Bytes} {tag : Nat}
    (decoded : decodeGenericTag firstRow bytes = some (tag, payload)) :
    ∃ tagBytes, bytes = tagBytes ++ payload ∧ 0 < tagBytes.length ∧ tagBytes.length ≤ 3 := by
  cases bytes with
  | nil => cases decoded
  | cons low tail =>
    simp only [decodeGenericTag] at decoded
    split at decoded
    · split at decoded
      · cases tail with
        | nil => simp at decoded
        | cons escaped rest =>
          simp only at decoded
          split at decoded
          · obtain ⟨high, rfl⟩ := longTag_cursor decoded
            exact ⟨[low, escaped, high], rfl, by simp, by simp⟩
          · contradiction
      · contradiction
    · split at decoded
      · obtain ⟨high, rfl⟩ := longTag_cursor decoded
        exact ⟨[low, high], rfl, by simp, by simp⟩
      · split at decoded
        · cases decoded
          exact ⟨[low], rfl, by simp, by simp⟩
        · contradiction

def decodeGeneric (firstRow : Bool) (bytes : Bytes) : Option (Row × Bytes) := do
  let (tag, payload) ← decodeGenericTag firstRow bytes
  let (words, suffix) ← unpackFields 7 tag payload
  pure (rowOfWords words, suffix)

theorem decodeGeneric_cursor {firstRow : Bool} {bytes suffix : Bytes} {row : Row}
    (decoded : decodeGeneric firstRow bytes = some (row, suffix)) :
    suffix <:+ bytes ∧ ∃ tag headerBytes, 0 < headerBytes ∧ headerBytes ≤ 3 ∧
      bytes.length = headerBytes + (genericWidths 7 tag).sum + suffix.length := by
  cases tagRead : decodeGenericTag firstRow bytes with
  | none => simp [decodeGeneric, tagRead] at decoded
  | some header =>
    obtain ⟨tag, payload⟩ := header
    obtain ⟨tagBytes, splitBytes, positive, maxBytes⟩ := genericTag_cursor tagRead
    cases fieldsRead : readPayload (genericWidths 7 tag) payload with
    | none => simp [decodeGeneric, tagRead, unpackFields_widths, fieldsRead] at decoded
    | some found =>
      obtain ⟨fields, rest⟩ := found
      simp [decodeGeneric, tagRead, unpackFields_widths, fieldsRead] at decoded
      obtain ⟨_, rfl⟩ := decoded
      obtain ⟨fieldSuffix, width⟩ := readPayload_cursor fieldsRead
      rw [splitBytes, List.length_append, width, ← Nat.add_assoc]
      exact ⟨fieldSuffix.trans (List.suffix_append tagBytes payload), tag, tagBytes.length,
        positive, maxBytes, rfl⟩

theorem decodeDelta_cursor {firstRow : Bool} {pos : Nat} {bytes suffix : Bytes} {row : Row}
    (decoded : decodeDelta firstRow pos bytes = some (row, suffix)) :
    suffix <:+ bytes ∧ ∃ tag : DeltaTag, bytes.head? = some tag.byte ∧
      bytes.length = 1 + tag.widths.sum + suffix.length := by
  cases bytes with
  | nil => cases decoded
  | cons low tail =>
    simp only [decodeDelta] at decoded
    split at decoded
    · cases known : DeltaTag.fromByte low with
      | none => simp [known] at decoded
      | some tag =>
        have tagByte : tag.byte = low := by
          unfold DeltaTag.fromByte at known
          split at known <;> simp at known <;> subst tag <;> rfl
        cases fieldsRead : readPayload tag.widths tail with
        | none => simp [known, fieldsRead] at decoded
        | some found =>
          obtain ⟨fields, rest⟩ := found
          cases reconstructed : reconstructDelta pos tag fields with
          | none => simp [known, fieldsRead, reconstructed] at decoded
          | some actual =>
            simp [known, fieldsRead, reconstructed] at decoded
            obtain ⟨_, rfl⟩ := decoded
            obtain ⟨⟨used, part⟩, width⟩ := readPayload_cursor fieldsRead
            refine ⟨⟨low :: used, ?_⟩, tag, by simp [tagByte], ?_⟩
            · simpa using congrArg (low :: ·) part
            · simp only [List.length_cons]
              omega
    · contradiction

private def single : Option (Row × Bytes) → Option (List Row × Bytes) :=
  Option.map fun (row, suffix) => ([row], suffix)

private def decodeUnbounded (firstRow : Bool) (pos remainingRows : Nat) (bytes : Bytes) :
    Option (List Row × Bytes) :=
  match dispatch firstRow bytes with
  | none => none
  | some .delta => single (decodeDelta firstRow pos bytes)
  | some .argument => single (decodeCompactArgument pos bytes)
  | some .small => single (decodeSmall pos bytes)
  | some .marker => single (decodeMarker bytes)
  | some .run => decodeRun (remainingRows * 28) bytes
  | some .generic => single (decodeGeneric firstRow bytes)

/-- Decode one physical chunk and return its rows and exact unread suffix.
Runs may consume several of the remaining rows. -/
def decodeChunk (firstRow : Bool) (pos remainingRows : Nat) (bytes : Bytes) :
    Option (List Row × Bytes) := do
  let (rows, suffix) ← decodeUnbounded firstRow pos remainingRows bytes
  if 0 < rows.length ∧ rows.length ≤ remainingRows then some (rows, suffix) else none

theorem decodeChunk_extent {firstRow : Bool} {pos remainingRows : Nat} {bytes suffix : Bytes}
    {rows : List Row} (decoded : decodeChunk firstRow pos remainingRows bytes = some (rows, suffix)) :
    0 < rows.length ∧ rows.length ≤ remainingRows := by
  unfold decodeChunk at decoded
  cases next : decodeUnbounded firstRow pos remainingRows bytes with
  | none => simp [next] at decoded
  | some result =>
    obtain ⟨readRows, unread⟩ := result
    rw [next] at decoded
    change (if 0 < readRows.length ∧ readRows.length ≤ remainingRows then
      some (readRows, unread) else none) = some (rows, suffix) at decoded
    split at decoded
    · cases decoded
      assumption
    · contradiction

private theorem decodeChunk_single {firstRow : Bool} {pos remainingRows : Nat} {bytes suffix : Bytes}
    {row : Row} (room : 0 < remainingRows)
    (decoded : decodeUnbounded firstRow pos remainingRows bytes = some ([row], suffix)) :
    decodeChunk firstRow pos remainingRows bytes = some ([row], suffix) := by
  have fits : 1 ≤ remainingRows := by omega
  simp [decodeChunk, decoded, fits]

private theorem delta_dispatch {firstRow : Bool} {pos : Nat} {bytes suffix : Bytes} {row : Row}
    (decoded : decodeDelta firstRow pos bytes = some (row, suffix)) :
    dispatch firstRow bytes = some .delta := by
  cases bytes with
  | nil => simp [decodeDelta] at decoded
  | cons low tail =>
    simp only [decodeDelta] at decoded
    split at decoded
    · rename_i selected
      simp [dispatch, selected.1, selected.2]
    · contradiction

theorem decodeChunk_delta {firstRow : Bool} {pos remainingRows : Nat} {bytes suffix : Bytes} {row : Row}
    (decoded : decodeDelta firstRow pos bytes = some (row, suffix)) (room : 0 < remainingRows) :
    decodeChunk firstRow pos remainingRows bytes = some ([row], suffix) := by
  apply decodeChunk_single room
  simp [decodeUnbounded, delta_dispatch decoded, decoded, single]

private theorem arg_dispatch {firstRow : Bool} {pos : Nat} {bytes suffix : Bytes} {row : Row}
    (decoded : decodeCompactArgument pos bytes = some (row, suffix)) :
    dispatch firstRow bytes = some .argument := by
  cases bytes with
  | nil => simp [decodeCompactArgument] at decoded
  | cons low tail =>
    have selected : low = 127 ∨ argumentPrefix low := by
      by_cases packed : low = 127
      · exact Or.inl packed
      · by_cases argument : argumentPrefix low
        · exact Or.inr argument
        · simp [decodeCompactArgument, packed, argument] at decoded
    have noDelta : ¬ deltaPrefix firstRow low := by
      simp only [deltaPrefix, argumentPrefix] at *
      omega
    simp [dispatch, noDelta, selected]

theorem decodeChunk_compactArgument {firstRow : Bool} {pos remainingRows : Nat}
    {bytes suffix : Bytes} {row : Row}
    (decoded : decodeCompactArgument pos bytes = some (row, suffix)) (room : 0 < remainingRows) :
    decodeChunk firstRow pos remainingRows bytes = some ([row], suffix) := by
  apply decodeChunk_single room
  simp [decodeUnbounded, arg_dispatch decoded, decoded, single]

theorem decodeChunk_argument {firstRow : Bool} {pos remainingRows : Nat}
    {bytes suffix : Bytes} {row : Row}
    (decoded : decodeArgument firstRow pos bytes = some (row, suffix)) (room : 0 < remainingRows) :
    decodeChunk firstRow pos remainingRows bytes = some ([row], suffix) := by
  unfold decodeArgument at decoded
  split at decoded
  · exact decodeChunk_delta decoded room
  · exact decodeChunk_compactArgument decoded room

theorem argument_roundTrip {firstRow : Bool} {pos value next remainingRows : Nat}
    {bytes : Bytes} (written : encodeArgument firstRow pos value next = some bytes)
    (suffix : Bytes) (room : 0 < remainingRows) :
    decodeChunk firstRow pos remainingRows (bytes ++ suffix) = some ([scalar 5 value next 0], suffix) :=
  decodeChunk_argument (TapeSpecial.argument_roundTrip written suffix) room

private theorem small_dispatch {firstRow : Bool} {pos : Nat} {bytes suffix : Bytes} {row : Row}
    (decoded : decodeSmall pos bytes = some (row, suffix)) :
    dispatch firstRow bytes = some .small := by
  cases bytes with
  | nil => simp [decodeSmall] at decoded
  | cons low tail =>
    have selected : smallPrefix low := by
      by_cases selected : smallPrefix low
      · assumption
      · simp [decodeSmall, selected] at decoded
    have noDelta : ¬ deltaPrefix firstRow low := by
      simp only [deltaPrefix, smallPrefix] at *
      omega
    have noArgument : ¬ (low = 127 ∨ argumentPrefix low) := by
      simp only [argumentPrefix, smallPrefix] at *
      omega
    simp [dispatch, noDelta, noArgument, selected]

theorem decodeChunk_small {firstRow : Bool} {pos remainingRows : Nat} {bytes suffix : Bytes} {row : Row}
    (decoded : decodeSmall pos bytes = some (row, suffix)) (room : 0 < remainingRows) :
    decodeChunk firstRow pos remainingRows bytes = some ([row], suffix) := by
  apply decodeChunk_single room
  simp [decodeUnbounded, small_dispatch decoded, decoded, single]

private theorem marker_dispatch {firstRow : Bool} {bytes suffix : Bytes} {row : Row}
    (decoded : decodeMarker bytes = some (row, suffix)) :
    dispatch firstRow bytes = some .marker := by
  fun_cases decodeMarker bytes <;>
    simp_all [dispatch, deltaPrefix, argumentPrefix, smallPrefix, markerPrefix]
  have absent : decodeMarker bytes = none := by apply decodeMarker.eq_14 <;> assumption
  rw [absent] at decoded
  contradiction

theorem decodeChunk_marker {firstRow : Bool} {pos remainingRows : Nat} {bytes suffix : Bytes} {row : Row}
    (decoded : decodeMarker bytes = some (row, suffix)) (room : 0 < remainingRows) :
    decodeChunk firstRow pos remainingRows bytes = some ([row], suffix) := by
  apply decodeChunk_single room
  simp [decodeUnbounded, marker_dispatch decoded, decoded, single]

private theorem generic_dispatch {firstRow : Bool} {bytes payload : Bytes} {tag : Nat}
    (decoded : decodeGenericTag firstRow bytes = some (tag, payload)) :
    dispatch firstRow bytes = some .generic := by
  cases bytes with
  | nil => simp [decodeGenericTag] at decoded
  | cons low tail =>
    by_cases delta : deltaPrefix firstRow low
    · by_cases escaped : low = 255
      · rw [dispatch, ite_eq_left delta, ite_eq_left escaped]
      · simp [decodeGenericTag, delta, escaped] at decoded
    · by_cases long : 128 ≤ low
      · have noArgument : ¬ (low = 127 ∨ argumentPrefix low) := by
          unfold argumentPrefix
          omega
        have noSmall : ¬ smallPrefix low := by unfold smallPrefix; omega
        have noMarker : ¬ markerPrefix low := by unfold markerPrefix; omega
        have noRun : ¬ runPrefix low tail := by
          rintro ⟨ident, high⟩
          cases tail with
          | nil => simp at high
          | cons byte rest =>
            simp at high
            subst byte
            simp only [decodeGenericTag, delta, long, ↓reduceIte] at decoded
            change (if 128 < 128 then _ else none) = some (tag, payload) at decoded
            simp at decoded
        simp [dispatch, delta, noArgument, noSmall, noMarker, noRun]
      · have valid : 4 ≤ low ∧ (low % 4 ≠ 3 ∨ low < 7) := by
          by_cases valid : 4 ≤ low ∧ (low % 4 ≠ 3 ∨ low < 7)
          · exact valid
          · simp [decodeGenericTag, delta, long, valid] at decoded
        have noArgument : ¬ (low = 127 ∨ argumentPrefix low) := by
          unfold argumentPrefix
          omega
        have noSmall : ¬ smallPrefix low := by unfold smallPrefix; omega
        have noMarker : ¬ markerPrefix low := by unfold markerPrefix; omega
        have noRun : ¬ runPrefix low tail := by unfold runPrefix; omega
        simp [dispatch, delta, noArgument, noSmall, noMarker, noRun]

theorem decodeChunk_generic {firstRow : Bool} {pos remainingRows tag : Nat} {bytes payload suffix : Bytes}
    {words : List UInt32} (tagRead : decodeGenericTag firstRow bytes = some (tag, payload))
    (fieldsRead : unpackFields 7 tag payload = some (words, suffix)) (room : 0 < remainingRows) :
    decodeChunk firstRow pos remainingRows bytes = some ([rowOfWords words], suffix) := by
  apply decodeChunk_single room
  simp [decodeUnbounded, generic_dispatch tagRead, decodeGeneric, tagRead, fieldsRead, single]

theorem genericRow_roundTrip (firstRow : Bool) (pos remainingRows : Nat) (words : List UInt32)
    (suffix : Bytes) (seven : words.length = 7) (room : 0 < remainingRows) :
    decodeChunk firstRow pos remainingRows
      (encodeGenericTag firstRow (packFields words).1 ++ (packFields words).2 ++ suffix) =
        some ([rowOfWords words], suffix) := by
  have decoded := TapePacking.genericRow_roundTrip firstRow words suffix seven
  generalize bytesEq : encodeGenericTag firstRow (packFields words).1 ++ (packFields words).2 ++ suffix = bytes
    at decoded ⊢
  cases readTag : decodeGenericTag firstRow bytes with
  | none => simp [readTag] at decoded
  | some result =>
    obtain ⟨tag, payload⟩ := result
    rw [readTag] at decoded
    exact decodeChunk_generic readTag decoded room

/-- Both production short fast paths read the same fields and unread suffix
as the bounded generic fallback. Their lookahead checks only choose the load
strategy, and do not contribute to the consumed width. -/
theorem decodeChunk_short_fields {firstRow : Bool} {pos remainingRows low : Nat}
    {bytes suffix : Bytes} {fields : List Nat}
    (tagRead : decodeGenericTag firstRow (low :: bytes) = some ((low - 4) ^^^ 4096, bytes))
    (lower : 4 ≤ low) (upper : low < 128)
    (fieldsRead : readPayload (shortWidths (low - 4)) bytes = some (fields, suffix))
    (room : 0 < remainingRows) :
    decodeChunk firstRow pos remainingRows (low :: bytes) =
      some ([rowOfWords (fields.map UInt32.ofNat)], suffix) := by
  apply decodeChunk_generic tagRead _ room
  rw [unpackFields_widths, short_generic_widths lower upper, fieldsRead]
  rfl

theorem decodeChunk_short_scalar {firstRow : Bool} {pos remainingRows low : Nat}
    {bytes suffix : Bytes} {fields : List Nat}
    (tagRead : decodeGenericTag firstRow (low :: bytes) = some ((low - 4) ^^^ 4096, bytes))
    (lower : 4 ≤ low) (upper : low ≤ 65) (scalarTag : low % 4 = 1)
    (fieldsRead : readPayload (scalarWidths (low - 4)) bytes = some (fields, suffix))
    (room : 0 < remainingRows) :
    decodeChunk firstRow pos remainingRows (low :: bytes) =
      some ([rowOfWords (fields.map UInt32.ofNat)], suffix) := by
  apply decodeChunk_generic tagRead _ room
  rw [unpackFields_widths, short_scalar_widths lower upper scalarTag, fieldsRead]
  rfl

theorem decodeChunk_run (kind : RunKind) (count : Nat) (firstRow : Bool) (pos remainingRows : Nat)
    (suffix : Bytes) (positive : 0 < count) (fitsByte : count < 256) (room : count ≤ remainingRows) :
    decodeChunk firstRow pos remainingRows (encodeRun kind count ++ suffix) =
      some (List.replicate count kind.row, suffix) := by
  by_cases one : count = 1
  · subst count
    have available : 0 < remainingRows := by omega
    cases kind
    · exact decodeChunk_marker (by rfl : decodeMarker (encodeRun .tombstone 1 ++ suffix) = _) available
    · exact decodeChunk_marker (by rfl : decodeMarker (encodeRun .plannerBarrier 1 ++ suffix) = _) available
  · have roomBytes : count * 28 ≤ remainingRows * 28 := by omega
    have decoded := run_roundTrip kind count (remainingRows * 28) suffix positive fitsByte roomBytes
    have selected : dispatch firstRow (encodeRun kind count ++ suffix) = some .run := by
      cases kind <;> simp [encodeRun, one, dispatch, deltaPrefix, argumentPrefix,
        smallPrefix, markerPrefix, runPrefix]
    simp [decodeChunk, decodeUnbounded, selected, decoded, positive, room]

theorem decodeChunk_generic_truncated {firstRow : Bool} {pos remainingRows tag : Nat}
    {bytes payload : Bytes} (tagRead : decodeGenericTag firstRow bytes = some (tag, payload))
    (short : payload.length < (genericWidths 7 tag).sum) :
    decodeChunk firstRow pos remainingRows bytes = none := by
  simp [decodeChunk, decodeUnbounded, generic_dispatch tagRead, decodeGeneric, tagRead,
    unpackFields_widths, readPayload_truncated short, single]

theorem decodeChunk_delta_truncated (tag : DeltaTag) (pos remainingRows : Nat) {payload : Bytes}
    (short : payload.length < tag.widths.sum) :
    decodeChunk false pos remainingRows (tag.byte :: payload) = none := by
  have selected := deltaTag_dispatch tag
  have tagRead : DeltaTag.fromByte tag.byte = some tag := by cases tag <;> rfl
  simp [decodeChunk, decodeUnbounded, dispatch, selected.1, selected.2, decodeDelta,
    tagRead, readPayload_truncated short, single]

theorem decodeChunk_unknown_delta {low pos remainingRows : Nat} {bytes : Bytes}
    (selected : deltaPrefix false low) (notEscape : low ≠ 255) (unknown : DeltaTag.fromByte low = none) :
    decodeChunk false pos remainingRows (low :: bytes) = none := by
  simp [decodeChunk, decodeUnbounded, dispatch, selected, notEscape, decodeDelta, unknown, single]

theorem decodeChunk_invalid_escape {low pos remainingRows : Nat} {bytes : Bytes}
    (invalid : ¬ (128 ≤ low ∧ low % 4 = 3)) :
    decodeChunk false pos remainingRows (255 :: low :: bytes) = none := by
  simp [decodeChunk, decodeUnbounded, dispatch, decodeGeneric, decodeGenericTag, deltaPrefix, invalid, single]

theorem decodeChunk_invalid_run (kind : RunKind) (count : Nat) (firstRow : Bool) (pos remainingRows : Nat)
    (suffix : Bytes) (invalid : count = 0 ∨ remainingRows < count) :
    decodeChunk firstRow pos remainingRows
      ((if kind = .tombstone then 128 else 129) :: 128 :: count :: suffix) = none := by
  have exceeds : ¬ (count ≠ 0 ∧ count * 28 ≤ remainingRows * 28) := by omega
  cases kind <;>
    simp [decodeChunk, decodeUnbounded, dispatch, deltaPrefix, argumentPrefix, smallPrefix,
      markerPrefix, runPrefix, decodeRun]
  all_goals
    intro rows rest success
    change (if count ≠ 0 ∧ count * 28 ≤ remainingRows * 28 then
      some (List.replicate count _, suffix) else none) = some (rows, rest) at success
    simp [exceeds] at success

end Dewdrop.TapeDispatch
