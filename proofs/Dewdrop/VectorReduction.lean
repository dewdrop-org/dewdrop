import Std

namespace Dewdrop.VectorReduction

/-!
The widened byte sum matched by `vectorize_counted_loop` in
`self_host/10_frontend/loop_rewrites.dew` (opcode 196) and lowered by
`encode_byte_reduction` in `self_host/30_backends/byte_reduction.dew` for Wasm memory32.

The matcher supplies an unsigned exclusive bound from the checked length of
the same immutable byte owner, a constant U32 start and an index step of one.
It covers the checked byte load, its zero extension and the U32 accumulator
update, excluding other effectful rows. There are no stores, so read aliases
need no disjointness assumption. Other values in the tape, the matcher's
recognition of the loop, and Wasm opcode decoding are outside this model.
-/

private def pairSum (a b : UInt8) : UInt16 := a.toUInt16 + b.toUInt16

private theorem pairSum_exact (a b : UInt8) : (pairSum a b).toNat = a.toNat + b.toNat := by
  have aByte := UInt8.toNat_lt_size a
  have bByte := UInt8.toNat_lt_size b
  simp only [UInt8.size] at aByte bByte
  simp only [pairSum, UInt16.toNat_add, UInt8.toNat_toUInt16]
  exact Nat.mod_eq_of_lt (by omega)

/-- The adjacent unsigned widening sums `i16x8.extadd_pairwise_i8x16_u`
    and `i32x4.extadd_pairwise_i16x8_u` compose into four-byte groups. -/
def sum4 (a b c d : UInt8) : UInt32 :=
  (pairSum a b).toUInt32 + (pairSum c d).toUInt32

theorem sum4_exact (a b c d : UInt8) : (sum4 a b c d).toNat = a.toNat + b.toNat + c.toNat + d.toNat := by
  have aByte := UInt8.toNat_lt_size a
  have bByte := UInt8.toNat_lt_size b
  have cByte := UInt8.toNat_lt_size c
  have dByte := UInt8.toNat_lt_size d
  simp only [UInt8.size] at aByte bByte cByte dByte
  rw [sum4, UInt32.toNat_add, UInt16.toNat_toUInt32, UInt16.toNat_toUInt32, pairSum_exact, pairSum_exact]
  rw [Nat.mod_eq_of_lt (by omega : a.toNat + b.toNat + (c.toNat + d.toNat) < 2 ^ 32)]
  omega

private theorem pairSum_as_words (a b : UInt8) :
    (pairSum a b).toUInt32 = a.toUInt32 + b.toUInt32 := by
  have aByte := UInt8.toNat_lt_size a
  have bByte := UInt8.toNat_lt_size b
  simp only [UInt8.size] at aByte bByte
  apply UInt32.toNat_inj.mp
  simp only [UInt16.toNat_toUInt32, pairSum_exact, UInt32.toNat_add, UInt8.toNat_toUInt32]
  exact (Nat.mod_eq_of_lt (by omega)).symm

private structure Lanes where
  lane0 : UInt32
  lane1 : UInt32
  lane2 : UInt32
  lane3 : UInt32

private def addLanes (acc chunk : Lanes) : Lanes :=
  ⟨acc.lane0 + chunk.lane0, acc.lane1 + chunk.lane1, acc.lane2 + chunk.lane2,
    acc.lane3 + chunk.lane3⟩

private def horizontal (lanes : Lanes) : UInt32 :=
  lanes.lane0 + lanes.lane1 + lanes.lane2 + lanes.lane3

def scalarSum (seed : UInt32) (bytes : List UInt8) : UInt32 :=
  bytes.foldl (fun acc byte => acc + byte.toUInt32) seed

