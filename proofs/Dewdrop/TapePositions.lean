import Dewdrop.TapeCompactionCopy
import Dewdrop.TapeCompactionEntry
import Dewdrop.AxiomAudit

/-!
Position stores in `compact_cached_tape` in `self_host/40_driver/module.dew`.
The pin phase supplies an array with one slot per original row, including
slot zero for the header. The plan chooses each scanned span before the
compactor writes its positions. A keep writes one slot. A collapsed run
writes one slot per consumed row with the same destination. The compactor
appends the end position only when the active tape shrinks.

The model uses natural array sizes and addresses. The U32 results below
justify the index operations at the declared physical tape extent. It
assumes the runtime allocated the position array and the append succeeds.
-/
namespace Dewdrop.TapePositions

open TapeSpecial (Row)
open TapeCompaction (Piece Plan address original dest dest_end relocate)

abbrev Table := Array Nat

structure Cursor where
  positions : Table
  row : Nat
  dst : Nat

/-- The position stores for one scanned span, in increasing word order. -/
def writeRun (dst : Nat) : Nat → Nat → Table → Table
  | 0, _, positions => positions
  | count + 1, row, positions =>
    writeRun dst count (row + 7) (positions.setIfInBounds (row / 7) dst)

def step (cursor : Cursor) (piece : Piece) : Cursor :=
  let count := piece.source.length
  ⟨writeRun cursor.dst count cursor.row cursor.positions, cursor.row + 7 * count, cursor.dst + 7⟩

def run : Cursor → Plan → Cursor
  | cursor, [] => cursor
  | cursor, piece :: rest => run (step cursor piece) rest

def start (positions : Table) : Cursor := ⟨positions, 7, 7⟩

def initial (endWord : Nat) : Table := Array.replicate (endWord / 7) 0

theorem initial_size (endWord : Nat) : (initial endWord).size = endWord / 7 := by simp [initial]

@[simp] theorem writeRun_size (dst count row : Nat) (positions : Table) :
    (writeRun dst count row positions).size = positions.size := by
  induction count generalizing row positions with
  | zero => rfl
  | succ count ih => simp [writeRun, ih]

theorem writeRun_preserve (dst count row slot : Nat) (positions : Table)
    (outside : slot < row / 7 ∨ row / 7 + count ≤ slot) :
    (writeRun dst count row positions)[slot]? = positions[slot]? := by
  induction count generalizing row positions with
  | zero => rfl
  | succ count ih =>
    have outTail : slot < (row + 7) / 7 ∨ (row + 7) / 7 + count ≤ slot := by omega
    rw [writeRun, ih _ _ outTail, Array.getElem?_setIfInBounds_ne (by omega)]

theorem writeRun_get (dst count row slot : Nat) (positions : Table)
    (room : row / 7 + count ≤ positions.size)
    (lo : row / 7 ≤ slot) (hi : slot < row / 7 + count) :
    (writeRun dst count row positions)[slot]? = some dst := by
  induction count generalizing row positions with
  | zero => omega
  | succ count ih =>
    rw [writeRun]
    by_cases first : slot = row / 7
    · have outside : slot < (row + 7) / 7 := by omega
      rw [writeRun_preserve _ _ _ _ _ (Or.inl outside), first,
        Array.getElem?_setIfInBounds_self_of_lt (by omega)]
    · apply ih
      · simp only [Array.size_setIfInBounds]
        omega
      · omega
      · omega

@[simp] theorem step_size (cursor : Cursor) (piece : Piece) :
    (step cursor piece).positions.size = cursor.positions.size := by simp [step]

@[simp] theorem run_size (cursor : Cursor) (plan : Plan) :
    (run cursor plan).positions.size = cursor.positions.size := by
  induction plan generalizing cursor with
  | nil => rfl
  | cons part rest ih => rw [run, ih, step_size]

private theorem step_table_index (cursor : Cursor) (piece : Piece) :
    (step cursor piece).row / 7 = cursor.row / 7 + piece.source.length := by
  change (cursor.row + 7 * piece.source.length) / 7 = _
  omega

