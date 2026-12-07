import Dewdrop.TapeStream
import Dewdrop.TapeCompaction
import Dewdrop.NativeLiveness

/-!
Observations of a tape after the retained writer's row normalization.
The header keeps its data even when its opcode is a binding. Non-header
rows whose payload is erased keep their opcode and position. The standard
demand walker skips those opcodes; its links still have to lead to argument
links or edge moves. Parser scope walks and optimizer queries that follow
barrier payloads use different observations.

These theorems concern save/load of the tape presented to the writer. They
do not equate a tape with an earlier snapshot before row compaction,
relocation, cleanup, or demand analysis.
-/
namespace Dewdrop.TapeObservation

open TapeSpecial (Row emptyRow)
open TapeStream (normalizeRow normalizeRows)
open ScopeFacts (Tape ValidRow word)

/-- Precisely the non-header opcodes with payload-free cache tags. -/
def erased (op : Nat) : Bool := [2, 37, 39, 45, 57, 58, 59].contains op

theorem normalized_opcode (row : Row) : (normalizeRow row).op = row.op := by
  unfold normalizeRow TapeWriter.canonicalRow
  split <;> rfl

theorem normalized_payload {row : Row} (kept : erased row.op = false) :
    normalizeRow row = row := by
  change [2, 37, 39, 45, 57, 58, 59].contains row.op = false at kept
  exact TapeWriter.canonicalRow_false_of_kept kept

theorem normalized_metadata {row : Row} (metadata : erased row.op = true) :
    normalizeRow row = emptyRow row.op := by
  obtain ⟨op, a, b, c, d, e, ty⟩ := row
  simp [erased] at metadata
  rcases metadata with rfl | rfl | rfl | rfl | rfl | rfl | rfl <;> rfl

/-- The production reverse planner tests this low-opcode mask before
    entering any operand case. -/
def reverseInert (op : Nat) : Bool :=
  (0x0E9870B008000024 : Nat).testBit op

theorem erased_reverse_inert {op : Nat} (metadata : erased op = true) :
    op < 64 ∧ reverseInert op = true := by
  simp [erased] at metadata
  rcases metadata with rfl | rfl | rfl | rfl | rfl | rfl | rfl <;> decide +kernel

theorem erased_skip_references {op : Nat} (metadata : erased op = true) :
    TapeCompaction.mask (emptyRow op) = 0 := by
  simp [erased] at metadata
  rcases metadata with rfl | rfl | rfl | rfl | rfl | rfl | rfl <;> rfl

/-- Word number on the seven-word row, rather than a value identifier. -/
def field (row : Row) : Nat → Nat
  | 0 => row.op
  | 1 => row.left
  | 2 => row.right
  | 3 => row.f3
  | 4 => row.f4
  | 5 => row.f5
  | _ => row.ty

/-- The fields selected by `cached_link_mask` (including the debug-record
    cases), with the separately flagged, folded result of a direct call. -/
abbrev retainedLinks := TapeCompaction.links

theorem metadata_has_no_retained_links {row : Row} (metadata : erased row.op = true) :
    retainedLinks row = [] := by
  obtain ⟨op, a, b, c, d, e, ty⟩ := row
  simp [erased] at metadata
  rcases metadata with rfl | rfl | rfl | rfl | rfl | rfl | rfl <;>
    simp [retainedLinks, TapeCompaction.links, TapeCompaction.mask]

theorem normalized_retainedLinks (row : Row) : retainedLinks (normalizeRow row) = retainedLinks row := by
  cases metadata : erased row.op with
  | false => rw [normalized_payload metadata]
  | true =>
    rw [metadata_has_no_retained_links metadata, metadata_has_no_retained_links]
    simpa only [normalized_opcode] using metadata

/-- Full row data for all retained CFG-bearing instructions. The header's
    flags and delimiters are treated separately by `observeTape`. -/
