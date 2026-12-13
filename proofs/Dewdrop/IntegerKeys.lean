import Dewdrop.Narrowing

namespace Dewdrop

/-- Integer representations accepted by `integer_type` in `self_host/10_frontend/scalar_types.dew`.
    `USize` and `ISize` select the 32- or 64-bit representation for their target. -/
inductive IntegerType where
  | u8 | i8 | u16 | i16 | u32 | i32 | u64 | i64
  deriving DecidableEq

/-- Compiler type IDs, including the target-resolved size types. -/
def integerTypeOfCode (code : UInt32) : Option IntegerType :=
  match code.toNat with
  | 6 => some .u8
  | 11 => some .i8
  | 12 => some .u16
  | 13 => some .i16
  | 1 | 18 => some .u32
  | 2 | 19 => some .i32
  | 3 | 14 => some .u64
  | 4 | 15 => some .i64
  | _ => none

def IntegerType.width : IntegerType → Nat
  | .u8 | .i8 => 8
  | .u16 | .i16 => 16
  | .u32 | .i32 => 32
  | .u64 | .i64 => 64

def IntegerType.storageWidth : IntegerType → Nat
  | .u64 | .i64 => 64
  | _ => 32

def IntegerType.isSigned : IntegerType → Bool
  | .i8 | .i16 | .i32 | .i64 => true
  | _ => false

/-- `sign_bit` uses the storage width, including for signed narrow values. -/
def IntegerType.signBit (ty : IntegerType) : UInt64 :=
  if ty.storageWidth = 64 then 0x8000_0000_0000_0000 else 0x8000_0000

/-- `value_mask`, the initial upper bound in `range_test`. -/
def IntegerType.valueMask : IntegerType → UInt64
  | .u8 => 0xff
  | .u16 => 0xffff
  | .u64 | .i64 => 0xffff_ffff_ffff_ffff
  | _ => 0xffff_ffff

/-- Canonical tape constant bits. Signed narrow integers sign-extend through bit
    31, then zero-extend to the U64 returned by `constant_bits_at`. -/
def IntegerType.encode (ty : IntegerType) (value : BitVec ty.width) : UInt64 :=
  UInt64.ofBitVec (if ty.isSigned then (value.signExtend ty.storageWidth).setWidth 64
                   else value.setWidth 64)

/-- Mathematical value of the source-width two's-complement or unsigned bits. -/
def IntegerType.value (ty : IntegerType) (bits : BitVec ty.width) : Int :=
  if ty.isSigned then bits.toInt else bits.toNat

/-- `signed_order` consumes canonical U64 tape bits and flips the storage sign bit. -/
def signedOrder (ty : IntegerType) (bits : UInt64) : UInt64 :=
  if ty.isSigned then bits ^^^ ty.signBit else bits

/-- The bit operations in `wrap_int_value` for an integer type. -/
def wrapIntegerBits (ty : IntegerType) (bits : UInt64) : UInt64 :=
  match ty with
  | .u8 => bits &&& 0xff
  | .u16 => bits &&& 0xffff
  | .i8 =>
    let low := bits &&& 0xff
    if low &&& 0x80 ≠ 0 then low ||| 0xffff_ff00 else low
  | .i16 =>
    let low := bits &&& 0xffff
    if low &&& 0x8000 ≠ 0 then low ||| 0xffff_0000 else low
  | .u32 | .i32 => bits &&& 0xffff_ffff
  | .u64 | .i64 => bits &&& 0xffff_ffff_ffff_ffff

private theorem bitMask_eq (bits width : Nat) :
    bits &&& 2 ^ width = if bits.testBit width then 2 ^ width else 0 := by
  apply Nat.eq_of_testBit_eq
  intro index
  rw [Nat.testBit_and, Nat.testBit_two_pow]
  by_cases atSign : width = index
  · subst index
    cases bits.testBit width <;> simp [Nat.testBit_two_pow_self]
  · cases bits.testBit width <;> simp [atSign, Nat.testBit_two_pow_of_ne]