theorem run_preserve_before (cursor : Cursor) (plan : Plan) (slot : Nat) (before : slot < cursor.row / 7) :
    (run cursor plan).positions[slot]? = cursor.positions[slot]? := by
  induction plan generalizing cursor with
  | nil => rfl
  | cons part rest ih =>
    have early : slot < (step cursor part).row / 7 := by rw [step_table_index]; omega
    rw [run, ih _ early]
    apply writeRun_preserve
    exact Or.inl before

theorem run_cursors (cursor : Cursor) (plan : Plan) :
    (run cursor plan).row = cursor.row + 7 * (original plan).length ∧
    (run cursor plan).dst = cursor.dst + 7 * plan.length := by
  induction plan generalizing cursor with
  | nil => simp [run, original]
  | cons part rest ih =>
    obtain ⟨row, dst⟩ := ih (step cursor part)
    change (run (step cursor part) rest).row = cursor.row + 7 * (part.source ++ original rest).length ∧
      (run (step cursor part) rest).dst = cursor.dst + 7 * (rest.length + 1)
    rw [row, dst, List.length_append]
    change cursor.row + 7 * part.source.length + 7 * (original rest).length = _ ∧
      cursor.dst + 7 + 7 * rest.length = _
    omega

theorem run_append (cursor : Cursor) (done rest : Plan) :
    run cursor (done ++ rest) = run (run cursor done) rest := by
  induction done generalizing cursor with
  | nil => rfl
  | cons part tail ih => exact ih (step cursor part)

/-- Pin checks on the still-unread rows see the original pin entries. -/
theorem run_preserve_unread (cursor : Cursor) (done : Plan) (slot : Nat)
    (unread : (run cursor done).row / 7 ≤ slot) :
    (run cursor done).positions[slot]? = cursor.positions[slot]? := by
  induction done generalizing cursor with
  | nil => rfl
  | cons part rest ih =>
    change (run (step cursor part) rest).row / 7 ≤ slot at unread
    change (run (step cursor part) rest).positions[slot]? = cursor.positions[slot]?
    rw [ih _ unread]
    have row := (run_cursors (step cursor part) rest).1
    rw [row] at unread
    have before : (step cursor part).row / 7 ≤ slot := by omega
    rw [step_table_index] at before
    exact writeRun_preserve _ _ _ _ _ (Or.inr before)

/-- After any scanned prefix, the tape-copy cursor and the positions-store
    cursor advance to the same physical addresses. Both parts of the
    compaction loop leave the remaining input suffix readable as at entry. -/
theorem scan_after_prefix (tape : TapeCompactionCopy.Cursor) (positions : Cursor) (done : Plan)
    (ordered : tape.dst ≤ tape.src) (sourceCursor : positions.row = address tape.src)
    (destCursor : positions.dst = address tape.dst) :
    let copied := TapeCompactionCopy.copyPlan tape done
    let stored := run positions done
    stored.row = address copied.src ∧ stored.dst = address copied.dst ∧
      (∀ word, stored.row ≤ word → copied.memory word = tape.memory word) ∧
      (∀ slot, stored.row / 7 ≤ slot → stored.positions[slot]? = positions.positions[slot]?) := by
  obtain ⟨copySrc, copyDst⟩ := TapeCompactionCopy.copy_cursors tape done
  obtain ⟨pinSrc, pinDst⟩ := run_cursors positions done
  have source : (run positions done).row = address (TapeCompactionCopy.copyPlan tape done).src := by
    rw [pinSrc, copySrc, sourceCursor]
    unfold address
    omega
  have destination : (run positions done).dst = address (TapeCompactionCopy.copyPlan tape done).dst := by
    rw [pinDst, copyDst, destCursor]
    unfold address
    omega
  have length := TapeCompaction.dest_le done (original done).length
  rw [dest_end] at length
  refine ⟨source, destination, ?_, run_preserve_unread positions done⟩
  intro word unread
  apply TapeCompactionCopy.copy_preserves_after
  rw [source, copySrc] at unread
  unfold address at *
  omega

/-- The run scanner checks the pin word and the entire zero tombstone row.
    A missing pin word yields false in this total model. -/
def zeroRunCandidate (memory : TapeCompactionCopy.Memory) (positions : Table) (row : Nat) : Bool :=
  (positions[row / 7]? == some 0) && TapeCompactionCopy.readRow memory row == TapeSpecial.emptyRow 27