def controlRows : List Nat := [21, 22, 23, 24, 25, 26, 36, 38, 46, 56, 60, 61]

def controlObservation (row : Row) : Option Row :=
  if controlRows.contains row.op then some row else none

theorem normalized_control (row : Row) : controlObservation (normalizeRow row) = controlObservation row := by
  cases metadata : erased row.op with
  | false => rw [normalized_payload metadata]
  | true =>
    rw [controlObservation, controlObservation, normalized_opcode]
    have control : controlRows.contains row.op = false := by
      simp [erased] at metadata
      rcases metadata with same | same | same | same | same | same | same <;> rw [same] <;> rfl
    simp only [control, Bool.false_eq_true, ↓reduceIte]

structure Observation where
  opcode : Nat
  control : Option Row
  references : List Nat
  instruction : Option Row
  deriving DecidableEq, Repr

def observeRow (row : Row) : Observation :=
  ⟨row.op, controlObservation row, retainedLinks row, if erased row.op then none else some row⟩

theorem normalize_observeRow (row : Row) : observeRow (normalizeRow row) = observeRow row := by
  simp only [observeRow, normalized_opcode, normalized_control, normalized_retainedLinks]
  cases metadata : erased row.op <;> simp [metadata, normalized_payload]

/-- Keep the entire seven-word header and one observation per body row. In
    particular a barrier contributes its opcode and virtual row position. -/
def observeTape : List Row → Option Row × List Observation
  | [] => (none, [])
  | header :: body => (some header, body.map observeRow)

theorem normalize_observeTape (rows : List Row) :
    observeTape (normalizeRows true rows) = observeTape rows := by
  cases rows with
  | nil => rfl
  | cons header body =>
    have keepHeader : TapeWriter.canonicalRow true header = header := by simp [TapeWriter.canonicalRow]
    simp [TapeWriter.canonicalRows, keepHeader, TapeWriter.canonicalRows_false,
      observeTape, List.map_map, Function.comp_def, normalize_observeRow]

/-- Compose all writer chunks, including complete rows and metadata runs,
    with the assembled loader and its unchanged byte suffix. The chunk
    relation certifies the accepted tags. -/
theorem decoded_observation {chunk : TapeStream.Decoder} {rows : List Row}
    {bytes : TapeSpecial.Bytes} (packed : TapeStream.Stream chunk true 0 rows bytes)
    (suffix : TapeSpecial.Bytes) :
    (TapeStream.decodeRowsWith chunk true 0 rows.length (bytes ++ suffix)).map
      (fun (decoded, tail) => (observeTape decoded, tail)) = some (observeTape rows, suffix) := by
  rw [packed.decodeRows suffix]
  simp [normalize_observeTape]

/-- Run the complete writer and the production dispatch model from the
    header. The consumed bytes can be followed by any other cache data. -/
theorem packRows_observation (rows : List Row)
    (capacity : 7 * rows.length + 7 < 2 ^ 32)
    (valid : ∀ row ∈ rows, TapeWriter.ValidRow row) (suffix : TapeSpecial.Bytes) :
    let packed := TapeStream.packRows true 0 rows (by simp) (by simp) (by omega) valid
    (TapeStream.decodeRows true 0 rows.length (packed.bytes ++ suffix)).map
      (fun (decoded, tail) => (observeTape decoded, tail)) = some (observeTape rows, suffix) :=
  decoded_observation (TapeStream.packRows true 0 rows (by simp) (by simp) (by omega) valid).stream suffix

/-- The Wasm stackification gap check counts non-debug rows, with a budget of
    four rows including the source. One planner barrier independently blocks
    the gap. The input lists here are the rows strictly between endpoints. -/
def directStackGap (middle : List Nat) : Bool :=
  middle.all (fun op => [0, 1, 2, 3, 16, 27].contains op) &&
    decide ((middle.filter (· != 16)).length ≤ 3)

/-- The shorter native compare/branch fusion scan accepts debug records,
    pattern state, and at most one tombstone. -/
