import Dewdrop.IntegerKeys

namespace Dewdrop.SignedDivision

inductive Operation where
  | quotient
  | remainder
  deriving DecidableEq

/-- The integer result uses truncation toward zero for both operations. -/
def Operation.eval (op : Operation) (left right : Int) : Int :=
  match op with
  | .quotient => left.tdiv right
  | .remainder => left.tmod right

/-- The part of `folded_division` between reading and wrapping the tape
    operands. Modular negation models subtraction from zero and masking to the
    storage width. The magnitudes are unsigned, including that of MIN. -/
def foldStorage (op : Operation) (left right : BitVec width) : BitVec width :=
  let x := if left.msb then -left else left
  let y := if right.msb then -right else right
  match op with
  | .quotient => if left.msb != right.msb then -(x / y) else x / y
  | .remainder => if left.msb then -(x % y) else x % y

private theorem abs_toNat (x : BitVec width) : x.abs.toNat = x.toInt.natAbs := by
  rw [BitVec.toNat_abs, BitVec.toInt_eq_msb_cond]
  cases x.msb <;> simp only [Bool.false_eq_true, ↓reduceIte]
  · rfl
  · have fits := x.isLt
    omega

theorem quotient_magnitudes (a b : Int) :
    a.tdiv b =
      if decide (a < 0) != decide (b < 0) then -((a.natAbs / b.natAbs : Nat) : Int)
      else (a.natAbs / b.natAbs : Nat) := by
  cases a <;> cases b <;> simp [Int.tdiv] <;> omega

theorem remainder_magnitudes (a b : Int) :
    a.tmod b =
      if a < 0 then -((a.natAbs % b.natAbs : Nat) : Int)
      else (a.natAbs % b.natAbs : Nat) := by
  cases a <;> cases b <;> simp [Int.tmod] <;> omega

private theorem unsignedQuotient (x y : BitVec width) :
    x / y = BitVec.ofNat width (x.toNat / y.toNat) := by
  rw [← BitVec.toNat_udiv]
  simpa only [BitVec.setWidth_eq] using (BitVec.ofNat_toNat width (x / y)).symm

private theorem unsignedRemainder (x y : BitVec width) :
    x % y = BitVec.ofNat width (x.toNat % y.toNat) := by
  rw [← BitVec.toNat_umod]
  simpa only [BitVec.setWidth_eq] using (BitVec.ofNat_toNat width (x % y)).symm

/-- The magnitude algorithm yields the modular representation of the
    truncating result, independently of the checked arithmetic guards. -/
theorem foldStorage_eq (op : Operation) (left right : BitVec width) :
    foldStorage op left right = BitVec.ofInt width (op.eval left.toInt right.toInt) := by
  cases op with
  | quotient =>
    change (if left.msb != right.msb then -(left.abs / right.abs)
          else left.abs / right.abs) = BitVec.ofInt width (left.toInt.tdiv right.toInt)
    rw [quotient_magnitudes, BitVec.msb_eq_toInt, BitVec.msb_eq_toInt,
      unsignedQuotient, abs_toNat, abs_toNat]
    split <;> simp [BitVec.neg_ofNat_eq_ofInt_neg, -Int.natCast_ediv]
  | remainder =>
    change (if left.msb then -(left.abs % right.abs) else left.abs % right.abs) =
      BitVec.ofInt width (left.toInt.tmod right.toInt)
    rw [remainder_magnitudes, BitVec.msb_eq_toInt, unsignedRemainder, abs_toNat, abs_toNat]
    by_cases negative : left.toInt < 0 <;>
      simp [negative, BitVec.neg_ofNat_eq_ofInt_neg, -Int.natCast_emod]

def minValue (width : Nat) : Int := -2 ^ (width - 1)

/-- This quotient lies above every representable signed value. -/
theorem min_div_negOne_out_of_range (bits : BitVec width) :
    bits.toInt < (minValue width).tdiv (-1) := by
  simpa [minValue] using BitVec.toInt_lt (x := bits)

/-- The same operands yield a representable zero remainder. -/
theorem min_rem_negOne (width : Nat) : (minValue width).tmod (-1) = 0 := by
  simp

