import Dewdrop.ScopeFacts

namespace Dewdrop.NativeLiveness

open ScopeFacts (Tape word ValidRow)

/-!
The backwards demand walk in `plan_scalar` and the loop-widening rule used by
the native x86 allocator. Row addresses are packed tape word offsets. The
immutable operand fields are separate from the two updated demand fields.
In a descending walk, the first consumer written to a zero last-use field is
the greatest consumer among the recorded reads. A selected range can start
with previously recorded last uses from later rows.

The operand decoder includes ordinary argument lists, live phi-edge moves,
selects, branches, returns, guards, and unpatterned integer binary rows.
The caller supplies any other operand reads. Raw-call folding, x86 patterns,
debug use, FP/vector effects, and other opcodes require a correct callback or
a profile where those cases emit no reads. Zero-terminated links use finite
fuel with an explicit length condition. The model assumes in-bounds row
layout, immutable operand fields and the same initial ledger as the compiler.
It does not establish CFG liveness completeness, alias-root/coalescing
correctness, or the safety of register reuse.
-/

structure Region where
  start : Nat
  stop : Nat

structure Use where
  value : Nat
  consumer : Nat
  region : Region

structure Fields where
  uses : Nat → UInt32
  last : Nat → Nat

def Fields.fromTape (tape : Tape) : Fields :=
  ⟨fun row => tape[row + 3]?.getD 0, fun row => word tape (row + 4)⟩

/-- The exact demand word update, including the cross-region sign bit. Last
    use is written only while word +4 is zero. -/
def demand (fields : Fields) (use : Use) : Fields :=
  { uses := fun value =>
      if value = use.value then
        let incremented := fields.uses value + 1
        if value < use.region.start ∨ use.region.stop ≤ value then
          incremented ||| 0x80000000
        else incremented
      else fields.uses value
    last := fun value =>
      if value = use.value ∧ fields.last value = 0 then use.consumer else fields.last value }

/-- When the tape has the mutable-loop flag, the reverse walk pre-seeds
    loop-header mutable phis so their backedge moves are already active. The
    seed affects the demand word only and does not invent a consumer. -/
def seedLoopPhi (tape : Tape) (fields : Fields) (row : Nat) : Fields :=
  if word tape row = 38 ∧ word tape (word tape (row + 2) + 2) ≠ 0 then
    { fields with uses := fun value => if value = row then 1 else fields.uses value }
  else fields

def seedLoopPhis (tape : Tape) (fields : Fields) (rows : List Nat) : Fields :=
  rows.foldl (seedLoopPhi tape) fields

@[simp] theorem seedLoopPhi_last (tape : Tape) (fields : Fields) (row : Nat) :
    (seedLoopPhi tape fields row).last = fields.last := by
  simp only [seedLoopPhi]
  split <;> rfl

theorem seedLoopPhis_last (tape : Tape) (fields : Fields) (rows : List Nat) :
    (seedLoopPhis tape fields rows).last = fields.last := by
  induction rows generalizing fields with
  | nil => rfl
  | cons row rest ih =>
    exact (ih (seedLoopPhi tape fields row)).trans (seedLoopPhi_last tape fields row)

def applyUses (fields : Fields) (reads : List Use) : Fields :=
  reads.foldl demand fields

def contribution (value : Nat) (use : Use) : Nat :=
  if use.value = value then use.consumer else 0

def latest (value : Nat) : List Use → Nat
  | [] => 0
  | use :: reads => max (contribution value use) (latest value reads)

def Descending (reads : List Use) : Prop :=
  reads.Pairwise (fun first later => later.consumer ≤ first.consumer)

def SeededLater (fields : Fields) (reads : List Use) : Prop :=
  ∀ value use, use ∈ reads → fields.last value = 0 ∨ use.consumer ≤ fields.last value

private theorem demand_last_max (fields : Fields) (use : Use) (value : Nat)
    (seed : fields.last value = 0 ∨ use.consumer ≤ fields.last value) :
    (demand fields use).last value = max (fields.last value) (contribution value use) := by
  by_cases matchValue : value = use.value
  · subst value
    rcases seed with zero | later
    · simp [demand, contribution, zero]
    · by_cases empty : fields.last use.value = 0
      · have consumerZero : use.consumer = 0 := by omega
        simp [demand, contribution, empty, consumerZero]
      · simp [demand, contribution, empty, Nat.max_eq_left later]
  · have opposite : use.value ≠ value := Ne.symm matchValue
    simp [demand, contribution, matchValue, opposite]

