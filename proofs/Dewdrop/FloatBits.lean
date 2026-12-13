import Dewdrop.Relation

namespace Dewdrop.FloatBits

open Dewdrop.Relation

/-!
The sign, exponent and fraction geometry used by `fp_compare` and
`fp_quiet_comparison` in self_host/10_frontend/float_bits.dew. F32 inputs are the
zero-extended 32-bit tape constants. A finite number is interpreted as an
exact signed integer multiple of the format's least positive subnormal.
The two infinities get ordered markers outside the finite range. NaNs are
unordered regardless of sign, signaling bit or payload. This model covers
the Boolean result and the native comparison eligibility test. Hardware
exception flags, arithmetic folding and decimal parsing are outside it.
-/

inductive Format where
  | f32
  | f64

def Format.fractionBits : Format → Nat
  | .f32 => 23
  | .f64 => 52

def Format.signIndex : Format → Nat
  | .f32 => 31
  | .f64 => 63

def Format.exponentMax : Format → Nat
  | .f32 => 255
  | .f64 => 2047

abbrev Encoding (fmt : Format) := BitVec (fmt.signIndex + 1)

def Format.signMask (fmt : Format) : Nat := 2 ^ fmt.signIndex
def Format.hidden (fmt : Format) : Nat := 2 ^ fmt.fractionBits
def Format.infinity (fmt : Format) : Nat := fmt.exponentMax * fmt.hidden

def magnitude (fmt : Format) (bits : Encoding fmt) : Nat :=
  bits.toNat &&& (fmt.signMask - 1)

def negative (fmt : Format) (bits : Encoding fmt) : Bool :=
  bits.toNat &&& fmt.signMask != 0

private theorem magnitude_eq_mod (fmt : Format) (bits : Encoding fmt) :
    magnitude fmt bits = bits.toNat % fmt.signMask :=
  Nat.and_two_pow_sub_one_eq_mod _ _

private theorem magnitude_lt_sign (fmt : Format) (bits : Encoding fmt) :
    magnitude fmt bits < fmt.signMask := by
  rw [magnitude_eq_mod]
  exact Nat.mod_lt _ (Nat.two_pow_pos _)

private theorem sign_word_eq (value bit : Nat) :
    value &&& 2 ^ bit = if value.testBit bit then 2 ^ bit else 0 := by
  apply Nat.eq_of_testBit_eq
  intro index
  rw [Nat.testBit_and, Nat.testBit_two_pow]
  by_cases atSign : bit = index
  · subst index
    cases value.testBit bit <;> simp [Nat.testBit_two_pow_self]
  · cases value.testBit bit <;> simp [atSign, Nat.testBit_two_pow_of_ne]

private theorem negative_eq_testBit (fmt : Format) (bits : Encoding fmt) :
    negative fmt bits = bits.toNat.testBit fmt.signIndex := by
  unfold negative Format.signMask
  rw [sign_word_eq]
  cases bits.toNat.testBit fmt.signIndex <;> simp

private theorem bits_split (fmt : Format) (bits : Encoding fmt) :
    bits.toNat = magnitude fmt bits + if negative fmt bits then fmt.signMask else 0 := by
  have lowWidth := bits.isLt
  have bound : bits.toNat < fmt.signMask * 2 := by
    simpa [Format.signMask, Nat.pow_succ] using lowWidth
  rw [magnitude_eq_mod, negative_eq_testBit]
  by_cases high : fmt.signMask ≤ bits.toNat
  · have signSet : bits.toNat.testBit fmt.signIndex = true :=
      Nat.testBit_of_two_pow_le_and_two_pow_add_one_gt high lowWidth
    rw [Nat.mod_eq_sub_mod high]
    have smaller : bits.toNat - fmt.signMask < fmt.signMask := by omega
    simp [signSet, Nat.mod_eq_of_lt smaller, Nat.sub_add_cancel high]
  · have below : bits.toNat < fmt.signMask := by omega
    have signClear : bits.toNat.testBit fmt.signIndex = false := Nat.testBit_lt_two_pow below
    simp [signClear, Nat.mod_eq_of_lt below]

private theorem encoding_eq_iff (fmt : Format) (left right : Encoding fmt) :
    left = right ↔ magnitude fmt left = magnitude fmt right ∧
      negative fmt left = negative fmt right := by
  constructor
  · rintro rfl
    exact ⟨rfl, rfl⟩
  · rintro ⟨mag, sign⟩
    apply BitVec.eq_of_toNat_eq
    rw [bits_split fmt left, bits_split fmt right, mag, sign]

