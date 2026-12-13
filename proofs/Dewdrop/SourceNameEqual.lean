import Dewdrop.SourceNameHash

/-!
# Exact source-name equality

This follows driver_equal in runtime/driver/features.dew,
source_spans_equal and dh_source_name_equal in runtime/driver/scanner.dew,
and same_name in self_host/40_driver/module.dew. Both operands are readable immutable
source spans. Their source offsets and buffer addresses come from the
SourceWindow contracts. In particular, choosing the right span preserves
the left buffer, even when the right selection refills another buffer.

The memory comparator models raw_load64 as eight little-endian bytes and
raw_load8 as one byte, under the platform contract that those reads are
valid at the given addresses. The current Linux hot-path files wrap some
scanner operations but do not override dh_source_name_equal.
-/

namespace Dewdrop.SourceNameEqual

open SourceWindow (Byte Buffer Corpus Reply State Selection Window Word)
open SourceNameHash (rangeBytes immutableByte immutableSpan)

def EqualBytes (left right : Buffer) (leftPos rightPos count : Nat) : Prop :=
  ∀ i, i < count → left (leftPos + i) = right (rightPos + i)

private theorem equalBytes_split (left right : Buffer) (leftPos rightPos first rest : Nat) :
    EqualBytes left right leftPos rightPos (first + rest) ↔
      EqualBytes left right leftPos rightPos first ∧
      EqualBytes left right (leftPos + first) (rightPos + first) rest := by
  constructor
  · intro same
    exact ⟨fun i bound => same i (by omega), fun i bound => by
      simpa only [Nat.add_assoc] using same (first + i) (by omega)⟩
  · rintro ⟨before, after⟩ i bound
    by_cases inFirst : i < first
    · exact before i inFirst
    · have offset : first + (i - first) = i := by omega
      simpa only [Nat.add_assoc, offset] using after (i - first) (by omega)

private theorem equalBytes_succ (left right : Buffer) (leftPos rightPos count : Nat) :
    EqualBytes left right leftPos rightPos (count + 1) ↔
      left leftPos = right rightPos ∧
        EqualBytes left right (leftPos + 1) (rightPos + 1) count := by
  have one : EqualBytes left right leftPos rightPos 1 ↔ left leftPos = right rightPos := by
    constructor
    · intro same
      simpa using same 0 (by decide)
    · intro same i bound
      have zero : i = 0 := by omega
      simpa [zero] using same
  simpa only [one, Nat.add_comm 1 count] using equalBytes_split left right leftPos rightPos 1 count

theorem rangeBytes_eq_iff (left right : Buffer) (leftPos rightPos count : Nat) :
    rangeBytes left leftPos count = rangeBytes right rightPos count ↔
      EqualBytes left right leftPos rightPos count := by
  induction count generalizing leftPos rightPos with
  | zero => simp [rangeBytes, EqualBytes]
  | succ count ih =>
    rw [rangeBytes, rangeBytes, List.cons.injEq, ih, equalBytes_succ]

private theorem rangeBytes_length (byteAt : Buffer) (first count : Nat) :
    (rangeBytes byteAt first count).length = count := by
  induction count generalizing first with
  | zero => rfl
  | succ count ih => simp [rangeBytes, ih]

def loadLE (memory : Buffer) (base : Nat) : Nat → Nat
  | 0 => 0
  | width + 1 => (memory base).toNat + 256 * loadLE memory (base + 1) width

private theorem loadLE_fits (memory : Buffer) (base width : Nat) :
    loadLE memory base width < 256^width := by
  induction width generalizing base with
  | zero => simp [loadLE]
  | succ width ih =>
    have low := UInt8.toNat_lt_size (memory base)
    have high := ih (base + 1)
    rw [loadLE, Nat.pow_succ]
    change (memory base).toNat < 256 at low
    omega

theorem loadLE_eq_iff (left right : Buffer) (leftPos rightPos width : Nat) :
    loadLE left leftPos width = loadLE right rightPos width ↔
      EqualBytes left right leftPos rightPos width := by
  induction width generalizing leftPos rightPos with
  | zero => simp [loadLE, EqualBytes]
  | succ width ih =>
    rw [loadLE, loadLE, equalBytes_succ, ← ih]
    constructor
    · intro equal
      have l := UInt8.toNat_lt_size (left leftPos)
      have r := UInt8.toNat_lt_size (right rightPos)
      change (left leftPos).toNat < 256 at l
      change (right rightPos).toNat < 256 at r
      exact ⟨UInt8.toNat_inj.mp (by omega), by omega⟩
    · rintro ⟨sameByte, sameTail⟩
      rw [sameByte, sameTail]

