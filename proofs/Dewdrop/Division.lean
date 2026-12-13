import Dewdrop.IntegerKeys

namespace Dewdrop

/-- The constant-divisor test for unsigned division and remainder strength reduction
    in `lower_operation` in `self_host/10_frontend/scalar_tape.dew`. -/
def unsignedPowerDivisor (divisor : UInt64) : Prop :=
  1 < divisor ∧ divisor &&& (divisor - 1) = 0

private theorem unsignedPowerDivisor_toNat (divisor : UInt64) (guard : unsignedPowerDivisor divisor) :
    1 < divisor.toNat ∧ divisor.toNat.isPowerOfTwo := by
  obtain ⟨aboveOne, singleBit⟩ := guard
  have lower := UInt64.lt_iff_toNat_lt.mp aboveOne
  have subtraction := UInt64.toNat_sub_of_le divisor 1 (UInt64.le_iff_toNat_le.mpr (by omega))
  have bitTest := congrArg UInt64.toNat singleBit
  rw [UInt64.toNat_and, subtraction] at bitTest
  exact ⟨lower, (Nat.and_sub_one_eq_zero_iff_isPowerOfTwo (by omega)).mp bitTest⟩

/-- The shift count calculated by repeatedly shifting the divisor right by one
    until it reaches one. Each right shift divides an unsigned word by two. -/
def powerDivisorShift (power : Nat) : Nat :=
  if 1 < power then powerDivisorShift (power / 2) + 1 else 0
termination_by power
decreasing_by omega

theorem powerDivisorShift_eq_log2 (power : Nat) : powerDivisorShift power = power.log2 := by
  rw [powerDivisorShift, Nat.log2_def]
  split <;> rename_i large
  · rw [ite_eq_left (by omega), powerDivisorShift_eq_log2]
  · rw [ite_eq_right (by omega)]
termination_by power
decreasing_by omega

/-- Once the raw U64 divisor passes the compiler's test and fits the source type,
    replacing unsigned division by a logical shift and unsigned remainder by a
    bit mask preserves the result. The count is below the source width. -/
theorem unsignedPowerDivision_sound (numerator : BitVec width) (divisor : UInt64)
    (fits : divisor.toNat < 2 ^ width) (guard : unsignedPowerDivisor divisor) :
    let sourceDivisor := BitVec.ofNat width divisor.toNat
    let count := powerDivisorShift divisor.toNat
    let mask := BitVec.ofNat width (divisor - 1).toNat
    (numerator / sourceDivisor = numerator >>> count) ∧
      (numerator % sourceDivisor = numerator &&& mask) ∧ 0 < count ∧ count < width := by
  obtain ⟨aboveOne, power⟩ := unsignedPowerDivisor_toNat divisor guard
  obtain ⟨exponent, exactPower⟩ := power
  have count : powerDivisorShift divisor.toNat = exponent := by
    rw [powerDivisorShift_eq_log2, exactPower, Nat.log2_two_pow]
  have exponentFits : exponent < width := by
    rw [exactPower] at fits
    exact (Nat.pow_lt_pow_iff_right (by decide : 1 < 2)).mp fits
  have exponentPositive : 0 < exponent := by
    cases exponent with
    | zero => simp_all
    | succ => omega
  have subtraction : (divisor - 1).toNat = divisor.toNat - 1 := by
    apply UInt64.toNat_sub_of_le
    rw [UInt64.le_iff_toNat_le]
    change 1 ≤ divisor.toNat
    omega
  dsimp only
  rw [count]
  refine ⟨?_, ?_, exponentPositive, exponentFits⟩
  · have asPower : BitVec.ofNat width divisor.toNat = BitVec.twoPow width exponent := by
      apply BitVec.eq_of_toNat_eq
      rw [BitVec.toNat_ofNat, BitVec.toNat_twoPow, exactPower]
    rw [asPower]
    exact BitVec.udiv_twoPow_eq_of_lt exponentFits
  · apply BitVec.eq_of_toNat_eq
    have divisorNat : (BitVec.ofNat width divisor.toNat).toNat = divisor.toNat := by
      rw [BitVec.toNat_ofNat, Nat.mod_eq_of_lt fits]
    have maskNat : (BitVec.ofNat width (divisor - 1).toNat).toNat = divisor.toNat - 1 := by
      rw [BitVec.toNat_ofNat, subtraction, Nat.mod_eq_of_lt (by omega)]
    rw [BitVec.toNat_umod, BitVec.toNat_and, divisorNat, maskNat, exactPower,
      Nat.and_two_pow_sub_one_eq_mod]

/-- The successful final `range_implies` test for `divisor != 0` makes the omitted
    zero guard in `lower_division` unreachable for every value satisfying the facts. -/
theorem lowerDivision_nonzero_of_range (ty : IntegerType) (divisor : BitVec ty.width)
    (facts : List RangeFact)
    (holds : ∀ fact ∈ facts, fact.Holds (signedOrder ty (ty.encode divisor)))
    (implies : let interval := narrowRanges ty.valueMask ⟨0, ty.valueMask⟩ facts
               rangeImplies 257 (signedOrder ty 0) interval.lower interval.upper = true) :
    ty.value divisor ≠ 0 := by
  have zeroBits : ty.encode (0#ty.width) = 0 := by cases ty <;> decide
  have zeroValue : ty.value (0#ty.width) = 0 := by cases ty <;> decide
  rw [← zeroValue]
  have comparison := integerComparison_after_narrowing_sound ty facts 257 divisor (0#ty.width)
    holds (by simpa only [zeroBits] using implies)
  exact comparison

end Dewdrop
