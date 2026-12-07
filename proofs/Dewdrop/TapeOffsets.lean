import Dewdrop.TapeSpecial
import Dewdrop.AxiomAudit

/-!
The cursor arithmetic and special displacement checks in `runtime/driver/tape.dew`.
The save-capacity check bounds the input extent before the writer starts. A
row operand described as in range names a word of that input tape. The
writer does not validate this property for arbitrary operands. The model
uses it only where the writer's expression itself cannot establish the bound.
The cache pointer, encoded storage, and allocation behavior are separate
from the row index and displacement arithmetic proved here.
-/
namespace Dewdrop.TapeOffsets

open TapeSpecial

/-- `tape_cache_words` applied to the worst-case 31 bytes per seven-word row. -/
def saveWords (count : Nat) : Nat := 3 + (count / 7 * 31 + 3) / 4

structure SaveExtent (count start : Nat) : Prop where
  countNonzero : count ≠ 0
  countAligned : count % 7 = 0
  capacity : start + saveWords count < 2^32

/-- Complete rows begin at these word offsets. Position zero is the first row. -/
def RowAt (count pos : Nat) : Prop := pos < count ∧ pos % 7 = 0

theorem save_arithmetic_fits_u64 {count start : Nat}
    (countFits : count < 2^32) (startFits : start < 2^32) :
    count / 7 * 31 + 3 < 2^64 ∧ start + saveWords count < 2^64 := by
  unfold saveWords
  omega

theorem SaveExtent.headroom {count start : Nat} (extent : SaveExtent count start) :
    count + 2^20 < 2^32 := by
  have capacity := extent.capacity
  have aligned := extent.countAligned
  unfold saveWords at capacity
  omega

theorem RowAt.field_in_range {count pos : Nat} (countAligned : count % 7 = 0)
    (row : RowAt count pos) {field : Nat} (validField : field < 7) : pos + field < count := by
  unfold RowAt at row
  omega

theorem RowAt.ordinal {count pos : Nat} (row : RowAt count pos) (countAligned : count % 7 = 0) :
    ∃ index < count / 7, pos = 7 * index := by
  unfold RowAt at row
  exact ⟨pos / 7, by omega, by omega⟩

theorem RowAt.previous {count pos : Nat} (row : RowAt count pos) (nonfirst : pos ≠ 0) :
    7 ≤ pos ∧ RowAt count (pos - 7) := by
  unfold RowAt at *
  omega

theorem RowAt.gap_aligned {count first later : Nat} (a : RowAt count first) (b : RowAt count later) :
    (later - first) % 7 = 0 := by
  unfold RowAt at a b
  omega

/-- The U64 byte cursors are relative to the first row, not the cache header. -/
def wordOffset (first cursor : BitVec 64) : BitVec 32 := ((cursor - first) >>> (2 : Nat)).setWidth 32

theorem wordOffset_exact {first cursor pos : Nat} (cursorFits : cursor < 2^64)
    (physical : cursor = first + 4 * pos) (wordFits : pos < 2^32) :
    (wordOffset (BitVec.ofNat 64 first) (BitVec.ofNat 64 cursor)).toNat = pos := by
  have baseFits : first < 2^64 := by omega
  have ordered : BitVec.ofNat 64 first ≤ BitVec.ofNat 64 cursor := by
    rw [BitVec.le_def, BitVec.toNat_ofNat, BitVec.toNat_ofNat,
      Nat.mod_eq_of_lt baseFits, Nat.mod_eq_of_lt cursorFits]
    omega
  rw [wordOffset, BitVec.toNat_setWidth, BitVec.toNat_ushiftRight,
    BitVec.toNat_sub_of_le ordered, BitVec.toNat_ofNat, BitVec.toNat_ofNat,
    Nat.mod_eq_of_lt baseFits, Nat.mod_eq_of_lt cursorFits]
  have distance : cursor - first = 4 * pos := by omega
  rw [distance, Nat.shiftRight_eq_div_pow]
  simpa using Nat.mod_eq_of_lt wordFits

