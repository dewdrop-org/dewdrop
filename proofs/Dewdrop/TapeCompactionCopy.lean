import Dewdrop.TapeCompaction
import Dewdrop.AxiomAudit

/-!
The forward word-copy pass of `compact_cached_tape` in `self_host/40_driver/module.dew`.
`TapeCompaction.Plan` gives the results of the pin checks and tombstone scans.
A singleton uses the current memory at each of its seven loads. A scanned
run emits a planner barrier and zero payload before advancing past the entire
run. The starting offsets count body rows, with the seven-word header at
word zero. The model concerns the copy pass before link relocation and
assumes backing storage for the original tape extent.
-/
namespace Dewdrop.TapeCompactionCopy

open TapeSpecial (Row emptyRow)
open TapeCompaction (Piece Plan address original build)

abbrev Memory := Nat → Nat

def rowWord (row : Row) : Nat → Nat
  | 0 => row.op
  | 1 => row.left
  | 2 => row.right
  | 3 => row.f3
  | 4 => row.f4
  | 5 => row.f5
  | 6 => row.ty
  | _ => 0

def readRow (mem : Memory) (base : Nat) : Row :=
  ⟨mem (base + 0), mem (base + 1), mem (base + 2), mem (base + 3),
   mem (base + 4), mem (base + 5), mem (base + 6)⟩

private theorem readRow_congr {before after : Memory} {base : Nat}
    (agrees : ∀ field < 7, after (base + field) = before (base + field)) :
    readRow after base = readRow before base := by
  simp only [readRow, agrees 0 (by decide), agrees 1 (by decide), agrees 2 (by decide),
    agrees 3 (by decide), agrees 4 (by decide), agrees 5 (by decide), agrees 6 (by decide)]

private theorem rowWord_readRow (mem : Memory) (base field : Nat) (bound : field < 7) :
    rowWord (readRow mem base) field = mem (base + field) := by
  have cases : field = 0 ∨ field = 1 ∨ field = 2 ∨ field = 3 ∨ field = 4 ∨ field = 5 ∨ field = 6 := by omega
  rcases cases with rfl | rfl | rfl | rfl | rfl | rfl | rfl <;> rfl

private theorem readRow_eq_of_words {mem : Memory} {base : Nat} {row : Row}
    (agrees : ∀ field < 7, mem (base + field) = rowWord row field) : readRow mem base = row := by
  cases row
  simp only [readRow, agrees 0 (by decide), agrees 1 (by decide), agrees 2 (by decide),
    agrees 3 (by decide), agrees 4 (by decide), agrees 5 (by decide), agrees 6 (by decide), rowWord]

private def store (mem : Memory) (dst value : Nat) : Memory := fun word => if word = dst then value else mem word

@[simp] private theorem store_here (mem : Memory) (dst value : Nat) : store mem dst value dst = value := by
  simp [store]

private theorem store_elsewhere (mem : Memory) (dst value word : Nat) (different : word ≠ dst) :
    store mem dst value word = mem word := by simp [store, different]

/-- Each load sees the result of earlier word stores, as in the Dew loop. -/
private def writeFields (readValue : Memory → Nat → Nat) (dst : Nat) : Memory → List Nat → Memory
  | mem, [] => mem
  | mem, field :: rest => writeFields readValue dst (store mem (dst + field) (readValue mem field)) rest

private theorem writeFields_preserves (mem : Memory) (dst : Nat) (readValue : Memory → Nat → Nat)
    (fields : List Nat) (word : Nat) (outside : ∀ i ∈ fields, word ≠ dst + i) :
    writeFields readValue dst mem fields word = mem word := by
  induction fields generalizing mem with
  | nil => rfl
  | cons field rest ih =>
    rw [writeFields, ih _ (fun i h => outside i (List.mem_cons_of_mem _ h)),
      store_elsewhere _ _ _ _ (outside field List.mem_cons_self)]

