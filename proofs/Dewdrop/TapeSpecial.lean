import Dewdrop.TapePacking

/-!
# Specialized retained tape rows

This is the byte-stream reading of selected writer and reader branches of
runtime/driver/tape.dew. A row address is its U32 word offset within the
tape. The reader returns the unused suffix so its result also describes
the exact byte cursor advance. A decoded single row advances the output
cursor by 28 bytes, and a run by 28 bytes per emitted row.

The inputs here are rows already selected for a specialized writer branch.
The outer selection priority, unchecked pointer accesses, cache headers and
assembly implementation are outside this model. Byte values are naturals
as in TapePacking. Forward address additions use U32 wrapping arithmetic,
with exact recovery proved from the original U32 source bounds.
-/

namespace Dewdrop.TapeSpecial

open TapePacking (storeBytes loadBytes loadBytes_storeBytes deltaPrefix)

abbrev Bytes := List Nat

structure Row where
  op : Nat
  left : Nat
  right : Nat
  f3 : Nat
  f4 : Nat
  f5 : Nat
  ty : Nat
  deriving DecidableEq, Repr

def scalar (op left right ty : Nat) : Row := ⟨op, left, right, 0, 0, 0, ty⟩

def emptyRow (op : Nat) : Row := scalar op 0 0 0

def block (op incoming : Nat) : Row := ⟨op, 0, 0, incoming, 0, 0, 0⟩

def packPayload : List Nat → List Nat → Bytes
  | width :: widths, field :: fields =>
    storeBytes width field ++ packPayload widths fields
  | _, _ => []

def readPayload : List Nat → Bytes → Option (List Nat × Bytes)
  | [], bytes => some ([], bytes)
  | width :: widths, bytes => do
    let (field, tail) ← loadBytes width bytes
    let (fields, rest) ← readPayload widths tail
    return (field :: fields, rest)

def Fits : List Nat → List Nat → Prop
  | [], [] => True
  | width :: widths, field :: fields => field < 256 ^ width ∧ Fits widths fields
  | _, _ => False

theorem readPayload_packPayload (widths fields : List Nat) (suffix : Bytes)
    (fits : Fits widths fields) :
    readPayload widths (packPayload widths fields ++ suffix) = some (fields, suffix) := by
  induction widths generalizing fields with
  | nil => cases fields with
    | nil => rfl
    | cons => exact False.elim fits
  | cons width widths ih =>
    cases fields with
    | nil => exact False.elim fits
    | cons field fields =>
      obtain ⟨head, tail⟩ := fits
      simp [readPayload, packPayload, List.append_assoc, loadBytes_storeBytes _ _ _ head,
        ih _ tail]

private theorem storeBytes_length (width field : Nat) : (storeBytes width field).length = width := by
  induction width generalizing field with
  | zero => rfl
  | succ width ih => simp [storeBytes, ih]

theorem packPayload_length (widths fields : List Nat) (fits : Fits widths fields) :
    (packPayload widths fields).length = widths.sum := by
  induction widths generalizing fields with
  | nil => rfl
  | cons width widths ih =>
    cases fields with
    | nil => exact False.elim fits
    | cons field fields =>
      have tail : Fits widths fields := fits.2
      simp [packPayload, storeBytes_length, ih _ tail]

private def back (pos gap : Nat) : Option Nat :=
  if 0 < gap ∧ gap ≤ pos then some (pos - gap) else none

private theorem back_sub {pos old : Nat} (earlier : old < pos) :
    back pos (pos - old) = some old := by
  simp [back, show 0 < pos - old ∧ pos - old ≤ pos by omega]; omega

/-- High U32 word of the runtime's U64 multiply. -/
def div7Magic (word : Nat) : Nat := word * 613566757 / 2^32

theorem div7_multiply_fits {word : Nat} (wordFits : word < 2^32) :
    word * 613566757 < 2^64 := by omega

theorem div7Magic_on_multiple {quotient : Nat} (wordFits : 7 * quotient < 2^32) :
    div7Magic (7 * quotient) = quotient := by
  unfold div7Magic
  omega

private theorem div7Magic_scaled {word : Nat} (wordFits : word < 2^32)
    (aligned : word % 7 = 0) : div7Magic word * 7 = word := by
  have := div7Magic_on_multiple (quotient := word / 7) (by omega)
  rw [show 7 * (word / 7) = word by omega] at this
  omega

private theorem back_magic_sub {pos old : Nat}
    (posFits : pos < 2^32) (earlier : old < pos) (aligned : (pos - old) % 7 = 0) :
    back pos (div7Magic (pos - old) * 7) = some old := by
  rw [div7Magic_scaled (by omega) aligned, back_sub earlier]

inductive DeltaTag where
  | binU32 | binBool | binTy | bin16Ty
  | runtimePrev | runtimeNear
  | callPrev | callNone | callNear
  | branch8 | branch16 | edgeJump | edgeMoves | edgePhi | move8 | move16 | phi | arg16
  | constByte | constU16 | constZeroU32 | constZeroBool
  | mutablePhi | zeroEdgeMove | alias8 | alias16
  deriving DecidableEq, Repr

def DeltaTag.byte : DeltaTag → Nat
  | .binU32 => 131 | .binBool => 135 | .binTy => 139 | .bin16Ty => 143
  | .runtimePrev => 147 | .runtimeNear => 151
  | .callPrev => 155 | .callNone => 159 | .callNear => 163
  | .branch8 => 167 | .branch16 => 171 | .edgeJump => 175 | .edgeMoves => 179 | .edgePhi => 183
  | .move8 => 187 | .move16 => 231
  | .phi => 191 | .arg16 => 195 | .constByte => 199 | .constU16 => 203
  | .constZeroU32 => 207 | .constZeroBool => 211 | .mutablePhi => 215
  | .zeroEdgeMove => 219 | .alias8 => 223 | .alias16 => 227

def DeltaTag.fromByte : Nat → Option DeltaTag
  | 131 => some .binU32 | 135 => some .binBool | 139 => some .binTy | 143 => some .bin16Ty
  | 147 => some .runtimePrev | 151 => some .runtimeNear
  | 155 => some .callPrev | 159 => some .callNone | 163 => some .callNear
  | 167 => some .branch8 | 171 => some .branch16 | 175 => some .edgeJump | 179 => some .edgeMoves
  | 183 => some .edgePhi | 187 => some .move8 | 231 => some .move16
  | 191 => some .phi | 195 => some .arg16
  | 199 => some .constByte | 203 => some .constU16 | 207 => some .constZeroU32
  | 211 => some .constZeroBool | 215 => some .mutablePhi | 219 => some .zeroEdgeMove
  | 223 => some .alias8 | 227 => some .alias16 | _ => none