private theorem quotient_fits (left right : BitVec width) (nonzero : right.toInt ≠ 0)
    (noOverflow : ¬ (left.toInt = minValue width ∧ right.toInt = -1)) :
    minValue width ≤ left.toInt.tdiv right.toInt ∧ left.toInt.tdiv right.toInt < 2 ^ (width - 1) := by
  let half : Nat := 2 ^ (width - 1)
  have halfPos : 0 < half := Nat.two_pow_pos _
  have leftLow : -(half : Int) ≤ left.toInt := by simpa [half] using BitVec.le_toInt left
  have leftHigh : left.toInt < (half : Int) := by simpa [half] using BitVec.toInt_lt (x := left)
  have absLeft : left.toInt.natAbs ≤ half := by omega
  have absQuotient := Nat.le_trans (Int.natAbs_tdiv_le_natAbs left.toInt right.toInt) absLeft
  change -(half : Int) ≤ left.toInt.tdiv right.toInt ∧ left.toInt.tdiv right.toInt < (half : Int)
  refine ⟨by omega, ?_⟩
  apply Classical.byContradiction
  intro tooLarge
  have absQuotientEq : (left.toInt.tdiv right.toInt).natAbs = half := by omega
  have exactDiv : left.toInt.natAbs / right.toInt.natAbs = half := by
    change left.toInt.natAbs.div right.toInt.natAbs = half
    simpa only [Int.natAbs_tdiv] using absQuotientEq
  have absLeftEq : left.toInt.natAbs = half := by
    have := Nat.div_le_self left.toInt.natAbs right.toInt.natAbs
    omega
  have atMin : left.toInt = minValue width := by
    have signedMin : left.toInt = -(half : Int) := by omega
    simpa [minValue, half] using signedMin
  have absRightOne : right.toInt.natAbs = 1 := by
    have absRightPos : 0 < right.toInt.natAbs := by omega
    apply Classical.byContradiction
    intro notOne
    have strict := Nat.div_lt_self (n := half) (k := right.toInt.natAbs) halfPos (by omega)
    rw [absLeftEq] at exactDiv
    omega
  rcases Int.natAbs_eq_iff.mp absRightOne with one | negOne
  · change right.toInt = 1 at one
    rw [one, Int.tdiv_one] at tooLarge
    omega
  · exact noOverflow ⟨atMin, negOne⟩

private theorem remainder_fits (left right : BitVec width) (nonzero : right.toInt ≠ 0) :
    minValue width ≤ left.toInt.tmod right.toInt ∧ left.toInt.tmod right.toInt < 2 ^ (width - 1) := by
  let half : Nat := 2 ^ (width - 1)
  have rightLow : -(half : Int) ≤ right.toInt := by simpa [half] using BitVec.le_toInt right
  have rightHigh : right.toInt < (half : Int) := by simpa [half] using BitVec.toInt_lt (x := right)
  have absRight : right.toInt.natAbs ≤ half := by omega
  have remainderAbs := Int.natAbs_tmod left.toInt right.toInt
  have small := Nat.mod_lt left.toInt.natAbs (show 0 < right.toInt.natAbs by omega)
  change -(half : Int) ≤ left.toInt.tmod right.toInt ∧ left.toInt.tmod right.toInt < (half : Int)
  omega

theorem source_result_fits (op : Operation) (left right : BitVec width) (nonzero : right.toInt ≠ 0)
    (noOverflow : op = .quotient → ¬ (left.toInt = minValue width ∧ right.toInt = -1)) :
    (BitVec.ofInt width (op.eval left.toInt right.toInt)).toInt = op.eval left.toInt right.toInt := by
  have widthPositive : 0 < width := by
    cases width with
    | zero => exact False.elim (nonzero (by simp [BitVec.eq_nil right]))
    | succ => omega
  cases op with
  | quotient =>
    obtain ⟨lower, upper⟩ := quotient_fits left right nonzero (noOverflow rfl)
    exact BitVec.toInt_ofInt_eq_self widthPositive lower upper
  | remainder =>
    obtain ⟨lower, upper⟩ := remainder_fits left right nonzero
    exact BitVec.toInt_ofInt_eq_self widthPositive lower upper

private def widen (x : BitVec width) : UInt64 := UInt64.ofBitVec (x.setWidth 64)

private theorem widen_toNat (x : BitVec width) (fits : width ≤ 64) :
    (widen x).toNat = x.toNat := by
  simp [widen, BitVec.toNat_setWidth_of_le fits]