private theorem writeFields_lookup (mem : Memory) (dst : Nat) (value : Nat → Nat) (fields : List Nat)
    (once : fields.Nodup) (field : Nat) (inside : field ∈ fields) :
    writeFields (fun _ => value) dst mem fields (dst + field) = value field := by
  induction fields generalizing mem with
  | nil => simp at inside
  | cons head rest ih =>
    have separated := List.nodup_cons.mp once
    rcases List.mem_cons.mp inside with rfl | later
    · rw [writeFields, writeFields_preserves, store_here]
      intro i h same
      have eq : i = field := by omega
      exact separated.1 (eq ▸ h)
    · exact ih _ separated.2 later

private theorem copyFields_reads_original (initial current : Memory) (src dst : Nat) (fields : List Nat)
    (separated : dst + 7 ≤ src) (fieldsFit : ∀ i ∈ fields, i < 7)
    (sourceStable : ∀ i < 7, current (src + i) = initial (src + i)) :
    writeFields (fun mem i => mem (src + i)) dst current fields =
      writeFields (fun _ i => initial (src + i)) dst current fields := by
  induction fields generalizing current with
  | nil => rfl
  | cons field rest ih =>
    have bound := fieldsFit field List.mem_cons_self
    simp only [writeFields, sourceStable field bound]
    apply ih _ (fun i h => fieldsFit i (List.mem_cons_of_mem _ h))
    intro i valid
    rw [store_elsewhere _ _ _ _ (by omega), sourceStable i valid]

/-- The production singleton branch omits stores when both cursors coincide. -/
def copyRow (mem : Memory) (src dst : Nat) : Memory :=
  if dst = src then mem else writeFields (fun state field => state (src + field)) dst mem (List.range 7)

/-- The run branch writes word zero as 59 and words one through six as zero. -/
def writeBarrier (mem : Memory) (dst : Nat) : Memory :=
  writeFields (fun _ field => rowWord (emptyRow 59) field) dst mem (List.range 7)

theorem copyRow_preserves (mem : Memory) (src dst word : Nat) (outside : word < dst ∨ dst + 7 ≤ word) :
    copyRow mem src dst word = mem word := by
  unfold copyRow
  split
  · rfl
  · apply writeFields_preserves
    intro field member
    have size := List.mem_range.mp member
    omega

theorem writeBarrier_preserves (mem : Memory) (dst word : Nat) (outside : word < dst ∨ dst + 7 ≤ word) :
    writeBarrier mem dst word = mem word := by
  apply writeFields_preserves
  intro field member
  have size := List.mem_range.mp member
  omega

theorem copyRow_words (mem : Memory) (src dst field : Nat) (valid : field < 7)
    (ordered : dst = src ∨ dst + 7 ≤ src) : copyRow mem src dst (dst + field) = mem (src + field) := by
  unfold copyRow
  split
  · rename_i equal
    rw [equal]
  · rename_i unequal
    have separated := ordered.resolve_left unequal
    rw [copyFields_reads_original mem mem src dst (List.range 7) separated
      (fun i h => List.mem_range.mp h) (fun _ _ => rfl)]
    exact writeFields_lookup _ _ _ _ List.nodup_range _ (List.mem_range.mpr valid)

theorem copyRow_reads (mem : Memory) (src dst : Nat) (ordered : dst = src ∨ dst + 7 ≤ src) :
    readRow (copyRow mem src dst) dst = readRow mem src := by
  apply readRow_eq_of_words
  intro field bound
  rw [copyRow_words _ _ _ _ bound ordered, rowWord_readRow _ _ _ bound]

theorem writeBarrier_reads (mem : Memory) (dst : Nat) : readRow (writeBarrier mem dst) dst = emptyRow 59 := by
  apply readRow_eq_of_words
  intro field bound
  exact writeFields_lookup _ _ _ _ List.nodup_range _ (List.mem_range.mpr bound)

structure Cursor where
  memory : Memory
  src : Nat
  dst : Nat

def step (cursor : Cursor) (piece : Piece) : Cursor :=
  let memory := match piece with
    | .keep _ => copyRow cursor.memory (address cursor.src) (address cursor.dst)
    | .gap _ => writeBarrier cursor.memory (address cursor.dst)
  ⟨memory, cursor.src + piece.source.length, cursor.dst + 1⟩

def copyPlan (cursor : Cursor) (plan : Plan) : Cursor := plan.foldl step cursor