private def vectorSum (lanes : Lanes) (bytes : List UInt8) : UInt32 :=
  match bytes with
  | b0 :: b1 :: b2 :: b3 :: b4 :: b5 :: b6 :: b7 ::
      b8 :: b9 :: b10 :: b11 :: b12 :: b13 :: b14 :: b15 :: rest =>
    let chunk := ⟨sum4 b0 b1 b2 b3, sum4 b4 b5 b6 b7, sum4 b8 b9 b10 b11, sum4 b12 b13 b14 b15⟩
    vectorSum (addLanes lanes chunk) rest
  | tail => scalarSum (horizontal lanes) tail
termination_by bytes.length

private theorem vectorSum_eq (lanes : Lanes) (bytes : List UInt8) :
    vectorSum lanes bytes = scalarSum (horizontal lanes) bytes := by
  fun_induction vectorSum lanes bytes with
  | case1 lanes b0 b1 b2 b3 b4 b5 b6 b7 b8 b9 b10 b11 b12 b13 b14 b15 rest chunk ih =>
    rw [ih]
    dsimp only [chunk]
    simp only [scalarSum, List.foldl_cons, horizontal, addLanes, sum4, pairSum_as_words]
    congr 1
    ac_rfl
  | case2 => rfl

private theorem scalarSum_seed (seed acc : UInt32) (bytes : List UInt8) :
    scalarSum (seed + acc) bytes = seed + scalarSum acc bytes := by
  induction bytes generalizing acc with
  | nil => rfl
  | cons byte rest ih => simp only [scalarSum, List.foldl_cons] at *; rw [UInt32.add_assoc, ih]

/-- Opcode 196 begins with zero lanes, sums lanes 0 to 3 in order, and
    processes the tail before the matcher adds the original seed. -/
def loweredSum (seed : UInt32) (bytes : List UInt8) (start : Nat) : UInt32 :=
  seed + vectorSum ⟨0, 0, 0, 0⟩ (bytes.drop start)

theorem loweredSum_eq (seed : UInt32) (bytes : List UInt8) (start : Nat) :
    loweredSum seed bytes start = scalarSum seed (bytes.drop start) := by
  simp [loweredSum, vectorSum_eq, horizontal, ← scalarSum_seed seed 0]

/-- The prologue decreases the remaining count with saturation at zero. -/
def remaining (length start : UInt32) : UInt32 := if start < length then length - start else 0

theorem remaining_toNat (length start : UInt32) :
    (remaining length start).toNat = length.toNat - start.toNat := by
  by_cases enters : start < length
  · simp [remaining, enters, UInt32.toNat_sub_of_le _ _ (UInt32.le_of_lt enters)]
  · have exhausted : length.toNat ≤ start.toNat := by
      simpa [UInt32.lt_iff_toNat_lt] using enters
    simp [remaining, enters, Nat.sub_eq_zero_of_le exhausted]

/-- Each taken vector or tail step subtracts its width without underflow. -/
theorem remaining_advance (count : UInt32) {step : Nat} (enough : step ≤ count.toNat) :
    (count - UInt32.ofNat step).toNat = count.toNat - step := by
  have bound := UInt32.toNat_ofNat_of_lt' (Nat.lt_of_le_of_lt enough (UInt32.toNat_lt_size count))
  have le : UInt32.ofNat step ≤ count := by
    rw [UInt32.le_iff_toNat_le, bound]
    exact enough
  rw [UInt32.toNat_sub_of_le _ _ le, bound]

def vectorCount (length start : Nat) : Nat := (length - start) / 16

def tailStart (length start : Nat) : Nat := start + 16 * vectorCount length start

def tailCount (length start : Nat) : Nat := (length - start) % 16

theorem vector_guard {length start chunk : Nat} :
    16 ≤ (length - start) - 16 * chunk ↔ chunk < vectorCount length start := by
  unfold vectorCount
  omega

theorem tail_count (length start : Nat) : length - tailStart length start = tailCount length start := by
  unfold tailStart vectorCount tailCount
  omega

theorem vector_index_bound {length start chunk lane : Nat}
    (chunkInRange : chunk < vectorCount length start) (laneInRange : lane < 16) :
    start + 16 * chunk + lane < length := by
  unfold vectorCount at chunkInRange
  omega