theorem zeroRunCandidate_after_prefix (tape : TapeCompactionCopy.Cursor) (positions : Cursor) (done : Plan)
    (ordered : tape.dst ≤ tape.src) (sourceCursor : positions.row = address tape.src)
    (destCursor : positions.dst = address tape.dst) (row : Nat) (unread : (run positions done).row ≤ row) :
    zeroRunCandidate (TapeCompactionCopy.copyPlan tape done).memory (run positions done).positions row =
      zeroRunCandidate tape.memory positions.positions row := by
  obtain ⟨_, _, words, slots⟩ := scan_after_prefix tape positions done ordered sourceCursor destCursor
  have pins := slots (row / 7) (Nat.div_le_div_right unread)
  have source : TapeCompactionCopy.readRow (TapeCompactionCopy.copyPlan tape done).memory row =
      TapeCompactionCopy.readRow tape.memory row := by
    have each (field : Nat) := words (row + field) (by omega)
    simp only [TapeCompactionCopy.readRow, each]
  rw [zeroRunCandidate, zeroRunCandidate, pins, source]

theorem step_order {cursor : Cursor} (part : Piece) (ordered : cursor.dst ≤ cursor.row) :
    (step cursor part).dst ≤ (step cursor part).row := by
  have positive : 1 ≤ part.source.length := by cases part <;> simp [Piece.source]
  change cursor.dst + 7 ≤ cursor.row + 7 * part.source.length
  omega

theorem run_order {cursor : Cursor} (plan : Plan) (ordered : cursor.dst ≤ cursor.row) :
    (run cursor plan).dst ≤ (run cursor plan).row := by
  induction plan generalizing cursor with
  | nil => exact ordered
  | cons part rest ih => exact ih (step_order part ordered)

/-- The lookup equation is derived from stores. The construction never
consults `TapeCompaction.dest`. -/
theorem run_entry (cursor : Cursor) (plan : Plan) (index : Nat)
    (room : cursor.row / 7 + (original plan).length ≤ cursor.positions.size)
    (inside : index < (original plan).length) :
    (run cursor plan).positions[cursor.row / 7 + index]? = some (cursor.dst + 7 * dest plan index) := by
  induction plan generalizing cursor index with
  | nil => simp [original] at inside
  | cons part rest ih =>
    change cursor.row / 7 + (part.source ++ original rest).length ≤ cursor.positions.size at room
    change index < (part.source ++ original rest).length at inside
    rw [List.length_append] at room inside
    by_cases head : index < part.source.length
    · have early : cursor.row / 7 + index < (step cursor part).row / 7 := by rw [step_table_index]; omega
      rw [run, run_preserve_before _ _ _ early]
      simp only [dest, head, ↓reduceIte, Nat.mul_zero, Nat.add_zero]
      apply writeRun_get
      · omega
      · omega
      · omega
    · have tailRoom : (step cursor part).row / 7 + (original rest).length ≤ (step cursor part).positions.size := by
        rw [step_table_index, step_size]
        omega
      have tailIndex : index - part.source.length < (original rest).length := by omega
      have written := ih (step cursor part) (index - part.source.length) tailRoom tailIndex
      rw [step_table_index] at written
      have same : cursor.row / 7 + part.source.length + (index - part.source.length) = cursor.row / 7 + index := by omega
      rw [same] at written
      change (run (step cursor part) rest).positions[cursor.row / 7 + index]? =
        some (cursor.dst + 7 * dest (part :: rest) index)
      rw [written]
      simp only [step, dest, head, ↓reduceIte]
      congr 1
      omega

/-- The production `offsets.push(dest)` is after the no-shrink early exit. -/
def finish (cursor : Cursor) : Option Table :=
  if cursor.dst = cursor.row then none else some (cursor.positions.push cursor.dst)

def table (positions : Table) (plan : Plan) : Table :=
  let final := run (start positions) plan
  final.positions.push final.dst

@[simp] theorem table_size (positions : Table) (plan : Plan) :
    (table positions plan).size = positions.size + 1 := by simp [table, start]

private theorem array_size_eq {positions : Table} {plan : Plan}
    (allocated : positions.size = address (original plan).length / 7) :
    positions.size = (original plan).length + 1 := by
  unfold address at allocated
  omega