def load64 (memory : Buffer) (base : Nat) : UInt64 := UInt64.ofNat (loadLE memory base 8)

theorem load64_eq_iff (left right : Buffer) (leftPos rightPos : Nat) :
    load64 left leftPos = load64 right rightPos ↔ EqualBytes left right leftPos rightPos 8 := by
  rw [← UInt64.toNat_inj, load64, load64]
  change loadLE left leftPos 8 % 2^64 = loadLE right rightPos 8 % 2^64 ↔ _
  rw [Nat.mod_eq_of_lt (loadLE_fits left leftPos 8), Nat.mod_eq_of_lt (loadLE_fits right rightPos 8)]
  exact loadLE_eq_iff left right leftPos rightPos 8

def byteTailEqual (left right : Buffer) (leftPos rightPos : Nat) : Nat → Bool
  | 0 => true
  | remaining + 1 =>
    left leftPos == right rightPos &&
      byteTailEqual left right (leftPos + 1) (rightPos + 1) remaining

theorem byteTailEqual_exact (left right : Buffer) (leftPos rightPos count : Nat) :
    byteTailEqual left right leftPos rightPos count = true ↔ EqualBytes left right leftPos rightPos count := by
  induction count generalizing leftPos rightPos with
  | zero => simp [byteTailEqual, EqualBytes]
  | succ count ih =>
    rw [byteTailEqual, Bool.and_eq_true, beq_iff_eq, ih, equalBytes_succ]

/-- Compare equal U64 loads while eight bytes remain, then use the byte
tail, with the same early exit as driver_equal. -/
def driverEqual (left right : Buffer) (leftPos rightPos count : Nat) : Bool :=
  if 8 ≤ count then
    load64 left leftPos == load64 right rightPos &&
      driverEqual left right (leftPos + 8) (rightPos + 8) (count - 8)
  else byteTailEqual left right leftPos rightPos count
termination_by count
decreasing_by omega

theorem driverEqual_exact (left right : Buffer) (leftPos rightPos count : Nat) :
    driverEqual left right leftPos rightPos count = true ↔ EqualBytes left right leftPos rightPos count := by
  induction count using Nat.strongRecOn generalizing leftPos rightPos with
  | ind count ih =>
    by_cases word : 8 ≤ count
    · rw [driverEqual, ite_eq_left word, Bool.and_eq_true, beq_iff_eq, load64_eq_iff,
        ih (count - 8) (by omega)]
      have split := equalBytes_split left right leftPos rightPos 8 (count - 8)
      rw [show 8 + (count - 8) = count by omega] at split
      exact split.symm
    · rw [driverEqual, ite_eq_right word, byteTailEqual_exact]

/-- The machine guard uses U64 end-at. The active-cursor invariant makes
the guard and every eight-byte address range exact. -/
theorem driver_word_read_bound {count cursor bufferOffset capacity : Nat}
    (cursorLive : cursor ≤ count) (guard : 8 ≤ count - cursor)
    (inBuffer : bufferOffset + count ≤ capacity) :
    cursor + 8 ≤ count ∧ bufferOffset + cursor + 8 ≤ capacity := by omega

theorem driver_byte_read_bound {count cursor bufferOffset capacity : Nat}
    (guard : cursor < count) (inBuffer : bufferOffset + count ≤ capacity) :
    bufferOffset + cursor < capacity := by omega

structure PairSelection where
  left : Selection
  right : Selection

/-- Both descriptor addresses are observed after the second lookup. -/
def PairSelection.leftWindow (pair : PairSelection) : Window :=
  pair.right.state.windows pair.left.index

def PairSelection.rightWindow (pair : PairSelection) : Window :=
  pair.right.state.windows pair.right.index

def windowRemaining (window : Window) (position : Nat) : Nat :=
  window.size - SourceWindow.wordOffset position window.start