/-- The backwards walk records an exact maximum of the prior last-use word
    and the consumers actually visited. Equal-offset reads at one instruction
    may occur in either order. -/
theorem applyUses_last_eq (fields : Fields) (reads : List Use) (value : Nat)
    (ordered : Descending reads) (seed : SeededLater fields reads) :
    (applyUses fields reads).last value = max (fields.last value) (latest value reads) := by
  induction reads generalizing fields with
  | nil => simp [applyUses, latest]
  | cons use reads ih =>
    obtain ⟨later, orderedTail⟩ := List.pairwise_cons.mp ordered
    have seedStep : SeededLater (demand fields use) reads := by
      intro row laterUse mem
      rw [demand_last_max fields use row (seed row use (by simp))]
      rcases seed row laterUse (by simp [mem]) with zero | bound
      · by_cases same : use.value = row
        · exact .inr (by simpa [zero, contribution, same] using later laterUse mem)
        · exact .inl (by simp [zero, contribution, same])
      · exact .inr (Nat.le_trans bound (Nat.le_max_left _ _))
    change (applyUses (demand fields use) reads).last value =
      max (fields.last value) (max (contribution value use) (latest value reads))
    rw [ih _ orderedTail seedStep, demand_last_max fields use value (seed value use (by simp)),
      Nat.max_assoc]

private theorem mem_le_latest {use : Use} {reads : List Use} (present : use ∈ reads) :
    use.consumer ≤ latest use.value reads := by
  induction reads with
  | nil => simp at present
  | cons head rest ih =>
    rcases List.mem_cons.mp present with same | later
    · subst head
      simpa [latest, contribution] using (Nat.le_max_left use.consumer (latest use.value rest))
    · exact Nat.le_trans (ih later) (Nat.le_max_right _ _)

theorem applyUses_covers {fields : Fields} {reads : List Use} {use : Use}
    (ordered : Descending reads) (seed : SeededLater fields reads) (present : use ∈ reads) :
    use.consumer ≤ (applyUses fields reads).last use.value := by
  rw [applyUses_last_eq _ _ _ ordered seed]
  exact Nat.le_trans (mem_le_latest present) (Nat.le_max_right _ _)

def linkedRows (tape : Tape) : Nat → Nat → List Nat
  | 0, _ => []
  | fuel + 1, link =>
    if link = 0 then [] else link :: linkedRows tape fuel (word tape (link + 2))

inductive LinkChain (tape : Tape) : Nat → List Nat → Prop where
  | nil : LinkChain tape 0 []
  | cons {row : Nat} {tail : List Nat} :
      ValidRow tape row → LinkChain tape (word tape (row + 2)) tail →
      LinkChain tape row (row :: tail)

theorem linkedRows_eq {tape : Tape} {link : Nat} {rows : List Nat}
    (chain : LinkChain tape link rows) {fuel : Nat} (enough : rows.length ≤ fuel) :
    linkedRows tape fuel link = rows := by
  induction chain generalizing fuel with
  | nil => cases fuel <;> simp [linkedRows]
  | cons valid _ ih =>
    cases fuel with
    | zero => simp at enough
    | succ fuel =>
      simp only [List.length_cons, Nat.succ_le_succ_iff] at enough
      have nonzero : _ ≠ 0 := Nat.ne_of_gt valid.1
      simp [linkedRows, nonzero, ih enough]

def liveMove (tape : Tape) (fields : Fields) (move : Nat) : Bool :=
  let dest := word tape (move + 6)
  word tape dest == 38 && fields.uses dest != 0

def callOperands (tape : Tape) (fuel row : Nat) : List Nat :=
  (linkedRows tape fuel (word tape (row + 2))).map (fun link => word tape (link + 1))

def edgeOperands (tape : Tape) (fields : Fields) (fuel row : Nat) : List Nat :=
  let moves := linkedRows tape fuel (word tape (row + 3))
  let moveOperands := (moves.filter (liveMove tape fields)).map (fun move => word tape (move + 1))
  let phi := word tape (row + 6)
  if phi ≠ 0 ∧ word tape phi = 24 ∧ fields.uses phi ≠ 0 then
    moveOperands ++ [word tape (row + 1)]
  else moveOperands

