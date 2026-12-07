import Dewdrop.TapeDispatch

/-!
The row selection in `runtime/driver/tape.dew`. Row data are the seven
words read by the writer, and position is a word offset from the start of
the tape. The result retains the exact bytes and the row count. The model
assumes allocated tape storage and well-bounded row offsets, independently
of the byte stream and without using its decoder to choose an encoding.
-/

namespace Dewdrop.TapeWriter

open TapeSpecial

/-- A tape field read by `raw_load32`. These bounds permit the standard
natural-number interpretation of comparisons and subtraction after guards. -/
structure Words32 (row : Row) : Prop where
  op : row.op < 2^32
  left : row.left < 2^32
  right : row.right < 2^32
  f3 : row.f3 < 2^32
  f4 : row.f4 < 2^32
  f5 : row.f5 < 2^32
  ty : row.ty < 2^32

/-- The worst-case cache reservation limits a valid tape to positions below
the U32 wrap point, even after adding the two-row step or a signed bias. -/
theorem reserved_tape_fits (rows start : Nat)
    (reserved : start + 3 + (31 * rows + 3) / 4 < 2^32) :
    7 * rows + 32768 < 2^32 := by omega

structure Position (first : Bool) (pos : Nat) : Prop where
  initial : first = true → pos = 0
  later : first = false → 7 ≤ pos
  room : pos + 14 < 2^32

theorem Position.ofReservation (ordinal rows start : Nat) (inside : ordinal < rows)
    (reserved : start + 3 + (31 * rows + 3) / 4 < 2^32) :
    Position (decide (ordinal = 0)) (7 * ordinal) := by
  have room := reserved_tape_fits rows start reserved
  constructor <;> simp <;> omega

/-- The values used by the two unscaled biased forms are tape links. -/
structure ValidRow (row : Row) : Prop extends Words32 row where
  jumpBias : row.op = 23 → row.right + 32768 < 2^32
  phiBias : row.op = 38 → row.left + 32768 < 2^32

theorem ValidRow.ofReservation (row : Row) (rows start : Nat) (words : Words32 row)
    (reserved : start + 3 + (31 * rows + 3) / 4 < 2^32)
    (jump : row.op = 23 → row.right < 7 * rows)
    (phi : row.op = 38 → row.left < 7 * rows) : ValidRow row := by
  have room := reserved_tape_fits rows start reserved
  exact ⟨words, fun h => by have := jump h; omega, fun h => by have := phi h; omega⟩

private def exact7 (word : Nat) : Prop := div7Magic word * 7 = word

private instance (word : Nat) : Decidable (exact7 word) := by unfold exact7; infer_instance

private theorem exact7_aligned (word : Nat) (exactDivision : exact7 word) : word % 7 = 0 := by
  unfold exact7 at exactDivision
  omega

private theorem bias_div_no_wrap (word : Nat) (fits : word < 2^32) :
    div7Magic word + 32768 < 2^32 := by unfold div7Magic; omega

/-- Equality with the scalar view follows from the three omitted zero words. -/
private theorem scalar_eq (row : Row) (zero3 : row.f3 = 0) (zero4 : row.f4 = 0)
    (zero5 : row.f5 = 0) : scalar row.op row.left row.right row.ty = row := by
  cases row
  simp_all [scalar]

private def Octets (bytes : Bytes) : Prop := ∀ byte ∈ bytes, byte < 256

private theorem octets_append {left right : Bytes} (a : Octets left) (b : Octets right) :
    Octets (left ++ right) :=
  fun _ h => (List.mem_append.mp h).elim (a _) (b _)

private theorem octets_cons {byte : Nat} {bytes : Bytes} (first : byte < 256) (rest : Octets bytes) :
    Octets (byte :: bytes) :=
  fun _ h => (List.mem_cons.mp h).elim (fun e => e ▸ first) (rest _)

private theorem store_budget (width word : Nat) :
    (TapePacking.storeBytes width word).length = width ∧ Octets (TapePacking.storeBytes width word) := by
  induction width generalizing word with
  | zero => simp [TapePacking.storeBytes, Octets]
  | succ width ih =>
    obtain ⟨size, octets⟩ := ih (word / 256)
    exact ⟨by simp [TapePacking.storeBytes, size],
      octets_cons (Nat.mod_lt _ (by decide)) octets⟩

private theorem payload_budget (widths fields : List Nat) :
    (packPayload widths fields).length ≤ widths.sum ∧ Octets (packPayload widths fields) := by
  induction widths generalizing fields with
  | nil => simp [packPayload, Octets]
  | cons width widths ih =>
    cases fields with
    | nil => simp [packPayload, Octets]
    | cons field fields =>
      obtain ⟨widthExact, headOctets⟩ := store_budget width field
      obtain ⟨restFits, restOctets⟩ := ih fields
      exact ⟨by simpa only [packPayload, List.length_append, List.sum_cons, widthExact] using
        Nat.add_le_add_left restFits width, octets_append headOctets restOctets⟩

private structure ByteBudget (bytes : Bytes) : Prop where
  positive : 0 < bytes.length
  bound : bytes.length ≤ 31
  octets : Octets bytes

private theorem delta_budget (tag : DeltaTag) (fields : List Nat) :
    ByteBudget (encodeDelta tag fields) := by
  obtain ⟨size, octets⟩ := payload_budget tag.widths fields
  have maxSize : tag.widths.sum ≤ 9 := by cases tag <;> decide
  have byte : tag.byte < 256 := by cases tag <;> decide
  exact ⟨by simp [encodeDelta], by simp [encodeDelta]; omega, octets_cons byte octets⟩

/-- These predicates/constructors are selected before any opcode-specific
encoding. The first word remains a special case in the outer writer. -/
private structure DeltaBytes (pos : Nat) (row : Row) where
  val : Bytes
  property : ∀ suffix, decodeDelta false pos (val ++ suffix) = some (row, suffix)
  budget : ByteBudget val

private abbrev deltaSome {pos : Nat} {row : Row} (bytes : Bytes)
    (property : ∀ suffix, decodeDelta false pos (bytes ++ suffix) = some (row, suffix))
    (budget : ByteBudget bytes := by apply delta_budget) : Option (DeltaBytes pos row) :=
  some ⟨bytes, property, budget⟩