theorem table_header (positions : Table) (plan : Plan) (nonempty : 0 < positions.size) :
    (table positions plan)[0]? = positions[0]? := by
  unfold table
  rw [Array.getElem?_push, ite_eq_right]
  · exact run_preserve_before (start positions) plan 0 (by change 0 < 7 / 7; decide)
  · simpa [start] using Nat.ne_of_lt nonempty

theorem table_body_entry {positions : Table} {plan : Plan} {i : Nat}
    (allocated : positions.size = address (original plan).length / 7)
    (inside : i < (original plan).length) :
    (table positions plan)[i + 1]? = some (address (dest plan i)) := by
  have size := array_size_eq allocated
  unfold table
  rw [Array.getElem?_push, ite_eq_right]
  · have written := run_entry (start positions) plan i (by simp [start, size, Nat.add_comm]) inside
    change (run (start positions) plan).positions[7 / 7 + i]? = some (7 + 7 * dest plan i) at written
    have index : 7 / 7 + i = i + 1 := by omega
    have value : 7 + 7 * dest plan i = address (dest plan i) := by unfold address; omega
    rwa [index, value] at written
  · simp only [run_size, start, size]
    omega

theorem table_end_entry {positions : Table} {plan : Plan}
    (allocated : positions.size = address (original plan).length / 7) :
    (table positions plan)[(original plan).length + 1]? = some (address plan.length) := by
  have index : (original plan).length + 1 = (run (start positions) plan).positions.size := by
    simpa only [run_size, start] using (array_size_eq allocated).symm
  unfold table
  rw [index, Array.getElem?_push_size, (run_cursors _ _).2]
  simp [start, address, Nat.add_mul, Nat.mul_comm, Nat.add_comm]

/-- The conditional table access in `relocate_cached_row`. `none` would
mean an out-of-bounds access. -/
def lookup (positions : Table) (endWord word : Nat) : Option Nat :=
  if 7 ≤ word ∧ word ≤ endWord ∧ word % 7 = 0 then positions[word / 7]? else some word

theorem lookup_relocate {positions : Table} {plan : Plan}
    (allocated : positions.size = address (original plan).length / 7) (word : Nat) :
    lookup (table positions plan) (address (original plan).length) word = some (relocate plan word) := by
  unfold lookup relocate
  split
  · rename_i valid
    let i := word / 7 - 1
    have ordinal : word / 7 = i + 1 := by dsimp [i]; have := valid.1; omega
    have endBound : i ≤ (original plan).length := by
      have := valid.2.1
      dsimp [i]
      unfold address at this
      omega
    change (table positions plan)[word / 7]? = some (address (dest plan i))
    rw [ordinal]
    by_cases last : i = (original plan).length
    · rw [last, dest_end]
      exact table_end_entry allocated
    · exact table_body_entry allocated (by omega)
  · rfl

theorem lookup_external {positions : Table} {endWord word : Nat}
    (external : word < 7 ∨ endWord < word ∨ word % 7 ≠ 0) : lookup positions endWord word = some word := by
  unfold lookup
  split
  · rename_i valid
    obtain ⟨low, high, aligned⟩ := valid
    omega
  · rfl

theorem ready_index_in_bounds {positions : Table} {plan : Plan} {word : Nat}
    (allocated : positions.size = address (original plan).length / 7)
    (within : word ≤ address (original plan).length) : word / 7 < (table positions plan).size := by
  rw [table_size, allocated]
  omega

theorem active_source {header : Row} {result : Nat} {body : List Row} {plan : Plan}
    (selected : TapeCompactionEntry.activePlan header result body = some plan) : original plan = body := by
  rw [TapeCompactionEntry.activePlan_eq selected, TapeCompaction.build_source]

theorem active_shrinks {header : Row} {result : Nat} {body : List Row} {plan : Plan}
    (selected : TapeCompactionEntry.activePlan header result body = some plan) :
    address plan.length < address body.length := by
  have small := TapeCompaction.dest_le plan (original plan).length
  rw [dest_end, active_source selected] at small
  have different : address plan.length ≠ address body.length := by
    intro equal
    rw [TapeCompactionEntry.activePlan_eq selected] at equal
    rw [TapeCompactionEntry.activePlan_unchanged equal] at selected
    contradiction
  unfold address at *
  omega