private theorem piece_nonempty (piece : Piece) : 1 ≤ piece.source.length := by
  cases piece <;> simp [Piece.source]

theorem step_order {cursor : Cursor} (piece : Piece) (ordered : cursor.dst ≤ cursor.src) :
    (step cursor piece).dst ≤ (step cursor piece).src := by
  have nonempty := piece_nonempty piece
  change cursor.dst + 1 ≤ cursor.src + piece.source.length
  omega

theorem step_writes_only_row (cursor : Cursor) (piece : Piece) (word : Nat)
    (outside : word < address cursor.dst ∨ address cursor.dst + 7 ≤ word) :
    (step cursor piece).memory word = cursor.memory word := by
  cases piece
  · exact copyRow_preserves _ _ _ _ outside
  · exact writeBarrier_preserves _ _ _ outside

/-- A row written earlier, and every word in the header, survives this step. -/
theorem step_preserves_prefix (cursor : Cursor) (piece : Piece) (word : Nat) (earlier : word < address cursor.dst) :
    (step cursor piece).memory word = cursor.memory word := step_writes_only_row cursor piece word (Or.inl earlier)

/-- The scan of a selected run finishes before any row is overwritten.
Singleton copies also preserve every word in the remaining input suffix. -/
theorem step_preserves_unread (cursor : Cursor) (piece : Piece) (ordered : cursor.dst ≤ cursor.src)
    (word : Nat) (unread : address (step cursor piece).src ≤ word) :
    (step cursor piece).memory word = cursor.memory word := by
  apply step_writes_only_row cursor piece word
  right
  have nonempty := piece_nonempty piece
  change address (cursor.src + piece.source.length) ≤ word at unread
  unfold address at *
  omega

/-- The actual source rows, beginning at the given body ordinal. -/
def RowsAt (mem : Memory) (base : Nat) (rows : List Row) : Prop :=
  ∀ i row, rows[i]? = some row → readRow mem (address (base + i)) = row

private theorem step_output (cursor : Cursor) (piece : Piece) (ordered : cursor.dst ≤ cursor.src)
    (selected : RowsAt cursor.memory cursor.src piece.source) :
    readRow (step cursor piece).memory (address cursor.dst) = piece.out := by
  cases piece with
  | keep row =>
    have slots : address cursor.dst = address cursor.src ∨ address cursor.dst + 7 ≤ address cursor.src := by
      unfold address
      omega
    exact (copyRow_reads _ _ _ slots).trans (selected 0 row rfl)
  | gap _ => exact writeBarrier_reads _ _

theorem copy_preserves_prefix (cursor : Cursor) (plan : Plan) (word : Nat) (oldWord : word < address cursor.dst) :
    (copyPlan cursor plan).memory word = cursor.memory word := by
  induction plan generalizing cursor with
  | nil => rfl
  | cons part rest ih =>
    change (copyPlan (step cursor part) rest).memory word = cursor.memory word
    have earlier : word < address (step cursor part).dst := by
      change word < address (cursor.dst + 1)
      unfold address at *
      omega
    rw [ih _ earlier, step_preserves_prefix _ _ _ oldWord]

/-- The pass writes only the destination span, even if storage continues past it. -/
theorem copy_preserves_after (cursor : Cursor) (plan : Plan) (word : Nat)
    (after : address (cursor.dst + plan.length) ≤ word) :
    (copyPlan cursor plan).memory word = cursor.memory word := by
  induction plan generalizing cursor with
  | nil => rfl
  | cons part rest ih =>
    change (copyPlan (step cursor part) rest).memory word = cursor.memory word
    have remaining : address ((step cursor part).dst + rest.length) ≤ word := by
      change address (cursor.dst + 1 + rest.length) ≤ word
      simpa [Nat.add_assoc, Nat.add_comm 1] using after
    rw [ih _ remaining]
    apply step_writes_only_row
    right
    unfold address at *
    simp only [List.length_cons] at after
    omega