def comparisonCount (pair : PairSelection) (leftPos rightPos remaining : Nat) : Nat :=
  min remaining (min (windowRemaining pair.leftWindow leftPos)
    (windowRemaining pair.rightWindow rightPos))

def compareChunk (pair : PairSelection) (leftPos rightPos count : Nat) : Bool :=
  driverEqual pair.leftWindow.buffer pair.rightWindow.buffer
    (SourceWindow.wordOffset leftPos pair.leftWindow.start)
    (SourceWindow.wordOffset rightPos pair.rightWindow.start) count

def selectPair (sources : Corpus) (leftPos rightPos : Nat) (state : State)
    (replies : List Reply) : Option PairSelection := do
  let left ← SourceWindow.select sources leftPos state replies
  let right ← SourceWindow.select sources rightPos left.state left.unused
  return ⟨left, right⟩

structure PairReady (sources : Corpus) (leftPos rightPos : Nat) (state : State)
    (replies : List Reply) (pair : PairSelection) : Prop where
  leftReady : SourceWindow.ReadReady sources leftPos state replies
  leftPicked : SourceWindow.select sources leftPos state replies = some pair.left
  rightReady : SourceWindow.ReadReady sources rightPos pair.left.state pair.left.unused
  rightPicked : SourceWindow.select sources rightPos pair.left.state pair.left.unused = some pair.right

theorem PairReady.picked {sources : Corpus} {leftPos rightPos : Nat} {state : State}
    {replies : List Reply} {pair : PairSelection}
    (ready : PairReady sources leftPos rightPos state replies pair) :
    selectPair sources leftPos rightPos state replies = some pair := by
  cases pair
  simp [selectPair, ready.leftPicked, ready.rightPicked]

private theorem pair_windows_sound {sources : Corpus} {leftPos rightPos : Nat} {state : State}
    {replies : List Reply} {pair : PairSelection} (wellFormed : sources.WellFormed)
    (sound : state.Sound sources) (leftLive : leftPos < sources.lastStop)
    (rightLive : rightPos < sources.lastStop)
    (ready : PairReady sources leftPos rightPos state replies pair) :
    pair.right.state.Sound sources ∧ pair.leftWindow.hit leftPos ∧ pair.rightWindow.hit rightPos := by
  obtain ⟨left, pickedLeft, leftSound, _, leftHit, _⟩ :=
    SourceWindow.select_sound wellFormed sound leftLive ready.leftReady
  have leftSame := Option.some.inj (pickedLeft.symm.trans ready.leftPicked)
  subst left
  obtain ⟨right, pickedRight, rightSound, _, rightHit, _⟩ :=
    SourceWindow.select_sound wellFormed leftSound rightLive ready.rightReady
  have rightSame := Option.some.inj (pickedRight.symm.trans ready.rightPicked)
  subst right
  have keeps := SourceWindow.second_selection_preserves_left ready.leftPicked ready.rightPicked
  refine ⟨rightSound, ?_, rightHit⟩
  simpa only [PairSelection.leftWindow, keeps] using leftHit

private theorem buffer_bytes_exact {sources : Corpus} {window : Window} {position count : Nat}
    (wellFormed : sources.WellFormed) (sound : window.Sound sources)
    (live : position < sources.lastStop) (hit : window.hit position)
    (fits : count ≤ windowRemaining window position) :
    ∀ i, i < count →
      window.buffer (SourceWindow.wordOffset position window.start + i) = immutableByte sources (position + i) := by
  obtain ⟨span, _, exactBytes⟩ := sound
  have wordFits := wellFormed.2.2
  have positionFits : position < 2^32 := by omega
  have offset := SourceWindow.Window.offset_eq_on_hit positionFits (by omega) hit
  have inside := (SourceWindow.Window.hit_iff positionFits (by omega)).mp hit
  intro i within
  have inBuffer : SourceWindow.wordOffset position window.start + i < window.size := by
    unfold windowRemaining at fits
    omega
  have address : window.start + (SourceWindow.wordOffset position window.start + i) = position + i := by omega
  have read := exactBytes _ inBuffer
  rw [address] at read
  simp [immutableByte, read]