private theorem mask_negate (x : BitVec width) (mask : UInt64) (fits : width ≤ 64)
    (fullMask : mask.toNat = 2 ^ width - 1) :
    (0 - widen x) &&& mask = widen (-x) := by
  apply UInt64.toNat_inj.mp
  rw [UInt64.toNat_and, fullMask, Nat.and_two_pow_sub_one_eq_mod, UInt64.toNat_sub,
    widen_toNat x fits, widen_toNat (-x) fits, BitVec.toNat_neg]
  change ((2 ^ 64 - x.toNat + 0) % 2 ^ 64) % 2 ^ width = (2 ^ width - x.toNat) % 2 ^ width
  have divides := Nat.pow_dvd_pow 2 fits
  have order := Nat.pow_le_pow_right (by decide : 0 < 2) fits
  have below := x.isLt
  have sum : 2 ^ 64 - x.toNat = (2 ^ 64 - 2 ^ width) + (2 ^ width - x.toNat) := by omega
  rw [Nat.add_zero, Nat.mod_mod_of_dvd _ divides, sum, Nat.add_mod,
    Nat.mod_eq_zero_of_dvd (Nat.dvd_sub divides (Nat.dvd_refl _)), Nat.zero_add, Nat.mod_mod]

private theorem and_sign (bits last : Nat) :
    bits &&& 2 ^ last = if bits.testBit last then 2 ^ last else 0 := by
  apply Nat.eq_of_testBit_eq
  intro index
  rw [Nat.testBit_and, Nat.testBit_two_pow]
  by_cases atSign : last = index
  · subst index
    cases bits.testBit last <;> simp [Nat.testBit_two_pow_self]
  · cases bits.testBit last <;> simp [atSign, Nat.testBit_two_pow_of_ne]

private theorem storageSign (value : BitVec (last + 1)) (sign : UInt64) (fits : last + 1 ≤ 64)
    (signBits : sign.toNat = 2 ^ last) : decide (widen value &&& sign ≠ 0) = value.msb := by
  have tested : (widen value &&& sign).toNat = if value.msb then 2 ^ last else 0 := by
    rw [UInt64.toNat_and, signBits, widen_toNat value fits, and_sign,
      BitVec.msb_eq_getLsbD_last, Nat.add_one_sub_one]
    rfl
  cases h : value.msb
  · have zero : widen value &&& sign = 0 := by
      apply UInt64.toNat_inj.mp
      simpa only [h, Bool.false_eq_true, ↓reduceIte, UInt64.toNat_zero] using tested
    simp [zero]
  · have nonzero : widen value &&& sign ≠ 0 := by
      intro zero
      simp only [zero, UInt64.toNat_zero, h, ↓reduceIte] at tested
      exact (Nat.ne_of_gt (Nat.two_pow_pos last)) tested.symm
    simp [nonzero]

private theorem widen_div (x y : BitVec width) (fits : width ≤ 64) :
    widen x / widen y = widen (x / y) := by
  apply UInt64.toNat_inj.mp
  simp [UInt64.toNat_div, widen_toNat, fits, BitVec.toNat_udiv]

private theorem widen_mod (x y : BitVec width) (fits : width ≤ 64) :
    widen x % widen y = widen (x % y) := by
  apply UInt64.toNat_inj.mp
  simp [UInt64.toNat_mod, widen_toNat, fits, BitVec.toNat_umod]

private def rawStorage (op : Operation) (mask sign left right : UInt64) : UInt64 :=
  let negativeLeft := decide (left &&& sign ≠ 0)
  let negativeRight := decide (right &&& sign ≠ 0)
  let x := if negativeLeft then (0 - left) &&& mask else left
  let y := if negativeRight then (0 - right) &&& mask else right
  match op with
  | .quotient => if negativeLeft != negativeRight then (0 - (x / y)) &&& mask else x / y
  | .remainder => if negativeLeft then (0 - (x % y)) &&& mask else x % y

private theorem rawStorage_eq (op : Operation) (mask sign : UInt64)
    (left right : BitVec (last + 1)) (fits : last + 1 ≤ 64)
    (fullMask : mask.toNat = 2 ^ (last + 1) - 1) (signBits : sign.toNat = 2 ^ last) :
    rawStorage op mask sign (widen left) (widen right) = widen (foldStorage op left right) := by
  cases op <;> cases negativeLeft : left.msb <;> cases negativeRight : right.msb <;>
    simp only [rawStorage, foldStorage, storageSign _ _ fits signBits, negativeLeft, negativeRight,
      Bool.false_eq_true, ↓reduceIte, bne_self_eq_false,
      widen_div _ _ fits, widen_mod _ _ fits, mask_negate _ _ fits fullMask] <;> rfl