theorem row_cursor {count start first countRows index : Nat} (extent : SaveExtent count start)
    (rows : count = 7 * countRows) (within : index < countRows)
    (storage : first + 4 * count < 2^64) :
    let cursor := first + 28 * index
    (wordOffset (BitVec.ofNat 64 first) (BitVec.ofNat 64 cursor)).toNat = 7 * index ∧
    (cursor = first ↔ index = 0) ∧
    cursor + 28 ≤ first + 4 * count := by
  have headroom := extent.headroom
  exact ⟨wordOffset_exact (by omega) (by omega) (by omega), by omega, by omega⟩

/-- `u32_high(u32_pair(x, 0) * 613566757)`. -/
def wordQuotient (word : BitVec 32) : BitVec 32 :=
  ((word.setWidth 64 * (613566757 : BitVec 64)) >>> (32 : Nat)).setWidth 32

theorem div7_word {word : BitVec 32} : (wordQuotient word).toNat = div7Magic word.toNat := by
  have input := word.isLt
  have product := div7_multiply_fits input
  have quotient : div7Magic word.toNat < 2^32 := by unfold div7Magic; omega
  rw [wordQuotient, BitVec.toNat_setWidth, BitVec.toNat_ushiftRight, BitVec.toNat_mul,
    BitVec.toNat_setWidth]
  change (((word.toNat % 2^64 * 613566757) % 2^64) >>> 32) % 2^32 = _
  rw [Nat.mod_eq_of_lt (by omega : word.toNat < 2^64), Nat.mod_eq_of_lt product,
    Nat.shiftRight_eq_div_pow]
  exact Nat.mod_eq_of_lt quotient

theorem div7_scale_fits {word : Nat} (wordFits : word < 2^32) : div7Magic word * 7 < 2^32 := by
  unfold div7Magic
  omega

/-- The writer's U32 `q * 7 == d` cannot succeed through wraparound. -/
theorem div7_word_check (word : BitVec 32) :
    wordQuotient word * 7 = word ↔ word.toNat % 7 = 0 := by
  rw [← BitVec.toNat_inj, BitVec.toNat_mul, div7_word]
  change (div7Magic word.toNat * 7) % 2^32 = word.toNat ↔ _
  rw [Nat.mod_eq_of_lt (div7_scale_fits word.isLt)]
  constructor
  · intro exactGap
    omega
  · intro aligned
    have decomposition : word.toNat = 7 * (word.toNat / 7) := by omega
    have quotient : div7Magic word.toNat = word.toNat / 7 :=
      (congrArg div7Magic decomposition).trans (div7Magic_on_multiple (by rw [← decomposition]; exact word.isLt))
    rw [quotient]
    omega

/-- The concrete width guard accompanying an accepted scaled displacement. -/
def Scaled (gap limit : Nat) : Prop :=
  (div7Magic gap * 7) % 2^32 = gap ∧ div7Magic gap ≤ limit

theorem Scaled.exact {gap limit : Nat} (fits : gap < 2^32) (chosen : Scaled gap limit) :
    div7Magic gap * 7 = gap := by
  simpa only [Nat.mod_eq_of_lt (div7_scale_fits fits)] using chosen.1

theorem Scaled.aligned {gap limit : Nat} (fits : gap < 2^32) (chosen : Scaled gap limit) :
    gap % 7 = 0 := by
  have exactGap := chosen.exact fits
  omega

theorem Scaled.strict {gap limit : Nat} (fits : gap < 2^32) (chosen : Scaled gap limit)
    (nonzero : gap ≠ 0) : 0 < div7Magic gap := by
  have exactGap := chosen.exact fits
  omega

theorem scaled_writer_check (gap : BitVec 32) (limit : Nat) :
    (wordQuotient gap * 7 = gap ∧ (wordQuotient gap).toNat ≤ limit) ↔ Scaled gap.toNat limit := by
  rw [← BitVec.toNat_inj, BitVec.toNat_mul, div7_word]
  rfl

/-- Backward writer displacements are exact and never decode as the zero gap. -/
theorem backward_word {row referenced : BitVec 32} (earlier : referenced < row) :
    (row - referenced).toNat = row.toNat - referenced.toNat ∧
    0 < (row - referenced).toNat ∧ row - (row - referenced) = referenced := by
  have h : referenced.toNat < row.toNat := BitVec.lt_def.mp earlier
  have gap := BitVec.toNat_sub_of_le (BitVec.le_of_lt earlier)
  have valid : row - referenced ≤ row := BitVec.le_def.mpr (by rw [gap]; omega)
  refine ⟨gap, by rw [gap]; omega, ?_⟩
  rw [← BitVec.toNat_inj, BitVec.toNat_sub_of_le valid, gap]
  omega

