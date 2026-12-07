import Std
import Dewdrop.SignedDivision
import Dewdrop.AxiomAudit

/-!
# Checked numeric runtime helpers

Models every Dew function in `runtime/checked/numeric.dew`:
`absolute_word`, `dd_div`, `dd_rem`, `dd_power`, `dd_power64`,
`dd_numeric_trap`, and `dd_assert`. `checked_trap(code)` aborts with diagnostic
index `code` (exit code `70`, modeled by `Outcome.trap code`). `dd_div` and
`dd_rem` discharge the nonzero-divisor precondition of `divide_nonzero` /
`remainder_nonzero` on every call site (including after `absolute_word(right)`).
`UInt32` and `UInt64` match Dew's wrapping `BitVec 32` / `BitVec 64` arithmetic.
-/

namespace Dewdrop.CheckedNumeric

/-- Result of a checked runtime numeric helper: returned value or trap code. -/
inductive Outcome (α : Type) where
  | ok (value : α)
  | trap (code : Nat)
  deriving DecidableEq, Repr

private theorem bv_shr1_lt {w} {x : BitVec w} (h : x ≠ 0) : (x >>> 1).toNat < x.toNat := by
  have : 0 < x.toNat := Nat.pos_of_ne_zero fun hz => h (BitVec.eq_of_toNat_eq hz)
  simp [Nat.shiftRight_eq_div_pow]; omega

/-- Width-polymorphic modular exponentiation, binary-exponentiation loop, and step count. -/
def powBV {w} (base : BitVec w) : Nat → BitVec w
  | 0 => 1
  | n + 1 => powBV base n * base