private def saveMove (pos : Nat) (row : Row) (valid : ValidRow row)
    (posFits : pos < 2^32) (op : row.op = 36) : Option (DeltaBytes pos row) := by
  let d1 := pos - row.left
  let d2 := if row.right = 0 then 0 else row.right - pos
  let d3 := if row.f3 = 0 then 0 else pos - row.f3
  let d4 := pos - row.f4
  let d6 := pos - row.ty
  let q1 := div7Magic d1
  let q2 := div7Magic d2
  let q3 := div7Magic d3
  let q4 := div7Magic d4
  let q6 := div7Magic d6
  let qrow := div7Magic pos
  let q5 := div7Magic row.f5
  if zero : row.left = 0 ∧ row.right = 0 ∧ row.f3 = 0 ∧ row.f4 = 0 ∧ row.f5 = 0 ∧ row.ty = 0 then
    exact deltaSome (encodeDelta .zeroEdgeMove []) fun suffix => by
      have : row = emptyRow 36 := by cases row; simp_all [emptyRow, scalar]
      simpa [this] using (zeroPayloadDelta_roundTrips pos suffix).2.2
  else if links : row.left < pos ∧ row.f4 < pos ∧ row.ty < pos ∧
      (row.right = 0 ∨ pos < row.right) ∧ (row.f3 = 0 ∨ row.f3 < pos) then
    if fit : exact7 d1 ∧ exact7 d2 ∧ exact7 d3 ∧ exact7 d4 ∧ exact7 d6 ∧
        exact7 pos ∧ exact7 row.f5 ∧ 1 ≤ q1 ∧ q1 ≤ 65535 ∧ q2 ≤ 255 ∧ q3 ≤ 255 ∧
        1 ≤ q4 ∧ q4 ≤ 255 ∧ 1 ≤ q6 ∧ q6 ≤ 65535 ∧
        (row.f5 = 0 ∨ (qrow < q5 + 32768 ∧ q5 + 32768 - qrow ≤ 65535)) then
      obtain ⟨left, four, ty, right, three⟩ := links
      obtain ⟨exact1, exact2, exact3, exact4, exact6, _posAligned, exact5, _q1Pos, q1Fits,
        q2Fits, q3Fits, _q4Pos, q4Fits, _q6Pos, q6Fits, five⟩ := fit
      have rightAligned : row.right = 0 ∨
          (pos < row.right ∧ row.right < 2^32 ∧ (row.right - pos) % 7 = 0) :=
        right.imp_right fun after =>
          ⟨after, valid.right, by simpa [d2, show row.right ≠ 0 by omega] using exact7_aligned _ exact2⟩
      have threeAligned : row.f3 = 0 ∨ (row.f3 < pos ∧ (pos - row.f3) % 7 = 0) :=
        if z : row.f3 = 0 then .inl z
        else .inr ⟨three.resolve_left z, by simpa [d3, z] using exact7_aligned _ exact3⟩
      have fiveAligned : row.f5 = 0 ∨ (row.f5 < 2^32 ∧ row.f5 % 7 = 0 ∧
          div7Magic pos < div7Magic row.f5 + 32768) :=
        five.imp_right fun h => ⟨valid.f5, exact7_aligned _ exact5, h.1⟩
      have fiveFits : (if row.f5 = 0 then 0 else q5 + 32768 - qrow) < 65536 := by
        split
        · decide
        · exact Nat.lt_succ_of_le (five.resolve_left ‹row.f5 ≠ 0›).2
      have fields : moveFields pos row =
          [q1, q2, q3, q4, if row.f5 = 0 then 0 else q5 + 32768 - qrow, q6] := by
        unfold moveFields
        change [q1, (if row.right = 0 then 0 else div7Magic (row.right - pos)),
          (if row.f3 = 0 then 0 else div7Magic (pos - row.f3)), q4,
          (if row.f5 = 0 then 0 else (q5 + 32768) % 2^32 - qrow), q6] = _
        rw [Nat.mod_eq_of_lt (bias_div_no_wrap _ valid.f5)]
        by_cases zr : row.right = 0 <;> by_cases z3 : row.f3 = 0 <;>
          simp [q2, q3, d2, d3, zr, z3, q5, div7Magic]
      let mk (wide : Bool) (h1 : q1 < cond wide 65536 256)
          (h6 : q6 < cond wide 65536 256) : Option (DeltaBytes pos row) :=
        deltaSome (encodeMoveDelta wide pos row) (fun suffix =>
          moveDelta_roundTrip wide pos row suffix op posFits ⟨left, exact7_aligned _ exact1⟩
            rightAligned threeAligned ⟨four, exact7_aligned _ exact4⟩ fiveAligned
            ⟨ty, exact7_aligned _ exact6⟩
            (by rw [fields]; cases wide <;> exact ⟨h1, by omega, by omega, by omega, fiveFits, h6, trivial⟩))
      exact if narrow : q1 ≤ 255 ∧ q6 ≤ 255 then
        mk false (Nat.lt_succ_of_le narrow.1) (Nat.lt_succ_of_le narrow.2)
      else mk true (Nat.lt_succ_of_le q1Fits) (Nat.lt_succ_of_le q6Fits)
    else exact none
  else exact none

private def saveMovedEdge (pos : Nat) (row : Row) (valid : ValidRow row)
    (op : row.op = 23) (zero4 : row.f4 = 0) : Option (DeltaBytes pos row) := by
  let d3 := row.f3 - pos
  let d5 := row.f5 - row.f3
  let q3 := div7Magic d3
  let q5 := div7Magic d5
  let qrow := div7Magic pos
  let q2 := div7Magic row.right
  if accept : row.left ≤ 1 ∧ row.ty = 0 ∧ pos < row.f3 ∧ row.f3 ≤ row.f5 ∧
      exact7 d3 ∧ 1 ≤ q3 ∧ q3 ≤ 255 ∧ exact7 d5 ∧ q5 ≤ 255 ∧ exact7 pos ∧
      exact7 row.right ∧ qrow ≤ q2 + 32768 ∧ q2 + 32768 - qrow ≤ 65535 then
    obtain ⟨left, zeroTy, first, last, exact3, _q3Pos, q3Fits, exact5, q5Fits, _posAligned,
      exact2, bias, biasFits⟩ := accept
    exact deltaSome (encodeDelta .edgeMoves (edgeMovesFields pos row.left row.right row.f3 row.f5)) fun suffix => by
      have same : (⟨23, row.left, row.right, row.f3, 0, row.f5, 0⟩ : Row) = row := by
        cases row; simp_all
      rw [← same]
      refine edgeMovesDelta_roundTrip _ _ _ _ _ _ first last valid.f5 valid.right
        (exact7_aligned _ exact2) (exact7_aligned _ exact3) (exact7_aligned _ exact5) bias ?_
      have fields : edgeMovesFields pos row.left row.right row.f3 row.f5 =
          [row.left, q3, q5, q2 + 32768 - qrow] := by
        unfold edgeMovesFields
        change [row.left, q3, q5, (q2 + 32768) % 2^32 - qrow] = _
        rw [Nat.mod_eq_of_lt (bias_div_no_wrap _ valid.right)]
      rw [fields]
      exact ⟨by omega, by omega, by omega, by omega, trivial⟩
  else exact none