def fusedBranchGap (middle : List Nat) : Bool :=
  middle.all (fun op => [16, 27, 44].contains op) &&
    decide ((middle.filter (· == 27)).length ≤ 1)

theorem normalization_preserves_planner_gaps (middle : List Row) :
    directStackGap ((middle.map normalizeRow).map Row.op) = directStackGap (middle.map Row.op) ∧
    fusedBranchGap ((middle.map normalizeRow).map Row.op) = fusedBranchGap (middle.map Row.op) := by
  have same : (middle.map normalizeRow).map Row.op = middle.map Row.op := by
    simp [List.map_map, Function.comp_def, normalized_opcode]
  rw [same]
  exact ⟨rfl, rfl⟩

/-- The separate compaction pass substitutes one barrier for at least five
    zero tombstones (35 words). Both opcode-based gap tests reject before
    and after that substitution. It is not a claim about general layout or
    other scheduling decisions when addresses change. -/
theorem compacted_tombstones_block_gaps (before after : List Nat) {count : Nat}
    (long : 5 ≤ count) :
    directStackGap (before ++ List.replicate count 27 ++ after) =
      directStackGap (before ++ [59] ++ after) ∧
    fusedBranchGap (before ++ List.replicate count 27 ++ after) =
      fusedBranchGap (before ++ [59] ++ after) := by
  unfold directStackGap fusedBranchGap
  simp [List.filter_append, List.all_append]
  exact ⟨fun _ _ => by omega, fun _ _ => by omega⟩

/-- A single operand chase used by the bitset pattern matchers, with alias
    resolution taken as identity in the witness below. This is deliberately
    outside the cached data-use projection. -/
def followBarrierStep (row : Row) (address : Nat) : Nat :=
  if row.op = 59 then row.left else address

theorem barrier_operand_query_changes :
    let barrier := TapeSpecial.scalar 59 7 21 1
    followBarrierStep barrier 28 = 7 ∧
    followBarrierStep (normalizeRow barrier) 28 = 0 ∧
    observeRow (normalizeRow barrier) = observeRow barrier := by
  decide +kernel

/-! ## Reads from the retained instruction and link tape -/

def readRow (tape : Tape) (address : Nat) : Row :=
  ⟨word tape address, word tape (address + 1), word tape (address + 2),
   word tape (address + 3), word tape (address + 4), word tape (address + 5),
   word tape (address + 6)⟩

private theorem readRow_field (tape : Tape) (address slot : Nat) (inRow : slot ≤ 6) :
    field (readRow tape address) slot = word tape (address + slot) := by
  have cases : slot = 0 ∨ slot = 1 ∨ slot = 2 ∨ slot = 3 ∨ slot = 4 ∨ slot = 5 ∨ slot = 6 := by omega
  rcases cases with rfl | rfl | rfl | rfl | rfl | rfl | rfl <;> rfl

/-- Relate packed arrays using the row result of the writer/loader contract.
    Addresses are relative to the same header, after any relocation. -/
structure Loaded (source loaded : Tape) : Prop where
  size : loaded.size = source.size
  header : readRow loaded 0 = readRow source 0
  body : ∀ address, ValidRow source address →
    readRow loaded address = normalizeRow (readRow source address)

/-- The list and its physical seven-word array agree at every row index.
    All words are viewed as unsigned U32, so this also fixes the row data
    represented by the array. -/
structure PackedRows (tape : Tape) (rows : List Row) : Prop where
  size : tape.size = 7 * rows.length
  row : ∀ index (inRange : index < rows.length), readRow tape (7 * index) = rows[index]