theorem active_table {header : Row} {result : Nat} {body : List Row} {plan : Plan}
    (selected : TapeCompactionEntry.activePlan header result body = some plan) (positions : Table) :
    finish (run (start positions) plan) = some (table positions plan) := by
  have ⟨row, dst⟩ := run_cursors (start positions) plan
  rw [active_source selected] at row
  have shrink := active_shrinks selected
  have different : (run (start positions) plan).dst ≠ (run (start positions) plan).row := by
    rw [row, dst]
    change 7 + 7 * plan.length ≠ 7 + 7 * body.length
    unfold address at shrink
    omega
  simp [finish, different, table]

theorem active_lookup {header : Row} {result : Nat} {body : List Row} {plan : Plan}
    (selected : TapeCompactionEntry.activePlan header result body = some plan)
    {positions : Table} (allocated : positions.size = address body.length / 7) (word : Nat) :
    ∃ actual, finish (run (start positions) plan) = some actual ∧
      lookup actual (address body.length) word = some (relocate plan word) := by
  refine ⟨table positions plan, active_table selected positions, ?_⟩
  have source := active_source selected
  rw [← source] at allocated ⊢
  exact lookup_relocate allocated word

/-- The tape and position projections use the same chosen spans. The body
ordinals of the copy and the word cursors of the stores agree at the end. -/
theorem copy_agrees (cursor : TapeCompactionCopy.Cursor) (positions : Table) (plan : Plan) :
    let copied := TapeCompactionCopy.copyPlan cursor plan
    let stored := run ⟨positions, address cursor.src, address cursor.dst⟩ plan
    stored.row = address copied.src ∧ stored.dst = address copied.dst := by
  have ⟨copySrc, copyDst⟩ := TapeCompactionCopy.copy_cursors cursor plan
  have ⟨positionsSrc, positionsDst⟩ := run_cursors ⟨positions, address cursor.src, address cursor.dst⟩ plan
  dsimp only
  rw [positionsSrc, positionsDst, copySrc, copyDst]
  change address cursor.src + 7 * (original plan).length = address (cursor.src + (original plan).length) ∧
    address cursor.dst + 7 * plan.length = address (cursor.dst + plan.length)
  unfold address
  exact ⟨by omega, by omega⟩

theorem active_copy {header : Row} {result : Nat} {body : List Row} {plan : Plan}
    (selected : TapeCompactionEntry.activePlan header result body = some plan)
    (mem : TapeCompactionCopy.Memory) (source : TapeCompactionCopy.RowsAt mem 0 body) (positions : Table) :
    let copied := TapeCompactionCopy.copyPlan ⟨mem, 0, 0⟩ plan
    let stored := run (start positions) plan
    TapeCompactionCopy.readRows copied.memory 0 plan.length = plan.map Piece.out ∧
      stored.row = address copied.src ∧ stored.dst = address copied.dst ∧
      finish stored = some (table positions plan) := by
  have present : TapeCompactionCopy.RowsAt mem 0 (original plan) := by rwa [active_source selected]
  have ⟨row, dst⟩ := copy_agrees ⟨mem, 0, 0⟩ positions plan
  exact ⟨TapeCompactionCopy.copy_correct (Nat.le_refl 0) present, row, dst, active_table selected positions⟩

theorem remaining_room (cursor : Cursor) (part : Piece) (rest : Plan)
    (room : cursor.row / 7 + (original (part :: rest)).length ≤ cursor.positions.size) :
    cursor.row / 7 + part.source.length ≤ cursor.positions.size ∧
      (step cursor part).row / 7 + (original rest).length ≤ (step cursor part).positions.size := by
  change cursor.row / 7 + (part.source ++ original rest).length ≤ cursor.positions.size at room
  rw [List.length_append] at room
  rw [step_table_index, step_size]
  omega