def storageMask (ty : IntegerType) : UInt64 :=
  if ty.storageWidth = 64 then 0xffff_ffff_ffff_ffff else 0xffff_ffff

def minBits (ty : IntegerType) : UInt64 :=
  match ty with
  | .i8 => 0xffff_ff80
  | .i16 => 0xffff_8000
  | _ => ty.signBit

/-- The signed branch of `folded_division` on canonical tape operands.
    `Operation.quotient` corresponds to opcode 47 and remainder to opcode 37. -/
def foldedDivision (op : Operation) (ty : IntegerType) (left right : UInt64) : UInt64 :=
  wrapIntegerBits ty (rawStorage op (storageMask ty) ty.signBit left right)

private theorem narrow_ofInt (value : Int) (fits : narrow ≤ wide) :
    (BitVec.ofInt wide value).setWidth narrow = BitVec.ofInt narrow value := by
  apply BitVec.eq_of_toNat_eq
  rw [BitVec.toNat_setWidth, BitVec.toNat_ofInt, BitVec.toNat_ofInt]
  have nonzero : ((2 ^ wide : Nat) : Int) ≠ 0 :=
    Int.ofNat_ne_zero.mpr (Nat.ne_of_gt (Nat.two_pow_pos wide))
  have arithmetic := Int.toNat_emod (x := value % ((2 ^ wide : Nat) : Int))
    (y := ((2 ^ narrow : Nat) : Int)) (Int.emod_nonneg _ nonzero) (Int.natCast_nonneg _)
  simp only [Int.toNat_natCast] at arithmetic
  rw [← arithmetic, Int.emod_emod_of_dvd _ (Int.ofNat_dvd.mpr (Nat.pow_dvd_pow 2 fits))]

private theorem encodedStorage (op : Operation) (ty : IntegerType) (signed : ty.isSigned = true)
    (left right : BitVec ty.width) (storage : ty.storageWidth = last + 1)
    (sourceFits : ty.width ≤ last + 1) (storageFits : last + 1 ≤ 64)
    (fullMask : (storageMask ty).toNat = 2 ^ (last + 1) - 1)
    (signBits : ty.signBit.toNat = 2 ^ last) :
    foldedDivision op ty (ty.encode left) (ty.encode right) =
      ty.encode (BitVec.ofInt ty.width (op.eval left.toInt right.toInt)) := by
  have canonical (x : BitVec ty.width) : ty.encode x = widen (x.signExtend (last + 1)) := by
    simp only [IntegerType.encode, signed, ite_true, widen]
    rw [storage]
  rw [foldedDivision, canonical left, canonical right, rawStorage_eq _ _ _ _ _ storageFits fullMask signBits,
    foldStorage_eq, BitVec.toInt_signExtend_of_le sourceFits, BitVec.toInt_signExtend_of_le sourceFits,
    wrapIntegerBits_eq_encode]
  simp [widen, BitVec.setWidth_setWidth_of_le _ (Nat.le_trans sourceFits storageFits), narrow_ofInt,
    sourceFits]

/-- The tape fold matches the truncating Int result encoded at the source
    width. Narrow inputs sign-extend to 32 bits before magnitude arithmetic
    and narrow back to I8 or I16 before the result is canonically re-encoded. -/
theorem foldedDivision_eq_encode (op : Operation) (ty : IntegerType) (signed : ty.isSigned = true)
    (left right : BitVec ty.width) :
    foldedDivision op ty (ty.encode left) (ty.encode right) =
      ty.encode (BitVec.ofInt ty.width (op.eval left.toInt right.toInt)) := by
  cases ty <;> simp [IntegerType.isSigned] at signed
  all_goals first
    | exact encodedStorage (last := 31) op _ rfl left right rfl (by decide) (by decide) rfl rfl
    | exact encodedStorage (last := 63) op _ rfl left right rfl (by decide) (by decide) rfl rfl

inductive Fault where
  | divideByZero
  | overflow
  deriving DecidableEq