private def saveAlias (pos left : Nat) (posFits : pos < 2^32) :
    Option (DeltaBytes pos (scalar 3 left 0 1)) := by
  let gap := pos - left
  let q := div7Magic gap
  if base : left < pos ∧ exact7 gap ∧ 1 ≤ q then
    let mk (wide : Bool) (h : q < cond wide 65536 256) : Option (DeltaBytes pos (scalar 3 left 0 1)) :=
      deltaSome (encodeAliasDelta wide pos left) fun suffix =>
        aliasDelta_roundTrip wide pos left suffix posFits base.1 (exact7_aligned _ base.2.1)
          (by cases wide <;> exact h)
    exact if narrow : q ≤ 255 then mk false (Nat.lt_succ_of_le narrow)
      else if wide : q ≤ 65535 then mk true (Nat.lt_succ_of_le wide) else none
  else exact none

private def smallConstant (left : Nat) : Prop := 1 ≤ left ∧ left ≤ 10

private instance (left : Nat) : Decidable (smallConstant left) := by unfold smallConstant; infer_instance

private def saveConst (pos left ty : Nat) : Option (DeltaBytes pos (scalar 0 left 0 ty)) := by
  if zeroU32 : left = 0 ∧ ty = 1 then
    obtain ⟨rfl, rfl⟩ := zeroU32
    exact deltaSome (encodeDelta .constZeroU32 []) fun suffix => (zeroPayloadDelta_roundTrips pos suffix).1
  else if zeroBool : left = 0 ∧ ty = 5 then
    obtain ⟨rfl, rfl⟩ := zeroBool
    exact deltaSome (encodeDelta .constZeroBool []) fun suffix => (zeroPayloadDelta_roundTrips pos suffix).2.1
  else if byte : left ≤ 255 ∧ ty ≤ 255 ∧ ¬ (ty = 1 ∧ smallConstant left) then
    exact deltaSome (encodeDelta .constByte [left, ty]) fun suffix =>
      byteConstantDelta_roundTrip pos left ty suffix (by omega) (by omega)
  else if word : left ≤ 65535 ∧ ty = 1 ∧ ¬smallConstant left then
    rw [word.2.1]
    exact deltaSome (encodeDelta .constU16 [left]) fun suffix =>
      halfwordConstantDelta_roundTrip pos left suffix (by omega)
  else exact none

private def saveCall (pos entry args ty : Nat) (runtime : Bool) (enough : 7 ≤ pos) :
    Option (DeltaBytes pos (scalar (if runtime then 28 else 4) entry args ty)) := by
  if sized : entry ≤ (if runtime then 255 else 65535) ∧ ty ≤ 255 then
    if previous : args = pos - 7 then
      exact deltaSome (encodeCallDelta (if runtime then .runtimePrev else .callPrev) pos entry args ty)
        (fun suffix => by
          cases runtime
          · exact callDelta_roundTrip .callPrev _ _ _ _ suffix (.inl ⟨.inl rfl, enough, previous⟩)
              ⟨by simp at sized; omega, by omega, trivial⟩
          · exact callDelta_roundTrip .runtimePrev _ _ _ _ suffix (.inl ⟨.inr rfl, enough, previous⟩)
              ⟨by simp at sized; omega, by omega, trivial⟩)
        (by cases runtime <;> apply delta_budget)
    else if null : runtime = false ∧ args = 0 then
      obtain ⟨rfl, missing⟩ := null
      exact deltaSome (encodeCallDelta .callNone pos entry args ty) fun suffix =>
        callDelta_roundTrip .callNone _ _ _ _ suffix (.inr (.inl ⟨rfl, missing⟩))
          ⟨by simp at sized; omega, by omega, trivial⟩
    else if near : args < pos ∧ pos - args ≤ 255 then
      exact deltaSome (encodeCallDelta (if runtime then .runtimeNear else .callNear) pos entry args ty)
        (fun suffix => by
          cases runtime
          · exact callDelta_roundTrip .callNear _ _ _ _ suffix (.inr (.inr ⟨.inl rfl, near.1⟩))
              ⟨by simp at sized; omega, by omega, by omega, trivial⟩
          · exact callDelta_roundTrip .runtimeNear _ _ _ _ suffix (.inr (.inr ⟨.inr rfl, near.1⟩))
              ⟨by simp at sized; omega, by omega, by omega, trivial⟩)
        (by cases runtime <;> apply delta_budget)
    else exact none
  else exact none

private def saveBranch (pos cond yes no : Nat) (yesFits : yes < 2^32) (noFits : no < 2^32) :
    Option (DeltaBytes pos (scalar 22 cond yes no)) := by
  if base : cond < pos ∧ pos - cond ≤ 255 ∧ pos < yes ∧ pos < no then
    if narrow : yes - pos ≤ 255 ∧ no - pos ≤ 255 then
      exact deltaSome (encodeBranchDelta .branch8 pos cond yes no) fun suffix =>
        branchDelta_roundTrip .branch8 pos cond yes no suffix (.inl rfl)
          base.1 base.2.2.1 base.2.2.2 yesFits noFits ⟨by omega, by omega, by omega, trivial⟩
    else if wide : yes - pos ≤ 65535 ∧ no - pos ≤ 65535 then
      exact deltaSome (encodeBranchDelta .branch16 pos cond yes no) fun suffix =>
        branchDelta_roundTrip .branch16 pos cond yes no suffix (.inr (.inl rfl))
          base.1 base.2.2.1 base.2.2.2 yesFits noFits ⟨by omega, by omega, by omega, trivial⟩
    else exact none
  else exact none