theorem callOperands_decode {tape : Tape} {fuel row : Nat} {links : List Nat}
    (chain : LinkChain tape (word tape (row + 2)) links) (enough : links.length ≤ fuel) :
    callOperands tape fuel row = links.map (fun link => word tape (link + 1)) := by
  simp [callOperands, linkedRows_eq chain enough]

theorem edgeOperands_read_live_move {tape : Tape} {fields : Fields} {fuel row move : Nat}
    {links : List Nat} (chain : LinkChain tape (word tape (row + 3)) links)
    (enough : links.length ≤ fuel) (member : move ∈ links) (active : liveMove tape fields move = true) :
    word tape (move + 1) ∈ edgeOperands tape fields fuel row := by
  simp only [edgeOperands, linkedRows_eq chain enough]
  have contains := List.mem_map_of_mem (f := fun move => word tape (move + 1))
    (List.mem_filter.mpr ⟨member, active⟩)
  split
  · exact List.mem_append.mpr (.inl contains)
  · exact contains

def unpatternedIntegerBinary (opcode : Nat) : Bool :=
  decide ((70 ≤ opcode ∧ opcode ≤ 79) ∨ (81 ≤ opcode ∧ opcode ≤ 90) ∨
    (106 ≤ opcode ∧ opcode ≤ 123 ∧ opcode ≠ 114 ∧ opcode ≠ 115) ∨
    (124 ≤ opcode ∧ opcode ≤ 139 ∧ opcode ≠ 132 ∧ opcode ≠ 133 ∧ opcode ≠ 136))

structure ScanOptions where
  linkFuel : Nat
  /-- For an ordinary call with no folded x86 raw-memory address. -/
  ordinaryCall : Nat → Bool := fun _ => true
  /-- The exact read sequence for cases outside the modeled opcode subset. -/
  otherOperands : Fields → Nat → List Nat := fun _ _ => []

def operands (options : ScanOptions) (tape : Tape) (fields : Fields) (row : Nat) : List Nat :=
  let op := word tape row
  let left := word tape (row + 1)
  let right := word tape (row + 2)
  if (op == 4 && options.ordinaryCall row) || op == 28 then
    callOperands tape options.linkFuel row
  else if op == 23 then edgeOperands tape fields options.linkFuel row
  else if op == 26 then
    if fields.uses (word tape (row + 3)) != 0 then [left, right, word tape (row + 6)] else []
  else if op == 22 || op == 25 || op == 40 || op == 42 || op == 43 then [left]
  else if op == 41 then [left, right]
  else if unpatternedIntegerBinary op then
    if fields.uses row != 0 then [left, right] else []
  else options.otherOperands fields row

structure Frame where
  fields : Fields
  region : Region

def readsAt (options : ScanOptions) (tape : Tape) (frame : Frame) (row : Nat) : List Use :=
  (operands options tape frame.fields row).map (fun value => ⟨value, row, frame.region⟩)

def afterRow (tape : Tape) (frame : Frame) (row : Nat) (reads : List Use) : Frame :=
  let region := if word tape row = 21 ∧ row = frame.region.start then
                  ⟨word tape (row + 3), row⟩ else frame.region
  ⟨applyUses frame.fields reads, region⟩

/-- Trace of reads from any consecutive portion of the reverse walk (or any
    supplied row list). The frame at entry contains the current region and
    demand fields. The optional synthetic return use at the tape end can be
    applied separately before entering this range. -/
def scanReads (options : ScanOptions) (tape : Tape) : List Nat → Frame → List Use
  | [], _ => []
  | row :: tail, frame =>
    let reads := readsAt options tape frame row
    reads ++ scanReads options tape tail (afterRow tape frame row reads)

def scanFrame (options : ScanOptions) (tape : Tape) : List Nat → Frame → Frame
  | [], frame => frame
  | row :: tail, frame =>
    scanFrame options tape tail (afterRow tape frame row (readsAt options tape frame row))

/-- The row schedule in a descending subset of seven-word tape rows. -/
def reverseRows (first : Nat) : Nat → List Nat
  | 0 => []
  | count + 1 => (first + 7 * count) :: reverseRows first count