theorem tail_index_bound {length start offset : Nat} (offsetInRange : offset < tailCount length start) :
    tailStart length start + offset < length := by
  rw [← tail_count] at offsetInRange
  omega

/-- The vector lanes and scalar tail partition exactly the original indices. -/
theorem read_indices (length start index : Nat) :
    start ≤ index ∧ index < length ↔
      (∃ chunk < vectorCount length start, ∃ lane < 16, index = start + 16 * chunk + lane) ∨
      (∃ offset < tailCount length start, index = tailStart length start + offset) := by
  constructor
  · intro ⟨low, high⟩
    by_cases inPrefix : index < tailStart length start
    · left
      refine ⟨(index - start) / 16, ?_, (index - start) % 16, by omega, by omega⟩
      unfold tailStart at inPrefix
      omega
    · right
      refine ⟨index - tailStart length start, ?_, by omega⟩
      rw [← tail_count]
      omega
  · intro reads
    rcases reads with ⟨chunk, chunkInRange, lane, laneInRange, rfl⟩ | ⟨offset, offsetInRange, rfl⟩
    · exact ⟨by omega, vector_index_bound chunkInRange laneInRange⟩
    · exact ⟨by unfold tailStart; omega, tail_index_bound offsetInRange⟩

theorem vector_indices_unique {start chunkA chunkB laneA laneB : Nat}
    (laneAInRange : laneA < 16) (laneBInRange : laneB < 16)
    (equal : start + 16 * chunkA + laneA = start + 16 * chunkB + laneB) :
    chunkA = chunkB ∧ laneA = laneB := by omega

theorem vector_before_tail {length start chunk lane : Nat}
    (chunkInRange : chunk < vectorCount length start) (laneInRange : lane < 16) :
    start + 16 * chunk + lane < tailStart length start := by
  unfold tailStart
  omega

/-- The checked value identifies a nonnull immutable object, with a four-byte
    header immediately before its byte payload in the Wasm byte memory. -/
structure ByteView where
  owner : UInt32
  bytes : List UInt8
  memorySize : Nat
  nonnull : owner ≠ 0
  objectFits : owner.toNat + 4 + bytes.length ≤ memorySize
  memory32 : memorySize ≤ UInt32.size

def ByteView.lengthWord (view : ByteView) : UInt32 := UInt32.ofNat view.bytes.length

@[simp] theorem ByteView.lengthWord_toNat (view : ByteView) : view.lengthWord.toNat = view.bytes.length := by
  have fits := view.objectFits
  have cap := view.memory32
  exact UInt32.toNat_ofNat_of_lt' (by omega)

def cursor (view : ByteView) (index : Nat) : UInt32 := view.owner + UInt32.ofNat index