private def saveEdge (pos left right ty : Nat)
    (rightFits : right < 2^32) (tyFits : ty < 2^32) (rightBias : right + 32768 < 2^32) :
    Option (DeltaBytes pos (scalar 23 left right ty)) := by
  if jump : left ≤ 1 ∧ ty = 0 ∧ pos ≤ right + 32768 ∧ right + 32768 - pos ≤ 65535 then
    rw [jump.2.1]
    exact deltaSome (encodeEdgeJumpDelta pos left right) fun suffix =>
      edgeJumpDelta_roundTrip pos left right suffix jump.1 rightBias jump.2.2.1 (by omega)
  else if phi : left < pos ∧ pos - left ≤ 255 ∧ pos < right ∧ right - pos ≤ 255 ∧
      pos < ty ∧ ty - pos ≤ 255 then
    exact deltaSome (encodeBranchDelta .edgePhi pos left right ty) fun suffix =>
      branchDelta_roundTrip .edgePhi pos left right ty suffix (.inr (.inr rfl))
        phi.1 phi.2.2.1 phi.2.2.2.2.1 rightFits tyFits ⟨by omega, by omega, by omega, trivial⟩
  else exact none

private def saveMutablePhi (pos left right ty : Nat) (leftBias : left + 32768 < 2^32) :
    Option (DeltaBytes pos (scalar 38 left right ty)) := by
  if fits : right < pos ∧ pos - right ≤ 255 ∧
      (left = 0 ∨ (pos < left + 32768 ∧ left + 32768 - pos ≤ 65535)) ∧ ty ≤ 255 then
    exact deltaSome (encodeMutablePhiDelta pos left right ty) fun suffix =>
      mutablePhiDelta_roundTrip pos left right ty suffix fits.1 (by omega) (by omega)
        (fits.2.2.1.imp_right fun h => ⟨leftBias, h.1, by omega⟩)
  else exact none

private def savePhi (pos left right ty : Nat) : Option (DeltaBytes pos (scalar 24 left right ty)) := by
  if fits : left < pos ∧ pos - left ≤ 255 ∧ right < pos ∧ pos - right ≤ 255 ∧ ty ≤ 255 then
    exact deltaSome (encodePhiDelta pos left right ty) fun suffix =>
      phiDelta_roundTrip pos left right ty suffix fits.1 fits.2.2.1 ⟨by omega, by omega, by omega, trivial⟩
  else exact none

private def saveBinary (pos op left right ty : Nat) (posFits : pos < 2^32) :
    Option (DeltaBytes pos (scalar op left right ty)) := by
  let dl := pos - left
  let dr := pos - right
  let ql := div7Magic dl
  let qr := div7Magic dr
  if opcode : 65 ≤ op ∧ op ≤ 255 ∧ left < pos ∧ right < pos ∧ ty ≤ 255 then
    if exactDiv : exact7 dl ∧ exact7 dr ∧ 1 ≤ ql ∧ 1 ≤ qr then
      let emit (tag : DeltaTag)
          (chosen : (tag = .binU32 ∧ ty = 1) ∨ (tag = .binBool ∧ ty = 5) ∨
            tag = .binTy ∨ tag = .bin16Ty)
          (fits : Fits tag.widths (if tag = .binU32 ∨ tag = .binBool then
            [op, ql, qr] else [op, ql, qr, ty])) : Option (DeltaBytes pos (scalar op left right ty)) :=
        deltaSome (encodeBinaryDelta tag pos op left right ty) fun suffix =>
          binaryDelta_roundTrip tag pos op left right ty suffix posFits opcode.2.2.1 opcode.2.2.2.1
            (exact7_aligned _ exactDiv.1) (exact7_aligned _ exactDiv.2.1) chosen fits
      if narrow : ql ≤ 255 ∧ qr ≤ 255 ∧ ¬ (op = 106 ∧ ty = 1 ∧ dl ≤ 255 ∧ dr ≤ 255) then
        if typeU32 : ty = 1 then
          exact emit .binU32 (.inl ⟨rfl, typeU32⟩) ⟨by omega, by omega, by omega, trivial⟩
        else if typeBool : ty = 5 then
          exact emit .binBool (.inr (.inl ⟨rfl, typeBool⟩)) ⟨by omega, by omega, by omega, trivial⟩
        else
          exact emit .binTy (.inr (.inr (.inl rfl))) ⟨by omega, by omega, by omega, by omega, trivial⟩
      else if wide : ql ≤ 65535 ∧ qr ≤ 65535 ∧ (255 < ql ∨ 255 < qr) ∧
          ¬(op = 106 ∧ ty = 1 ∧ left ≤ 65535 ∧ right ≤ 65535) then
        exact emit .bin16Ty (.inr (.inr (.inr rfl))) ⟨by omega, by omega, by omega, by omega, trivial⟩
      else exact none
    else exact none
  else exact none

private def saveDeltaScalar (pos op left right ty : Nat) (valid : ValidRow (scalar op left right ty))
    (enough : 7 ≤ pos) (posFits : pos < 2^32) : Option (DeltaBytes pos (scalar op left right ty)) := by
  if alias : op = 3 ∧ right = 0 ∧ ty = 1 ∧ left < pos then
    rw [alias.1, alias.2.1, alias.2.2.1]; exact saveAlias pos left posFits
  else if constant : op = 0 ∧ right = 0 then
    rw [constant.1, constant.2]; exact saveConst pos left ty
  else if runtime : op = 28 then
    rw [runtime]; exact saveCall pos left right ty true enough
  else if call : op = 4 then
    rw [call]; exact saveCall pos left right ty false enough
  else if branch : op = 22 then
    rw [branch]; exact saveBranch pos left right ty valid.right valid.ty
  else if edge : op = 23 then
    rw [edge]; exact saveEdge pos left right ty valid.right valid.ty (valid.jumpBias edge)
  else if mutablePhi : op = 38 then
    rw [mutablePhi]; exact saveMutablePhi pos left right ty (valid.phiBias mutablePhi)
  else if phi : op = 24 then
    rw [phi]; exact savePhi pos left right ty
  else exact saveBinary pos op left right ty posFits