/-- Magnitude in units of the least positive subnormal. Exponent field zero
    has no implicit leading one. For infinity this same formula supplies an
    order marker above every finite magnitude. -/
def magnitudeUnits (hidden mag : Nat) : Nat :=
  let exponent := mag / hidden
  let fraction := mag % hidden
  (fraction + if exponent = 0 then 0 else hidden) * 2 ^ (exponent - 1)

theorem magnitudeUnits_lt {hidden a b : Nat} (hiddenPositive : 0 < hidden) (ordered : a < b) :
    magnitudeUnits hidden a < magnitudeUnits hidden b := by
  let ea := a / hidden
  let eb := b / hidden
  let fa := a % hidden
  let fb := b % hidden
  have splitA : fa + hidden * ea = a := Nat.mod_add_div a hidden
  have splitB : fb + hidden * eb = b := Nat.mod_add_div b hidden
  have fracA : fa < hidden := Nat.mod_lt a hiddenPositive
  have exponentLe : ea ≤ eb := Nat.div_le_div_right (Nat.le_of_lt ordered)
  change (fa + if ea = 0 then 0 else hidden) * 2 ^ (ea - 1) <
    (fb + if eb = 0 then 0 else hidden) * 2 ^ (eb - 1)
  by_cases sameExponent : ea = eb
  · have fractions : fa < fb := by
      rw [sameExponent] at splitA
      omega
    rw [sameExponent]
    exact Nat.mul_lt_mul_of_pos_right (Nat.add_lt_add_right fractions _) (Nat.two_pow_pos _)
  · have exponentLt : ea < eb := Nat.lt_of_le_of_ne exponentLe sameExponent
    have normalB : eb ≠ 0 := Nat.ne_of_gt (Nat.lt_of_le_of_lt (Nat.zero_le ea) exponentLt)
    rw [ite_eq_right normalB]
    by_cases subnormalA : ea = 0
    · rw [ite_eq_left subnormalA, subnormalA]
      simp only [Nat.zero_sub, Nat.pow_zero, Nat.mul_one, Nat.add_zero]
      exact Nat.lt_of_lt_of_le fracA
        (Nat.le_trans (Nat.le_add_left hidden fb)
          (Nat.le_mul_of_pos_right _ (Nat.two_pow_pos _)))
    · rw [ite_eq_right subnormalA]
      have first : (fa + hidden) * 2 ^ (ea - 1) < (hidden * 2) * 2 ^ (ea - 1) := by
        apply Nat.mul_lt_mul_of_pos_right _ (Nat.two_pow_pos _)
        omega
      have exponentA : ea - 1 + 1 = ea := Nat.sub_add_cancel (Nat.pos_of_ne_zero subnormalA)
      have boundary : (hidden * 2) * 2 ^ (ea - 1) = hidden * 2 ^ ea := by
        conv => rhs; rw [← exponentA, Nat.pow_succ]
        simp only [Nat.mul_assoc, Nat.mul_comm 2]
      have second : hidden * 2 ^ ea ≤ (fb + hidden) * 2 ^ (eb - 1) := by
        apply Nat.mul_le_mul (Nat.le_add_left _ _)
        exact Nat.pow_le_pow_right (by decide) (Nat.le_sub_of_add_le (Nat.succ_le_of_lt exponentLt))
      exact Nat.lt_of_lt_of_le first (boundary ▸ second)

private theorem magnitudeUnits_lt_iff {hidden a b : Nat} (positive : 0 < hidden) :
    magnitudeUnits hidden a < magnitudeUnits hidden b ↔ a < b := by
  constructor
  · intro h
    by_cases ordered : a < b
    · exact ordered
    · rcases Nat.eq_or_lt_of_le (Nat.le_of_not_gt ordered) with equal | less
      · simp [equal] at h
      · have reversed := magnitudeUnits_lt positive less
        omega
  · exact magnitudeUnits_lt positive

private theorem magnitudeUnits_eq_iff {hidden a b : Nat} (positive : 0 < hidden) :
    magnitudeUnits hidden a = magnitudeUnits hidden b ↔ a = b := by
  have forward := @magnitudeUnits_lt_iff hidden a b positive
  have reverse := @magnitudeUnits_lt_iff hidden b a positive
  omega

private theorem magnitudeUnits_zero_iff {hidden mag : Nat} (positive : 0 < hidden) :
    magnitudeUnits hidden mag = 0 ↔ mag = 0 := by
  have zeroUnits : magnitudeUnits hidden 0 = 0 := by simp [magnitudeUnits]
  simpa only [zeroUnits] using (magnitudeUnits_eq_iff (a := mag) (b := 0) positive)