/-- The seven source and destination fields lie below the original tape end.
The next source and destination can reach that end, which is one-past-last. -/
theorem step_in_bounds {cursor : Cursor} (piece : Piece) {remaining field : Nat}
    (ordered : cursor.dst ≤ cursor.src) (enough : piece.source.length ≤ remaining)
    (valid : field < 7) (wordEnd : address (cursor.src + remaining) < 2^32) :
    address cursor.src + field < address (cursor.src + remaining) ∧
    address cursor.dst + field < address (cursor.src + remaining) ∧
    address (step cursor piece).src ≤ address (cursor.src + remaining) ∧
    address (step cursor piece).dst ≤ address (cursor.src + remaining) ∧
    address (step cursor piece).src < 2^32 ∧ address (step cursor piece).dst < 2^32 := by
  have nonempty := piece_nonempty piece
  change _ ∧ _ ∧ address (cursor.src + piece.source.length) ≤ _ ∧ address (cursor.dst + 1) ≤ _ ∧
    address (cursor.src + piece.source.length) < 2^32 ∧
    address (cursor.dst + 1) < 2^32
  unfold address at *
  exact ⟨by omega, by omega, by omega, by omega, by omega, by omega⟩

theorem copy_cursors (cursor : Cursor) (plan : Plan) :
    (copyPlan cursor plan).src = cursor.src + (original plan).length ∧
    (copyPlan cursor plan).dst = cursor.dst + plan.length := by
  induction plan generalizing cursor with
  | nil => simp [copyPlan, original]
  | cons part rest ih =>
    obtain ⟨src, dst⟩ := ih (step cursor part)
    change (copyPlan (step cursor part) rest).src = cursor.src + (part.source ++ original rest).length ∧
      (copyPlan (step cursor part) rest).dst = cursor.dst + (rest.length + 1)
    rw [src, dst, List.length_append]
    change (cursor.src + part.source.length) + (original rest).length = _ ∧ (cursor.dst + 1) + rest.length = _
    omega

def readRows (mem : Memory) (base count : Nat) : List Row :=
  (List.range count).map fun i => readRow mem (address (base + i))

theorem readRows_source (mem : Memory) (base count : Nat) : RowsAt mem base (readRows mem base count) := by
  intro i row read
  have valid : i < count := by
    have within := (List.getElem?_eq_some_iff.mp read).1
    simpa [readRows] using within
  simpa only [readRows, List.getElem?_map, List.getElem?_range valid, Option.map_some, Option.some.injEq] using read

private theorem rowsAt_exact {mem : Memory} {base : Nat} {rows : List Row} (present : RowsAt mem base rows) :
    readRows mem base rows.length = rows := by
  apply List.ext_getElem
  · simp [readRows]
  · intro i lhs rhs
    have read := present i rows[i] (List.getElem?_eq_getElem rhs)
    simpa [readRows] using read

theorem scanned_run_source (cursor : Cursor) (extra : Nat)
    (source : RowsAt cursor.memory cursor.src (Piece.gap extra).source) (i : Nat) (within : i < extra + 5) :
    readRow cursor.memory (address (cursor.src + i)) = emptyRow 27 := by
  exact source i _ (by simp [Piece.source, List.getElem?_replicate_of_lt within])

theorem collapse_run (cursor : Cursor) (extra : Nat) (ordered : cursor.dst ≤ cursor.src) :
    let after := step cursor (.gap extra)
    readRow after.memory (address cursor.dst) = emptyRow 59 ∧
      after.src = cursor.src + (extra + 5) ∧ after.dst = cursor.dst + 1 ∧
      ∀ word, address after.src ≤ word → after.memory word = cursor.memory word := by
  exact ⟨writeBarrier_reads _ _, by simp [step, Piece.source], rfl,
    fun word unread => step_preserves_unread cursor (.gap extra) ordered word unread⟩

private theorem selected_piece {cursor : Cursor} {part : Piece} {rest : Plan}
    (source : RowsAt cursor.memory cursor.src (original (part :: rest))) :
    RowsAt cursor.memory cursor.src part.source := by
  intro i r read
  obtain ⟨within, _⟩ := List.getElem?_eq_some_iff.mp read
  apply source i r
  change (part.source ++ original rest)[i]? = some r
  rwa [List.getElem?_append_left within]