/-- The caller has applied the eligible-opcode precheck around
`save_delta_row`; this helper models its remaining decisions. -/
private def saveDeltaRow (pos : Nat) (row : Row) (valid : ValidRow row)
    (enough : 7 ≤ pos) (posFits : pos < 2^32) : Option (DeltaBytes pos row) := by
  if move : row.op = 36 then
    exact saveMove pos row valid posFits move
  else if zero4 : row.f4 = 0 then
    if zero : row.f3 = 0 ∧ row.f5 = 0 then
      cases row; simp only at zero4 zero; obtain ⟨rfl, rfl⟩ := zero; subst zero4
      exact saveDeltaScalar pos _ _ _ _ valid enough posFits
    else if movedEdge : row.op = 23 then
      exact saveMovedEdge pos row valid movedEdge zero4
    else exact none
  else exact none

private def arithmeticDeltaOpcode (op : Nat) : Prop :=
  op = 0 ∨ op = 3 ∨ op = 4 ∨ (22 ≤ op ∧ op ≤ 24) ∨ op = 28 ∨ op = 36 ∨ op = 38 ∨
    (65 ≤ op ∧ op ≤ 255)

private instance (op : Nat) : Decidable (arithmeticDeltaOpcode op) := by
  unfold arithmeticDeltaOpcode
  infer_instance

private def droppedTag : Nat → Option Nat
  | 2 => some 0
  | 37 => some 1
  | 39 => some 2
  | 45 => some 3
  | 57 => some 35
  | 58 => some 39
  | _ => none

/-- Some optimizer bookkeeping opcodes carry no retained payload. Opcode
59 shares the same normalization, with its repetition count encoded. -/
def canonicalRow (first : Bool) (row : Row) : Row :=
  if first = false ∧ ((droppedTag row.op).isSome = true ∨ row.op = 59) then emptyRow row.op
  else row

def canonicalRows : Bool → List Row → List Row
  | _, [] => []
  | first, head :: tail => canonicalRow first head :: canonicalRows false tail

theorem canonicalRows_false (rows : List Row) :
    canonicalRows false rows = rows.map (canonicalRow false) := by
  induction rows with
  | nil => rfl
  | cons head tail ih => simp [canonicalRows, ih]

private theorem droppedTag_decodes (op tag : Nat) (written : droppedTag op = some tag)
    (suffix : Bytes) : decodeMarker (tag :: suffix) = some (emptyRow op, suffix) := by
  fun_cases droppedTag op <;> simp_all [droppedTag] <;> subst tag <;> rfl

private theorem droppedTag_octet (op tag : Nat) (written : droppedTag op = some tag) :
    tag < 256 := by
  fun_cases droppedTag op <;> simp_all [droppedTag] <;> subst tag <;> decide

private theorem canonicalRow_ordinary (first : Bool) (row : Row)
    (keep : first = true ∨ (droppedTag row.op).isSome = false)
    (planner : first = true ∨ row.op ≠ 59) : canonicalRow first row = row := by
  cases first <;> simp_all [canonicalRow]

theorem canonicalRow_false_of_kept {row : Row}
    (kept : [2, 37, 39, 45, 57, 58, 59].contains row.op = false) :
    canonicalRow false row = row := by
  have notDropped : (droppedTag row.op).isSome = false := by
    generalize row.op = code at kept ⊢
    fun_cases droppedTag code <;> simp_all
  exact canonicalRow_ordinary false row (.inr notDropped) (.inr fun eq => by simp [eq] at kept)

/-- The widths packed by the common scalar shortcut are a specialization
of the generic width tag and little-endian field sequence. -/
private def genericBytes (first : Bool) (row : Row) : Bytes :=
  let packed := TapePacking.packFields (TapeDispatch.wordsOfRow row)
  TapePacking.encodeGenericTag first packed.1 ++ packed.2