theorem Loaded.ofPackedRows {source loaded : Tape} {header : Row} {body : List Row}
    (before : PackedRows source (header :: body))
    (after : PackedRows loaded (normalizeRows true (header :: body))) : Loaded source loaded := by
  have sameLength : (normalizeRows true (header :: body)).length = (header :: body).length :=
    TapeStream.normalizeRows_length true _
  have headerIntact : TapeWriter.canonicalRow true header = header := by simp [TapeWriter.canonicalRow]
  have sameSize : loaded.size = source.size := by rw [after.size, before.size, sameLength]
  refine ⟨sameSize, ?_, ?_⟩
  · have present : 0 < (header :: body).length := by simp
    have readSource := before.row 0 present
    have readLoaded := after.row 0 (sameLength.symm ▸ present)
    simpa [TapeWriter.canonicalRows, headerIntact] using readLoaded.trans readSource.symm
  · intro address valid
    have alignment : 7 * (address / 7) = address := by
      have aligned := valid.2.1
      omega
    obtain ⟨offset, quotient⟩ : ∃ offset, address / 7 = offset + 1 := by
      have positive := valid.1
      exact ⟨address / 7 - 1, by omega⟩
    have fits : offset < body.length := by
      have inTape := valid.2.2
      rw [before.size, List.length_cons] at inTape
      omega
    have sourceRow := before.row (offset + 1) (by simpa using fits)
    have loadedRow := after.row (offset + 1) (by simpa [sameLength] using fits)
    rw [quotient] at alignment
    rw [alignment] at sourceRow loadedRow
    rw [sourceRow]
    simpa [TapeWriter.canonicalRows, headerIntact, TapeWriter.canonicalRows_false] using loadedRow

theorem Loaded.valid {source loaded : Tape} (saved : Loaded source loaded)
    {address : Nat} (atSource : ValidRow source address) : ValidRow loaded address := by
  simpa only [ValidRow, saved.size] using atSource

theorem Loaded.opcode {source loaded : Tape} (saved : Loaded source loaded)
    {address : Nat} (valid : ValidRow source address) : word loaded address = word source address := by
  have identical := congrArg Row.op (saved.body address valid)
  simpa only [readRow, normalized_opcode] using identical

def Addressable (tape : Tape) (address : Nat) : Prop := address = 0 ∨ ValidRow tape address

theorem Loaded.opcode_or_header {source loaded : Tape} (saved : Loaded source loaded)
    {address : Nat} (valid : Addressable source address) : word loaded address = word source address := by
  rcases valid with rfl | row
  · exact congrArg Row.op saved.header
  · exact saved.opcode row

theorem Loaded.field {source loaded : Tape} (saved : Loaded source loaded) {address slot : Nat}
    (valid : ValidRow source address) (kept : erased (word source address) = false) (inRow : slot ≤ 6) :
    word loaded (address + slot) = word source (address + slot) := by
  rw [← readRow_field loaded address slot inRow, ← readRow_field source address slot inRow,
    saved.body address valid, normalized_payload kept]

theorem Loaded.barrier_left_zero {source loaded : Tape} (saved : Loaded source loaded)
    {address : Nat} (valid : ValidRow source address) (barrier : word source address = 59) :
    word loaded (address + 1) = 0 := by
  have erase : erased (readRow source address).op = true := by simp [readRow, barrier, erased]
  exact congrArg Row.left ((saved.body address valid).trans (normalized_metadata erase))

/-- The two post-chase predicates in the x86 bitset and bitset-SLP matchers.
    `masked` describes the SLP matcher's other checks on an AND at the
    chased row. These predicates only decide a pattern match. -/
def bitsetLeft (tape : Tape) (resolve : Nat → Nat) (pl p32 pa padd : Nat) : Prop :=
  pl = p32 ∨ pl = pa ∨ pl = padd ∨
    (word tape pl = 113 ∧
      (resolve (word tape (pl + 1)) = p32 ∨ resolve (word tape (pl + 2)) = p32)) ∨
    (word tape pl = 9 ∧
      (resolve (word tape (pl + 1)) = pa ∨ resolve (word tape (pl + 1)) = padd))