def powerLoop {w} (remaining factor result : BitVec w) : BitVec w :=
  if remaining = 0 then result
  else powerLoop (remaining >>> 1) (factor * factor)
         (if (remaining &&& 1#w) ≠ 0 then result * factor else result)
termination_by remaining.toNat
decreasing_by exact bv_shr1_lt ‹_›

def powerSteps {w} (remaining : BitVec w) : Nat :=
  if remaining = 0 then 0 else 1 + powerSteps (remaining >>> 1)
termination_by remaining.toNat
decreasing_by exact bv_shr1_lt ‹_›

/-- Exact modular exponentiation on `UInt32` and `UInt64`. -/
def pow32 (base : UInt32) (n : Nat) : UInt32 := .ofBitVec (powBV base.toBitVec n)
def pow64 (base : UInt64) (n : Nat) : UInt64 := .ofBitVec (powBV base.toBitVec n)
instance : Pow UInt32 Nat := ⟨pow32⟩
instance : Pow UInt64 Nat := ⟨pow64⟩

/-- Models `absolute_word` in `runtime/checked/numeric.dew` (`INT32_MIN ↦ 2^31`). -/
def absolute_word (value : UInt32) : UInt32 :=
  if (value >>> 31) = 0 then value else 0 - value

/-- Models `dd_div` in `runtime/checked/numeric.dew`. -/
def dd_div (left right signed : UInt32) : Outcome UInt32 :=
  if right = 0 then .trap 34
  else if signed = 0 then .ok (left / right)
  else if left = 2147483648 && right = 4294967295 then .trap 35
  else
    let q := absolute_word left / absolute_word right
    .ok (if ((left ^^^ right) >>> 31) = 0 then q else 0 - q)

/-- Models `dd_rem` in `runtime/checked/numeric.dew`. -/
def dd_rem (left right signed : UInt32) : Outcome UInt32 :=
  if right = 0 then .trap 34
  else if signed = 0 then .ok (left % right)
  else
    let r := absolute_word left % absolute_word right
    .ok (if (left >>> 31) = 0 then r else 0 - r)

/-- Binary-exponentiation loops, step counts, `dd_power`, and `dd_power64`. -/
def powerLoop32 (remaining factor result : UInt32) : UInt32 :=
  .ofBitVec (powerLoop remaining.toBitVec factor.toBitVec result.toBitVec)
def powerSteps32 (remaining : UInt32) : Nat := powerSteps remaining.toBitVec
def dd_power (base exponent signed : UInt32) : Outcome UInt32 :=
  if signed ≠ 0 && (exponent >>> 31) ≠ 0 then .trap 40 else .ok (powerLoop32 exponent base 1)

def powerLoop64 (remaining factor result : UInt64) : UInt64 :=
  .ofBitVec (powerLoop remaining.toBitVec factor.toBitVec result.toBitVec)
def powerSteps64 (remaining : UInt64) : Nat := powerSteps remaining.toBitVec
def dd_power64 (base exponent : UInt64) (signed : UInt32) : Outcome UInt64 :=
  if signed ≠ 0 && (exponent >>> 63) ≠ 0 then .trap 40 else .ok (powerLoop64 exponent base 1)

/-- Models `dd_numeric_trap` and `dd_assert` in `runtime/checked/numeric.dew`. -/
def dd_numeric_trap (reason : UInt32) : Outcome UInt32 :=
  .trap ((34 : UInt32) + (if reason < 5 then reason else 5)).toNat
def dd_assert (ok : UInt32) : Outcome UInt32 :=
  if ok = 0 then .trap 38 else .ok ok

/-! ### Bit-level helpers and `absolute_word` -/

private theorem bv_toNat_lt_iff_msb_false {n} (x : BitVec (n + 1)) :
    x.toNat < 2 ^ n ↔ x.msb = false := by
  have h1 := BitVec.toInt_eq_msb_cond (x := x)
  have h2 := BitVec.toInt_lt (x := x)
  have h3 := BitVec.le_toInt x
  have hpow : ((2 ^ n : Nat) : Int) = (2 : Int) ^ n := Int.natCast_pow 2 n
  have h2n : ((2 ^ (n + 1) : Nat) : Int) = 2 * ((2 ^ n : Nat) : Int) := by
    rw [Nat.pow_succ, Nat.mul_comm, Int.natCast_mul]; rfl
  rw [h2n] at h1; rw [Nat.add_sub_cancel, ← hpow] at h2 h3
  cases h : x.msb <;> (simp only [h, Bool.false_eq_true, ↓reduceIte] at h1; simp; omega)

private theorem bv_shr_last_eq_zero {n} (x : BitVec (n + 1)) :
    x >>> n = 0 ↔ x.msb = false := by
  rw [← bv_toNat_lt_iff_msb_false, BitVec.toNat_eq]
  simp [Nat.shiftRight_eq_div_pow, Nat.div_eq_zero_iff]

private theorem u32_shr31_eq_zero (x : UInt32) : (x >>> 31) = 0 ↔ x.toBitVec.msb = false := by
  rw [← UInt32.toBitVec_inj]; simpa [UInt32.toBitVec_shiftRight] using bv_shr_last_eq_zero x.toBitVec

private theorem u64_shr63_eq_zero (x : UInt64) : (x >>> 63) = 0 ↔ x.toBitVec.msb = false := by
  rw [← UInt64.toBitVec_inj]; simpa [UInt64.toBitVec_shiftRight] using bv_shr_last_eq_zero x.toBitVec

private theorem u32_eq_iff_toInt (x c : UInt32) :
    x = c ↔ x.toBitVec.toInt = c.toBitVec.toInt :=
  ⟨fun h => h ▸ rfl, fun h => UInt32.toBitVec_inj.mp (BitVec.toInt_inj.mp h)⟩

theorem absolute_word_toBitVec (value : UInt32) :
    (absolute_word value).toBitVec =
      if value.toBitVec.msb then -value.toBitVec else value.toBitVec := by
  have h := u32_shr31_eq_zero value
  unfold absolute_word; cases hm : value.toBitVec.msb <;> simp_all

theorem absolute_word_toNat (value : UInt32) :
    (absolute_word value).toNat = value.toBitVec.toInt.natAbs := by
  have h1 : (absolute_word value).toNat = (absolute_word value).toBitVec.toNat := rfl
  rw [h1, absolute_word_toBitVec, BitVec.toInt_eq_msb_cond]
  cases hm : value.toBitVec.msb
  · simp
  · have hge : 2 ^ 31 ≤ value.toBitVec.toNat :=
      Nat.not_lt.mp fun hlt => by simp [(bv_toNat_lt_iff_msb_false _).mp hlt] at hm
    have hlt := value.toBitVec.isLt
    simp only [↓reduceIte, BitVec.toNat_neg]; omega

/-- `absolute_word` preserves nonzeroness (discharging `u32_div_nonzero` / `u32_rem_nonzero`). -/
theorem absolute_word_eq_zero_iff (value : UInt32) :
    absolute_word value = 0 ↔ value = 0 := by
  rw [← UInt32.toNat_inj, absolute_word_toNat]
  exact ⟨fun h => UInt32.toBitVec_inj.mp (BitVec.toInt_inj.mp (by simpa using Int.natAbs_eq_zero.mp h)),
    fun h => by subst h; decide⟩

theorem absolute_word_int32_min : absolute_word 0x80000000 = 0x80000000 := by decide

/-! ### `dd_div` specification -/

theorem dd_div_trap34_iff (left right signed : UInt32) :
    dd_div left right signed = .trap 34 ↔ right = 0 := by
  unfold dd_div
  by_cases hr : right = 0 <;> by_cases hs : signed = 0 <;>
    by_cases h1 : left = 2147483648 <;> by_cases h2 : right = 4294967295 <;> simp_all

theorem dd_div_trap35_iff (left right signed : UInt32) :
    dd_div left right signed = .trap 35 ↔
      signed ≠ 0 ∧ left = 0x80000000 ∧ right = 0xffffffff := by
  unfold dd_div
  by_cases hr : right = 0 <;> by_cases hs : signed = 0 <;>
    by_cases h1 : left = 2147483648 <;> by_cases h2 : right = 4294967295 <;> simp_all

theorem dd_div_trap_codes (left right signed : UInt32) (code : Nat)
    (htrap : dd_div left right signed = .trap code) : code = 34 ∨ code = 35 := by
  unfold dd_div at htrap
  by_cases hr : right = 0 <;> by_cases hs : signed = 0 <;>
    by_cases h1 : left = 2147483648 <;> by_cases h2 : right = 4294967295 <;> simp_all

theorem dd_div_unsigned (left right : UInt32) (hr : right ≠ 0) :
    dd_div left right 0 = .ok (left / right) := by simp [dd_div, hr]

private theorem dd_div_signed_bits (left right : UInt32) :
    (if ((left ^^^ right) >>> 31) = 0 then absolute_word left / absolute_word right
     else 0 - (absolute_word left / absolute_word right)).toBitVec =
      SignedDivision.foldStorage .quotient left.toBitVec right.toBitVec := by
  have h := u32_shr31_eq_zero (left ^^^ right)
  simp only [UInt32.toBitVec_xor, BitVec.msb_xor] at h
  unfold SignedDivision.foldStorage
  cases hm : (left.toBitVec.msb != right.toBitVec.msb) <;> simp_all [absolute_word_toBitVec]

/-- Signed `dd_div` returns the exact truncated-toward-zero 32-bit signed quotient
for every non-trapping pair `(left, right)`, including `INT32_MIN` when `right ≠ -1`. -/
theorem dd_div_signed_exact (left right signed : UInt32)
    (hs : signed ≠ 0) (hr : right ≠ 0)
    (hnoOverflow : ¬ (left = 0x80000000 ∧ right = 0xffffffff)) :
    ∃ q, dd_div left right signed = .ok q ∧
      q.toBitVec.toInt = Int.tdiv left.toBitVec.toInt right.toBitVec.toInt := by
  refine ⟨if ((left ^^^ right) >>> 31) = 0 then absolute_word left / absolute_word right
      else 0 - (absolute_word left / absolute_word right),
    by simp [dd_div, hr, hs, hnoOverflow], ?_⟩
  rw [dd_div_signed_bits, SignedDivision.foldStorage_eq]
  simpa [SignedDivision.Operation.eval] using
    SignedDivision.source_result_fits .quotient left.toBitVec right.toBitVec
      (by simpa [u32_eq_iff_toInt right 0] using hr)
      fun _ ⟨hl, hr'⟩ => hnoOverflow
        ⟨(u32_eq_iff_toInt left 0x80000000).mpr (hl.trans (by decide)),
         (u32_eq_iff_toInt right 0xffffffff).mpr (hr'.trans (by decide))⟩

/-- `INT32_MIN` boundary corollary: `dd_div` succeeds whenever `right ∉ {0, 0xffffffff}`. -/
theorem dd_div_int32_min_non_neg_one (right signed : UInt32)
    (hs : signed ≠ 0) (hr : right ≠ 0) (hnotNegOne : right ≠ 0xffffffff) :
    ∃ q, dd_div 0x80000000 right signed = .ok q ∧
      q.toBitVec.toInt = Int.tdiv (-2147483648) right.toBitVec.toInt := by
  obtain ⟨q, hok, hint⟩ :=
    dd_div_signed_exact 0x80000000 right signed hs hr fun ⟨_, h⟩ => hnotNegOne h
  exact ⟨q, hok, (by decide : (0x80000000 : UInt32).toBitVec.toInt = -2147483648) ▸ hint⟩

/-! ### `dd_rem` specification -/

theorem dd_rem_trap34_iff (left right signed : UInt32) :
    dd_rem left right signed = .trap 34 ↔ right = 0 := by
  unfold dd_rem; by_cases hr : right = 0 <;> by_cases hs : signed = 0 <;> simp_all

theorem dd_rem_never_traps_nonzero (left right signed : UInt32) (hr : right ≠ 0) :
    ∀ code, dd_rem left right signed ≠ .trap code := by
  intro code; unfold dd_rem; by_cases hs : signed = 0 <;> simp [hr, hs]

/-- Signed `dd_rem` never traps on `INT32_MIN % -1` and returns `.ok 0`. -/
theorem dd_rem_int32_min_neg_one (signed : UInt32) (hs : signed ≠ 0) :
    dd_rem 0x80000000 0xffffffff signed = .ok 0 := by simp [dd_rem, hs]; decide

theorem dd_rem_unsigned (left right : UInt32) (hr : right ≠ 0) :
    dd_rem left right 0 = .ok (left % right) := by simp [dd_rem, hr]

private theorem dd_rem_signed_bits (left right : UInt32) :
    (if (left >>> 31) = 0 then absolute_word left % absolute_word right
     else 0 - (absolute_word left % absolute_word right)).toBitVec =
      SignedDivision.foldStorage .remainder left.toBitVec right.toBitVec := by
  have h := u32_shr31_eq_zero left
  unfold SignedDivision.foldStorage
  cases hm : left.toBitVec.msb <;> simp_all [absolute_word_toBitVec]

/-- Signed `dd_rem` returns the exact truncated-toward-zero 32-bit signed remainder
for every nonzero divisor, satisfying `left = right * Int.tdiv left right + r`. -/
theorem dd_rem_signed_exact (left right signed : UInt32)
    (hs : signed ≠ 0) (hr : right ≠ 0) :
    ∃ r, dd_rem left right signed = .ok r ∧
      r.toBitVec.toInt = Int.tmod left.toBitVec.toInt right.toBitVec.toInt ∧
      left.toBitVec.toInt =
        right.toBitVec.toInt * Int.tdiv left.toBitVec.toInt right.toBitVec.toInt +
          r.toBitVec.toInt := by
  have hrInt : (if (left >>> 31) = 0 then absolute_word left % absolute_word right
      else 0 - (absolute_word left % absolute_word right)).toBitVec.toInt =
      Int.tmod left.toBitVec.toInt right.toBitVec.toInt := by
    rw [dd_rem_signed_bits, SignedDivision.foldStorage_eq]
    simpa [SignedDivision.Operation.eval] using
      SignedDivision.source_result_fits .remainder left.toBitVec right.toBitVec
        (by simpa [u32_eq_iff_toInt right 0] using hr) fun h => nomatch h
  exact ⟨_, by simp [dd_rem, hr, hs], hrInt,
    hrInt ▸ (Int.mul_tdiv_add_tmod left.toBitVec.toInt right.toBitVec.toInt).symm⟩

/-- Combined quotient-remainder identity whenever both `dd_div` and `dd_rem` succeed. -/
theorem dd_div_rem_signed_identity (left right signed : UInt32)
    (hs : signed ≠ 0) (hr : right ≠ 0)
    (hnoOverflow : ¬ (left = 0x80000000 ∧ right = 0xffffffff)) :
    ∃ q r, dd_div left right signed = .ok q ∧ dd_rem left right signed = .ok r ∧
      left.toBitVec.toInt = right.toBitVec.toInt * q.toBitVec.toInt + r.toBitVec.toInt := by
  obtain ⟨q, hdiv, hq⟩ := dd_div_signed_exact left right signed hs hr hnoOverflow
  obtain ⟨r, hrem, _, hid⟩ := dd_rem_signed_exact left right signed hs hr
  exact ⟨q, r, hdiv, hrem, hq ▸ hid⟩

/-! ### Unified `BitVec` exponentiation and `dd_power` / `dd_power64` specifications -/

private theorem powBV_mul_two {w} (x : BitVec w) (n : Nat) :
    powBV (x * x) n = powBV x (2 * n) := by
  induction n with
  | zero => rfl
  | succ n ih =>
    rw [powBV, ih, show 2 * (n + 1) = 2 * n + 1 + 1 by omega, powBV, powBV, BitVec.mul_assoc]

private theorem powBV_toNat {w} (base : BitVec w) (n : Nat) :
    (powBV base n).toNat = base.toNat ^ n % 2 ^ w := by
  induction n with
  | zero => simp [powBV]
  | succ n ih => rw [powBV, BitVec.toNat_mul, ih, Nat.pow_succ, Nat.mod_mul_mod]

private theorem powerLoop_spec {w} (remaining factor result : BitVec w) :
    powerLoop remaining factor result = result * powBV factor remaining.toNat := by
  unfold powerLoop; split
  · rename_i hz; simp [hz, powBV]
  · rename_i hz
    have hpos : 0 < remaining.toNat := Nat.pos_of_ne_zero fun h => hz (BitVec.eq_of_toNat_eq h)
    have hand : (remaining &&& 1#w).toNat = remaining.toNat % 2 := by
      rw [BitVec.toNat_and, BitVec.toNat_ofNat,
        Nat.mod_eq_of_lt (Nat.lt_of_le_of_lt hpos remaining.isLt), Nat.and_one_is_mod]
    rw [powerLoop_spec (remaining >>> 1), BitVec.toNat_ushiftRight, Nat.shiftRight_eq_div_pow,
      Nat.pow_one, powBV_mul_two]
    generalize hq : remaining.toNat / 2 = q
    split <;> rename_i hodd
    · have : (remaining &&& 1#w).toNat ≠ 0 := fun h => hodd (BitVec.eq_of_toNat_eq h)
      rw [show remaining.toNat = 2 * q + 1 by omega, powBV, BitVec.mul_assoc, BitVec.mul_comm factor]
    · have : (remaining &&& 1#w).toNat = 0 := by rw [Classical.not_not.mp hodd]; rfl
      rw [show remaining.toNat = 2 * q by omega]
termination_by remaining.toNat
decreasing_by exact bv_shr1_lt ‹_›

private theorem powerSteps_le {w} (k : Nat) (remaining : BitVec w)
    (hlt : remaining.toNat < 2 ^ k) : powerSteps remaining ≤ k := by
  induction k generalizing remaining with
  | zero =>
    rw [powerSteps]
    simp [BitVec.eq_of_toNat_eq (by simp at hlt ⊢; omega : remaining.toNat = (0 : BitVec w).toNat)]
  | succ k ih =>
    rw [powerSteps]; split
    · exact Nat.zero_le _
    · have := ih (remaining >>> 1) (by simp [Nat.shiftRight_eq_div_pow, Nat.pow_succ] at hlt ⊢; omega)
      omega

theorem pow32_toNat (base : UInt32) (n : Nat) :
    (base ^ n).toNat = base.toNat ^ n % 2 ^ 32 := powBV_toNat base.toBitVec n

/-- `powerLoop32` terminates in at most 32 iterations (31 for nonnegative signed exponents). -/
theorem powerSteps32_le_32 (exponent : UInt32) : powerSteps32 exponent ≤ 32 :=
  powerSteps_le 32 exponent.toBitVec exponent.toBitVec.isLt

theorem powerSteps32_le_31_of_nonneg (exponent : UInt32) (h : (exponent >>> 31) = 0) :
    powerSteps32 exponent ≤ 31 :=
  powerSteps_le 31 exponent.toBitVec
    ((bv_toNat_lt_iff_msb_false _).mpr ((u32_shr31_eq_zero _).mp h))

theorem dd_power_trap40_iff (base exponent signed : UInt32) :
    dd_power base exponent signed = .trap 40 ↔ signed ≠ 0 ∧ exponent.toBitVec.toInt < 0 := by
  simp [dd_power, u32_shr31_eq_zero, BitVec.msb_eq_toInt]

theorem dd_power_exact (base exponent signed : UInt32)
    (hok : ¬ (signed ≠ 0 ∧ exponent.toBitVec.toInt < 0)) :
    dd_power base exponent signed = .ok (base ^ exponent.toNat) ∧ powerSteps32 exponent ≤ 32 :=
  ⟨by simp [dd_power, u32_shr31_eq_zero, BitVec.msb_eq_toInt, hok, powerLoop32, powerLoop_spec]; rfl,
   powerSteps32_le_32 exponent⟩

theorem pow64_toNat (base : UInt64) (n : Nat) :
    (base ^ n).toNat = base.toNat ^ n % 2 ^ 64 := powBV_toNat base.toBitVec n

/-- `powerLoop64` terminates in at most 64 iterations (63 for nonnegative signed exponents). -/
theorem powerSteps64_le_64 (exponent : UInt64) : powerSteps64 exponent ≤ 64 :=
  powerSteps_le 64 exponent.toBitVec exponent.toBitVec.isLt

theorem powerSteps64_le_63_of_nonneg (exponent : UInt64) (h : (exponent >>> 63) = 0) :
    powerSteps64 exponent ≤ 63 :=
  powerSteps_le 63 exponent.toBitVec
    ((bv_toNat_lt_iff_msb_false _).mpr ((u64_shr63_eq_zero _).mp h))

theorem dd_power64_trap40_iff (base exponent : UInt64) (signed : UInt32) :
    dd_power64 base exponent signed = .trap 40 ↔ signed ≠ 0 ∧ exponent.toBitVec.toInt < 0 := by
  simp [dd_power64, u64_shr63_eq_zero, BitVec.msb_eq_toInt]

theorem dd_power64_exact (base exponent : UInt64) (signed : UInt32)
    (hok : ¬ (signed ≠ 0 ∧ exponent.toBitVec.toInt < 0)) :
    dd_power64 base exponent signed = .ok (base ^ exponent.toNat) ∧ powerSteps64 exponent ≤ 64 :=
  ⟨by simp [dd_power64, u64_shr63_eq_zero, BitVec.msb_eq_toInt, hok, powerLoop64, powerLoop_spec]; rfl,
   powerSteps64_le_64 exponent⟩

/-! ### `dd_numeric_trap` and `dd_assert` specifications -/

theorem dd_numeric_trap_spec (reason : UInt32) :
    ∃ code, dd_numeric_trap reason = .trap code ∧
      34 ≤ code ∧ code ≤ 39 ∧ code = 34 + min reason.toNat 5 := by
  refine ⟨_, rfl, ?_⟩
  by_cases h : reason < 5
  · have : reason.toNat < 5 := h
    simp only [h, ↓reduceIte, UInt32.toNat_add, UInt32.reduceToNat]; omega
  · have : 5 ≤ reason.toNat := Nat.not_lt.mp h
    simp only [h, ↓reduceIte, UInt32.reduceAdd, UInt32.reduceToNat]; omega

theorem dd_assert_trap38_iff (ok : UInt32) :
    dd_assert ok = .trap 38 ↔ ok = 0 := by
  unfold dd_assert; by_cases h : ok = 0 <;> simp [h]

theorem dd_assert_ok (ok : UInt32) (h : ok ≠ 0) :
    dd_assert ok = .ok ok := by simp [dd_assert, h]

end Dewdrop.CheckedNumeric

#audit_dewdrop_proofs Dewdrop.CheckedNumeric