private theorem unsignedWrap (bits mask : UInt64) (width : Nat) (fits : width ≤ 64)
    (maskBits : mask.toNat = 2 ^ width - 1) :
    bits &&& mask = UInt64.ofBitVec ((bits.toBitVec.setWidth width).setWidth 64) := by
  apply UInt64.toNat_inj.mp
  change (bits &&& mask).toNat = ((bits.toBitVec.setWidth width).setWidth 64).toNat
  rw [UInt64.toNat_and, maskBits, Nat.and_two_pow_sub_one_eq_mod,
    BitVec.toNat_setWidth_of_le fits, BitVec.toNat_setWidth]
  rfl

private theorem signedNarrowWrap (bits mask sign fill : UInt64) (last : Nat) (fits : last + 1 ≤ 32)
    (maskBits : mask.toNat = 2 ^ (last + 1) - 1) (signBits : sign.toNat = 2 ^ last)
    (fillBits : fill.toNat = 2 ^ 32 - 2 ^ (last + 1)) :
    (let low := bits &&& mask; if low &&& sign ≠ 0 then low ||| fill else low) =
      UInt64.ofBitVec (((bits.toBitVec.setWidth (last + 1)).signExtend 32).setWidth 64) := by
  let source := bits.toBitVec.setWidth (last + 1)
  let low := bits &&& mask
  change (if low &&& sign ≠ 0 then low ||| fill else low) = _
  have lowBits : low.toNat = source.toNat := by
    dsimp only [low, source]
    rw [UInt64.toNat_and, maskBits, Nat.and_two_pow_sub_one_eq_mod, BitVec.toNat_setWidth]
    rfl
  have signTest : (low &&& sign ≠ 0) ↔ source.msb = true := by
    simp only [ne_eq, ← UInt64.toNat_inj]
    rw [UInt64.toNat_and, lowBits, signBits, bitMask_eq,
      BitVec.msb_eq_getLsbD_last, Nat.add_one_sub_one]
    change (if source.toNat.testBit last then 2 ^ last else 0) ≠ 0 ↔
      source.toNat.testBit last = true
    cases source.toNat.testBit last <;> simp
  apply UInt64.toNat_inj.mp
  change (if low &&& sign ≠ 0 then low ||| fill else low).toNat =
    ((source.signExtend 32).setWidth 64).toNat
  rw [BitVec.toNat_setWidth_of_le (by decide : 32 ≤ 64)]
  rw [BitVec.toNat_signExtend, BitVec.toNat_setWidth_of_le fits]
  by_cases negative : source.msb = true
  · rw [ite_eq_left (signTest.mpr negative), ite_eq_left negative, UInt64.toNat_or, lowBits, fillBits]
    have aligned := Nat.dvd_sub (Nat.pow_dvd_pow 2 fits) (Nat.dvd_refl (2 ^ (last + 1)))
    obtain ⟨high, fillValue⟩ := aligned
    rw [fillValue, Nat.or_comm, ← Nat.two_pow_add_eq_or_of_lt source.isLt, Nat.add_comm]
  · rw [ite_eq_right (fun actual => negative (signTest.mp actual)), ite_eq_right negative, Nat.add_zero]
    exact lowBits

/-- `wrap_int_value` encodes the source-width low bits in canonical tape form. -/
theorem wrapIntegerBits_eq_encode (ty : IntegerType) (bits : UInt64) :
    wrapIntegerBits ty bits = ty.encode (bits.toBitVec.setWidth ty.width) := by
  cases ty with
  | u8 => exact unsignedWrap bits 0xff 8 (by decide) rfl
  | i8 => exact signedNarrowWrap bits 0xff 0x80 0xffff_ff00 7 (by decide) rfl rfl rfl
  | u16 => exact unsignedWrap bits 0xffff 16 (by decide) rfl
  | i16 => exact signedNarrowWrap bits 0xffff 0x8000 0xffff_0000 15 (by decide) rfl rfl rfl
  | u32 => exact unsignedWrap bits 0xffff_ffff 32 (by decide) rfl
  | i32 =>
    change _ = UInt64.ofBitVec (((bits.toBitVec.setWidth 32).signExtend 32).setWidth 64)
    rw [BitVec.signExtend_eq]
    exact unsignedWrap bits 0xffff_ffff 32 (by decide) rfl
  | u64 => exact unsignedWrap bits 0xffff_ffff_ffff_ffff 64 (by decide) rfl
  | i64 =>
    change _ = UInt64.ofBitVec (((bits.toBitVec.setWidth 64).signExtend 64).setWidth 64)
    rw [BitVec.signExtend_eq]
    exact unsignedWrap bits 0xffff_ffff_ffff_ffff 64 (by decide) rfl