def bitsetSLPLeft (tape : Tape) (masked : Nat → Prop) (pl pos : Nat) : Prop :=
  pl = pos ∨ (word tape pl = 113 ∧ masked pl)

/-- If a matcher does reach a reloaded barrier, its chase reaches the header.
    With the binding header and positive candidate addresses, both match
    predicates decline at this point. This conclusion does not require
    a reachability invariant about the earlier optimizer's pruning. -/
theorem Loaded.bitset_barrier_declines {source loaded : Tape} (saved : Loaded source loaded)
    {address p32 pa padd pos : Nat} (valid : ValidRow source address) (barrier : word source address = 59)
    (headerTag : word source 0 = 2) (resolve : Nat → Nat) (zeroSentinel : resolve 0 = 0)
    (p32Live : p32 ≠ 0) (paLive : pa ≠ 0) (paddLive : padd ≠ 0) (posLive : pos ≠ 0)
    (masked : Nat → Prop) :
    let next := resolve (word loaded (address + 1))
    next = 0 ∧ ¬bitsetLeft loaded resolve next p32 pa padd ∧ ¬bitsetSLPLeft loaded masked next pos := by
  have sameHeader : word loaded 0 = 2 :=
    (saved.opcode_or_header (.inl rfl)).trans headerTag
  have nextZero : resolve (word loaded (address + 1)) = 0 := by
    rw [saved.barrier_left_zero valid barrier, zeroSentinel]
  simp [nextZero, bitsetLeft, bitsetSLPLeft, sameHeader, Ne.symm p32Live, Ne.symm paLive,
    Ne.symm paddLive, Ne.symm posLive]

/-- Argument and edge-move lists have typed, in-bounds link rows. The
    terminal zero is a sentinel rather than another link. -/
inductive TypedLinks (tape : Tape) (opcode : Nat) : Nat → List Nat → Prop where
  | nil : TypedLinks tape opcode 0 []
  | cons {link : Nat} {rest : List Nat} (valid : ValidRow tape link)
      (tag : word tape link = opcode)
      (later : TypedLinks tape opcode (word tape (link + 2)) rest) :
      TypedLinks tape opcode link (link :: rest)

private theorem TypedLinks.raw {tape : Tape} {opcode link : Nat} {rows : List Nat}
    (typed : TypedLinks tape opcode link rows) : NativeLiveness.LinkChain tape link rows := by
  induction typed with
  | nil => exact .nil
  | cons valid _ _ ih => exact .cons valid ih

private theorem TypedLinks.member {tape : Tape} {opcode start : Nat} {rows : List Nat}
    (typed : TypedLinks tape opcode start rows) {link : Nat} (present : link ∈ rows) :
    ValidRow tape link ∧ word tape link = opcode := by
  induction typed with
  | nil => simp at present
  | cons valid tag _ ih =>
    rcases List.mem_cons.mp present with rfl | later
    · exact ⟨valid, tag⟩
    · exact ih later

theorem TypedLinks.loaded {source loaded : Tape} {opcode start : Nat} {rows : List Nat}
    (typed : TypedLinks source opcode start rows) (saved : Loaded source loaded)
    (preserved : erased opcode = false) : TypedLinks loaded opcode start rows := by
  induction typed with
  | nil => exact .nil
  | cons valid tag _ ih =>
    have sameNext := saved.field (slot := 2) valid (by simpa [tag] using preserved) (by decide)
    exact .cons (saved.valid valid) ((saved.opcode valid).trans tag) (sameNext.symm ▸ ih)

private theorem TypedLinks.field {source loaded : Tape} {opcode start link slot : Nat}
    {rows : List Nat} (typed : TypedLinks source opcode start rows) (saved : Loaded source loaded)
    (preserved : erased opcode = false) (present : link ∈ rows) (inRow : slot ≤ 6) :
    word loaded (link + slot) = word source (link + slot) := by
  obtain ⟨valid, tag⟩ := typed.member present
  exact saved.field valid (by simpa [tag] using preserved) inRow