/-- The clipped chunk is nonempty, fits both buffers, and returns true
exactly when the two source slices agree byte-for-byte. -/
theorem compareChunk_exact {sources : Corpus} {leftPos rightPos remaining : Nat} {state : State}
    {replies : List Reply} {pair : PairSelection} (wellFormed : sources.WellFormed)
    (sound : state.Sound sources) (leftLive : leftPos < sources.lastStop)
    (rightLive : rightPos < sources.lastStop) (more : 0 < remaining)
    (ready : PairReady sources leftPos rightPos state replies pair) :
    let count := comparisonCount pair leftPos rightPos remaining
    pair.right.state.Sound sources ∧ 0 < count ∧ count ≤ remaining ∧
      SourceWindow.wordOffset leftPos pair.leftWindow.start + count ≤ pair.leftWindow.size ∧
      SourceWindow.wordOffset rightPos pair.rightWindow.start + count ≤ pair.rightWindow.size ∧
      (compareChunk pair leftPos rightPos count = true ↔
        EqualBytes (immutableByte sources) (immutableByte sources) leftPos rightPos count) := by
  obtain ⟨nextSound, leftHit, rightHit⟩ := pair_windows_sound wellFormed sound leftLive rightLive ready
  let count := comparisonCount pair leftPos rightPos remaining
  have leftRemaining : count ≤ windowRemaining pair.leftWindow leftPos := by
    unfold count comparisonCount
    omega
  have rightRemaining : count ≤ windowRemaining pair.rightWindow rightPos := by
    unfold count comparisonCount
    omega
  have lbytes := buffer_bytes_exact wellFormed (nextSound pair.left.index) leftLive leftHit leftRemaining
  have rbytes := buffer_bytes_exact wellFormed (nextSound pair.right.index) rightLive rightHit rightRemaining
  have leftOffset : SourceWindow.wordOffset leftPos pair.leftWindow.start < pair.leftWindow.size := leftHit
  have rightOffset : SourceWindow.wordOffset rightPos pair.rightWindow.start < pair.rightWindow.size := rightHit
  refine ⟨nextSound, by unfold comparisonCount windowRemaining; omega,
    by unfold comparisonCount; omega, ?_, ?_, ?_⟩
  · unfold windowRemaining at leftRemaining
    exact (by omega : SourceWindow.wordOffset leftPos pair.leftWindow.start + count ≤
      pair.leftWindow.size)
  · unfold windowRemaining at rightRemaining
    exact (by omega : SourceWindow.wordOffset rightPos pair.rightWindow.start + count ≤
      pair.rightWindow.size)
  · rw [compareChunk, driverEqual_exact]
    constructor
    · intro equal i within
      rw [← lbytes i within, ← rbytes i within]
      exact equal i within
    · intro equal i within
      exact (lbytes i within).trans ((equal i within).trans (rbytes i within).symm)

structure CompareResult where
  equal : Bool
  state : State
  unused : List Reply

/-- The exported runtime result is a canonical Boolean carried as U32. -/
def CompareResult.word (result : CompareResult) : Word :=
  if result.equal then 1 else 0

theorem CompareResult.word_eq_one (result : CompareResult) : result.word = 1 ↔ result.equal = true := by
  cases value : result.equal <;> simp [CompareResult.word, value]

/-- A successful comparison can finish as soon as a clipped chunk differs.
The later read plan is required only if that chunk agrees. -/
inductive SpanPlan (sources : Corpus) (first other bytes : Nat) : Nat → State → List Reply → Prop where
  | done {cursor state replies} (finished : bytes ≤ cursor) :
      SpanPlan sources first other bytes cursor state replies
  | chunk {cursor state replies pair}
      (pending : cursor < bytes)
      (ready : PairReady sources (first + cursor) (other + cursor) state replies pair)
      (rest : let count := comparisonCount pair (first + cursor) (other + cursor) (bytes - cursor)
        compareChunk pair (first + cursor) (other + cursor) count = true →
        SpanPlan sources first other bytes (cursor + count) pair.right.state pair.right.unused) :
      SpanPlan sources first other bytes cursor state replies