inductive Class where
  | zero | subnormal | normal | infinity | nan
  deriving DecidableEq

/-- IEEE classification by exponent and fraction fields. The sign and
    fraction's quiet bit do not change NaN membership. -/
def classify (fmt : Format) (bits : Encoding fmt) : Class :=
  let exp := magnitude fmt bits / fmt.hidden
  let frac := magnitude fmt bits % fmt.hidden
  if exp = fmt.exponentMax then
    if frac = 0 then .infinity else .nan
  else if exp = 0 then
    if frac = 0 then .zero else .subnormal
  else .normal

private theorem exponent_less_iff (fmt : Format) (mag limit : Nat) :
    mag / fmt.hidden < limit ↔ mag < limit * fmt.hidden :=
  Nat.div_lt_iff_lt_mul (Nat.two_pow_pos _)

private theorem exp_le_max (fmt : Format) (bits : Encoding fmt) :
    magnitude fmt bits / fmt.hidden ≤ fmt.exponentMax := by
  have width : fmt.signMask = (fmt.exponentMax + 1) * fmt.hidden := by
    cases fmt <;> decide
  exact Nat.lt_succ_iff.mp ((exponent_less_iff fmt _ _).2 (width ▸ magnitude_lt_sign fmt bits))

theorem classify_nan_iff (fmt : Format) (bits : Encoding fmt) :
    classify fmt bits = .nan ↔ fmt.infinity < magnitude fmt bits := by
  have maxPositive : 0 ≠ fmt.exponentMax := by cases fmt <;> decide
  have maxExp := exp_le_max fmt bits
  have divide := exponent_less_iff fmt (magnitude fmt bits) fmt.exponentMax
  have parts := Nat.mod_add_div (magnitude fmt bits) fmt.hidden
  by_cases expFull : magnitude fmt bits / fmt.hidden = fmt.exponentMax
  · rw [expFull, Nat.mul_comm fmt.hidden] at parts
    simp only [classify, expFull, ite_true, Format.infinity]
    split <;> simp_all <;> omega
  · have exponentLt : magnitude fmt bits / fmt.hidden < fmt.exponentMax := by omega
    have below := divide.mp exponentLt
    by_cases zeroExp : magnitude fmt bits / fmt.hidden = 0 <;>
      by_cases zeroFrac : magnitude fmt bits % fmt.hidden = 0 <;>
        simp [classify, expFull, zeroExp, zeroFrac, Format.infinity, maxPositive,
          Nat.not_lt_of_ge (Nat.le_of_lt below)]

theorem classify_infinity_iff (fmt : Format) (bits : Encoding fmt) :
    classify fmt bits = .infinity ↔ magnitude fmt bits = fmt.infinity := by
  have maxPositive : 0 ≠ fmt.exponentMax := by cases fmt <;> decide
  have maxExp := exp_le_max fmt bits
  have divide := exponent_less_iff fmt (magnitude fmt bits) fmt.exponentMax
  have parts := Nat.mod_add_div (magnitude fmt bits) fmt.hidden
  by_cases expFull : magnitude fmt bits / fmt.hidden = fmt.exponentMax
  · rw [expFull, Nat.mul_comm fmt.hidden] at parts
    simp only [classify, expFull, ite_true, Format.infinity]
    split <;> simp_all <;> omega
  · have below := divide.mp (Nat.lt_of_le_of_ne maxExp expFull)
    have distinct := Nat.ne_of_lt below
    by_cases zeroExp : magnitude fmt bits / fmt.hidden = 0 <;>
      by_cases zeroFrac : magnitude fmt bits % fmt.hidden = 0 <;>
        simp [classify, expFull, zeroExp, zeroFrac, Format.infinity, maxPositive, distinct]

theorem finite_lt_infinity_marker (fmt : Format) (bits : Encoding fmt)
    (finite : classify fmt bits ≠ .infinity ∧ classify fmt bits ≠ .nan) :
    magnitudeUnits fmt.hidden (magnitude fmt bits) < magnitudeUnits fmt.hidden fmt.infinity := by
  have distinct : magnitude fmt bits ≠ fmt.infinity :=
    fun h => finite.1 ((classify_infinity_iff fmt bits).mpr h)
  have notAbove : ¬ fmt.infinity < magnitude fmt bits :=
    fun h => finite.2 ((classify_nan_iff fmt bits).mpr h)
  exact magnitudeUnits_lt (Nat.two_pow_pos _) (Nat.lt_of_le_of_ne (Nat.le_of_not_gt notAbove) distinct)