theorem mem_reverseRows {first count row : Nat} :
    row ∈ reverseRows first count ↔ ∃ index < count, row = first + 7 * index := by
  induction count with
  | zero => simp [reverseRows]
  | succ count ih =>
    simp only [reverseRows, List.mem_cons, ih]
    constructor
    · rintro (rfl | ⟨index, before, rfl⟩)
      · exact ⟨count, by omega, rfl⟩
      · exact ⟨index, by omega, rfl⟩
    · rintro ⟨index, before, rfl⟩
      by_cases last : index = count
      · exact .inl (by rw [last])
      · exact .inr ⟨index, by omega, rfl⟩

private theorem reverseRows_ordered (first count : Nat) :
    (reverseRows first count).Pairwise (fun a b => b ≤ a) := by
  induction count with
  | zero => exact .nil
  | succ count ih =>
    apply List.Pairwise.cons _ ih
    intro row member
    obtain ⟨index, before, rfl⟩ := mem_reverseRows.mp member
    omega

theorem scanReads_consumer_mem {options : ScanOptions} {tape : Tape} {rows : List Nat}
    {frame : Frame} {use : Use} (present : use ∈ scanReads options tape rows frame) :
    use.consumer ∈ rows := by
  induction rows generalizing frame with
  | nil => simp [scanReads] at present
  | cons row tail ih =>
    rcases List.mem_append.mp present with head | later
    · obtain ⟨_, _, rfl⟩ := List.mem_map.mp head
      simp
    · exact List.mem_cons_of_mem _ (ih later)

private theorem readsAt_consumer {options : ScanOptions} {tape : Tape} {frame : Frame} {row : Nat}
    {use : Use} (present : use ∈ readsAt options tape frame row) : use.consumer = row := by
  obtain ⟨_, _, rfl⟩ := List.mem_map.mp present
  rfl

theorem scanReads_ordered (options : ScanOptions) (tape : Tape) (rows : List Nat) (frame : Frame)
    (ordered : rows.Pairwise (fun a b => b ≤ a)) :
    Descending (scanReads options tape rows frame) := by
  induction rows generalizing frame with
  | nil => exact .nil
  | cons row tail ih =>
    obtain ⟨before, orderedTail⟩ := List.pairwise_cons.mp ordered
    apply List.pairwise_append.mpr
    refine ⟨?_, ih _ orderedTail, ?_⟩
    · apply List.pairwise_iff_getElem.mpr
      intro i j iFits jFits order
      rw [readsAt_consumer (List.getElem_mem iFits), readsAt_consumer (List.getElem_mem jFits)]
      exact Nat.le_refl _
    · intro read inHead next inTail
      rw [readsAt_consumer inHead]
      exact before next.consumer (scanReads_consumer_mem inTail)

theorem scanFrame_fields (options : ScanOptions) (tape : Tape) (rows : List Nat) (frame : Frame) :
    (scanFrame options tape rows frame).fields =
      applyUses frame.fields (scanReads options tape rows frame) := by
  induction rows generalizing frame with
  | nil => rfl
  | cons row tail ih =>
    simp only [scanFrame, scanReads, ih, afterRow, applyUses, List.foldl_append]

/-- For arbitrary aligned starting offset and row count, every recorded
    consumer is at or below the resulting +4 field of its input. If the prior
    state was zeroed, the seeded bound follows from the left disjunct. -/
theorem reverseRange_covers (options : ScanOptions) (tape : Tape) (first count : Nat) (frame : Frame)
    (seed : ∀ value, frame.fields.last value = 0 ∨ first + 7 * count ≤ frame.fields.last value)
    {use : Use} (present : use ∈ scanReads options tape (reverseRows first count) frame) :
    use.consumer ≤ (scanFrame options tape (reverseRows first count) frame).fields.last use.value := by
  rw [scanFrame_fields]
  apply applyUses_covers (scanReads_ordered _ _ _ _ (reverseRows_ordered first count)) _ present
  intro value read inTrace
  obtain ⟨index, before, occurrence⟩ := mem_reverseRows.mp (scanReads_consumer_mem inTrace)
  rcases seed value with empty | late
  · exact .inl empty
  · exact .inr (by omega)

structure Interval where
  lo : Nat
  hi : Nat
  deriving DecidableEq

def Interval.Contains (interval : Interval) (row : Nat) : Prop :=
  interval.lo ≤ row ∧ row ≤ interval.hi

def initialInterval (fields : Fields) (definition : Nat) : Interval :=
  ⟨definition, max definition (fields.last definition)⟩