/-- A writer's forward gap restores the same U32 reference, even at the upper word limit. -/
theorem forward_word {row referenced : BitVec 32} (later : row < referenced) :
    (referenced - row).toNat = referenced.toNat - row.toNat ∧
    0 < (referenced - row).toNat ∧ row + (referenced - row) = referenced := by
  have h : row.toNat < referenced.toNat := BitVec.lt_def.mp later
  have gap := BitVec.toNat_sub_of_le (BitVec.le_of_lt later)
  refine ⟨gap, by rw [gap]; omega, ?_⟩
  rw [← BitVec.toNat_inj, BitVec.toNat_add, gap]
  have bound := referenced.isLt
  omega

theorem load_count_add {position count : BitVec 32} (checked : count ≤ 0xffffffff#32 - position) :
    (position + count).toNat = position.toNat + count.toNat := by
  have bound := position.isLt
  have maxLe : position ≤ 0xffffffff#32 := BitVec.le_def.mpr (by change position.toNat ≤ 4294967295; omega)
  rw [BitVec.le_def, BitVec.toNat_sub_of_le maxLe] at checked
  rw [BitVec.toNat_add, Nat.mod_eq_of_lt]
  change count.toNat ≤ 4294967295 - position.toNat at checked
  omega

theorem previous_word {count pos : Nat} (row : RowAt count pos) (nonfirst : pos ≠ 0)
    (wordFits : pos < 2^32) :
    (BitVec.ofNat 32 pos - 7).toNat = pos - 7 ∧ 7 ≤ pos := by
  have start := (row.previous nonfirst).1
  have ordered : (7 : BitVec 32) ≤ BitVec.ofNat 32 pos := by
    rw [BitVec.le_def, BitVec.toNat_ofNat, Nat.mod_eq_of_lt wordFits]
    exact start
  rw [BitVec.toNat_sub_of_le ordered, BitVec.toNat_ofNat, Nat.mod_eq_of_lt wordFits]
  exact ⟨rfl, start⟩

/-- `row + q*7` for the compact and extended argument links. The zero code
means no next link, and codes one and two stay positive and distinguishable. -/
def linkWord (row : BitVec 32) (code : Nat) : BitVec 32 :=
  if code = 0 then 0 else row + BitVec.ofNat 32 code * 7

theorem implicit_link_exact {count start pos code : Nat} (extent : SaveExtent count start)
    (row : RowAt count pos) (codeFits : code ≤ 2) :
    (linkWord (BitVec.ofNat 32 pos) code).toNat = if code = 0 then 0 else pos + code * 7 := by
  have headroom := extent.headroom
  have posFits : pos < 2^32 := by have := row.1; omega
  by_cases terminal : code = 0
  · simp [linkWord, terminal]
  · have room : pos + code * 7 < 2^32 := by have := row.1; omega
    have codeRoom : code < 2^32 := by omega
    have offsetRoom : code * 7 < 2^32 := by omega
    simp only [linkWord, terminal, ↓reduceIte, BitVec.toNat_add, BitVec.toNat_mul,
      BitVec.toNat_ofNat, Nat.mod_eq_of_lt posFits, Nat.mod_eq_of_lt codeRoom]
    change (pos + (code * 7) % 2^32) % 2^32 = _
    rw [Nat.mod_eq_of_lt offsetRoom, Nat.mod_eq_of_lt room]

theorem implicit_link_injective {count start pos left right : Nat} (extent : SaveExtent count start)
    (row : RowAt count pos) (leftFits : left ≤ 2) (rightFits : right ≤ 2) :
    linkWord (BitVec.ofNat 32 pos) left = linkWord (BitVec.ofNat 32 pos) right ↔ left = right := by
  rw [← BitVec.toNat_inj, implicit_link_exact extent row leftFits,
    implicit_link_exact extent row rightFits]
  split <;> split <;> omega

theorem alias_from_writer {pos value : Nat} (wide : Bool) (suffix : Bytes)
    (wordFits : pos < 2^32) (earlier : value < pos)
    (checked : Scaled (pos - value) (if wide then 65535 else 255)) :
    decodeDelta false pos (encodeAliasDelta wide pos value ++ suffix) =
      some (scalar 3 value 0 1, suffix) := by
  apply aliasDelta_roundTrip wide pos value suffix wordFits earlier (checked.aligned (by omega))
  have width := checked.2
  cases wide <;> simp_all <;> omega

theorem binary_from_writer {pos op left right ty : Nat} (tag : DeltaTag) (suffix : Bytes)
    (wordFits : pos < 2^32) (leftBefore : left < pos) (rightBefore : right < pos)
    (opFits : op ≤ 255) (typeFits : ty ≤ 255)
    (choice : (tag = .binU32 ∧ ty = 1) ∨ (tag = .binBool ∧ ty = 5) ∨
      tag = .binTy ∨ tag = .bin16Ty)
    (leftGap : Scaled (pos - left) (if tag = .bin16Ty then 65535 else 255))
    (rightGap : Scaled (pos - right) (if tag = .bin16Ty then 65535 else 255)) :
    decodeDelta false pos (encodeBinaryDelta tag pos op left right ty ++ suffix) =
      some (scalar op left right ty, suffix) := by
  apply binaryDelta_roundTrip tag pos op left right ty suffix wordFits leftBefore rightBefore
    (leftGap.aligned (by omega)) (rightGap.aligned (by omega)) choice
  have leftWidth := leftGap.2
  have rightWidth := rightGap.2
  rcases choice with ⟨rfl, rfl⟩ | ⟨rfl, rfl⟩ | rfl | rfl <;>
    simp_all [DeltaTag.widths, Fits] <;> omega

theorem branch_from_writer {pos condition : Nat} (yes no : BitVec 32) (tag : DeltaTag) (suffix : Bytes)
    (choice : tag = .branch8 ∨ tag = .branch16 ∨ tag = .edgePhi)
    (conditionBefore : condition < pos) (yesAfter : pos < yes.toNat) (noAfter : pos < no.toNat)
    (conditionWidth : pos - condition ≤ 255)
    (yesWidth : yes.toNat - pos ≤ if tag = .branch16 then 65535 else 255)
    (noWidth : no.toNat - pos ≤ if tag = .branch16 then 65535 else 255) :
    decodeDelta false pos (encodeBranchDelta tag pos condition yes.toNat no.toNat ++ suffix) =
      some (scalar (if tag = .edgePhi then 23 else 22) condition yes.toNat no.toNat, suffix) := by
  apply branchDelta_roundTrip _ _ _ _ _ _ choice conditionBefore yesAfter noAfter yes.isLt no.isLt
  rcases choice with rfl | rfl | rfl <;> simp_all [DeltaTag.widths, Fits] <;> omega

/-- The writer computes the addition in U32 before it checks ordering and width. -/
def Biased (pos target : Nat) : Prop :=
  pos ≤ (target + 32768) % 2^32 ∧ (target + 32768) % 2^32 - pos ≤ 65535

theorem biased_writer_check (pos target : BitVec 32) :
    (pos ≤ target + 32768 ∧ target + 32768 - pos ≤ 65535) ↔ Biased pos.toNat target.toNat := by
  constructor
  · rintro ⟨ordered, width⟩
    have first := BitVec.le_def.mp ordered
    rw [BitVec.toNat_add] at first
    rw [BitVec.le_def, BitVec.toNat_sub_of_le ordered, BitVec.toNat_add] at width
    exact ⟨first, width⟩
  · rintro ⟨ordered, width⟩
    have wordOrder : pos ≤ target + 32768 := by
      rw [BitVec.le_def, BitVec.toNat_add]
      exact ordered
    refine ⟨wordOrder, ?_⟩
    rw [BitVec.le_def, BitVec.toNat_sub_of_le wordOrder, BitVec.toNat_add]
    exact width

theorem biased_no_wrap {count start pos target : Nat} (extent : SaveExtent count start)
    (inTape : target < count) (checked : Biased pos target) :
    target + 32768 < 2^32 ∧ pos ≤ target + 32768 ∧ target + 32768 - pos < 65536 := by
  have headroom := extent.headroom
  have safe : target + 32768 < 2^32 := by omega
  simp only [Biased, Nat.mod_eq_of_lt safe] at checked
  exact ⟨safe, checked.1, by have := checked.2; omega⟩

theorem edge_jump_from_writer {count start pos flag target : Nat} (extent : SaveExtent count start)
    (inTape : target < count) (checked : Biased pos target) (flagFits : flag ≤ 1) (suffix : Bytes) :
    decodeDelta false pos (encodeEdgeJumpDelta pos flag target ++ suffix) =
      some (scalar 23 flag target 0, suffix) := by
  obtain ⟨safe, before, fits⟩ := biased_no_wrap extent inTape checked
  exact edgeJumpDelta_roundTrip pos flag target suffix flagFits safe before fits

theorem mutable_phi_from_writer {count start pos left right ty : Nat} (extent : SaveExtent count start)
    (earlier : right < pos) (rightFits : pos - right ≤ 255) (typeFits : ty ≤ 255)
    (leftOkay : left = 0 ∨ (left < count ∧ pos < (left + 32768) % 2^32 ∧ Biased pos left))
    (suffix : Bytes) :
    decodeDelta false pos (encodeMutablePhiDelta pos left right ty ++ suffix) =
      some (scalar 38 left right ty, suffix) := by
  apply mutablePhiDelta_roundTrip pos left right ty suffix earlier (by omega) (by omega)
  rcases leftOkay with terminal | ⟨inTape, positive, checked⟩
  · exact Or.inl terminal
  · obtain ⟨safe, _, fits⟩ := biased_no_wrap extent inTape checked
    rw [Nat.mod_eq_of_lt safe] at positive
    exact Or.inr ⟨safe, positive, fits⟩

theorem scaled_bias_no_wrap {pos target : Nat} (targetFits : target < 2^32) (checked : Biased pos (div7Magic target)) :
    div7Magic target + 32768 < 2^32 ∧ pos ≤ div7Magic target + 32768 ∧
      div7Magic target + 32768 - pos ≤ 65535 := by
  have bound := div7_scale_fits targetFits
  have safe : div7Magic target + 32768 < 2^32 := by omega
  exact ⟨safe, by simpa only [Biased, Nat.mod_eq_of_lt safe] using checked⟩

theorem edge_moves_from_writer {pos flag target first last : Nat} (suffix : Bytes)
    (firstAfter : pos < first) (lastAfter : first ≤ last) (lastFits : last < 2^32)
    (targetFits : target < 2^32) (targetCheck : div7Magic target * 7 % 2^32 = target)
    (firstCheck : Scaled (first - pos) 255) (lastCheck : Scaled (last - first) 255)
    (flagFits : flag ≤ 1) (biasCheck : Biased (div7Magic pos) (div7Magic target)) :
    decodeDelta false pos (encodeDelta .edgeMoves (edgeMovesFields pos flag target first last) ++ suffix) =
      some (⟨23, flag, target, first, 0, last, 0⟩, suffix) := by
  have ⟨safe, before, fits⟩ := scaled_bias_no_wrap targetFits biasCheck
  have targetScaled : Scaled target (div7Magic target) := ⟨targetCheck, Nat.le_refl _⟩
  apply edgeMovesDelta_roundTrip _ _ _ _ _ _ firstAfter lastAfter lastFits targetFits
    (targetScaled.aligned targetFits) (firstCheck.aligned (by omega)) (lastCheck.aligned (by omega)) before
  change flag < 256 ∧ div7Magic (first - pos) < 256 ∧ div7Magic (last - first) < 256 ∧
    (div7Magic target + 32768) % 2^32 - div7Magic pos < 65536 ∧ True
  rw [Nat.mod_eq_of_lt safe]
  exact ⟨by omega, by have := firstCheck.2; omega, by have := lastCheck.2; omega, by omega, trivial⟩

def moveLimit (wide : Bool) : Nat := if wide then 65535 else 255

/-- The nonzero edge-move row branch of `save_delta_row`, after the optional
zero fields have been split out. `posFits`, `rightFits` and `targetFits` come
from the representation as U32 words, independently of the writer tests. -/
structure MoveChecks (wide : Bool) (pos : Nat) (row : Row) : Prop where
  opcode : row.op = 36
  posFits : pos < 2^32
  rightFits : row.right < 2^32
  targetFits : row.f5 < 2^32
  left : row.left < pos ∧ Scaled (pos - row.left) (moveLimit wide)
  right : row.right = 0 ∨ (pos < row.right ∧ Scaled (row.right - pos) 255)
  extra : row.f3 = 0 ∨ (row.f3 < pos ∧ Scaled (pos - row.f3) 255)
  destination : row.f4 < pos ∧ Scaled (pos - row.f4) 255
  target : row.f5 = 0 ∨ (div7Magic row.f5 * 7 % 2^32 = row.f5 ∧
    div7Magic pos < (div7Magic row.f5 + 32768) % 2^32 ∧ Biased (div7Magic pos) (div7Magic row.f5))
  result : row.ty < pos ∧ Scaled (pos - row.ty) (moveLimit wide)

theorem move_from_writer {wide : Bool} {pos : Nat} {row : Row} (checked : MoveChecks wide pos row)
    (suffix : Bytes) : decodeDelta false pos (encodeMoveDelta wide pos row ++ suffix) = some (row, suffix) := by
  have posFits := checked.posFits
  have rightFits := checked.rightFits
  have targetFits := checked.targetFits
  have left := checked.left
  have right := checked.right
  have extra := checked.extra
  have destination := checked.destination
  have target := checked.target
  have result := checked.result
  apply moveDelta_roundTrip _ _ _ _ checked.opcode posFits
  · exact ⟨left.1, left.2.aligned (by omega)⟩
  · rcases right with h | ⟨before, gap⟩
    · exact Or.inl h
    · exact Or.inr ⟨before, rightFits, gap.aligned (by omega)⟩
  · rcases extra with h | ⟨before, gap⟩
    · exact Or.inl h
    · exact Or.inr ⟨before, gap.aligned (by omega)⟩
  · exact ⟨destination.1, destination.2.aligned (by omega)⟩
  · rcases target with h | ⟨exactTarget, positive, bias⟩
    · exact Or.inl h
    · have scaled : Scaled row.f5 (div7Magic row.f5) := ⟨exactTarget, Nat.le_refl _⟩
      rw [Nat.mod_eq_of_lt (scaled_bias_no_wrap targetFits bias).1] at positive
      exact Or.inr ⟨targetFits, scaled.aligned targetFits, positive⟩
  · exact ⟨result.1, result.2.aligned (by omega)⟩
  have rightBound : (if row.right = 0 then 0 else div7Magic (row.right - pos)) < 256 := by
    rcases right with h | ⟨before, gap⟩
    · simp [h]
    · have nonzero : row.right ≠ 0 := by omega
      rw [ite_eq_right nonzero]
      have := gap.2
      omega
  have extraBound : (if row.f3 = 0 then 0 else div7Magic (pos - row.f3)) < 256 := by
    rcases extra with h | ⟨before, gap⟩
    · simp [h]
    · split
      · decide
      · have := gap.2
        omega
  have biasBound : (if row.f5 = 0 then 0 else
      (div7Magic row.f5 + 32768) % 2^32 - div7Magic pos) < 65536 := by
    rcases target with h | ⟨_, _, bias⟩
    · simp [h]
    · split
      · decide
      · have := bias.2
        omega
  have leftBound := left.2.2
  have destinationBound := destination.2.2
  have resultBound := result.2.2
  cases wide <;>
    change _ ∧ _ ∧ _ ∧ _ ∧ _ ∧ _ ∧ True <;>
    simp [moveLimit] at leftBound resultBound <;>
    exact ⟨by omega, rightBound, extraBound, by omega, biasBound, by omega, trivial⟩

theorem previous_call_from_writer {count start pos entry args ty : Nat} (extent : SaveExtent count start)
    (row : RowAt count pos) (nonfirst : pos ≠ 0) (runtime : Bool) (suffix : Bytes)
    (isPrevious : args = (BitVec.ofNat 32 pos - 7).toNat)
    (entryFits : entry ≤ if runtime then 255 else 65535) (typeFits : ty ≤ 255) :
    let tag := if runtime then DeltaTag.runtimePrev else DeltaTag.callPrev
    decodeDelta false pos (encodeCallDelta tag pos entry args ty ++ suffix) =
      some (scalar (if runtime then 28 else 4) entry args ty, suffix) := by
  have posFits : pos < 2^32 := by have := extent.headroom; have := row.1; omega
  obtain ⟨previous, enough⟩ := previous_word row nonfirst posFits
  rw [previous] at isPrevious
  cases runtime
  · exact callDelta_roundTrip .callPrev pos entry args ty suffix
      (Or.inl ⟨Or.inl rfl, enough, isPrevious⟩) ⟨by simp at entryFits; omega, by omega, trivial⟩
  · exact callDelta_roundTrip .runtimePrev pos entry args ty suffix
      (Or.inl ⟨Or.inr rfl, enough, isPrevious⟩) ⟨by simp at entryFits; omega, by omega, trivial⟩

theorem near_call_from_writer {pos entry args ty : Nat} (runtime : Bool) (suffix : Bytes)
    (earlier : args < pos) (gapFits : pos - args ≤ 255)
    (entryFits : entry ≤ if runtime then 255 else 65535) (typeFits : ty ≤ 255) :
    let tag := if runtime then DeltaTag.runtimeNear else DeltaTag.callNear
    decodeDelta false pos (encodeCallDelta tag pos entry args ty ++ suffix) =
      some (scalar (if runtime then 28 else 4) entry args ty, suffix) := by
  cases runtime
  · exact callDelta_roundTrip .callNear pos entry args ty suffix
      (Or.inr (Or.inr ⟨Or.inl rfl, earlier⟩)) ⟨by simp at entryFits; omega, by omega, by omega, trivial⟩
  · exact callDelta_roundTrip .runtimeNear pos entry args ty suffix
      (Or.inr (Or.inr ⟨Or.inr rfl, earlier⟩)) ⟨by simp at entryFits; omega, by omega, by omega, trivial⟩

theorem phi_from_writer {pos left right ty : Nat} (suffix : Bytes)
    (leftBefore : left < pos) (rightBefore : right < pos)
    (leftFits : pos - left ≤ 255) (rightFits : pos - right ≤ 255) (typeFits : ty ≤ 255) :
    decodeDelta false pos (encodePhiDelta pos left right ty ++ suffix) =
      some (scalar 24 left right ty, suffix) :=
  phiDelta_roundTrip pos left right ty suffix leftBefore rightBefore ⟨by omega, by omega, by omega, trivial⟩

/-- Compact links reserve code three for a literal U16; the extended
argument format only uses the first three codes. -/
def selectLink (pos next : Nat) : Nat :=
  if next = 0 then 0
  else if next = (pos + 1 * 7) % 2^32 then 1
  else if next = (pos + 2 * 7) % 2^32 then 2
  else 3

theorem select_link_no_wrap {count start pos next : Nat} (extent : SaveExtent count start)
    (row : RowAt count pos) :
    selectLink pos next =
      if next = 0 then 0 else if next = pos + 7 then 1 else if next = pos + 14 then 2 else 3 := by
  have headroom := extent.headroom
  have within := row.1
  unfold selectLink
  rw [Nat.mod_eq_of_lt (by omega : pos + 1 * 7 < 2^32), Nat.mod_eq_of_lt (by omega : pos + 2 * 7 < 2^32)]

/-- The opcode-five selector after checking the four trailing zero words.
Actual previous-row substitution and the packed payload are in TapeSpecial. -/
def saveArgument (pos value next : Nat) : Option Bytes :=
  if value ≤ 65535 ∧ next ≤ 65535 then
    some (encodeCompactArgument pos value next)
  else if pos ≠ 0 ∧ value < pos ∧ pos - value ≤ 65535 ∧ selectLink pos next ≤ 2 then
    some (encodeArgDelta pos value (selectLink pos next))
  else none

theorem saveArgument_eq (pos value next : Nat) :
    saveArgument pos value next = encodeArgument (decide (pos = 0)) pos value next := by
  unfold saveArgument encodeArgument
  simp only [Nat.lt_succ_iff, decide_eq_false_iff_not]
  rfl

theorem argument_from_writer {pos value next : Nat} {bytes : Bytes}
    (saved : saveArgument pos value next = some bytes) (suffix : Bytes) :
    decodeArgument (decide (pos = 0)) pos (bytes ++ suffix) = some (scalar 5 value next 0, suffix) :=
  argument_roundTrip ((saveArgument_eq pos value next).symm.trans saved) suffix

theorem compact_payload_word (gap link : BitVec 32) (gapFits : gap.toNat ≤ 63) (linkFits : link.toNat ≤ 3) :
    (((gap <<< (2 : Nat)) ||| link).toNat = gap.toNat * 4 + link.toNat) ∧
    (((gap <<< (2 : Nat)) ||| link).toNat < 256) := by
  rw [BitVec.toNat_or, BitVec.toNat_shiftLeft]
  change ((gap.toNat <<< 2) % 2^32 ||| link.toNat) = _ ∧ ((gap.toNat <<< 2) % 2^32 ||| link.toNat) < _
  have shiftFits : gap.toNat <<< 2 < 2^32 := by rw [Nat.shiftLeft_eq]; omega
  rw [Nat.mod_eq_of_lt shiftFits]
  exact compactArgument_packed_byte gap.toNat link.toNat gapFits linkFits

theorem forward_scaled_reader {count start pos : Nat} (extent : SaveExtent count start)
    (row : RowAt count pos) (gap : BitVec 32) (gapWidth : gap.toNat ≤ 65535) :
    (BitVec.ofNat 32 pos + gap * 7).toNat = pos + gap.toNat * 7 := by
  have headroom := extent.headroom
  have within := row.1
  have scaleFits : gap.toNat * 7 < 2^32 := by omega
  have additionFits : pos + gap.toNat * 7 < 2^32 := by omega
  rw [BitVec.toNat_add, BitVec.toNat_ofNat, BitVec.toNat_mul,
    Nat.mod_eq_of_lt (by omega : pos < 2^32)]
  change (pos + (gap.toNat * 7) % 2^32) % 2^32 = _
  rw [Nat.mod_eq_of_lt scaleFits, Nat.mod_eq_of_lt additionFits]

theorem scanned_run_cursor {count start pos : Nat} (extent : SaveExtent count start)
    (row : RowAt count pos) (kind : RunKind) (head : Row) (tail : List Row)
    (more : (head :: tail).length ≤ (count - pos) / 7) (matched : kind.matches head = true)
    (suffix : Bytes) :
    let run := (scanRun kind 255 (head :: tail)).1
    decodeRun (4 * (count - pos)) (encodeRun kind run ++ suffix) =
      some (List.replicate run kind.row, suffix) ∧
    pos + 7 * run ≤ count ∧ (pos + 7 * run) % 7 = 0 ∧ pos + 7 * run < 2^32 ∧ 0 < run ∧ run ≤ 255 := by
  have scan := scanRun_exact kind 255 (head :: tail)
  generalize scanEq : scanRun kind 255 (head :: tail) = result at scan
  cases result with
  | mk run remaining =>
    have runBound : run ≤ (count - pos) / 7 := by
      have consumed := scan.2.2.1
      rw [List.length_take] at consumed
      exact Nat.le_trans (consumed ▸ Nat.min_le_right run (head :: tail).length) more
    have room : run * 28 ≤ 4 * (count - pos) := by omega
    have result := scannedRun_roundTrip kind head tail (4 * (count - pos)) suffix matched (by simpa [scanEq] using room)
    rw [scanEq] at result
    have within := row.1
    have aligned := row.2
    have headroom := extent.headroom
    exact ⟨result.1, by omega, by omega, by omega, result.2.1, result.2.2.1⟩

/-- A malformed raw edge target can satisfy the local writer guard after
wraparound. Tape membership is the extra premise used by edge_jump_from_writer. -/
theorem unchecked_edge_wrap :
    Biased 7 4294934536 ∧
      decodeDelta false 7 (encodeEdgeJumpDelta 7 0 4294934536) = none := by
  unfold Biased
  decide +kernel

end Dewdrop.TapeOffsets

#audit_dewdrop_proofs Dewdrop.TapeOffsets