/-- `fp_quiet_comparison`, including the exact fraction mask from Dew. -/
def quietComparison (fmt : Format) (bits : Encoding fmt) : Bool :=
  let mag := magnitude fmt bits
  decide (fmt.hidden ≤ mag ∧ mag < fmt.infinity) || (mag &&& (fmt.hidden - 1) == 0)

theorem quietComparison_exact_classes (fmt : Format) (bits : Encoding fmt) :
    quietComparison fmt bits = true ↔
      classify fmt bits = .normal ∨ classify fmt bits = .zero ∨ classify fmt bits = .infinity := by
  have expMax := exp_le_max fmt bits
  have expZero : magnitude fmt bits / fmt.hidden = 0 ↔ magnitude fmt bits < fmt.hidden := by
    simpa using exponent_less_iff fmt (magnitude fmt bits) 1
  have belowInfinity : magnitude fmt bits / fmt.hidden < fmt.exponentMax ↔
      magnitude fmt bits < fmt.infinity := exponent_less_iff fmt _ _
  have fracMask : magnitude fmt bits &&& (fmt.hidden - 1) = magnitude fmt bits % fmt.hidden :=
    Nat.and_two_pow_sub_one_eq_mod _ _
  have maxPositive : 0 ≠ fmt.exponentMax := by cases fmt <;> decide
  simp only [quietComparison]
  rw [fracMask]
  by_cases expFull : magnitude fmt bits / fmt.hidden = fmt.exponentMax
  · have notBelow : ¬ magnitude fmt bits < fmt.infinity := by
      rw [← belowInfinity, expFull]
      omega
    by_cases zeroFrac : magnitude fmt bits % fmt.hidden = 0 <;>
      simp [classify, expFull, notBelow, zeroFrac]
  · have below : magnitude fmt bits < fmt.infinity :=
      belowInfinity.mp (Nat.lt_of_le_of_ne expMax expFull)
    by_cases zeroExp : magnitude fmt bits / fmt.hidden = 0
    · have subnormalMag := expZero.mp zeroExp
      have notNormal := Nat.not_le_of_gt subnormalMag
      by_cases zeroFrac : magnitude fmt bits % fmt.hidden = 0 <;>
        simp [classify, zeroExp, notNormal, zeroFrac, maxPositive]
    · have normalMag := Nat.le_of_not_gt (fun h => zeroExp (expZero.mpr h))
      simp [below, normalMag, classify, expFull, zeroExp]

def signedUnits (fmt : Format) (bits : Encoding fmt) : Int :=
  let mag := Int.ofNat (magnitudeUnits fmt.hidden (magnitude fmt bits))
  if negative fmt bits then -mag else mag

def ieeeUnits (fmt : Format) (bits : Encoding fmt) : Option Int :=
  if classify fmt bits = .nan then none else some (signedUnits fmt bits)

private def bitsEqual (fmt : Format) (left right : Encoding fmt) : Bool :=
  left == right || decide (magnitude fmt left = 0 ∧ magnitude fmt right = 0)

private def bitsLess (fmt : Format) (left right : Encoding fmt) : Bool :=
  let a := magnitude fmt left
  let b := magnitude fmt right
  if negative fmt left then !negative fmt right || decide (b < a)
  else !negative fmt right && decide (a < b)

private theorem bitsEqual_iff (fmt : Format) (left right : Encoding fmt) :
    bitsEqual fmt left right = true ↔ signedUnits fmt left = signedUnits fmt right := by
  have positive : 0 < fmt.hidden := Nat.two_pow_pos _
  have eqMags := @magnitudeUnits_eq_iff fmt.hidden (magnitude fmt left) (magnitude fmt right) positive
  have zeroLeft := @magnitudeUnits_zero_iff fmt.hidden (magnitude fmt left) positive
  have zeroRight := @magnitudeUnits_zero_iff fmt.hidden (magnitude fmt right) positive
  simp only [bitsEqual, Bool.or_eq_true, beq_iff_eq, decide_eq_true_eq, encoding_eq_iff]
  cases signLeft : negative fmt left <;> cases signRight : negative fmt right <;>
    simp [signedUnits, signLeft, signRight] <;> omega