private theorem rowOfWords_exact (row : Row) (fits : Words32 row) :
    TapeDispatch.rowOfWords (TapeDispatch.wordsOfRow row) = row := by
  cases row; cases fits
  simp [TapeDispatch.rowOfWords, TapeDispatch.wordsOfRow,
    UInt32.toNat_ofNat', Nat.mod_eq_of_lt, *]

private theorem kind_fits (word : UInt32) : TapePacking.fieldKind word < 4 := by
  unfold TapePacking.fieldKind
  split <;> try decide
  split <;> try decide
  split <;> decide

private theorem fieldKind_byte (word : Nat) (fits : word ≤ 255) :
    TapePacking.fieldKind (UInt32.ofNat word) = if word = 0 then 0 else 1 := by
  simp [TapePacking.fieldKind, UInt32.toNat_ofNat_of_lt' (show word < 2^32 by omega), fits]

private theorem commonTag_exact (first : Bool) (a b : Nat) (fitA : a < 4) (fitB : b < 4)
    (ty : Nat) (byteTy : ty ≤ 1) :
    TapePacking.encodeGenericTag first (1 + 4 * a + 16 * b + 4096 * ty) =
      (if ty = 0 then [129 + 4 * a + 16 * b, 0] else [5 + 4 * a + 16 * b]) := by
  rcases (by omega : a = 0 ∨ a = 1 ∨ a = 2 ∨ a = 3) with rfl | rfl | rfl | rfl <;>
    rcases (by omega : b = 0 ∨ b = 1 ∨ b = 2 ∨ b = 3) with rfl | rfl | rfl | rfl <;>
    rcases (by omega : ty = 0 ∨ ty = 1) with rfl | rfl <;> cases first <;> decide

private def commonScalarBytes (op left right ty : Nat) : Bytes :=
  let a := TapePacking.fieldKind (UInt32.ofNat left)
  let b := TapePacking.fieldKind (UInt32.ofNat right)
  (if ty = 0 then [129 + 4 * a + 16 * b, 0] else [5 + 4 * a + 16 * b]) ++
    [op] ++ TapePacking.storeBytes (TapePacking.fieldWidth a) left ++
    TapePacking.storeBytes (TapePacking.fieldWidth b) right ++ (if ty = 0 then [] else [ty])

private theorem commonScalar_exact (first : Bool) (op left right ty : Nat)
    (opcode : 0 < op) (opByte : op ≤ 255) (tyByte : ty ≤ 255)
    (leftFits : left < 2^32) (rightFits : right < 2^32) :
    commonScalarBytes op left right ty = genericBytes first (scalar op left right ty) := by
  let a := TapePacking.fieldKind (UInt32.ofNat left)
  let b := TapePacking.fieldKind (UInt32.ofNat right)
  have opKind : TapePacking.fieldKind (UInt32.ofNat op) = 1 := by
    simp [fieldKind_byte _ opByte, show op ≠ 0 by omega]
  have widths :
      (TapePacking.packFields (TapeDispatch.wordsOfRow (scalar op left right ty))).1 =
      1 + 4 * a + 16 * b + 4096 * (if ty = 0 then 0 else 1) := by
    simp only [TapeDispatch.wordsOfRow, scalar, TapePacking.packFields, opKind, fieldKind_byte _ tyByte]
    change 1 + 4 * (a + 4 * (b + 4 * (0 + 4 * (0 + 4 * (0 + 4 * ((if ty = 0 then 0 else 1) + 4 * 0)))))) = _
    omega
  have payload :
      (TapePacking.packFields (TapeDispatch.wordsOfRow (scalar op left right ty))).2 =
      [op] ++ TapePacking.storeBytes (TapePacking.fieldWidth a) left ++
      TapePacking.storeBytes (TapePacking.fieldWidth b) right ++ (if ty = 0 then [] else [ty]) := by
    by_cases zero : ty = 0 <;>
      simp [TapeDispatch.wordsOfRow, scalar, TapePacking.packFields, opKind, fieldKind_byte _ tyByte,
        (show TapePacking.fieldKind 0 = 0 from rfl),
        UInt32.toNat_ofNat_of_lt' leftFits, UInt32.toNat_ofNat_of_lt' rightFits,
        UInt32.toNat_ofNat_of_lt' (show op < 2^32 by omega),
        UInt32.toNat_ofNat_of_lt' (show ty < 2^32 by omega),
        Nat.mod_eq_of_lt (show op < 256 by omega), Nat.mod_eq_of_lt (show ty < 256 by omega),
        TapePacking.fieldWidth, TapePacking.storeBytes, zero, a, b, List.append_assoc]
  unfold commonScalarBytes genericBytes
  dsimp only
  rw [widths, payload, commonTag_exact first a b (kind_fits _) (kind_fits _) _ (by split <;> decide)]
  by_cases zero : ty = 0 <;> simp [zero, a, b, List.append_assoc]

private theorem generic_decodes (first : Bool) (pos remaining : Nat) (row : Row) (fits : Words32 row)
    (suffix : Bytes) (room : remaining > 0) :
    TapeDispatch.decodeChunk first pos remaining (genericBytes first row ++ suffix) =
      some ([row], suffix) := by
  unfold genericBytes
  simpa only [List.append_assoc, rowOfWords_exact row fits] using
    TapeDispatch.genericRow_roundTrip first pos remaining (TapeDispatch.wordsOfRow row) suffix rfl room

private theorem fields_budget (words : List UInt32) :
    (TapePacking.packFields words).1 < 4 ^ words.length ∧
    (TapePacking.packFields words).2.length ≤ 4 * words.length ∧
    Octets (TapePacking.packFields words).2 := by
  induction words with
  | nil => simp [TapePacking.packFields, Octets]
  | cons word words ih =>
    have kind := kind_fits word
    have width : TapePacking.fieldWidth (TapePacking.fieldKind word) ≤ 4 := by
      unfold TapePacking.fieldWidth; split <;> omega
    obtain ⟨widthExact, fieldBytes⟩ :=
      store_budget (TapePacking.fieldWidth (TapePacking.fieldKind word)) word.toNat
    obtain ⟨tagFits, size, bytes⟩ := ih
    simp only [TapePacking.packFields, List.length_cons, Nat.pow_succ, List.length_append, widthExact]
    exact ⟨by omega, by omega, octets_append fieldBytes bytes⟩

private theorem generic_tag_budget (first : Bool) (tag : Nat) (fits : tag < 16384) :
    0 < (TapePacking.encodeGenericTag first tag).length ∧
    (TapePacking.encodeGenericTag first tag).length ≤ 3 ∧
    Octets (TapePacking.encodeGenericTag first tag) := by
  by_cases short : TapePacking.shortTag tag
  · simp [TapePacking.encodeGenericTag, short, Octets]; have := short.1; omega
  · by_cases wide : first = false ∧ tag % 4 = 3 <;>
      simp [TapePacking.encodeGenericTag, short, wide, Octets,
        show tag % 128 + 128 < 256 by omega, show tag / 128 < 256 by omega]

private theorem generic_budget (first : Bool) (row : Row) : ByteBudget (genericBytes first row) := by
  obtain ⟨tagFits, size, bytes⟩ := fields_budget (TapeDispatch.wordsOfRow row)
  have length : (TapeDispatch.wordsOfRow row).length = 7 := rfl
  rw [length] at tagFits size
  obtain ⟨positive, width, octets⟩ := generic_tag_budget first _ tagFits
  exact ⟨by simp [genericBytes]; omega, by simp [genericBytes]; omega, octets_append octets bytes⟩

private theorem single_budget (tag : Nat) (fits : tag < 256) : ByteBudget [tag] :=
  ⟨by simp, by simp, by simpa [Octets] using fits⟩

private theorem payload_only_budget (tag : Nat) (widths fields : List Nat)
    (fits : tag < 256) (space : widths.sum ≤ 30) : ByteBudget (tag :: packPayload widths fields) := by
  obtain ⟨size, bytes⟩ := payload_budget widths fields
  exact ⟨by simp, by simp; omega, octets_cons fits bytes⟩

structure Written (first : Bool) (pos : Nat) (head : Row) (tail : List Row) where
  bytes : Bytes
  count : Nat
  positive : 0 < count
  available : count ≤ (head :: tail).length
  decodes : ∀ suffix,
    TapeDispatch.decodeChunk first pos (head :: tail).length (bytes ++ suffix) =
      some (canonicalRows first ((head :: tail).take count), suffix)
  bytesPositive : 0 < bytes.length
  rowDensity : count ≤ 85 * bytes.length
  byteBound : bytes.length ≤ 31 * count
  octets : ∀ byte ∈ bytes, byte < 256

theorem canonicalRows_length (first : Bool) (rows : List Row) :
    (canonicalRows first rows).length = rows.length := by
  induction rows generalizing first with
  | nil => rfl
  | cons head tail ih => simp [canonicalRows, ih]

theorem Written.progress {first : Bool} {pos : Nat} {head : Row} {tail : List Row}
    (written : Written first pos head tail) :
    (canonicalRows first ((head :: tail).take written.count)).length = written.count ∧
    ((head :: tail).drop written.count).length < (head :: tail).length := by
  rw [canonicalRows_length, List.length_take, Nat.min_eq_left written.available, List.length_drop]
  exact ⟨rfl, by have := written.positive; simp; omega⟩

private def one (first : Bool) (pos : Nat) (head : Row) (tail : List Row) (bytes : Bytes) (output : Row)
    (canonical : canonicalRow first head = output)
    (decodes : ∀ suffix, TapeDispatch.decodeChunk first pos (head :: tail).length (bytes ++ suffix) =
      some ([output], suffix)) (budget : ByteBudget bytes) : Written first pos head tail :=
  ⟨bytes, 1, by decide, by simp, by simpa [canonicalRows, canonical] using decodes,
    budget.positive, by have := budget.positive; omega, by simpa using budget.bound, budget.octets⟩

private theorem run_canonical_each (kind : RunKind) (row : Row)
    (hit : kind.matches row = true) (first : Bool)
    (planner : kind = .plannerBarrier → first = false) :
    canonicalRow first row = kind.row := by
  cases kind with
  | tombstone =>
    have same : row = RunKind.tombstone.row := of_decide_eq_true hit
    subst row
    cases first <;> simp [canonicalRow, RunKind.row, emptyRow, scalar, droppedTag]
  | plannerBarrier =>
    have op : row.op = 59 := by simpa [RunKind.matches] using hit
    simp [canonicalRow, planner rfl, op, RunKind.row]

private theorem run_canonical (kind : RunKind) (rows : List Row)
    (hit : rows.all kind.matches = true) (first : Bool)
    (planner : kind = .plannerBarrier → first = false) :
    canonicalRows first rows = List.replicate rows.length kind.row := by
  induction rows generalizing first with
  | nil => rfl
  | cons head tail ih =>
    simp only [List.all_cons, Bool.and_eq_true] at hit
    simp [canonicalRows, run_canonical_each kind head hit.1 first planner,
      ih hit.2 false (fun _ => rfl), List.replicate_succ]

private def writeRun (first : Bool) (pos : Nat) (head : Row) (tail : List Row) (kind : RunKind)
    (matched : kind.matches head = true) (planner : kind = .plannerBarrier → first = false) :
    Written first pos head tail := by
  let count := (scanRun kind 255 (head :: tail)).1
  have positive : 0 < count := by simp [count, scanRun, matched]
  have exactScan : count ≤ 255 ∧ ((head :: tail).take count).length = count ∧
      ((head :: tail).take count).all kind.matches = true :=
    let ⟨bound, _, length, all⟩ := scanRun_exact kind 255 (head :: tail)
    ⟨bound, length, all⟩
  have room : count ≤ (head :: tail).length := by rw [← exactScan.2.1, List.length_take]; omega
  have size := run_encoded_size kind count
  exact ⟨encodeRun kind count, count, positive, room,
    fun suffix => by
      rw [run_canonical kind _ exactScan.2.2 first planner, exactScan.2.1]
      exact TapeDispatch.decodeChunk_run kind count first pos _ suffix positive (by omega) room,
    by rw [size]; split <;> decide, by rw [size]; split <;> omega, by rw [size]; split <;> omega,
    by have octet := Nat.mod_lt count (by decide : 0 < 256)
       by_cases single : count = 1 <;> cases kind <;> simp [encodeRun, single, octet]⟩

private def writeArgument (first : Bool) (pos : Nat) (head : Row) (tail : List Row)
    (keep : first = true ∨ (droppedTag head.op).isSome = false) : Option (Written first pos head tail) := by
  if arg : head.op = 5 ∧ head.f3 = 0 ∧ head.f4 = 0 ∧ head.f5 = 0 ∧ head.ty = 0 then
    match h : encodeArgument first pos head.left head.right with
    | none => exact none
    | some bytes =>
      have same := scalar_eq head arg.2.1 arg.2.2.1 arg.2.2.2.1
      rw [arg.1, arg.2.2.2.2] at same
      obtain ⟨positive, bounded, octets⟩ := argument_wire_bounds h
      exact some (one first pos head tail bytes (scalar 5 head.left head.right 0)
        ((canonicalRow_ordinary _ _ keep (.inr (by omega))).trans same.symm)
        (fun suffix => TapeDispatch.argument_roundTrip h suffix (by simp))
        ⟨positive, by omega, fun byte member => of_decide_eq_true (List.all_eq_true.mp octets byte member)⟩)
  else exact none

private def writeDelta (first : Bool) (pos : Nat) (head : Row) (tail : List Row)
    (offset : Position first pos) (valid : ValidRow head)
    (keep : first = true ∨ (droppedTag head.op).isSome = false) : Option (Written first pos head tail) := by
  if tryDelta : first = false ∧ arithmeticDeltaOpcode head.op then
    have room := offset.room
    match saveDeltaRow pos head valid (offset.later tryDelta.1) (by omega) with
    | none => exact none
    | some written =>
      have notPlanner : head.op ≠ 59 := by
        have := tryDelta.2; unfold arithmeticDeltaOpcode at this; omega
      exact some (one first pos head tail written.val head
        (canonicalRow_ordinary _ _ keep (.inr notPlanner))
        (fun suffix => by rw [tryDelta.1]; exact TapeDispatch.decodeChunk_delta (written.property suffix) (by simp))
        written.budget)
  else exact none

private def writeSmall (first : Bool) (pos : Nat) (head : Row) (tail : List Row)
    (keep : first = true ∨ (droppedTag head.op).isSome = false) : Option (Written first pos head tail) := by
  if fields : head.f3 = 0 ∧ head.f4 = 0 ∧ head.f5 = 0 then
    have same := scalar_eq head fields.1 fields.2.1 fields.2.2
    have short (bytes : Bytes) (output : Row) (same : output = head) (notPlanner : head.op ≠ 59)
        (decodes : ∀ suffix, decodeSmall pos (bytes ++ suffix) = some (output, suffix))
        (budget : ByteBudget bytes) :
        Option (Written first pos head tail) :=
      some (one first pos head tail bytes output
        ((canonicalRow_ordinary _ _ keep (.inr notPlanner)).trans same.symm)
        (fun suffix => TapeDispatch.decodeChunk_small (decodes suffix) (by simp)) budget)
    if const : head.op = 0 ∧ head.ty = 1 ∧ head.right = 0 ∧ smallConstant head.left then
      exact short (encodeSmallConst head.left) (scalar 0 head.left 0 1)
        (by simpa only [const.1, const.2.1, const.2.2.1] using same) (by omega)
        (fun suffix => smallConst_roundTrip head.left pos suffix const.2.2.2.1 const.2.2.2.2)
        (single_budget _ (by have := const.2.2.2.2; change 75 + (head.left - 1) * 4 < 256; omega))
    else if alias : head.op = 3 ∧ head.ty ≤ 255 ∧ head.right = 0 ∧ head.left < pos ∧
        pos - head.left ≤ 255 then
      exact short (encodeSmallAlias pos head.left head.ty) (scalar 3 head.left 0 head.ty)
        (by simpa only [alias.1, alias.2.2.1] using same) (by omega)
        (fun suffix => smallAlias_roundTrip pos head.left head.ty suffix alias.2.2.2.1
          (by omega) (by omega)) (by apply payload_only_budget <;> decide)
    else if add : head.op = 106 ∧ head.ty = 1 then
      have result : scalar 106 head.left head.right 1 = head := by
        simpa only [add.1, add.2] using same
      if delta : head.left < pos ∧ head.right < pos ∧
          pos - head.left ≤ 255 ∧ pos - head.right ≤ 255 then
        exact short (encodeSmallAddDelta pos head.left head.right) _ result (by omega)
          (fun suffix => smallAddDelta_roundTrip pos head.left head.right suffix delta.1 delta.2.1
            (by omega) (by omega)) (by apply payload_only_budget <;> decide)
      else if literal : head.left ≤ 65535 ∧ head.right ≤ 65535 ∧
          (255 < head.left ∨ 255 < head.right) then
        exact short (encodeSmallAddLiteral head.left head.right) _ result (by omega)
          (fun suffix => smallAddLiteral_roundTrip pos head.left head.right suffix
            (by omega) (by omega)) (by apply payload_only_budget <;> decide)
      else exact none
    else exact none
  else exact none

private def writeMarker (first : Bool) (pos : Nat) (head : Row) (tail : List Row)
    (keep : first = true ∨ (droppedTag head.op).isSome = false) : Option (Written first pos head tail) := by
  if shared : head.left = 0 ∧ head.right = 0 ∧ head.f4 = 0 ∧ head.f5 = 0 ∧ head.ty = 0 then
    have blockRow : block head.op head.f3 = head := by
      cases head
      simp_all [block]
    have marker (tag : Nat) (output : Row) (equal : output = head) (notPlanner : head.op ≠ 59)
        (decodes : ∀ suffix, decodeMarker (tag :: suffix) = some (output, suffix)) (octet : tag < 256) :
        Option (Written first pos head tail) :=
      some (one first pos head tail [tag] output
        ((canonicalRow_ordinary _ _ keep (.inr notPlanner)).trans equal.symm)
        (fun suffix => TapeDispatch.decodeChunk_marker (decodes suffix) (by simp)) (single_budget tag octet))
    if control : head.op = 21 ∧ head.f3 ≤ 2 then
      exact marker (7 + head.f3 * 4) (block 21 head.f3)
        (by simpa only [control.1] using blockRow) (by omega)
        (fun suffix => blockMarker_roundTrip head.f3 suffix control.2) (by omega)
    else if barrier : head.op = 27 ∧ head.f3 = 1 then
      exact marker 31 (block 27 1) (by simpa only [barrier.1, barrier.2] using blockRow)
        (by omega) (fun _ => rfl) (by decide)
    else if dead : head.op = 46 ∧ head.f3 = 0 then
      exact marker 19 (emptyRow 46) (by change block 46 0 = head; simpa only [dead.1, dead.2] using blockRow)
        (by omega) (fun _ => rfl) (by decide)
    else exact none
  else exact none

/-- Select the exact production encoding and its consumed source prefix.
The reader round trip is a proof field that is erased from the executable
selection. The only lossy rows are the explicitly discarded payloads. -/
def writeChunk (first : Bool) (pos : Nat) (head : Row) (tail : List Row)
    (offset : Position first pos) (valid : ValidRow head) : Written first pos head tail := by
  if dropped : first = false ∧ (droppedTag head.op).isSome = true then
    match h : droppedTag head.op with
    | none => exact False.elim (by simp [h] at dropped)
    | some tag =>
      refine one first pos head tail [tag] (emptyRow head.op) ?_ ?_ (single_budget tag (droppedTag_octet _ _ h))
      · simp [canonicalRow, dropped.1, dropped.2]
      · intro suffix
        exact TapeDispatch.decodeChunk_marker (droppedTag_decodes _ _ h suffix) (by simp)
  else
    have keep : first = true ∨ (droppedTag head.op).isSome = false := by
      cases first <;> simp_all
    match (writeArgument first pos head tail keep).orElse (fun _ =>
        (writeDelta first pos head tail offset valid keep).orElse (fun _ =>
          (writeSmall first pos head tail keep).orElse (fun _ =>
            writeMarker first pos head tail keep))) with
    | some written => exact written
    | none =>
      if planner : first = false ∧ head.op = 59 then
        exact writeRun first pos head tail .plannerBarrier
          (by simp [RunKind.matches, planner.2]) (fun _ => planner.1)
      else if tombstone : head = emptyRow 27 then
        exact writeRun first pos head tail .tombstone
          (by simp [RunKind.matches, RunKind.row, tombstone]) (by simp)
      else
        have notPlanner : first = true ∨ head.op ≠ 59 := by cases first <;> simp_all
        have canon := canonicalRow_ordinary first head keep notPlanner
        if common : 0 < head.op ∧ head.op ≤ 255 ∧ head.f3 = 0 ∧ head.f4 = 0 ∧ head.f5 = 0 ∧
            head.ty ≤ 255 then
          have bytes : commonScalarBytes head.op head.left head.right head.ty = genericBytes first head :=
            (commonScalar_exact first _ _ _ _ common.1 common.2.1 common.2.2.2.2.2
              valid.left valid.right).trans
              (congrArg (genericBytes first) (scalar_eq _ common.2.2.1 common.2.2.2.1 common.2.2.2.2.1))
          exact one first pos head tail (commonScalarBytes head.op head.left head.right head.ty) head canon
            (fun suffix => bytes ▸ generic_decodes first pos _ head valid.toWords32 suffix (by simp))
            (bytes ▸ generic_budget first head)
        else
          exact one first pos head tail (genericBytes first head) head canon
            (fun suffix => generic_decodes first pos _ head valid.toWords32 suffix (by simp))
            (generic_budget first head)

end Dewdrop.TapeWriter