def DeltaTag.widths : DeltaTag → List Nat
  | .binU32 | .binBool | .runtimeNear | .branch8 | .edgePhi | .phi => [1, 1, 1]
  | .binTy => [1, 1, 1, 1]
  | .bin16Ty => [1, 2, 2, 1]
  | .runtimePrev | .constByte => [1, 1]
  | .callPrev | .callNone => [2, 1]
  | .callNear | .mutablePhi => [2, 1, 1]
  | .branch16 => [1, 2, 2]
  | .edgeMoves => [1, 1, 1, 2]
  | .move8 => [1, 1, 1, 1, 2, 1]
  | .move16 => [2, 1, 1, 1, 2, 2]
  | .edgeJump | .arg16 => [1, 2]
  | .constU16 | .alias16 => [2]
  | .constZeroU32 | .constZeroBool | .zeroEdgeMove => []
  | .alias8 => [1]

private theorem DeltaTag.fromByte_byte (tag : DeltaTag) :
    DeltaTag.fromByte tag.byte = some tag := by cases tag <;> rfl

theorem deltaTag_dispatch (tag : DeltaTag) :
    deltaPrefix false tag.byte ∧ tag.byte ≠ 255 := by cases tag <;> decide

private def binary (pos op l r ty : Nat) : Option Row := do
  let left ← back pos (l * 7)
  let right ← back pos (r * 7)
  return scalar op left right ty

private def branch (pos op condition yes no : Nat) : Option Row := do
  let left ← back pos condition
  return scalar op left ((pos + yes) % 2^32) ((pos + no) % 2^32)

private def biasBack (pos biased : Nat) : Option Nat :=
  let sum := (pos + biased) % 2^32
  if 32768 ≤ sum then some (sum - 32768) else none

private def moveBack (pos gap : Nat) : Option Nat :=
  if gap = 0 then some 0 else back pos (gap * 7)

private def moveBias (pos biased : Nat) : Option Nat :=
  if biased = 0 then some 0 else (biasBack (div7Magic pos) biased).map (fun q => q * 7 % 2^32)

private def move (pos q1 q2 q3 q4 b5 q6 : Nat) : Option Row := do
  let left ← back pos (q1 * 7)
  let f3 ← moveBack pos q3
  let f4 ← back pos (q4 * 7)
  let f5 ← moveBias pos b5
  let ty ← back pos (q6 * 7)
  return ⟨36, left, if q2 = 0 then 0 else (pos + q2 * 7) % 2^32, f3, f4, f5, ty⟩

def reconstructDelta (pos : Nat) : DeltaTag → List Nat → Option Row
  | .binU32, [op, l, r] => binary pos op l r 1
  | .binBool, [op, l, r] => binary pos op l r 5
  | .binTy, [op, l, r, ty] | .bin16Ty, [op, l, r, ty] => binary pos op l r ty
  | .runtimePrev, [entry, ty] => do
    let right ← back pos 7
    return scalar 28 entry right ty
  | .runtimeNear, [entry, gap, ty] => do
    let right ← back pos gap
    return scalar 28 entry right ty
  | .callPrev, [entry, ty] => do
    let right ← back pos 7
    return scalar 4 entry right ty
  | .callNone, [entry, ty] => some (scalar 4 entry 0 ty)
  | .callNear, [entry, gap, ty] => do
    let right ← back pos gap
    return scalar 4 entry right ty
  | .branch8, [condition, yes, no] | .branch16, [condition, yes, no] =>
    branch pos 22 condition yes no
  | .edgeJump, [flag, biased] => do
    let right ← biasBack pos biased
    return scalar 23 flag right 0
  | .edgeMoves, [flag, q3, q5, biased] => do
    if q3 = 0 then none else
      let right ← biasBack (div7Magic pos) biased
      let f3 := (pos + q3 * 7) % 2^32
      return ⟨23, flag, right * 7 % 2^32, f3, 0, (f3 + q5 * 7) % 2^32, 0⟩
  | .edgePhi, [condition, yes, no] => branch pos 23 condition yes no
  | .move8, [q1, q2, q3, q4, b5, q6] | .move16, [q1, q2, q3, q4, b5, q6] =>
    move pos q1 q2 q3 q4 b5 q6
  | .phi, [leftGap, rightGap, ty] => do
    let left ← back pos leftGap
    let right ← back pos rightGap
    return scalar 24 left right ty
  | .arg16, [link, gap] =>
    if link ≤ 2 then do
      let left ← back pos gap
      return scalar 5 left (if link = 0 then 0 else (pos + link * 7) % 2^32) 0
    else none
  | .constByte, [value, ty] => some (scalar 0 value 0 ty)
  | .constU16, [value] => some (scalar 0 value 0 1)
  | .constZeroU32, [] => some (scalar 0 0 0 1)
  | .constZeroBool, [] => some (scalar 0 0 0 5)
  | .mutablePhi, [biased, gap, ty] => do
    let left ← if biased = 0 then some 0 else biasBack pos biased
    let right ← back pos gap
    return scalar 38 left right ty
  | .zeroEdgeMove, [] => some (emptyRow 36)
  | .alias8, [quotient] | .alias16, [quotient] => do
    let left ← back pos (quotient * 7)
    return scalar 3 left 0 1
  | _, _ => none

def encodeDelta (tag : DeltaTag) (fields : List Nat) : Bytes :=
  tag.byte :: packPayload tag.widths fields

def decodeDelta (firstRow : Bool) (pos : Nat) : Bytes → Option (Row × Bytes)
  | [] => none
  | low :: suffix =>
    if deltaPrefix firstRow low ∧ low ≠ 255 then do
      let tag ← DeltaTag.fromByte low
      let (fields, rest) ← readPayload tag.widths suffix
      let row ← reconstructDelta pos tag fields
      return (row, rest)
    else none

theorem delta_roundTrip (tag : DeltaTag) (fields : List Nat) (pos : Nat) (row : Row)
    (suffix : Bytes) (fits : Fits tag.widths fields)
    (reconstructed : reconstructDelta pos tag fields = some row) :
    decodeDelta false pos (encodeDelta tag fields ++ suffix) = some (row, suffix) := by
  simp [decodeDelta, encodeDelta, deltaTag_dispatch tag, DeltaTag.fromByte_byte,
    readPayload_packPayload _ _ _ fits, reconstructed]

theorem delta_encoded_size (tag : DeltaTag) (fields : List Nat) (fits : Fits tag.widths fields) :
    (encodeDelta tag fields).length = 1 + tag.widths.sum := by
  simp [encodeDelta, packPayload_length _ _ fits, Nat.add_comm]