private theorem cursor_toNat (view : ByteView) {index : Nat} (inRange : index ≤ view.bytes.length) :
    (cursor view index).toNat = view.owner.toNat + index := by
  have fits := view.objectFits
  have cap := view.memory32
  have indexFits : index < UInt32.size := by omega
  have cursorFits : view.owner.toNat + index < UInt32.size := by omega
  rw [cursor, UInt32.toNat_add, UInt32.toNat_ofNat_of_lt' indexFits]
  exact Nat.mod_eq_of_lt cursorFits

theorem cursor_advance (view : ByteView) {index step : Nat} (inRange : index + step ≤ view.bytes.length) :
    cursor view index + UInt32.ofNat step = cursor view (index + step) := by
  have fits := view.objectFits
  have cap := view.memory32
  have stepFits : step < UInt32.size := by omega
  have cursorFits : view.owner.toNat + index + step < UInt32.size := by omega
  apply UInt32.toNat_inj.mp
  rw [UInt32.toNat_add, cursor_toNat view (by omega), UInt32.toNat_ofNat_of_lt' stepFits,
    cursor_toNat view inRange, Nat.mod_eq_of_lt cursorFits, Nat.add_assoc]

/-- The offset-4 vector load lies inside both the object's payload and the
    linear memory. The base used by the instruction has no U32 wrap. -/
theorem vector_load (view : ByteView) {start chunk : Nat}
    (chunkInRange : chunk < vectorCount view.bytes.length start) :
    let index := start + 16 * chunk
    (cursor view index).toNat + 4 = view.owner.toNat + 4 + index ∧
      (cursor view index).toNat + 4 + 16 ≤ view.owner.toNat + 4 + view.bytes.length ∧
      (cursor view index).toNat + 4 + 16 ≤ view.memorySize := by
  dsimp only
  have last := vector_index_bound chunkInRange (show 15 < 16 by decide)
  have fits := view.objectFits
  rw [cursor_toNat view (by omega)]
  omega

/-- The offset-4 one-byte tail load also lies inside the same payload. -/
theorem tail_load (view : ByteView) {start offset : Nat}
    (offsetInRange : offset < tailCount view.bytes.length start) :
    let index := tailStart view.bytes.length start + offset
    (cursor view index).toNat + 4 = view.owner.toNat + 4 + index ∧
      (cursor view index).toNat + 4 < view.owner.toNat + 4 + view.bytes.length ∧
      (cursor view index).toNat + 4 < view.memorySize := by
  dsimp only
  have read := tail_index_bound offsetInRange
  have fits := view.objectFits
  rw [cursor_toNat view (by omega)]
  omega

/-- The pass computes the surviving induction value separately, including the
    empty iteration range when the start is already beyond the length. -/
theorem final_index (length start : Nat) :
    start + (length - start) = max length start := by omega

def finalIndexWord (length start : UInt32) : UInt32 := if length < start then start else length

theorem finalIndexWord_toNat (length start : UInt32) :
    (finalIndexWord length start).toNat = max length.toNat start.toNat := by
  by_cases exhausted : length < start
  · have ordered := Nat.le_of_lt (UInt32.lt_iff_toNat_lt.mp exhausted)
    simp [finalIndexWord, exhausted, Nat.max_eq_right ordered]
  · have ordered : start.toNat ≤ length.toNat := by simpa [UInt32.lt_iff_toNat_lt] using exhausted
    simp [finalIndexWord, exhausted, Nat.max_eq_left ordered]

private theorem finalIndexWord_eq (length start : UInt32) :
    finalIndexWord length start = UInt32.ofNat (max length.toNat start.toNat) := by
  have lengthFits := UInt32.toNat_lt_size length
  have startFits := UInt32.toNat_lt_size start
  have fits : max length.toNat start.toNat < UInt32.size := by omega
  apply UInt32.toNat_inj.mp
  rw [finalIndexWord_toNat, UInt32.toNat_ofNat_of_lt' fits]

inductive Outcome where
  | nullTrap
  | done (sum index : UInt32)

def sourceLoop (view : Option ByteView) (seed start : UInt32) : Outcome :=
  match view with
  | none => .nullTrap
  | some present =>
    .done (scalarSum seed (present.bytes.drop start.toNat))
      (UInt32.ofNat (start.toNat + (present.bytes.length - start.toNat)))

def loweredLoop (view : Option ByteView) (seed start : UInt32) : Outcome :=
  match view with
  | none => .nullTrap
  | some present =>
    .done (loweredSum seed present.bytes start.toNat) (finalIndexWord present.lengthWord start)

/-- The header's original null check is preserved even if the loop has no
    iterations. A valid byte view gives the same sum and final index. -/
theorem loweredLoop_eq (view : Option ByteView) (seed start : UInt32) :
    loweredLoop view seed start = sourceLoop view seed start := by
  cases view <;> simp [loweredLoop, sourceLoop, loweredSum_eq, final_index, finalIndexWord_eq]

end Dewdrop.VectorReduction