private theorem unread_rows {cursor : Cursor} {part : Piece} {rest : Plan}
    (ordered : cursor.dst ≤ cursor.src)
    (source : RowsAt cursor.memory cursor.src (original (part :: rest))) :
    RowsAt (step cursor part).memory (step cursor part).src (original rest) := by
  intro i row read
  have old : readRow cursor.memory (address (cursor.src + (part.source.length + i))) = row := by
    apply source (part.source.length + i) row
    change (part.source ++ original rest)[part.source.length + i]? = some row
    rwa [List.getElem?_append_right (by omega), Nat.add_sub_cancel_left]
  have same : readRow (step cursor part).memory (address ((step cursor part).src + i)) =
      readRow cursor.memory (address ((step cursor part).src + i)) := by
    apply readRow_congr
    intro field valid
    apply step_preserves_unread cursor part ordered
    unfold address
    omega
  rw [same]
  change readRow cursor.memory (address ((cursor.src + part.source.length) + i)) = _
  rwa [Nat.add_assoc]

theorem copy_rows {cursor : Cursor} {plan : Plan} (ordered : cursor.dst ≤ cursor.src)
    (source : RowsAt cursor.memory cursor.src (original plan)) :
    RowsAt (copyPlan cursor plan).memory cursor.dst (plan.map Piece.out) := by
  induction plan generalizing cursor with
  | nil => intro i row read; simp at read
  | cons part rest ih =>
    have stepResult := step_output cursor part ordered (selected_piece source)
    have remaining := ih (step_order part ordered) (unread_rows ordered source)
    intro i row read
    change readRow (copyPlan (step cursor part) rest).memory (address (cursor.dst + i)) = row
    cases i with
    | zero =>
      have equal : part.out = row := by simpa using read
      rw [Nat.add_zero, ← equal, ← stepResult]
      apply readRow_congr
      intro field valid
      apply copy_preserves_prefix
      change address cursor.dst + field < address (cursor.dst + 1)
      unfold address
      omega
    | succ i =>
      have found : (rest.map Piece.out)[i]? = some row := by simpa using read
      have readRest := remaining i row found
      change readRow (copyPlan (step cursor part) rest).memory (address (cursor.dst + 1 + i)) = row at readRest
      simpa [Nat.add_assoc, Nat.add_comm 1] using readRest

/-- The active output prefix agrees with the planner before any link relocation. -/
theorem copy_correct {cursor : Cursor} {plan : Plan} (ordered : cursor.dst ≤ cursor.src)
    (source : RowsAt cursor.memory cursor.src (original plan)) :
    readRows (copyPlan cursor plan).memory cursor.dst plan.length = plan.map Piece.out := by
  simpa using rowsAt_exact (copy_rows ordered source)

theorem build_copy_correct (mem : Memory) (header : Row) (result : Nat) (body : List Row)
    (source : RowsAt mem 0 body) :
    let plan := build header result body
    let done := copyPlan ⟨mem, 0, 0⟩ plan
    readRows done.memory 0 plan.length = plan.map Piece.out ∧
      readRow done.memory 0 = readRow mem 0 ∧ done.src = body.length ∧ done.dst = plan.length := by
  have rows : RowsAt mem 0 (original (build header result body)) := by
    rwa [TapeCompaction.build_source]
  refine ⟨copy_correct (Nat.le_refl 0) rows, ?_, ?_⟩
  · apply readRow_congr
    intro field valid
    apply copy_preserves_prefix
    simpa [address] using valid
  · simpa [TapeCompaction.build_source] using copy_cursors ⟨mem, 0, 0⟩ (build header result body)

theorem build_copy_from_memory (mem : Memory) (count result : Nat) :
    let header := readRow mem 0
    let body := readRows mem 0 count
    let plan := build header result body
    let done := copyPlan ⟨mem, 0, 0⟩ plan
    readRows done.memory 0 plan.length = plan.map Piece.out ∧
      readRow done.memory 0 = header ∧ done.src = count ∧ done.dst = plan.length := by
  simpa only [readRows, List.length_map, List.length_range] using
    build_copy_correct mem (readRow mem 0) result (readRows mem 0 count) (readRows_source mem 0 count)

end Dewdrop.TapeCompactionCopy

#audit_dewdrop_proofs Dewdrop.TapeCompactionCopy