/-- Failure tests used by guard opcodes 40 and 41. The latter applies to
    quotient only, even though remainder uses the same magnitude routine. -/
def guardFault (op : Operation) (ty : IntegerType) (left right : UInt64) : Option Fault :=
  if right = 0 then some .divideByZero
  else if op = .quotient ∧ left = minBits ty ∧ right = storageMask ty then some .overflow
  else none

def sourceFault (op : Operation) (width : Nat) (left right : Int) : Option Fault :=
  if right = 0 then some .divideByZero
  else if op = .quotient ∧ left = minValue width ∧ right = -1 then some .overflow
  else none

private theorem storage_bounds (ty : IntegerType) :
    ty.width ≤ ty.storageWidth ∧ ty.storageWidth ≤ 64 := by cases ty <;> decide

private theorem encodedInt (ty : IntegerType) (signed : ty.isSigned = true) (x : BitVec ty.width) :
    ((ty.encode x).toBitVec.setWidth ty.storageWidth).toInt = x.toInt := by
  simp [IntegerType.encode, signed, BitVec.setWidth_setWidth_of_le _ (storage_bounds ty).2,
    BitVec.toInt_signExtend_of_le (storage_bounds ty).1]

private theorem encoded_eq_iff (ty : IntegerType) (signed : ty.isSigned = true) (x y : BitVec ty.width) :
    ty.encode x = ty.encode y ↔ x.toInt = y.toInt := by
  constructor
  · intro same
    have sameDecoded := congrArg (fun bits : UInt64 => (bits.toBitVec.setWidth ty.storageWidth).toInt) same
    simpa only [encodedInt ty signed] using sameDecoded
  · intro same
    rw [BitVec.toInt_inj.mp same]

/-- The emitted guards' raw comparisons recognize exactly the corresponding
    mathematical failures on well-formed tape encodings. -/
theorem guardFault_eq (op : Operation) (ty : IntegerType) (signed : ty.isSigned = true)
    (left right : BitVec ty.width) :
    guardFault op ty (ty.encode left) (ty.encode right) =
      sourceFault op ty.width left.toInt right.toInt := by
  have positive : 0 < ty.width := by cases ty <;> decide
  have zeroBits : ty.encode (0#ty.width) = 0 := by cases ty <;> decide
  have negativeOneBits : ty.encode (BitVec.allOnes ty.width) = storageMask ty := by
    cases ty <;> simp [IntegerType.isSigned] at signed <;> decide
  have minimumBits : ty.encode (BitVec.intMin ty.width) = minBits ty := by
    cases ty <;> simp [IntegerType.isSigned] at signed <;> decide
  have zero : ty.encode right = 0 ↔ right.toInt = 0 := by
    rw [← zeroBits, encoded_eq_iff ty signed, BitVec.toInt_zero]
  have negOne : ty.encode right = storageMask ty ↔ right.toInt = -1 := by
    rw [← negativeOneBits, encoded_eq_iff ty signed, BitVec.toInt_allOnes, ite_eq_left positive]
  have minimum : ty.encode left = minBits ty ↔ left.toInt = minValue ty.width := by
    rw [← minimumBits, encoded_eq_iff ty signed, BitVec.toInt_intMin_of_pos positive, minValue]
  simp [guardFault, sourceFault, zero, negOne, minimum]

/-- Passing the guards means the modular fold decodes to the exact
    mathematical signed result. -/
theorem checked_fold_exact (op : Operation) (ty : IntegerType) (signed : ty.isSigned = true)
    (left right : BitVec ty.width)
    (safe : guardFault op ty (ty.encode left) (ty.encode right) = none) :
    (((foldedDivision op ty (ty.encode left) (ty.encode right)).toBitVec.setWidth
      ty.storageWidth).toInt) = op.eval left.toInt right.toInt := by
  rw [guardFault_eq op ty signed] at safe
  have nonzero : right.toInt ≠ 0 := by
    intro zero
    simp [sourceFault, zero] at safe
  have noOverflow (quotient : op = .quotient) :
      ¬ (left.toInt = minValue ty.width ∧ right.toInt = -1) := by
    intro ⟨minimum, negativeOne⟩
    simp [sourceFault, quotient, minimum, negativeOne] at safe
  rw [foldedDivision_eq_encode op ty signed, encodedInt ty signed]
  exact source_result_fits op left right nonzero noOverflow

end Dewdrop.SignedDivision