private theorem bitsLess_iff_of_unequal (fmt : Format) (left right : Encoding fmt)
    (ne : signedUnits fmt left ≠ signedUnits fmt right) :
    bitsLess fmt left right = true ↔ signedUnits fmt left < signedUnits fmt right := by
  have positive : 0 < fmt.hidden := Nat.two_pow_pos _
  have leMags := @magnitudeUnits_lt_iff fmt.hidden (magnitude fmt left) (magnitude fmt right) positive
  have gtMags := @magnitudeUnits_lt_iff fmt.hidden (magnitude fmt right) (magnitude fmt left) positive
  cases signLeft : negative fmt left <;> cases signRight : negative fmt right <;>
    simp [bitsLess, signedUnits, signLeft, signRight] at ne ⊢ <;> omega

private def bitOrder (fmt : Format) (left right : Encoding fmt) : Ordering :=
  if bitsEqual fmt left right then .eq else if bitsLess fmt left right then .lt else .gt

private theorem bitOrder_eq (fmt : Format) (left right : Encoding fmt) :
    bitOrder fmt left right = intOrder (signedUnits fmt left) (signedUnits fmt right) := by
  have equal := bitsEqual_iff fmt left right
  by_cases eq : signedUnits fmt left = signedUnits fmt right
  · simp [bitOrder, intOrder, equal.mpr eq, eq]
  · have notEqual : bitsEqual fmt left right ≠ true := fun h => eq (equal.mp h)
    have order := bitsLess_iff_of_unequal fmt left right eq
    simp [bitOrder, intOrder, notEqual, order, eq]

private def unorderedResult : Comparison → Bool
  | .ne => true
  | _ => false

/-- The six comparison opcodes 256–261 in `fp_compare`. True and false
    correspond to its U64 results 1 and 0. -/
def fpCompare (fmt : Format) (op : Comparison) (left right : Encoding fmt) : Bool :=
  if fmt.infinity < magnitude fmt left ∨ fmt.infinity < magnitude fmt right then unorderedResult op
  else
    let equal := bitsEqual fmt left right
    let less := bitsLess fmt left right
    match op with
    | .eq => equal
    | .ne => !equal
    | .lt => !equal && less
    | .le => equal || less
    | .gt => !equal && !less
    | .ge => equal || !less

/-- The mathematical comparison of the independently decoded operands.
    In the unordered case only inequality evaluates to true. -/
def ieeeCompare (fmt : Format) (op : Comparison) (left right : Encoding fmt) : Bool :=
  match ieeeUnits fmt left, ieeeUnits fmt right with
  | some a, some b => op.holds (intOrder a b)
  | _, _ => unorderedResult op

private theorem fpCompare_ordered (fmt : Format) (op : Comparison) (left right : Encoding fmt)
    (ordered : ¬ (fmt.infinity < magnitude fmt left ∨ fmt.infinity < magnitude fmt right)) :
    fpCompare fmt op left right = op.holds (bitOrder fmt left right) := by
  cases op <;> cases equal : bitsEqual fmt left right <;> cases less : bitsLess fmt left right <;>
    simp [fpCompare, ordered, bitOrder, equal, less, Comparison.holds]

/-- Every F32/F64 comparison agrees with the exact decoded values. This
    includes negative and positive zero, finite subnormals and normals, both
    infinities, and NaNs with any sign, payload or signaling bit. -/
theorem fpCompare_correct (fmt : Format) (op : Comparison) (left right : Encoding fmt) :
    fpCompare fmt op left right = ieeeCompare fmt op left right := by
  have leftClass := classify_nan_iff fmt left
  have rightClass := classify_nan_iff fmt right
  by_cases leftNan : fmt.infinity < magnitude fmt left
  · simp [fpCompare, ieeeCompare, ieeeUnits, leftNan, leftClass.mpr leftNan]
  · by_cases rightNan : fmt.infinity < magnitude fmt right
    · have orderedLeft : classify fmt left ≠ .nan := fun h => leftNan (leftClass.mp h)
      simp [fpCompare, ieeeCompare, ieeeUnits, rightNan, orderedLeft, rightClass.mpr rightNan]
    · have ordered : ¬ (fmt.infinity < magnitude fmt left ∨ fmt.infinity < magnitude fmt right) :=
        fun h => h.elim leftNan rightNan
      have orderedLeft : classify fmt left ≠ .nan := fun h => leftNan (leftClass.mp h)
      have orderedRight : classify fmt right ≠ .nan := fun h => rightNan (rightClass.mp h)
      rw [fpCompare_ordered fmt op left right ordered, bitOrder_eq]
      simp [ieeeCompare, ieeeUnits, orderedLeft, orderedRight]

end Dewdrop.FloatBits