def WalksArguments (options : NativeLiveness.ScanOptions) (tape : Tape) (address : Nat) : Prop :=
  ((word tape address == 4 && options.ordinaryCall address) || word tape address == 28) = true

/-- Phase premises for the existing backwards demand model. Only calls
    being walked need an argument list. Edge destinations must be valid
    definition rows or the preserved zero sentinel. A shared options record
    supplies the same external observations for other opcode classes. -/
structure DemandPhase (options : NativeLiveness.ScanOptions) (tape : Tape) (addresses : List Nat) : Prop where
  valid : ∀ address ∈ addresses, ValidRow tape address
  args : ∀ address ∈ addresses, WalksArguments options tape address →
    ∃ links, TypedLinks tape 5 (word tape (address + 2)) links ∧ links.length ≤ options.linkFuel
  edges : ∀ address ∈ addresses, word tape address = 23 →
    ∃ moves, TypedLinks tape 36 (word tape (address + 3)) moves ∧ moves.length ≤ options.linkFuel ∧
      (∀ move ∈ moves, Addressable tape (word tape (move + 6))) ∧
      Addressable tape (word tape (address + 6))

private theorem WalksArguments.kept {options : NativeLiveness.ScanOptions} {tape : Tape}
    {address : Nat} (reads : WalksArguments options tape address) :
    erased (word tape address) = false := by
  simp [WalksArguments] at reads
  rcases reads with ⟨call, _⟩ | service
  · simp [call, erased]
  · simp [service, erased]