/-- The delta decoder is disabled at row zero. Dispatch there may instead
interpret appropriate bytes through the separate generic decoder. -/
theorem delta_first_row_rejected (tag : DeltaTag) (fields : List Nat) (pos : Nat)
    (suffix : Bytes) : decodeDelta true pos (encodeDelta tag fields ++ suffix) = none := by
  simp [decodeDelta, encodeDelta, deltaPrefix]

def encodeAliasDelta (wide : Bool) (pos value : Nat) : Bytes :=
  encodeDelta (if wide then .alias16 else .alias8) [div7Magic (pos - value)]

theorem aliasDelta_roundTrip (wide : Bool) (pos value : Nat) (suffix : Bytes)
    (posFits : pos < 2^32) (earlier : value < pos) (aligned : (pos - value) % 7 = 0)
    (width : div7Magic (pos - value) < if wide then 65536 else 256) :
    decodeDelta false pos (encodeAliasDelta wide pos value ++ suffix) =
      some (scalar 3 value 0 1, suffix) := by
  cases wide <;> exact delta_roundTrip _ _ _ _ _ ⟨width, trivial⟩
    (by simp [reconstructDelta, back_magic_sub posFits earlier aligned])

def encodeBinaryDelta (tag : DeltaTag) (pos op left right ty : Nat) : Bytes :=
  let core := [op, div7Magic (pos - left), div7Magic (pos - right)]
  encodeDelta tag (if tag = .binU32 ∨ tag = .binBool then core else core ++ [ty])

theorem binaryDelta_roundTrip (tag : DeltaTag) (pos op left right ty : Nat) (suffix : Bytes)
    (posFits : pos < 2^32) (leftEarlier : left < pos) (rightEarlier : right < pos)
    (leftAligned : (pos - left) % 7 = 0) (rightAligned : (pos - right) % 7 = 0)
    (chosen : (tag = .binU32 ∧ ty = 1) ∨ (tag = .binBool ∧ ty = 5) ∨
      tag = .binTy ∨ tag = .bin16Ty)
    (fits : Fits tag.widths (if tag = .binU32 ∨ tag = .binBool then
      [op, div7Magic (pos - left), div7Magic (pos - right)]
      else [op, div7Magic (pos - left), div7Magic (pos - right), ty])) :
    decodeDelta false pos (encodeBinaryDelta tag pos op left right ty ++ suffix) =
      some (scalar op left right ty, suffix) := by
  apply delta_roundTrip _ _ _ _ _ fits
  rcases chosen with ⟨rfl, rfl⟩ | ⟨rfl, rfl⟩ | rfl | rfl <;>
    simp [reconstructDelta, binary, back_magic_sub posFits leftEarlier leftAligned,
      back_magic_sub posFits rightEarlier rightAligned]

def encodeBranchDelta (tag : DeltaTag) (pos condition yes no : Nat) : Bytes :=
  encodeDelta tag [pos - condition, yes - pos, no - pos]