/-- The storage-width sign-bit toggle is its own inverse. -/
theorem signedOrder_involutive (ty : IntegerType) (bits : UInt64) :
    signedOrder ty (signedOrder ty bits) = bits := by
  by_cases signed : ty.isSigned = true <;> simp [signedOrder, signed, UInt64.xor_assoc]

private theorem signQuotient (bits width : Nat) (fits : bits < 2 ^ width * 2) :
    bits / 2 ^ width = if bits < 2 ^ width then 0 else 1 := by
  have belowTwo := (Nat.div_lt_iff_lt_mul (Nat.two_pow_pos width)).mpr
    (show bits < 2 * 2 ^ width by omega)
  split
  · exact Nat.div_eq_of_lt ‹bits < 2 ^ width›
  · have nonzero := (Nat.le_div_iff_mul_le (Nat.two_pow_pos width)).mpr
      (show 1 * 2 ^ width ≤ bits by omega)
    omega

private theorem xorSign_toInt (bits : BitVec (width + 1)) :
    ((bits.toNat ^^^ 2 ^ width : Nat) : Int) = bits.toInt + (2 ^ width : Nat) := by
  have fits := bits.isLt
  rw [Nat.pow_succ] at fits
  have quotient := signQuotient bits.toNat width fits
  have low : (bits.toNat ^^^ 2 ^ width) % 2 ^ width = bits.toNat % 2 ^ width := by
    rw [Nat.xor_mod_two_pow, Nat.mod_self, Nat.xor_zero]
  have high : (bits.toNat ^^^ 2 ^ width) / 2 ^ width = bits.toNat / 2 ^ width ^^^ 1 := by
    rw [Nat.xor_div_two_pow, Nat.div_self (Nat.two_pow_pos width)]
  have original := Nat.mod_add_div bits.toNat (2 ^ width)
  have flipped := Nat.mod_add_div (bits.toNat ^^^ 2 ^ width) (2 ^ width)
  rw [low, high, quotient] at flipped
  rw [quotient] at original
  rw [BitVec.toInt_eq_toNat_cond, Nat.pow_succ]
  by_cases below : bits.toNat < 2 ^ width
  · rw [ite_eq_left below] at original flipped
    rw [ite_eq_left (by omega)]
    simp only [Nat.mul_zero, Nat.add_zero, Nat.zero_xor, Nat.mul_one] at original flipped
    omega
  · rw [ite_eq_right below] at original flipped
    rw [ite_eq_right (by omega)]
    simp only [Nat.mul_one, Nat.xor_self, Nat.mul_zero, Nat.add_zero] at original flipped
    omega

private def keyOffset (ty : IntegerType) : Int :=
  if ty.isSigned then ty.signBit.toNat else 0

private theorem unsignedKey_toInt (bits : BitVec width) (fits : width ≤ 64) :
    ((UInt64.ofBitVec (bits.setWidth 64)).toNat : Int) = (bits.toNat : Int) + 0 := by
  rw [UInt64.toNat_ofBitVec, BitVec.toNat_setWidth_of_le fits, Int.add_zero]

private theorem signedKey32_toInt (bits : BitVec width) (fits : width ≤ 32) :
    ((UInt64.ofBitVec ((bits.signExtend 32).setWidth 64) ^^^ 0x8000_0000).toNat : Int) =
      bits.toInt + 0x8000_0000 := by
  rw [UInt64.toNat_xor, UInt64.toNat_ofBitVec,
    BitVec.toNat_setWidth_of_le (by decide : 32 ≤ 64)]
  have shift := xorSign_toInt (width := 31) (bits.signExtend 32)
  rw [BitVec.toInt_signExtend_of_le fits] at shift
  exact shift