theorem Loaded.callOperands {source loaded : Tape} {fuel address : Nat} {links : List Nat}
    (saved : Loaded source loaded) (valid : ValidRow source address)
    (kept : erased (word source address) = false)
    (typed : TypedLinks source 5 (word source (address + 2)) links)
    (enough : links.length ≤ fuel) :
    NativeLiveness.callOperands loaded fuel address = NativeLiveness.callOperands source fuel address := by
  have same := saved.field (slot := 2) valid kept (by decide)
  have after := typed.loaded saved (by decide)
  have after' : NativeLiveness.LinkChain loaded (word loaded (address + 2)) links :=
    same.symm ▸ after.raw
  rw [NativeLiveness.callOperands_decode after' enough, NativeLiveness.callOperands_decode typed.raw enough]
  apply List.map_congr_left
  intro link present
  exact typed.field saved (by decide) present (by decide)

private theorem moveOperands_eq {source loaded : Tape} {start : Nat} {moves : List Nat}
    (saved : Loaded source loaded) (fields : NativeLiveness.Fields)
    (typed : TypedLinks source 36 start moves)
    (targets : ∀ move ∈ moves, Addressable source (word source (move + 6))) :
    (moves.filter (NativeLiveness.liveMove loaded fields)).map (fun move => word loaded (move + 1)) =
      (moves.filter (NativeLiveness.liveMove source fields)).map (fun move => word source (move + 1)) := by
  have sameCondition : ∀ move ∈ moves,
      NativeLiveness.liveMove loaded fields move = NativeLiveness.liveMove source fields move := by
    intro move present
    have sameDest := typed.field (slot := 6) saved (by decide) present (by decide)
    rw [NativeLiveness.liveMove, NativeLiveness.liveMove, sameDest,
      saved.opcode_or_header (targets move present)]
  rw [List.filter_congr sameCondition]
  apply List.map_congr_left
  intro move present
  exact typed.field saved (by decide) ((List.mem_filter.mp present).1) (by decide)

theorem Loaded.edgeOperands {source loaded : Tape} {fuel address : Nat} {moves : List Nat}
    (saved : Loaded source loaded) (fields : NativeLiveness.Fields) (valid : ValidRow source address)
    (edge : word source address = 23)
    (typed : TypedLinks source 36 (word source (address + 3)) moves) (enough : moves.length ≤ fuel)
    (targets : ∀ move ∈ moves, Addressable source (word source (move + 6)))
    (phi : Addressable source (word source (address + 6))) :
    NativeLiveness.edgeOperands loaded fields fuel address = NativeLiveness.edgeOperands source fields fuel address := by
  have kept : erased (word source address) = false := by simp [edge, erased]
  have sameHead := saved.field (slot := 3) valid kept (by decide)
  have samePhi := saved.field (slot := 6) valid kept (by decide)
  have sameValue := saved.field (slot := 1) valid kept (by decide)
  have after := typed.loaded saved (by decide)
  have after' : NativeLiveness.LinkChain loaded (word loaded (address + 3)) moves :=
    sameHead.symm ▸ after.raw
  simp only [NativeLiveness.edgeOperands, NativeLiveness.linkedRows_eq after' enough,
    NativeLiveness.linkedRows_eq typed.raw enough, samePhi, sameValue,
    saved.opcode_or_header phi, moveOperands_eq saved fields typed targets]

/-- The demand model routes erased rows to its shared fallback. The
    production reverse planner selects no operands on these rows, as
    certified by `erased_reverse_inert`. -/
theorem metadata_demand_fallback (options : NativeLiveness.ScanOptions) (tape : Tape)
    (fields : NativeLiveness.Fields) {address : Nat} (metadata : erased (word tape address) = true) :
    NativeLiveness.operands options tape fields address = options.otherOperands fields address := by
  simp [erased] at metadata
  rcases metadata with tag | tag | tag | tag | tag | tag | tag <;>
    simp [NativeLiveness.operands, NativeLiveness.unpatternedIntegerBinary, tag]

theorem Loaded.operands {source loaded : Tape} {addresses : List Nat}
    {options : NativeLiveness.ScanOptions} (saved : Loaded source loaded)
    (phase : DemandPhase options source addresses) (fields : NativeLiveness.Fields)
    {address : Nat} (present : address ∈ addresses) :
    NativeLiveness.operands options loaded fields address = NativeLiveness.operands options source fields address := by
  have valid := phase.valid address present
  have sameOp := saved.opcode valid
  cases metadata : erased (word source address) with
  | true =>
    have loadedMetadata : erased (word loaded address) = true := by rwa [sameOp]
    rw [metadata_demand_fallback options loaded fields loadedMetadata,
      metadata_demand_fallback options source fields metadata]
  | false =>
    obtain ⟨sameLeft, sameRight, sameThird, sameType⟩ :
        word loaded (address + 1) = word source (address + 1) ∧
        word loaded (address + 2) = word source (address + 2) ∧
        word loaded (address + 3) = word source (address + 3) ∧
        word loaded (address + 6) = word source (address + 6) :=
      ⟨saved.field valid metadata (by decide), saved.field valid metadata (by decide),
        saved.field valid metadata (by decide), saved.field valid metadata (by decide)⟩
    simp only [NativeLiveness.operands, sameOp, sameLeft, sameRight, sameThird, sameType]
    by_cases reads : WalksArguments options source address
    · have active : ((word source address == 4 && options.ordinaryCall address) ||
          word source address == 28) = true := reads
      simp only [active, ↓reduceIte]
      obtain ⟨links, typed, enough⟩ := phase.args address present reads
      exact saved.callOperands valid (WalksArguments.kept reads) typed enough
    · have inactive : ¬((word source address == 4 && options.ordinaryCall address) ||
          word source address == 28) = true := reads
      simp only [inactive, Bool.false_eq_true, ↓reduceIte]
      by_cases edge : word source address = 23
      · simp only [beq_iff_eq, edge, ↓reduceIte]
        obtain ⟨moves, typed, enough, targets, phi⟩ := phase.edges address present edge
        exact saved.edgeOperands fields valid edge typed enough targets phi
      · simp only [beq_iff_eq, edge, ↓reduceIte]

theorem Loaded.afterRow {source loaded : Tape} (saved : Loaded source loaded)
    (frame : NativeLiveness.Frame) (reads : List NativeLiveness.Use) {address : Nat}
    (valid : ValidRow source address) :
    NativeLiveness.afterRow loaded frame address reads = NativeLiveness.afterRow source frame address reads := by
  by_cases block : word source address = 21
  · have kept : erased (word source address) = false := by simp [block, erased]
    simp [NativeLiveness.afterRow, saved.opcode valid, saved.field (slot := 3) valid kept (by decide)]
  · simp [NativeLiveness.afterRow, saved.opcode valid, block]

private theorem DemandPhase.tail {options : NativeLiveness.ScanOptions} {source : Tape}
    {address : Nat} {rest : List Nat} (phase : DemandPhase options source (address :: rest)) :
    DemandPhase options source rest :=
  ⟨fun row member => phase.valid row (List.mem_cons_of_mem _ member),
    fun row member => phase.args row (List.mem_cons_of_mem _ member),
    fun row member => phase.edges row (List.mem_cons_of_mem _ member)⟩

/-- Start with the same entry demand ledger on both arrays. Under the typed
    link premises the concrete backwards-walk model then makes the same
    reads and reaches the same region and ledger after every scanned row. -/
theorem Loaded.demand_walk {source loaded : Tape} {options : NativeLiveness.ScanOptions}
    {addresses : List Nat} (saved : Loaded source loaded) (phase : DemandPhase options source addresses)
    (frame : NativeLiveness.Frame) :
    NativeLiveness.scanReads options loaded addresses frame = NativeLiveness.scanReads options source addresses frame ∧
      NativeLiveness.scanFrame options loaded addresses frame = NativeLiveness.scanFrame options source addresses frame := by
  induction addresses generalizing frame with
  | nil => exact ⟨rfl, rfl⟩
  | cons address rest ih =>
    have present : address ∈ address :: rest := List.mem_cons_self
    have sameReads : NativeLiveness.readsAt options loaded frame address =
        NativeLiveness.readsAt options source frame address := by
      simp [NativeLiveness.readsAt, saved.operands phase frame.fields present]
    have sameFrame := saved.afterRow frame (NativeLiveness.readsAt options source frame address)
      (phase.valid address present)
    obtain ⟨sameTail, sameFinal⟩ :=
      ih phase.tail (NativeLiveness.afterRow source frame address (NativeLiveness.readsAt options source frame address))
    simp only [NativeLiveness.scanReads, NativeLiveness.scanFrame, sameReads, sameFrame, sameTail, sameFinal, and_self]

/-- A retained byte stream, then the same native-demand pass over its
    reconstructed array. The decoder conclusion specifies the exact rows
    required of the loaded array witness. -/
theorem decoded_demand_observation {chunk : TapeStream.Decoder} {header : Row} {body : List Row}
    {bytes : TapeSpecial.Bytes} {source loaded : Tape} {options : NativeLiveness.ScanOptions}
    {addresses : List Nat} (packed : TapeStream.Stream chunk true 0 (header :: body) bytes)
    (suffix : TapeSpecial.Bytes) (before : PackedRows source (header :: body))
    (after : PackedRows loaded (normalizeRows true (header :: body)))
    (phase : DemandPhase options source addresses) (frame : NativeLiveness.Frame) :
    (TapeStream.decodeRowsWith chunk true 0 (header :: body).length (bytes ++ suffix)).map
      (fun (decoded, tail) => (observeTape decoded, tail)) = some (observeTape (header :: body), suffix) ∧
    NativeLiveness.scanReads options loaded addresses frame = NativeLiveness.scanReads options source addresses frame ∧
    NativeLiveness.scanFrame options loaded addresses frame = NativeLiveness.scanFrame options source addresses frame :=
  ⟨decoded_observation packed suffix, (Loaded.ofPackedRows before after).demand_walk phase frame⟩


end Dewdrop.TapeObservation