def spanLoop (sources : Corpus) (first other bytes : Nat) :
    Nat → Nat → State → List Reply → Option CompareResult
  | 0, cursor, state, replies =>
    if cursor < bytes then none else some ⟨true, state, replies⟩
  | fuel + 1, cursor, state, replies =>
    if cursor < bytes then do
      let pair ← selectPair sources (first + cursor) (other + cursor) state replies
      let count := comparisonCount pair (first + cursor) (other + cursor) (bytes - cursor)
      if 0 < count then
        if compareChunk pair (first + cursor) (other + cursor) count then
          spanLoop sources first other bytes fuel (cursor + count) pair.right.state pair.right.unused
        else some ⟨false, pair.right.state, pair.right.unused⟩
      else none
    else some ⟨true, state, replies⟩

/-- The running U32 source positions and cursor updates stay representable
because both spans are bounded by the final source stop. -/
theorem span_positions_word_exact {first other cursor count total eof : Nat}
    (left : first + total ≤ eof) (right : other + total ≤ eof)
    (advance : cursor + count ≤ total) (eofFits : eof < 2^32) :
    (BitVec.ofNat 32 first + BitVec.ofNat 32 cursor).toNat = first + cursor ∧
      (BitVec.ofNat 32 other + BitVec.ofNat 32 cursor).toNat = other + cursor ∧
      (BitVec.ofNat 32 cursor + BitVec.ofNat 32 count).toNat = cursor + count :=
  ⟨SourceNameHash.chunk_position_word_exact (limit := eof) (by omega) eofFits,
    SourceNameHash.chunk_position_word_exact (limit := eof) (by omega) eofFits,
    SourceNameHash.chunk_position_word_exact (limit := eof) (by omega) eofFits⟩

theorem spanLoop_exact {sources : Corpus} {first other bytes cursor : Nat} {state : State}
    {replies : List Reply} (plan : SpanPlan sources first other bytes cursor state replies)
    (wellFormed : sources.WellFormed) (sound : state.Sound sources)
    (leftFits : first + bytes ≤ sources.lastStop) (rightFits : other + bytes ≤ sources.lastStop)
    (fuel : Nat) (enough : bytes - cursor ≤ fuel) :
    ∃ result, spanLoop sources first other bytes fuel cursor state replies = some result ∧
      result.state.Sound sources ∧
      (result.equal = true ↔ EqualBytes (immutableByte sources) (immutableByte sources)
        (first + cursor) (other + cursor) (bytes - cursor)) := by
  induction plan generalizing fuel with
  | @done cursor state replies finished =>
    refine ⟨⟨true, state, replies⟩, ?_, sound, ?_⟩
    · cases fuel <;> simp [spanLoop, Nat.not_lt_of_ge finished]
    · simp [EqualBytes, Nat.sub_eq_zero_of_le finished]
  | @chunk cursor state replies pair pending ready _ ih =>
    obtain ⟨nextSound, positive, bounded, _, _, chunkExact⟩ :=
      compareChunk_exact wellFormed sound (by omega) (by omega) (Nat.sub_pos_of_lt pending) ready
    let count := comparisonCount pair (first + cursor) (other + cursor) (bytes - cursor)
    have countPositive : 0 < count := positive
    have countFits : count ≤ bytes - cursor := bounded
    have split := equalBytes_split (immutableByte sources) (immutableByte sources)
      (first + cursor) (other + cursor) count (bytes - (cursor + count))
    rw [show count + (bytes - (cursor + count)) = bytes - cursor by omega] at split
    cases fuel with
    | zero => omega
    | succ fuel =>
      have outer :
          spanLoop sources first other bytes (fuel + 1) cursor state replies =
            if compareChunk pair (first + cursor) (other + cursor) count then
              spanLoop sources first other bytes fuel (cursor + count) pair.right.state pair.right.unused
            else some ⟨false, pair.right.state, pair.right.unused⟩ := by
        rw [spanLoop, ite_eq_left pending, ready.picked]
        change (if 0 < count then _ else _) = _
        rw [ite_eq_left countPositive]
      cases agrees : compareChunk pair (first + cursor) (other + cursor) count with
      | false =>
        refine ⟨⟨false, pair.right.state, pair.right.unused⟩, ?_, nextSound, ?_⟩
        · rw [outer, agrees]
          rfl
        · constructor
          · intro impossible
            cases impossible
          · intro all
            have accepted := chunkExact.mpr (split.mp all).1
            change compareChunk pair (first + cursor) (other + cursor) count = true at accepted
            rw [agrees] at accepted
            cases accepted
      | true =>
        have enoughRest : bytes - (cursor + count) ≤ fuel := by omega
        obtain ⟨result, ran, finalSound, exactTail⟩ := ih agrees nextSound fuel enoughRest
        refine ⟨result, ?_, finalSound, ?_⟩
        · rw [outer, agrees]
          exact ran
        · have firstChunk := chunkExact.mp agrees
          constructor
          · intro equal
            exact split.mpr ⟨firstChunk, by simpa only [Nat.add_assoc] using exactTail.mp equal⟩
          · intro all
            exact exactTail.mpr (by simpa only [Nat.add_assoc] using (split.mp all).2)