/-- This use lies at or after its defining row. A backward use instead needs
    an explicit lower-endpoint touch, e.g. at an incoming phi edge. -/
theorem initialInterval_contains_forward_use {fields : Fields} {use : Use}
    (defined : use.value ≤ use.consumer) (covered : use.consumer ≤ fields.last use.value) :
    (initialInterval fields use.value).Contains use.consumer :=
  ⟨defined, Nat.le_trans covered (Nat.le_max_right _ _)⟩

theorem reverseRange_contains_forward_use (options : ScanOptions) (tape : Tape)
    (first count : Nat) (frame : Frame)
    (seed : ∀ value, frame.fields.last value = 0 ∨ first + 7 * count ≤ frame.fields.last value)
    {use : Use} (present : use ∈ scanReads options tape (reverseRows first count) frame)
    (defined : use.value ≤ use.consumer) :
    (initialInterval (scanFrame options tape (reverseRows first count) frame).fields use.value).Contains
      use.consumer :=
  initialInterval_contains_forward_use defined (reverseRange_covers options tape first count frame seed present)

/-- `x86_widen_interval` for a value that has an allocated item. -/
def Interval.touch (interval : Interval) (row : Nat) : Interval :=
  ⟨min interval.lo row, max interval.hi row⟩

def widenPoints (interval : Interval) (points : List Nat) : Interval :=
  points.foldl Interval.touch interval

private theorem Interval.touch_contains {interval : Interval} {point row : Nat}
    (already : interval.Contains row) : (interval.touch point).Contains row :=
  ⟨Nat.le_trans (Nat.min_le_left _ _) already.1, Nat.le_trans already.2 (Nat.le_max_left _ _)⟩

/-- The endpoint updates retain every previously covered point and each
    explicitly touched point from phi/return/select handling. -/
theorem widenPoints_contains {interval : Interval} {points : List Nat} {row : Nat}
    (needed : interval.Contains row ∨ row ∈ points) : (widenPoints interval points).Contains row := by
  induction points generalizing interval with
  | nil => simpa [widenPoints] using needed
  | cons point rest ih =>
    apply ih
    rcases needed with old | touched
    · exact .inl (Interval.touch_contains old)
    · rcases List.mem_cons.mp touched with rfl | later
      · exact .inl ⟨Nat.min_le_right _ _, Nat.le_max_right _ _⟩
      · exact .inr later

structure LoopRange where
  header : Nat
  backedge : Nat
  deriving DecidableEq

/-- Range pairs collected by `x86_assign_fixed_homes`. Both pre-recorded
    block backedges and actual backwards opcode-23 edges are included. -/
def collectLoops (tape : Tape) (rows : List Nat) : List LoopRange :=
  rows.filterMap fun row =>
    let op := word tape row
    let second := word tape (row + 2)
    if op = 21 ∧ second ≠ 0 then some ⟨row, second⟩
    else if op = 23 ∧ second < row ∧ word tape second = 21 then some ⟨second, row⟩
    else none

def widenLoop (lo hi : Nat) (loop : LoopRange) : Nat :=
  if lo < loop.header ∧ loop.header ≤ hi ∧ hi < loop.backedge then loop.backedge else hi

def widenRound (lo : Nat) (loops : List LoopRange) (hi : Nat) : Nat :=
  loops.foldl (widenLoop lo) hi

def LoopClosed (lo hi : Nat) (loops : List LoopRange) : Prop :=
  ∀ loop ∈ loops, lo < loop.header → loop.header ≤ hi → loop.backedge ≤ hi

private theorem widenLoop_ge (lo hi : Nat) (loop : LoopRange) :
    hi ≤ widenLoop lo hi loop := by
  unfold widenLoop
  split
  · omega
  · exact Nat.le_refl _

theorem widenRound_ge (lo hi : Nat) (loops : List LoopRange) :
    hi ≤ widenRound lo loops hi := by
  induction loops generalizing hi with
  | nil => exact Nat.le_refl hi
  | cons loop rest ih => exact Nat.le_trans (widenLoop_ge lo hi loop) (ih _)