/-- Before each scanned row store, division by seven selects an allocated
slot. The increment to the next row, including the end, fits in U32. -/
theorem writeRun_word_index {row dst count offset : Nat} {positions : Table}
    (room : row / 7 + count ≤ positions.size) (inside : offset < count)
    (endFits : row + 7 * count < 2^32) (ordered : dst ≤ row) :
    let atRow := row + 7 * offset
    atRow / 7 < positions.size ∧ dst < 2^32 ∧
      ((BitVec.ofNat 32 atRow) / 7).toNat = atRow / 7 ∧
      ((BitVec.ofNat 32 atRow) + 7).toNat = atRow + 7 := by
  dsimp only
  have rowFits : row + 7 * offset < 2^32 := by omega
  have nextFits : row + 7 * offset + 7 < 2^32 := by omega
  refine ⟨by omega, by omega, ?_, ?_⟩
  · rw [BitVec.toNat_udiv, BitVec.toNat_ofNat, Nat.mod_eq_of_lt rowFits]
    rfl
  · rw [BitVec.toNat_add, BitVec.toNat_ofNat, Nat.mod_eq_of_lt rowFits]
    exact Nat.mod_eq_of_lt nextFits

/-- A store at any point of the body pass accesses the initial allocation.
The helper index is the unsigned division used at the production store. -/
theorem store_after_prefix {positions : Table} (done : Plan) (part : Piece) (rest : Plan) {offset : Nat}
    (allocated : positions.size = address (original (done ++ part :: rest)).length / 7)
    (endFits : address (original (done ++ part :: rest)).length < 2^32) (inside : offset < part.source.length) :
    let cursor := run (start positions) done
    let word := cursor.row + 7 * offset
    word / 7 < cursor.positions.size ∧ cursor.dst < 2^32 ∧
      ((BitVec.ofNat 32 word) / 7).toNat = word / 7 ∧
      ((BitVec.ofNat 32 word) + 7).toNat = word + 7 := by
  have sizes : (original (done ++ part :: rest)).length =
      (original done).length + part.source.length + (original rest).length := by
    change ((done ++ part :: rest).flatMap Piece.source).length = _
    rw [List.flatMap_append]
    change (original done ++ (part.source ++ original rest)).length = _
    simp only [List.length_append]
    omega
  let cursor := run (start positions) done
  have row : cursor.row = 7 + 7 * (original done).length := (run_cursors (start positions) done).1
  have size : cursor.positions.size = positions.size := run_size (start positions) done
  have room : cursor.row / 7 + part.source.length ≤ cursor.positions.size := by
    rw [row, size, allocated, sizes]
    unfold address
    omega
  have enough : cursor.row + 7 * part.source.length < 2^32 := by
    rw [row]
    rw [sizes] at endFits
    unfold address at endFits
    omega
  have ordered : cursor.dst ≤ cursor.row := run_order done (Nat.le_refl 7)
  exact writeRun_word_index room inside enough ordered

theorem grown_table_fits {positions : Table} {plan : Plan}
    (allocated : positions.size = address (original plan).length / 7)
    (endFits : address (original plan).length < 2^32) : (table positions plan).size < 2^32 := by
  rw [table_size, allocated]
  omega

/-- The guarded lookup uses U32 ordering, remainder and unsigned division. -/
def lookupWord (positions : Table) (endWord word : BitVec 32) : Option Nat :=
  if 7 ≤ word ∧ word ≤ endWord ∧ word % 7 = 0 then positions[(word / 7).toNat]? else some word.toNat

theorem lookupWord_eq (positions : Table) (endWord word : BitVec 32) :
    lookupWord positions endWord word = lookup positions endWord.toNat word.toNat := by
  simp only [lookupWord, lookup, BitVec.le_def, ← BitVec.toNat_inj, BitVec.toNat_umod, BitVec.toNat_udiv]
  rfl

theorem lookup_word_relocate {positions : Table} {plan : Plan}
    (allocated : positions.size = address (original plan).length / 7)
    (endFits : address (original plan).length < 2^32) (word : BitVec 32) :
    lookupWord (table positions plan) (BitVec.ofNat 32 (address (original plan).length)) word =
      some (relocate plan word.toNat) ∧ relocate plan word.toNat < 2^32 := by
  rw [lookupWord_eq, BitVec.toNat_ofNat, Nat.mod_eq_of_lt endFits]
  exact ⟨lookup_relocate allocated _, Nat.lt_of_le_of_lt (TapeCompaction.relocate_le plan _) word.isLt⟩

end Dewdrop.TapePositions

#audit_dewdrop_proofs Dewdrop.TapePositions