def sourceSpansEqual (sources : Corpus) (first other bytes : Nat) (state : State)
    (replies : List Reply) : Option CompareResult :=
  spanLoop sources first other bytes bytes 0 state replies

theorem sourceSpansEqual_exact {sources : Corpus} {first other bytes : Nat} {state : State}
    {replies : List Reply} (plan : SpanPlan sources first other bytes 0 state replies)
    (wellFormed : sources.WellFormed) (sound : state.Sound sources)
    (leftFits : first + bytes ≤ sources.lastStop) (rightFits : other + bytes ≤ sources.lastStop) :
    ∃ result, sourceSpansEqual sources first other bytes state replies = some result ∧
      result.state.Sound sources ∧
      (result.equal = true ↔ rangeBytes (immutableByte sources) first bytes =
        rangeBytes (immutableByte sources) other bytes) := by
  obtain ⟨result, ran, finalSound, exact⟩ :=
    spanLoop_exact plan wellFormed sound leftFits rightFits bytes (by omega)
  refine ⟨result, ran, finalSound, ?_⟩
  simpa only [Nat.add_zero, Nat.sub_zero, rangeBytes_eq_iff] using exact

def sameName (sources : Corpus) (first stop other otherStop : Word) (state : State)
    (replies : List Reply) : Option CompareResult :=
  let count := stop - first
  if count = otherStop - other then
    if first = other then some ⟨true, state, replies⟩
    else sourceSpansEqual sources first.toNat other.toNat count.toNat state replies
  else some ⟨false, state, replies⟩

private theorem nameLength_exact {first stop : Word} (ordered : first ≤ stop) :
    (stop - first).toNat = stop.toNat - first.toNat := by
  have ascending : first.toNat ≤ stop.toNat := ordered
  have firstFits := first.isLt
  have stopFits := stop.isLt
  rw [BitVec.toNat_sub]
  omega

/-- The length check and equal-offset shortcut do not select windows.
Otherwise the runtime comparator supplies exact equality of the two slices. -/
theorem sameName_exact {sources : Corpus} {first stop other otherStop : Word} {state : State}
    {replies : List Reply} (wellFormed : sources.WellFormed) (sound : state.Sound sources)
    (leftOrdered : first ≤ stop) (rightOrdered : other ≤ otherStop)
    (leftFits : stop.toNat ≤ sources.lastStop) (rightFits : otherStop.toNat ≤ sources.lastStop)
    (ready : stop - first = otherStop - other → first ≠ other →
      SpanPlan sources first.toNat other.toNat (stop - first).toNat 0 state replies) :
    ∃ result, sameName sources first stop other otherStop state replies = some result ∧
      result.state.Sound sources ∧
      (result.equal = true ↔ immutableSpan sources first.toNat stop.toNat =
        immutableSpan sources other.toNat otherStop.toNat) := by
  have leftLength := nameLength_exact leftOrdered
  have rightLength := nameLength_exact rightOrdered
  have lstart : first.toNat ≤ stop.toNat := leftOrdered
  have rstart : other.toNat ≤ otherStop.toNat := rightOrdered
  by_cases lengths : stop - first = otherStop - other
  · have sameWidth := congrArg BitVec.toNat lengths
    rw [leftLength, rightLength] at sameWidth
    by_cases sameStart : first = other
    · subst other
      have sameStop : stop = otherStop := BitVec.eq_of_toNat_eq (by omega)
      subst otherStop
      exact ⟨⟨true, state, replies⟩, by simp [sameName], sound, by simp⟩
    · obtain ⟨result, compared, finalSound, exact⟩ :=
        sourceSpansEqual_exact (ready lengths sameStart) wellFormed sound
          (by omega) (by omega)
      refine ⟨result, ?_, finalSound, ?_⟩
      · simpa only [sameName, ite_eq_left lengths, ite_eq_right sameStart] using compared
      · simpa only [leftLength, immutableSpan, ← sameWidth] using exact
  · have different : immutableSpan sources first.toNat stop.toNat ≠
        immutableSpan sources other.toNat otherStop.toNat := by
      intro same
      have sameWidth := congrArg List.length same
      simp only [immutableSpan, rangeBytes_length] at sameWidth
      exact lengths (BitVec.eq_of_toNat_eq (by rw [leftLength, rightLength, sameWidth]))
    exact ⟨⟨false, state, replies⟩, by simp [sameName, lengths], sound, by simp [different]⟩