theorem branchDelta_roundTrip (tag : DeltaTag) (pos condition yes no : Nat)
    (suffix : Bytes) (chosen : tag = .branch8 ∨ tag = .branch16 ∨ tag = .edgePhi)
    (before : condition < pos) (yesAfter : pos < yes) (noAfter : pos < no)
    (yesFits : yes < 2^32) (noFits : no < 2^32)
    (fits : Fits tag.widths [pos - condition, yes - pos, no - pos]) :
    decodeDelta false pos (encodeBranchDelta tag pos condition yes no ++ suffix) =
      some (scalar (if tag = .edgePhi then 23 else 22) condition yes no, suffix) := by
  apply delta_roundTrip _ _ _ _ _ fits
  rcases chosen with rfl | rfl | rfl <;>
    simp [reconstructDelta, branch, back_sub before, Nat.add_sub_cancel' (Nat.le_of_lt yesAfter),
      Nat.add_sub_cancel' (Nat.le_of_lt noAfter), Nat.mod_eq_of_lt yesFits, Nat.mod_eq_of_lt noFits]

def encodePhiDelta (pos left right ty : Nat) : Bytes :=
  encodeDelta .phi [pos - left, pos - right, ty]

theorem phiDelta_roundTrip (pos left right ty : Nat) (suffix : Bytes)
    (leftEarlier : left < pos) (rightEarlier : right < pos)
    (fits : Fits DeltaTag.phi.widths [pos - left, pos - right, ty]) :
    decodeDelta false pos (encodePhiDelta pos left right ty ++ suffix) =
      some (scalar 24 left right ty, suffix) := by
  apply delta_roundTrip _ _ _ _ _ fits
  simp [reconstructDelta, back_sub leftEarlier, back_sub rightEarlier]

def encodeCallDelta (tag : DeltaTag) (pos entry args ty : Nat) : Bytes :=
  encodeDelta tag (if tag = .callNear ∨ tag = .runtimeNear then
    [entry, pos - args, ty] else [entry, ty])

theorem callDelta_roundTrip (tag : DeltaTag) (pos entry args ty : Nat) (suffix : Bytes)
    (chosen : ((tag = .callPrev ∨ tag = .runtimePrev) ∧ 7 ≤ pos ∧ args = pos - 7) ∨
      (tag = .callNone ∧ args = 0) ∨
      ((tag = .callNear ∨ tag = .runtimeNear) ∧ args < pos))
    (fits : Fits tag.widths (if tag = .callNear ∨ tag = .runtimeNear then
      [entry, pos - args, ty] else [entry, ty])) :
    decodeDelta false pos (encodeCallDelta tag pos entry args ty ++ suffix) =
      some (scalar (if tag = .runtimePrev ∨ tag = .runtimeNear then 28 else 4) entry args ty,
        suffix) := by
  apply delta_roundTrip _ _ _ _ _ fits
  rcases chosen with ⟨h, enough, rfl⟩ | ⟨rfl, rfl⟩ | ⟨h, earlier⟩
  · rcases h with rfl | rfl <;> simp [reconstructDelta, back, enough]
  · rfl
  · rcases h with rfl | rfl <;> simp [reconstructDelta, back_sub earlier]

def encodeArgDelta (pos value link : Nat) : Bytes :=
  encodeDelta .arg16 [link, pos - value]

theorem argDelta_roundTrip (pos value link : Nat) (suffix : Bytes)
    (earlier : value < pos) (gap : pos - value < 65536) (linkFits : link ≤ 2) :
    decodeDelta false pos (encodeArgDelta pos value link ++ suffix) =
      some (scalar 5 value (if link = 0 then 0 else (pos + link * 7) % 2^32) 0, suffix) := by
  apply delta_roundTrip
  · exact ⟨by omega, gap, trivial⟩
  · simp [reconstructDelta, back_sub earlier, linkFits]

theorem byteConstantDelta_roundTrip (pos value ty : Nat) (suffix : Bytes)
    (value8 : value < 256) (type8 : ty < 256) :
    decodeDelta false pos (encodeDelta .constByte [value, ty] ++ suffix) =
      some (scalar 0 value 0 ty, suffix) :=
  delta_roundTrip _ _ _ _ _ ⟨value8, type8, trivial⟩ rfl

theorem halfwordConstantDelta_roundTrip (pos value : Nat) (suffix : Bytes)
    (valueFits : value < 65536) :
    decodeDelta false pos (encodeDelta .constU16 [value] ++ suffix) =
      some (scalar 0 value 0 1, suffix) :=
  delta_roundTrip _ _ _ _ _ ⟨valueFits, trivial⟩ rfl

theorem zeroPayloadDelta_roundTrips (pos : Nat) (suffix : Bytes) :
    decodeDelta false pos (encodeDelta .constZeroU32 [] ++ suffix) =
      some (scalar 0 0 0 1, suffix) ∧
    decodeDelta false pos (encodeDelta .constZeroBool [] ++ suffix) =
      some (scalar 0 0 0 5, suffix) ∧
    decodeDelta false pos (encodeDelta .zeroEdgeMove [] ++ suffix) =
      some (emptyRow 36, suffix) := by
  exact ⟨delta_roundTrip _ _ _ _ _ trivial rfl, delta_roundTrip _ _ _ _ _ trivial rfl,
    delta_roundTrip _ _ _ _ _ trivial rfl⟩

private def biasedField (pos value : Nat) : Nat := (value + 32768) % 2^32 - pos

private theorem biasBack_biasedField {pos value : Nat}
    (noWrap : value + 32768 < 2^32) (before : pos ≤ value + 32768) :
    biasBack pos (biasedField pos value) = some value := by
  simp [biasBack, biasedField, Nat.mod_eq_of_lt noWrap, Nat.add_sub_cancel' before]

def encodeEdgeJumpDelta (pos flag target : Nat) : Bytes :=
  encodeDelta .edgeJump [flag, biasedField pos target]

/-- The signed-bias writer and reader agree when adding the bias to the
original U32 target does not wrap. -/
theorem edgeJumpDelta_roundTrip (pos flag target : Nat) (suffix : Bytes)
    (flagFits : flag ≤ 1) (noWrap : target + 32768 < 2^32) (before : pos ≤ target + 32768)
    (fits : target + 32768 - pos < 65536) :
    decodeDelta false pos (encodeEdgeJumpDelta pos flag target ++ suffix) =
      some (scalar 23 flag target 0, suffix) :=
  delta_roundTrip _ _ _ _ _
    ⟨by omega, by simpa [biasedField, Nat.mod_eq_of_lt noWrap] using fits, trivial⟩
    (by simp [reconstructDelta, biasBack_biasedField noWrap before])

def encodeMutablePhiDelta (pos left right ty : Nat) : Bytes :=
  encodeDelta .mutablePhi [if left = 0 then 0 else biasedField pos left, pos - right, ty]

theorem mutablePhiDelta_roundTrip (pos left right ty : Nat) (suffix : Bytes)
    (earlier : right < pos) (gap : pos - right < 256) (typeFits : ty < 256)
    (bias : left = 0 ∨
      (left + 32768 < 2^32 ∧ pos < left + 32768 ∧ left + 32768 - pos < 65536)) :
    decodeDelta false pos (encodeMutablePhiDelta pos left right ty ++ suffix) =
      some (scalar 38 left right ty, suffix) := by
  by_cases zero : left = 0
  · subst left
    exact delta_roundTrip _ _ _ _ _ ⟨by simp, gap, typeFits, trivial⟩
      (by simp [reconstructDelta, back_sub earlier])
  · obtain ⟨noWrap, before, fits⟩ := bias.resolve_left zero
    have nonzero : biasedField pos left ≠ 0 := by
      simp only [biasedField, Nat.mod_eq_of_lt noWrap]; omega
    exact delta_roundTrip _ _ _ _ _
      ⟨by simpa [zero, biasedField, Nat.mod_eq_of_lt noWrap] using fits, gap, typeFits, trivial⟩
      (by simp [reconstructDelta, zero, nonzero, back_sub earlier,
        biasBack_biasedField noWrap (Nat.le_of_lt before)])

def edgeMovesFields (pos flag target first last : Nat) : List Nat :=
  [flag, div7Magic (first - pos), div7Magic (last - first),
    biasedField (div7Magic pos) (div7Magic target)]

theorem edgeMovesDelta_roundTrip (pos flag target first last : Nat) (suffix : Bytes)
    (firstAfter : pos < first) (lastAfter : first ≤ last) (lastFits : last < 2^32)
    (targetFits : target < 2^32) (targetAligned : target % 7 = 0)
    (firstAligned : (first - pos) % 7 = 0) (lastAligned : (last - first) % 7 = 0)
    (bias : div7Magic pos ≤ div7Magic target + 32768)
    (fits : Fits DeltaTag.edgeMoves.widths (edgeMovesFields pos flag target first last)) :
    decodeDelta false pos (encodeDelta .edgeMoves (edgeMovesFields pos flag target first last) ++ suffix) =
      some (⟨23, flag, target, first, 0, last, 0⟩, suffix) := by
  apply delta_roundTrip _ _ _ _ _ fits
  have firstGap := div7Magic_scaled (by omega : first - pos < 2^32) firstAligned
  have lastGap := div7Magic_scaled (by omega : last - first < 2^32) lastAligned
  have targetExact := div7Magic_scaled targetFits targetAligned
  simp [edgeMovesFields, reconstructDelta, show div7Magic (first - pos) ≠ 0 by omega,
    show pos + div7Magic (first - pos) * 7 = first by omega,
    show first + div7Magic (last - first) * 7 = last by omega, targetExact,
    biasBack_biasedField (show div7Magic target + 32768 < 2^32 by omega) bias,
    Nat.mod_eq_of_lt targetFits, Nat.mod_eq_of_lt (show first < 2^32 by omega),
    Nat.mod_eq_of_lt lastFits]

private def optionalDelta (value distance : Nat) : Nat :=
  if value = 0 then 0 else div7Magic distance

private def optionalBias (pos value : Nat) : Nat :=
  if value = 0 then 0 else biasedField (div7Magic pos) (div7Magic value)

private theorem optionalForward_recover {pos target : Nat}
    (valid : target = 0 ∨ (pos < target ∧ target < 2^32 ∧ (target - pos) % 7 = 0)) :
    let q := optionalDelta target (target - pos)
    (if q = 0 then 0 else (pos + q * 7) % 2^32) = target := by
  rcases valid with rfl | ⟨after, fits, aligned⟩
  · simp [optionalDelta]
  · have scaled := div7Magic_scaled (by omega : target - pos < 2^32) aligned
    simp [optionalDelta, show target ≠ 0 by omega, show div7Magic (target - pos) ≠ 0 by omega,
      scaled, Nat.add_sub_cancel' (Nat.le_of_lt after), Nat.mod_eq_of_lt fits]

private theorem optionalBack_recover {pos target : Nat} (posFits : pos < 2^32)
    (valid : target = 0 ∨ (target < pos ∧ (pos - target) % 7 = 0)) :
    let q := optionalDelta target (pos - target)
    (if q = 0 then some 0 else back pos (q * 7)) = some target := by
  by_cases zero : target = 0
  · simp [zero, optionalDelta]
  · obtain ⟨early, aligned⟩ := valid.resolve_left zero
    have scaled := div7Magic_scaled (by omega : pos - target < 2^32) aligned
    simp [optionalDelta, zero, show div7Magic (pos - target) ≠ 0 by omega,
      back_magic_sub posFits early aligned]

private theorem optionalBias_recover {pos target : Nat}
    (valid : target = 0 ∨ (target < 2^32 ∧ target % 7 = 0 ∧
      div7Magic pos < div7Magic target + 32768)) :
    let b := optionalBias pos target
    (if b = 0 then some 0 else (biasBack (div7Magic pos) b).map (fun q => q * 7 % 2^32)) =
      some target := by
  by_cases zero : target = 0
  · simp [optionalBias, zero]
  · obtain ⟨fits, aligned, before⟩ := valid.resolve_left zero
    have exactTarget := div7Magic_scaled fits aligned
    have noWrap : div7Magic target + 32768 < 2^32 := by omega
    have biasedNonzero : biasedField (div7Magic pos) (div7Magic target) ≠ 0 := by
      simp only [biasedField, Nat.mod_eq_of_lt noWrap]; omega
    simp [optionalBias, zero, biasedNonzero, biasBack_biasedField noWrap (Nat.le_of_lt before),
      exactTarget, Nat.mod_eq_of_lt fits]

def moveFields (pos : Nat) (row : Row) : List Nat :=
  [div7Magic (pos - row.left), optionalDelta row.right (row.right - pos),
    optionalDelta row.f3 (pos - row.f3), div7Magic (pos - row.f4), optionalBias pos row.f5,
    div7Magic (pos - row.ty)]

def encodeMoveDelta (wide : Bool) (pos : Nat) (row : Row) : Bytes :=
  encodeDelta (if wide then .move16 else .move8) (moveFields pos row)

theorem moveDelta_roundTrip (wide : Bool) (pos : Nat) (row : Row) (suffix : Bytes)
    (opcode : row.op = 36) (posFits : pos < 2^32)
    (left : row.left < pos ∧ (pos - row.left) % 7 = 0)
    (right : row.right = 0 ∨ (pos < row.right ∧ row.right < 2^32 ∧ (row.right - pos) % 7 = 0))
    (f3 : row.f3 = 0 ∨ (row.f3 < pos ∧ (pos - row.f3) % 7 = 0))
    (f4 : row.f4 < pos ∧ (pos - row.f4) % 7 = 0)
    (f5 : row.f5 = 0 ∨ (row.f5 < 2^32 ∧ row.f5 % 7 = 0 ∧
      div7Magic pos < div7Magic row.f5 + 32768))
    (ty : row.ty < pos ∧ (pos - row.ty) % 7 = 0)
    (fits : Fits (if wide then DeltaTag.move16 else DeltaTag.move8).widths (moveFields pos row)) :
    decodeDelta false pos (encodeMoveDelta wide pos row ++ suffix) = some (row, suffix) := by
  apply delta_roundTrip _ _ _ _ _ fits
  have rightForward := optionalForward_recover right
  have f3Back : moveBack pos (optionalDelta row.f3 (pos - row.f3)) = some row.f3 :=
    optionalBack_recover posFits f3
  have f5Back : moveBias pos (optionalBias pos row.f5) = some row.f5 :=
    optionalBias_recover f5
  cases wide <;>
    (cases row; dsimp only at *; simp_all [reconstructDelta, move, moveFields,
      back_magic_sub posFits left.1 left.2, back_magic_sub posFits f4.1 f4.2,
      back_magic_sub posFits ty.1 ty.2])

def smallPrefix (low : Nat) : Prop := 75 ≤ low ∧ low ≤ 123 ∧ low % 4 = 3

instance (low : Nat) : Decidable (smallPrefix low) := by unfold smallPrefix; infer_instance

def decodeSmall (pos : Nat) : Bytes → Option (Row × Bytes)
  | [] => none
  | low :: bytes => do
    if smallPrefix low then
      if low = 123 then
        let ([left, right], suffix) ← readPayload [2, 2] bytes | none
        return (scalar 106 left right 1, suffix)
      else if 115 ≤ low then
        let ([gap, field], suffix) ← readPayload [1, 1] bytes | none
        let left ← back pos gap
        if low = 115 then return (scalar 3 left 0 field, suffix)
        else
          let right ← back pos field
          return (scalar 106 left right 1, suffix)
      else return (scalar 0 (1 + (low - 75) / 4) 0 1, bytes)
    else none

def encodeSmallConst (value : Nat) : Bytes :=
  [75 + (value - 1) * 4]

def encodeSmallAlias (pos left ty : Nat) : Bytes :=
  115 :: packPayload [1, 1] [pos - left, ty]

def encodeSmallAddDelta (pos left right : Nat) : Bytes :=
  119 :: packPayload [1, 1] [pos - left, pos - right]

def encodeSmallAddLiteral (left right : Nat) : Bytes :=
  123 :: packPayload [2, 2] [left, right]

theorem small_encoded_sizes (pos left right ty : Nat) :
    (encodeSmallConst left).length = 1 ∧ (encodeSmallAlias pos left ty).length = 3 ∧
    (encodeSmallAddDelta pos left right).length = 3 ∧ (encodeSmallAddLiteral left right).length = 5 :=
  ⟨rfl, rfl, rfl, rfl⟩

theorem smallConst_roundTrip (value pos : Nat) (suffix : Bytes)
    (positive : 1 ≤ value) (fits : value ≤ 10) :
    decodeSmall pos (encodeSmallConst value ++ suffix) = some (scalar 0 value 0 1, suffix) := by
  simp [decodeSmall, encodeSmallConst, smallPrefix, show 75 + (value - 1) * 4 ≠ 123 by omega,
    show ¬115 ≤ 75 + (value - 1) * 4 by omega, show 1 + (value - 1) = value by omega]
  omega

theorem smallAlias_roundTrip (pos left ty : Nat) (suffix : Bytes) (earlier : left < pos)
    (gap : pos - left < 256) (typeFits : ty < 256) :
    decodeSmall pos (encodeSmallAlias pos left ty ++ suffix) =
      some (scalar 3 left 0 ty, suffix) := by
  simp [decodeSmall, encodeSmallAlias, smallPrefix,
    readPayload_packPayload [1, 1] [pos - left, ty] suffix ⟨gap, typeFits, trivial⟩,
    back_sub earlier]

theorem smallAddDelta_roundTrip (pos left right : Nat) (suffix : Bytes)
    (leftEarlier : left < pos) (rightEarlier : right < pos)
    (leftGap : pos - left < 256) (rightGap : pos - right < 256) :
    decodeSmall pos (encodeSmallAddDelta pos left right ++ suffix) =
      some (scalar 106 left right 1, suffix) := by
  simp [decodeSmall, encodeSmallAddDelta, smallPrefix,
    readPayload_packPayload [1, 1] [pos - left, pos - right] suffix ⟨leftGap, rightGap, trivial⟩,
    back_sub leftEarlier, back_sub rightEarlier]

theorem smallAddLiteral_roundTrip (pos left right : Nat) (suffix : Bytes)
    (leftFits : left < 65536) (rightFits : right < 65536) :
    decodeSmall pos (encodeSmallAddLiteral left right ++ suffix) =
      some (scalar 106 left right 1, suffix) := by
  simp [decodeSmall, encodeSmallAddLiteral, smallPrefix,
    readPayload_packPayload [2, 2] [left, right] suffix ⟨leftFits, rightFits, trivial⟩]

def decodeMarker : Bytes → Option (Row × Bytes)
  | 0 :: suffix => some (emptyRow 2, suffix)
  | 1 :: suffix => some (emptyRow 37, suffix)
  | 2 :: suffix => some (emptyRow 39, suffix)
  | 3 :: suffix => some (emptyRow 45, suffix)
  | 7 :: suffix => some (block 21 0, suffix)
  | 11 :: suffix => some (block 21 1, suffix)
  | 15 :: suffix => some (block 21 2, suffix)
  | 19 :: suffix => some (emptyRow 46, suffix)
  | 23 :: suffix => some (emptyRow 27, suffix)
  | 27 :: suffix => some (emptyRow 59, suffix)
  | 31 :: suffix => some (block 27 1, suffix)
  | 35 :: suffix => some (emptyRow 57, suffix)
  | 39 :: suffix => some (emptyRow 58, suffix)
  | _ => none

theorem blockMarker_roundTrip (incoming : Nat) (suffix : Bytes) (fits : incoming ≤ 2) :
    decodeMarker ((7 + incoming * 4) :: suffix) = some (block 21 incoming, suffix) := by
  rcases (by omega : incoming = 0 ∨ incoming = 1 ∨ incoming = 2) with rfl | rfl | rfl <;> rfl

inductive RunKind where
  | tombstone
  | plannerBarrier
  deriving DecidableEq, Repr

def RunKind.row : RunKind → Row
  | .tombstone => emptyRow 27
  | .plannerBarrier => emptyRow 59

def RunKind.matches (kind : RunKind) (row : Row) : Bool :=
  match kind with
  | .tombstone => decide (row = kind.row)
  | .plannerBarrier => row.op == 59

/-- The writer's source cursor has already moved past the first matched row.
The same 255-row cap is modeled by scanning with at most 255 matches total. -/
def scanRun (kind : RunKind) : Nat → List Row → Nat × List Row
  | 0, rows => (0, rows)
  | _ + 1, [] => (0, [])
  | fuel + 1, row :: tail =>
    if kind.matches row then
      let (count, suffix) := scanRun kind fuel tail
      (count + 1, suffix)
    else (0, row :: tail)

theorem scanRun_exact (kind : RunKind) (fuel : Nat) (rows : List Row) :
    let (count, suffix) := scanRun kind fuel rows
    count ≤ fuel ∧ rows = rows.take count ++ suffix ∧
      (rows.take count).length = count ∧ (rows.take count).all kind.matches = true := by
  induction fuel generalizing rows with
  | zero => simp [scanRun]
  | succ fuel ih =>
    cases rows with
    | nil => simp [scanRun]
    | cons row tail =>
      by_cases matched : kind.matches row = true
      · obtain ⟨remaining, parts, length, all⟩ := ih tail
        simp only [scanRun, matched, ↓reduceIte, Nat.succ_le_succ_iff, List.take_succ_cons,
          List.cons_append, List.cons.injEq, true_and, List.length_cons, Nat.add_right_cancel_iff,
          List.all_cons, Bool.true_and]
        exact ⟨remaining, parts, length, all⟩
      · simp [scanRun, matched]

def encodeRun (kind : RunKind) (count : Nat) : Bytes :=
  if count = 1 then
    [if kind = .tombstone then 23 else 27]
  else
    [if kind = .tombstone then 128 else 129, 128, count % 256]

private def decodeLongRun (kind : RunKind) (destBytes count : Nat) (suffix : Bytes) :
    Option (List Row × Bytes) :=
  if count ≠ 0 ∧ count * 28 ≤ destBytes then some (List.replicate count kind.row, suffix)
  else none

def decodeRun (destBytes : Nat) : Bytes → Option (List Row × Bytes)
  | 23 :: suffix => some ([RunKind.tombstone.row], suffix)
  | 27 :: suffix => some ([RunKind.plannerBarrier.row], suffix)
  | 128 :: 128 :: count :: suffix => decodeLongRun .tombstone destBytes count suffix
  | 129 :: 128 :: count :: suffix => decodeLongRun .plannerBarrier destBytes count suffix
  | _ => none

theorem run_roundTrip (kind : RunKind) (count destBytes : Nat) (suffix : Bytes)
    (positive : 0 < count) (fitsByte : count < 256) (room : count * 28 ≤ destBytes) :
    decodeRun destBytes (encodeRun kind count ++ suffix) =
      some (List.replicate count kind.row, suffix) := by
  by_cases one : count = 1
  · subst count; cases kind <;> rfl
  · cases kind <;> simp [encodeRun, one, Nat.mod_eq_of_lt fitsByte, decodeRun, decodeLongRun,
      show count ≠ 0 by omega, room]

theorem run_extent (kind : RunKind) (count : Nat) (fitsByte : count < 256) :
    (List.replicate count kind.row).length * 28 = count * 28 ∧ count * 28 ≤ 7140 := by
  simp; omega

theorem run_encoded_size (kind : RunKind) (count : Nat) :
    (encodeRun kind count).length = if count = 1 then 1 else 3 := by
  by_cases single : count = 1 <;> simp [encodeRun, single]

theorem run_markers_avoid_delta (kind : RunKind) (count : Nat) (firstRow : Bool) :
    ¬ deltaPrefix firstRow ((encodeRun kind count).headD 0) := by
  by_cases single : count = 1 <;> cases kind <;> simp [encodeRun, single, deltaPrefix]

/-- Combining the writer's bounded scan with the count byte, the decoder
consumes the complete marker and advances by exactly the scanned rows. The
caller supplies the first-row exclusion for planner barriers. -/
theorem scannedRun_roundTrip (kind : RunKind) (head : Row) (tail : List Row)
    (destBytes : Nat) (packedSuffix : Bytes) (matched : kind.matches head = true)
    (room : (scanRun kind 255 (head :: tail)).1 * 28 ≤ destBytes) :
    let count := (scanRun kind 255 (head :: tail)).1
    decodeRun destBytes (encodeRun kind count ++ packedSuffix) =
      some (List.replicate count kind.row, packedSuffix) ∧
      0 < count ∧ count ≤ 255 ∧ (List.replicate count kind.row).length * 28 = count * 28 := by
  have positive : 0 < (scanRun kind 255 (head :: tail)).1 := by
    simp [scanRun, matched]
  have bounded : (scanRun kind 255 (head :: tail)).1 ≤ 255 :=
    (scanRun_exact kind 255 (head :: tail)).1
  exact ⟨run_roundTrip _ _ _ _ positive (by omega) room, positive, bounded, by simp⟩

private theorem replicate_of_all {α : Type} {f : Row → α} {p : Row → Bool} {x : α}
    (step : ∀ r, p r = true → f r = x) :
    ∀ {rows : List Row}, rows.all p = true → rows.map f = List.replicate rows.length x
  | [], _ => rfl
  | r :: rs, h => by
    simp only [List.all_cons, Bool.and_eq_true] at h
    simp [step r h.1, replicate_of_all step h.2, List.replicate_succ]

theorem run_reconstructs_tombstones (rows : List Row) (fuel : Nat) :
    let (count, _) := scanRun .tombstone fuel rows
    rows.take count = List.replicate count RunKind.tombstone.row := by
  obtain ⟨_, _, length, all⟩ := scanRun_exact .tombstone fuel rows
  simpa [length] using replicate_of_all (f := id)
    (fun _ h => by simpa [RunKind.matches] using h) all

theorem run_reconstructs_planner_opcodes (rows : List Row) (fuel : Nat) :
    let (count, _) := scanRun .plannerBarrier fuel rows
    (rows.take count).map (fun row => emptyRow row.op) =
      List.replicate count RunKind.plannerBarrier.row := by
  obtain ⟨_, _, length, all⟩ := scanRun_exact .plannerBarrier fuel rows
  simpa [length] using replicate_of_all (f := fun row => emptyRow row.op)
    (fun r h => by simpa [RunKind.matches, RunKind.row] using congrArg emptyRow (beq_iff_eq.mp h)) all

/-! ## Compact and extended argument links -/

private def argumentNext (pos link : Nat) : Nat :=
  if link = 0 then 0 else (pos + link * 7) % 2^32

private def argumentLink (pos next : Nat) : Nat :=
  if next = 0 then 0
  else if next = argumentNext pos 1 then 1
  else if next = argumentNext pos 2 then 2
  else 3

private theorem argumentLink_bounded (pos next : Nat) : argumentLink pos next ≤ 3 := by
  unfold argumentLink
  split <;> try decide
  split <;> try decide
  split <;> decide

private theorem argumentLink_reconstruct {pos next : Nat} (implicit : argumentLink pos next ≠ 3) :
    argumentNext pos (argumentLink pos next) = next := by
  unfold argumentLink at implicit ⊢
  split at * <;> simp_all [argumentNext]
  split at * <;> simp_all

private def argumentLiteralNext (link next : Nat) : Bytes :=
  if link = 3 then storeBytes 2 next else []

private def finishArgument (pos link value : Nat) (bytes : Bytes) : Option (Row × Bytes) :=
  if link = 3 then do
    let (next, suffix) ← loadBytes 2 bytes
    return (scalar 5 value next 0, suffix)
  else some (scalar 5 value (argumentNext pos link) 0, bytes)

private theorem finishArgument_roundTrip (pos value next : Nat) (suffix : Bytes)
    (nextFits : next < 65536) :
    finishArgument pos (argumentLink pos next) value
      (argumentLiteralNext (argumentLink pos next) next ++ suffix) =
        some (scalar 5 value next 0, suffix) := by
  by_cases literal : argumentLink pos next = 3
  · simp [finishArgument, argumentLiteralNext, literal, loadBytes_storeBytes 2 _ _ nextFits]
  · simp [finishArgument, argumentLiteralNext, literal, argumentLink_reconstruct literal]

def argumentPrefix (low : Nat) : Prop := 43 ≤ low ∧ low ≤ 71 ∧ low % 4 = 3

instance (low : Nat) : Decidable (argumentPrefix low) := by unfold argumentPrefix; infer_instance

/-- The compact reader consumes either the 127 tag and packed gap/link byte,
or a tag containing the previous/literal flag and link. -/
def decodeCompactArgument (pos : Nat) : Bytes → Option (Row × Bytes)
  | [] => none
  | low :: bytes =>
    if low = 127 then do
      let (packed, suffix) ← loadBytes 1 bytes
      let value ← back pos (packed / 4)
      finishArgument pos (packed % 4) value suffix
    else if argumentPrefix low then
      let kind := (low - 43) / 4
      let link := kind % 4
      if 4 ≤ kind then do
        let (value, suffix) ← loadBytes 2 bytes
        finishArgument pos link value suffix
      else if 7 ≤ pos then finishArgument pos link (pos - 7) bytes else none
    else none

private def compactArgumentPrefix (pos value link : Nat) : Bytes :=
  if pos < 7 ∨ value ≠ pos - 7 then
    if value < pos ∧ pos - value ≤ 63 then
      127 :: storeBytes 1 ((pos - value) * 4 + link)
    else (59 + link * 4) :: storeBytes 2 value
  else [43 + link * 4]

theorem compactArgument_packed_byte (gap link : Nat) (gapFits : gap ≤ 63) (linkFits : link ≤ 3) :
    ((gap <<< 2) ||| link) = gap * 4 + link ∧ ((gap <<< 2) ||| link) < 256 := by
  rw [← Nat.shiftLeft_add_eq_or_of_lt (by omega : link < 2^2), Nat.shiftLeft_eq]
  exact ⟨rfl, by omega⟩

def encodeCompactArgument (pos value next : Nat) : Bytes :=
  let link := argumentLink pos next
  compactArgumentPrefix pos value link ++ argumentLiteralNext link next

private theorem compactArgumentPrefix_recover (pos value link : Nat) (suffix : Bytes)
    (linkFits : link ≤ 3) (valueFits : value < 65536) :
    decodeCompactArgument pos (compactArgumentPrefix pos value link ++ suffix) =
      finishArgument pos link value suffix := by
  unfold compactArgumentPrefix
  split
  · split
    · rename_i nearby
      simp [decodeCompactArgument,
        loadBytes_storeBytes 1 _ _ (show (pos - value) * 4 + link < 256 by omega),
        show ((pos - value) * 4 + link) / 4 = pos - value by omega,
        show ((pos - value) * 4 + link) % 4 = link by omega, back_sub nearby.1]
    · have marked : argumentPrefix (59 + link * 4) := by unfold argumentPrefix; omega
      simp [decodeCompactArgument, marked, show 59 + link * 4 ≠ 127 by omega,
        show (59 + link * 4 - 43) / 4 = 4 + link by omega,
        show (4 + link) % 4 = link by omega, loadBytes_storeBytes 2 _ _ valueFits]
  · rename_i notLiteral
    have marked : argumentPrefix (43 + link * 4) := by unfold argumentPrefix; omega
    simp [decodeCompactArgument, marked, show 43 + link * 4 ≠ 127 by omega, show ¬4 ≤ link by omega,
      show 7 ≤ pos by omega, show pos - 7 = value by omega,
      Nat.mod_eq_of_lt (show link < 4 by omega)]

theorem compactArgument_roundTrip (pos value next : Nat) (suffix : Bytes)
    (valueFits : value < 65536) (nextFits : next < 65536) :
    decodeCompactArgument pos (encodeCompactArgument pos value next ++ suffix) =
      some (scalar 5 value next 0, suffix) := by
  rw [encodeCompactArgument, List.append_assoc,
    compactArgumentPrefix_recover _ _ _ _ (argumentLink_bounded pos next) valueFits]
  exact finishArgument_roundTrip pos value next suffix nextFits

/-- This is the writer selection for opcode 5 with four zero trailing fields.
Large literal links fall back to the generic row codec. -/
def encodeArgument (firstRow : Bool) (pos value next : Nat) : Option Bytes :=
  if value < 65536 ∧ next < 65536 then
    some (encodeCompactArgument pos value next)
  else if firstRow = false ∧ value < pos ∧ pos - value < 65536 ∧ argumentLink pos next < 3 then
    some (encodeArgDelta pos value (argumentLink pos next))
  else none

def decodeArgument (firstRow : Bool) (pos : Nat) (bytes : Bytes) : Option (Row × Bytes) :=
  if bytes.headD 0 = 195 then decodeDelta firstRow pos bytes
  else decodeCompactArgument pos bytes

private theorem compactArgument_notExtended (pos value next : Nat) (suffix : Bytes) :
    (encodeCompactArgument pos value next ++ suffix).headD 0 ≠ 195 := by
  have := argumentLink_bounded pos next
  unfold encodeCompactArgument compactArgumentPrefix
  split
  · split <;> simp <;> omega
  · simp; omega

theorem argument_roundTrip {firstRow : Bool} {pos value next : Nat} {bytes : Bytes}
    (written : encodeArgument firstRow pos value next = some bytes) (suffix : Bytes) :
    decodeArgument firstRow pos (bytes ++ suffix) = some (scalar 5 value next 0, suffix) := by
  unfold encodeArgument at written
  split at written
  · rename_i compact; cases written
    rw [decodeArgument, ite_eq_right (compactArgument_notExtended pos value next suffix)]
    exact compactArgument_roundTrip pos value next suffix compact.1 compact.2
  · split at written
    · rename_i extended
      obtain ⟨rfl, earlier, gap, linkFits⟩ := extended
      cases written
      have eq := argumentLink_reconstruct (by omega : argumentLink pos next ≠ 3)
      unfold argumentNext at eq
      simpa [decodeArgument, encodeArgDelta, encodeDelta, DeltaTag.byte, eq] using
        argDelta_roundTrip pos value (argumentLink pos next) suffix earlier gap (by omega)
    · simp at written

private theorem storeBytes_each_byte (width field : Nat) :
    (storeBytes width field).all (fun byte => byte < 256) = true := by
  induction width generalizing field with
  | zero => rfl
  | succ width ih =>
    simp [storeBytes, ih, Nat.mod_lt _ (by decide : 0 < 256)]

private theorem argumentPrefix_bounds (pos value link : Nat) (linkFits : link ≤ 3) :
    0 < (compactArgumentPrefix pos value link).length ∧
    (compactArgumentPrefix pos value link).length ≤ 3 ∧
    (compactArgumentPrefix pos value link).all (fun byte => byte < 256) = true := by
  unfold compactArgumentPrefix
  split
  · split <;> simp [storeBytes_each_byte, storeBytes_length, show 59 + link * 4 < 256 by omega]
  · simp [show 43 + link * 4 < 256 by omega]

theorem argument_wire_bounds {firstRow : Bool} {pos value next : Nat} {bytes : Bytes}
    (written : encodeArgument firstRow pos value next = some bytes) :
    0 < bytes.length ∧ bytes.length ≤ 5 ∧ bytes.all (fun byte => byte < 256) = true := by
  unfold encodeArgument at written
  split at written
  · cases written
    obtain ⟨posLen, prefixSize, prefixBytes⟩ :=
      argumentPrefix_bounds pos value _ (argumentLink_bounded pos next)
    have nextBounds : (argumentLiteralNext (argumentLink pos next) next).length ≤ 2 ∧
        (argumentLiteralNext (argumentLink pos next) next).all (fun byte => byte < 256) = true := by
      unfold argumentLiteralNext
      split <;> simp [storeBytes_each_byte, storeBytes_length]
    simp only [encodeCompactArgument, List.length_append, List.all_append, prefixBytes,
      nextBounds.2, Bool.and_self]
    exact ⟨by omega, by omega, trivial⟩
  · split at written
    · cases written
      simp [encodeArgDelta, encodeDelta, DeltaTag.byte, DeltaTag.widths, packPayload,
        storeBytes_each_byte, storeBytes_length]
    · simp at written

/-- Concrete witnesses for the previous-row, halfword literal, packed-near,
and extended branches. -/
theorem argument_wire_examples :
    encodeArgument false 21 14 35 = some [51] ∧
    encodeArgument true 0 0 7 = some [63, 0, 0] ∧
    encodeArgument false 70 56 91 = some [127, 59, 91, 0] ∧
    encodeArgument false 70000 65534 70007 = some [195, 1, 114, 17] ∧
    encodeArgument true 70000 65534 70007 = none := by
  decide

end Dewdrop.TapeSpecial