private theorem signedKey64_toInt (bits : BitVec 64) :
    ((UInt64.ofBitVec ((bits.signExtend 64).setWidth 64) ^^^ 0x8000_0000_0000_0000).toNat : Int) =
      bits.toInt + 0x8000_0000_0000_0000 := by
  rw [BitVec.signExtend_eq, BitVec.setWidth_eq]
  rw [UInt64.toNat_xor, UInt64.toNat_ofBitVec]
  exact xorSign_toInt (width := 63) bits

private theorem signedOrder_toInt (ty : IntegerType) (bits : BitVec ty.width) :
    ((signedOrder ty (ty.encode bits)).toNat : Int) = ty.value bits + keyOffset ty := by
  cases ty <;> first
    | exact unsignedKey_toInt bits (by decide)
    | exact signedKey32_toInt bits (by decide)
    | exact signedKey64_toInt bits

/-- The source integer comparisons, in mathematical integer order. -/
def integerComparison (op : UInt32) (value bound : Int) : Prop :=
  match op.toNat with
  | 256 => value = bound
  | 257 => value ≠ bound
  | 258 => value < bound
  | 259 => value ≤ bound
  | 260 => bound < value
  | _ => bound ≤ value

/-- Unsigned U64 key comparisons agree with source integer comparisons. -/
theorem rangeComparison_signedOrder_iff (op : UInt32) (ty : IntegerType)
    (value bound : BitVec ty.width) :
    rangeComparison op (signedOrder ty (ty.encode value)) (signedOrder ty (ty.encode bound)) ↔
      integerComparison op (ty.value value) (ty.value bound) := by
  have valueKey := signedOrder_toInt ty value
  have boundKey := signedOrder_toInt ty bound
  unfold rangeComparison integerComparison
  split <;> simp_all only <;> omega

private theorem unsignedKey_fits (bits : BitVec width) (fits : width ≤ 64) :
    (UInt64.ofBitVec (bits.setWidth 64)).toNat ≤ 2 ^ width - 1 := by
  rw [UInt64.toNat_ofBitVec, BitVec.toNat_setWidth_of_le fits]
  exact Nat.le_pred_of_lt bits.isLt

private theorem signedKey32_fits (bits : BitVec 32) :
    (UInt64.ofBitVec (bits.setWidth 64) ^^^ 0x8000_0000).toNat ≤ 0xffff_ffff := by
  rw [UInt64.toNat_xor, UInt64.toNat_ofBitVec,
    BitVec.toNat_setWidth_of_le (by decide : 32 ≤ 64)]
  exact Nat.le_pred_of_lt (Nat.xor_lt_two_pow bits.isLt (by decide : 0x8000_0000 < 2 ^ 32))

/-- The compiler's initial interval includes the key of every source value. -/
theorem signedOrder_le_valueMask (ty : IntegerType) (bits : BitVec ty.width) :
    (signedOrder ty (ty.encode bits)).toNat ≤ ty.valueMask.toNat := by
  cases ty <;> first
    | exact unsignedKey_fits bits (by decide)
    | exact signedKey32_fits (bits.signExtend 32)
    | exact Nat.le_pred_of_lt (UInt64.toNat_lt_size (signedOrder .i64 (IntegerType.encode _ bits)))

/-- A successful range implication after narrowing also holds for the source
    integers, provided the selected facts hold for the evaluated key. -/
theorem integerComparison_after_narrowing_sound (ty : IntegerType) (facts : List RangeFact)
    (op : UInt32) (value bound : BitVec ty.width)
    (holds : ∀ fact ∈ facts, fact.Holds (signedOrder ty (ty.encode value)))
    (implies : let interval := narrowRanges ty.valueMask ⟨0, ty.valueMask⟩ facts
               rangeImplies op (signedOrder ty (ty.encode bound)) interval.lower interval.upper = true) :
    integerComparison op (ty.value value) (ty.value bound) :=
  (rangeComparison_signedOrder_iff op ty value bound).mp
    (rangeImplies_after_narrowing_sound ty.valueMask facts op _ _
      (signedOrder_le_valueMask ty value) holds implies)

end Dewdrop