private theorem widenRound_le_of_closed {lo hi upper : Nat} {loops : List LoopRange}
    (bounded : hi ≤ upper) (closed : LoopClosed lo upper loops) :
    widenRound lo loops hi ≤ upper := by
  induction loops generalizing hi with
  | nil => exact bounded
  | cons loop rest ih =>
    apply ih _ (fun item mem => closed item (List.mem_cons_of_mem _ mem))
    unfold widenLoop
    split
    · rename_i crosses
      exact closed loop (by simp) crosses.1 (Nat.le_trans crosses.2.1 bounded)
    · exact bounded

theorem widenRound_fixed_iff {lo hi : Nat} {loops : List LoopRange} :
    widenRound lo loops hi = hi ↔ LoopClosed lo hi loops := by
  constructor
  · intro fixed
    induction loops with
    | nil => simp [LoopClosed]
    | cons loop rest ih =>
      change widenRound lo rest (widenLoop lo hi loop) = hi at fixed
      have loopFixed : widenLoop lo hi loop = hi := by
        have leRest := widenRound_ge lo (widenLoop lo hi loop) rest
        rw [fixed] at leRest
        exact Nat.le_antisymm leRest (widenLoop_ge lo hi loop)
      rw [loopFixed] at fixed
      intro item member crosses reaches
      rcases List.mem_cons.mp member with rfl | later
      · by_cases before : hi < item.backedge
        · have crossing : lo < item.header ∧ item.header ≤ hi ∧ hi < item.backedge :=
            ⟨crosses, reaches, before⟩
          simp [widenLoop, crossing] at loopFixed
          omega
        · omega
      · exact ih fixed item later crosses reaches
  · intro closed
    exact Nat.le_antisymm (widenRound_le_of_closed (Nat.le_refl _) closed) (widenRound_ge _ _ _)

/-- A fuelled form of the native repeated widening sweep. A round without a
    change is the production loop's stopping condition. -/
def widenLoopEnd (lo : Nat) (loops : List LoopRange) : Nat → Nat → Nat
  | 0, hi => hi
  | fuel + 1, hi =>
    let next := widenRound lo loops hi
    if next = hi then hi else widenLoopEnd lo loops fuel next

theorem widenLoopEnd_ge (lo hi fuel : Nat) (loops : List LoopRange) :
    hi ≤ widenLoopEnd lo loops fuel hi := by
  induction fuel generalizing hi with
  | zero => exact Nat.le_refl hi
  | succ fuel ih =>
    simp only [widenLoopEnd]
    split
    · exact Nat.le_refl _
    · exact Nat.le_trans (widenRound_ge lo hi loops) (ih _)

theorem widenLoopEnd_le_of_closed {lo hi upper fuel : Nat} {loops : List LoopRange}
    (bounded : hi ≤ upper) (closed : LoopClosed lo upper loops) :
    widenLoopEnd lo loops fuel hi ≤ upper := by
  induction fuel generalizing hi with
  | zero => exact bounded
  | succ fuel ih =>
    simp only [widenLoopEnd]
    split
    · exact bounded
    · exact ih (widenRound_le_of_closed bounded closed)

/-- Every changing round strictly increases the end and stays below the
    greatest admitted backedge. With enough fuel the result is closed under
    every loop range, in the order supplied by the allocator. -/
theorem widenLoopEnd_closed {lo hi cap fuel : Nat} {loops : List LoopRange}
    (bounded : hi ≤ cap) (backedges : ∀ loop ∈ loops, loop.backedge ≤ cap)
    (enough : cap - hi < fuel) : LoopClosed lo (widenLoopEnd lo loops fuel hi) loops := by
  have capClosed : LoopClosed lo cap loops := fun loop member _ _ => backedges loop member
  induction fuel generalizing hi with
  | zero => omega
  | succ fuel ih =>
    simp only [widenLoopEnd]
    split
    · rename_i fixed
      exact widenRound_fixed_iff.mp fixed
    · rename_i changed
      have nextBound := widenRound_le_of_closed bounded capClosed
      have progress := Nat.lt_of_le_of_ne (widenRound_ge lo hi loops) (Ne.symm changed)
      exact ih nextBound (by omega)

theorem widenLoopEnd_preserves_point {interval : Interval} {row fuel : Nat}
    (loops : List LoopRange) (contained : interval.Contains row) :
    (Interval.mk interval.lo (widenLoopEnd interval.lo loops fuel interval.hi)).Contains row :=
  ⟨contained.1, Nat.le_trans contained.2 (widenLoopEnd_ge _ _ _ _)⟩

end Dewdrop.NativeLiveness