/-- On spans spelling UTF-8 names, the exact predicate used after the hash
prefilter accepts precisely equal names. -/
theorem sameName_spelling_exact {sources : Corpus} {first stop other otherStop : Word}
    {state : State} {replies : List Reply} {leftName rightName : String}
    (wellFormed : sources.WellFormed) (sound : state.Sound sources)
    (leftOrdered : first ≤ stop) (rightOrdered : other ≤ otherStop)
    (leftFits : stop.toNat ≤ sources.lastStop) (rightFits : otherStop.toNat ≤ sources.lastStop)
    (ready : stop - first = otherStop - other → first ≠ other →
      SpanPlan sources first.toNat other.toNat (stop - first).toNat 0 state replies)
    (leftSpelling : immutableSpan sources first.toNat stop.toNat = leftName.toUTF8.data.toList)
    (rightSpelling : immutableSpan sources other.toNat otherStop.toNat = rightName.toUTF8.data.toList) :
    ∃ result, sameName sources first stop other otherStop state replies = some result ∧
      result.state.Sound sources ∧ (result.word = 1 ↔ leftName = rightName) := by
  obtain ⟨result, ran, finalSound, exact⟩ :=
    sameName_exact wellFormed sound leftOrdered rightOrdered leftFits rightFits ready
  refine ⟨result, ran, finalSound, ?_⟩
  rw [result.word_eq_one, exact, leftSpelling, rightSpelling, Array.toList_inj, ← ByteArray.ext_iff]
  exact String.toByteArray_inj

private def comparisonSources : Corpus :=
  .more ⟨0, 32770, .embedded, fun i =>
    if i = 32767 then 97 else if i = 32768 then 98 else if i = 32769 then 99 else 120⟩
    (.last ⟨32771, 4, .embedded, fun i => UInt8.ofNat (97 + i)⟩)

/-- An equal name crossing a window boundary and stored again in a separate
file. Further cases exercise a different spelling, and overlapping slices. -/
theorem span_comparison_examples :
    (sameName comparisonSources 32767 32770 32771 32774 State.initial []).map CompareResult.word =
      some 1 ∧
    (sameName comparisonSources 32767 32770 32772 32775 State.initial []).map CompareResult.word =
      some 0 ∧
    (sameName comparisonSources 10 20 11 21 State.initial []).map CompareResult.word = some 1 := by
  decide +kernel

/-- Equal offsets and mismatched lengths leave the cold cache untouched. -/
theorem no_read_comparison_examples :
    (sameName comparisonSources 32767 32770 32767 32770 State.initial []).map
      (fun result => (result.word, result.state.recent)) = some (1, false) ∧
    (sameName comparisonSources 32767 32770 32771 32773 State.initial []).map
      (fun result => (result.word, result.state.recent)) = some (0, false) := by
  decide

/-- A mismatch at offset seven is outside a seven-byte tail but inside an
eight-byte load. A mismatch at offset eight is detected by the following tail. -/
theorem word_and_tail_examples :
    driverEqual (fun _ => 65) (fun i => if i = 7 then 66 else 65) 0 0 7 = true ∧
    driverEqual (fun _ => 65) (fun i => if i = 7 then 66 else 65) 0 0 8 = false ∧
    driverEqual (fun _ => 65) (fun i => if i = 8 then 66 else 65) 0 0 8 = true ∧
    driverEqual (fun _ => 65) (fun i => if i = 8 then 66 else 65) 0 0 9 = false := by
  decide +kernel

end Dewdrop.SourceNameEqual
