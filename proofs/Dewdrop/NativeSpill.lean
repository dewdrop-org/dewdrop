import Std

/-!
# Native scalar stack homes

This is the memory arm of native_slot and native_spill in
self_host/30_backends/native_machine.dew, with x86_slot, arm_slot and rv_slot in their
respective backend files. A home reaching this path has already been
classified as a stack home. Prologue layout uses the actual allocated
home count, including the reduced x86 count where the compiler selects
the compact register-only layout.

The ABI provides a mapped, writable frame and a stable frame pointer at
each access. This model describes scalar integer/GPR homes, including the
compiler-managed frame mark. Long AArch64 and RV64 paths assume correct
immediate materialization and reserve X11 or X29 respectively as address
scratch. A store source must survive that address calculation.
Register allocation, SIMD homes, dynamic stack allocations, and execution
of stack probes have separate contracts.
-/

namespace Dewdrop.NativeSpill

inductive Target where
  | x86 | aarch64 | rv64
  deriving DecidableEq

inductive Width where
  | narrow | wide
  deriving DecidableEq

def Width.bytes : Width → Nat
  | .narrow => 4
  | .wide => 8

theorem Width.byte_bounds (width : Width) : 0 < width.bytes ∧ width.bytes ≤ 8 := by
  cases width <;> decide

def distance (home : Nat) : Nat := 8 * (home + 1)

def distanceWord (home : BitVec 32) : BitVec 32 := (home + 1#32) <<< (3 : Nat)

theorem distanceWord_exact {home : BitVec 32} (fits : distance home.toNat < 2^32) :
    (distanceWord home).toNat = distance home.toNat := by
  rw [distanceWord, BitVec.toNat_shiftLeft, BitVec.toNat_add, Nat.shiftLeft_eq]
  change ((home.toNat + 1) % 2^32 * 8) % 2^32 = _
  unfold distance at *
  rw [Nat.mod_eq_of_lt (by omega : home.toNat + 1 < 2^32), Nat.mod_eq_of_lt (by omega)]
  omega

def extent (homes padding : Nat) : Nat := 16 * ((homes * 8 + padding + 15) / 16)

def extentWord (homes padding : BitVec 32) : BitVec 32 :=
  (homes * 8#32 + padding + 15#32) &&& 0xfffffff0#32

private theorem extent_mask (n : BitVec 32) :
    n &&& 0xfffffff0#32 = (n >>> (4 : Nat)) <<< (4 : Nat) := by
  have mask : ∀ i : Fin 32, (0xfffffff0#32).getLsbD i.val = !decide (i.val < 4) := by
    decide +kernel
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  have atBit := mask ⟨i, hi⟩
  change (0xfffffff0#32).getLsbD i = !decide (i < 4) at atBit
  by_cases low : i < 4
  · simp [atBit, low]
  · have cancel : 4 + (i - 4) = i := by omega
    simp [atBit, low, hi, cancel]

theorem extentWord_exact {homes padding : BitVec 32}
    (inputFits : homes.toNat * 8 + padding.toNat + 15 < 2^32) :
    (extentWord homes padding).toNat = extent homes.toNat padding.toNat := by
  rw [extentWord, extent_mask, BitVec.toNat_shiftLeft, BitVec.toNat_ushiftRight,
    BitVec.toNat_add, BitVec.toNat_add, BitVec.toNat_mul, Nat.shiftRight_eq_div_pow, Nat.shiftLeft_eq]
  have scaled : homes.toNat * 8 < 2^32 := by omega
  have padded : homes.toNat * 8 + padding.toNat < 2^32 := by omega
  change ((((homes.toNat * 8) % 2^32 + padding.toNat) % 2^32 + 15) % 2^32 / 16 * 16) % 2^32 = _
  rw [Nat.mod_eq_of_lt scaled, Nat.mod_eq_of_lt padded, Nat.mod_eq_of_lt inputFits,
    Nat.mod_eq_of_lt (by omega)]
  unfold extent
  omega

theorem extent_covers (homes padding : Nat) : 8 * homes + padding ≤ extent homes padding := by
  unfold extent
  omega

theorem extent_aligned (homes padding : Nat) : extent homes padding % 16 = 0 := by
  unfold extent
  omega

def armSavedCount (homes : Nat) : Nat := min homes 5

def armPadding (homes : Nat) : Nat := max 32 (8 * armSavedCount homes)

def armPaddingWord (homes : BitVec 32) : BitVec 32 := if homes < 5#32 then 32#32 else 40#32

theorem armPaddingWord_exact (homes : BitVec 32) :
    (armPaddingWord homes).toNat = armPadding homes.toNat := by
  unfold armPaddingWord armPadding armSavedCount
  split
  · rename_i h
    change homes.toNat < 5 at h
    have less : homes.toNat ≤ 5 := by omega
    rw [Nat.min_eq_left less, Nat.max_eq_left (by omega)]
    rfl
  · rename_i h
    change ¬homes.toNat < 5 at h
    rw [Nat.min_eq_right (by omega), Nat.max_eq_right (by decide)]
    rfl

theorem armExtentWord_exact {homes : BitVec 32}
    (inputFits : homes.toNat * 8 + armPadding homes.toNat + 15 < 2^32) :
    (extentWord homes (armPaddingWord homes)).toNat = extent homes.toNat (armPadding homes.toNat) := by
  rw [extentWord_exact (by rwa [armPaddingWord_exact]), armPaddingWord_exact]

/-- Entry SP is measured on arrival at the callee. On x86 CALL has
already pushed the return address. The scalar prologues then reserve
8 bytes for old RBP or 16 bytes for FP and the link register. -/
def headerBytes : Target → Nat
  | .x86 => 8
  | .aarch64 | .rv64 => 16

def framePointer (target : Target) (entrySP : Nat) : Nat :=
  entrySP - headerBytes target

def stackPointer (fp homes padding : Nat) : Nat := fp - extent homes padding

def homeAddress (fp home : Nat) : Nat := fp - distance home

def armSaveAddress (fp homes padding saved : Nat) : Nat :=
  stackPointer fp homes padding + 8 * saved

def Separate (left leftWidth right rightWidth : Nat) : Prop :=
  left + leftWidth ≤ right ∨ right + rightWidth ≤ left

theorem home_in_frame {fp homes padding home : Nat} (allocated : extent homes padding ≤ fp)
    (active : home < homes) (width : Width) :
    stackPointer fp homes padding ≤ homeAddress fp home ∧
      homeAddress fp home + width.bytes ≤ fp := by
  have extentFits := extent_covers homes padding
  have bounded := width.byte_bounds
  unfold stackPointer homeAddress distance
  omega

theorem prologue_home_in_frame {target : Target} {entrySP homes padding home : Nat}
    (allocated : headerBytes target + extent homes padding ≤ entrySP) (active : home < homes)
    (width : Width) :
    let fp := framePointer target entrySP
    entrySP - headerBytes target - extent homes padding ≤ homeAddress fp home ∧
      homeAddress fp home + width.bytes ≤ fp := by
  have frame : extent homes padding ≤ framePointer target entrySP := by unfold framePointer; omega
  exact home_in_frame frame active width

theorem home_address_aligned {fp homes padding home : Nat} (allocated : extent homes padding ≤ fp)
    (active : home < homes) (aligned : fp % 8 = 0) : homeAddress fp home % 8 = 0 := by
  have inFrame : distance home ≤ extent homes padding := by
    have extentFits := extent_covers homes padding
    unfold distance
    omega
  have bound := Nat.le_trans inFrame allocated
  unfold homeAddress distance at *
  omega

/-- Different final home numbers give disjoint byte ranges, regardless
of the 32-bit or 64-bit width of either access. -/
theorem homes_separate {fp homes padding first other : Nat} (allocated : extent homes padding ≤ fp)
    (fActive : first < homes) (oActive : other < homes) (distinct : first ≠ other)
    (fWidth oWidth : Width) :
    Separate (homeAddress fp first) fWidth.bytes (homeAddress fp other) oWidth.bytes := by
  have extentFits := extent_covers homes padding
  have fBound := fWidth.byte_bounds
  have oBound := oWidth.byte_bounds
  unfold Separate homeAddress distance
  omega

/-- The ordinary callee saves are wide writes to home numbers below the
spill indices. Allocation and save count are the caller's layout facts. -/
theorem ordinary_save_separate {fp homes padding saved spill saveCount : Nat}
    (allocated : extent homes padding ≤ fp) (saveActive : saved < saveCount)
    (spillActive : spill < homes) (afterSaves : saveCount ≤ spill) (width : Width) :
    Separate (homeAddress fp saved) 8 (homeAddress fp spill) width.bytes :=
  homes_separate allocated (by omega) spillActive (by omega) .wide width

/-- AArch64 Windows saves at SP+8*saved. The complete save extent must
fit below the scalar homes, including rounding slack after the final
home. Four saves fit in 32 bytes, while five can require the next
16-byte-aligned reservation. -/
theorem arm_save_separate {fp homes padding saved spill saveCount : Nat}
    (allocated : extent homes padding ≤ fp) (saveActive : saved < saveCount)
    (spillActive : spill < homes) (room : 8 * saveCount + 8 * homes ≤ extent homes padding)
    (width : Width) :
    Separate (armSaveAddress fp homes padding saved) 8 (homeAddress fp spill) width.bytes := by
  unfold Separate armSaveAddress stackPointer homeAddress distance
  exact .inl (by omega)

theorem arm_save_separate_of_padding {fp homes padding saved spill saveCount : Nat}
    (allocated : extent homes padding ≤ fp) (saveActive : saved < saveCount)
    (spillActive : spill < homes) (room : 8 * saveCount ≤ padding) (width : Width) :
    Separate (armSaveAddress fp homes padding saved) 8 (homeAddress fp spill) width.bytes := by
  have bound := extent_covers homes padding
  exact arm_save_separate allocated saveActive spillActive (by omega) width

theorem arm_windows_save_separate {fp homes saved spill : Nat}
    (allocated : extent homes (armPadding homes) ≤ fp) (saveActive : saved < armSavedCount homes)
    (spillActive : spill < homes) (width : Width) :
    Separate (armSaveAddress fp homes (armPadding homes) saved) 8 (homeAddress fp spill) width.bytes :=
  arm_save_separate_of_padding allocated saveActive spillActive (Nat.le_max_right _ _) width

/-- The old Windows AArch64 32-byte pad aliases the fifth save with the
last home in an even-sized frame. This is a statement about addresses. -/
theorem arm_legacy_pad_overlap {fp homes : Nat} (nonempty : 0 < homes) (even : homes % 2 = 0)
    (allocated : extent homes 32 ≤ fp) :
    armSaveAddress fp homes 32 4 = homeAddress fp (homes - 1) := by
  unfold armSaveAddress stackPointer extent homeAddress distance at *
  omega

/-- Signed displacement recovered from the emitted immediate field, or
the long-path scratch-register offset. Long ARM materializes its positive
U32 constant in W11 before subtracting it from X29. Long RV64
materializes the U64 negative constant in X29 and adds it to S0. -/
def emittedOffset (target : Target) (home : BitVec 32) : Int :=
  let dist := distanceWord home
  match target with
  | .x86 =>
    if dist.toNat ≤ 128 then ((0#32 - dist).setWidth 8).toInt
    else (0#32 - dist).toInt
  | .aarch64 =>
    if dist.toNat ≤ 256 then ((0#32 - dist).setWidth 9).toInt
    else -(dist.toNat : Int)
  | .rv64 =>
    if dist.toNat ≤ 2048 then ((0#32 - dist).setWidth 12).toInt
    else (0#64 - dist.setWidth 64).toInt

private theorem narrowedNeg8 (x : BitVec 32) : ((0#32 - x).setWidth 8) = -(x.setWidth 8) := by
  rw [BitVec.zero_sub, BitVec.setWidth_neg_of_le (by decide)]

private theorem narrowedNeg9 (x : BitVec 32) : ((0#32 - x).setWidth 9) = -(x.setWidth 9) := by
  rw [BitVec.zero_sub, BitVec.setWidth_neg_of_le (by decide)]

private theorem narrowedNeg12 (x : BitVec 32) : ((0#32 - x).setWidth 12) = -(x.setWidth 12) := by
  rw [BitVec.zero_sub, BitVec.setWidth_neg_of_le (by decide)]

private theorem signed_neg_exact {bits d : Nat} (positive : 0 < bits)
    (fits : (d : Int) ≤ 2 ^ (bits - 1)) : (-BitVec.ofNat bits d).toInt = -(d : Int) := by
  rw [← BitVec.ofInt_natCast, ← BitVec.ofInt_neg]
  exact BitVec.toInt_ofInt_eq_self positive (by omega)
    (by have bound : 0 < (2 : Int) ^ (bits - 1) := Int.pow_pos (by decide); omega)

theorem emittedOffset_exact (target : Target) {home : BitVec 32}
    (fits : distance home.toNat < 2^32) (x86Fits : target = .x86 → distance home.toNat ≤ 2^31) :
    emittedOffset target home = -(distance home.toNat : Int) := by
  let d := distanceWord home
  have exactD : d.toNat = distance home.toNat := distanceWord_exact fits
  rw [← exactD]
  cases target
  · change (if d.toNat ≤ 128 then ((0#32 - d).setWidth 8).toInt else (0#32 - d).toInt) = _
    split
    · rename_i short
      rw [narrowedNeg8]
      exact signed_neg_exact (by decide : 0 < 8) (by omega : (d.toNat : Int) ≤ 128)
    · have long := x86Fits rfl
      rw [BitVec.zero_sub]
      simpa using signed_neg_exact (by decide : 0 < 32) (by omega : (d.toNat : Int) ≤ 2147483648)
  · change (if d.toNat ≤ 256 then ((0#32 - d).setWidth 9).toInt else -(d.toNat : Int)) = _
    split
    · rename_i short
      rw [narrowedNeg9]
      exact signed_neg_exact (by decide : 0 < 9) (by omega : (d.toNat : Int) ≤ 256)
    · rfl
  · change (if d.toNat ≤ 2048 then ((0#32 - d).setWidth 12).toInt
      else (0#64 - d.setWidth 64).toInt) = _
    split
    · rename_i short
      rw [narrowedNeg12]
      exact signed_neg_exact (by decide : 0 < 12) (by omega : (d.toNat : Int) ≤ 2048)
    · rw [BitVec.zero_sub]
      have widened : d.setWidth 64 = BitVec.ofNat 64 d.toNat := by
        apply BitVec.eq_of_toNat_eq
        simp
      rw [widened]
      exact signed_neg_exact (by decide : 0 < 64) (by omega : (d.toNat : Int) ≤ 9223372036854775808)

/-- Native effective address. The signed addition is supplied by the
backend's memory operand or its address-materialization sequence. -/
def emittedAddress (target : Target) (fp : Nat) (home : BitVec 32) : BitVec 64 :=
  BitVec.ofInt 64 ((fp : Int) + emittedOffset target home)

theorem emittedAddress_exact (target : Target) {fp homes padding : Nat} {home : BitVec 32}
    (allocated : extent homes padding ≤ fp) (active : home.toNat < homes) (addressFits : fp < 2^64)
    (distanceFits : distance home.toNat < 2^32)
    (x86Fits : target = .x86 → distance home.toNat ≤ 2^31) :
    (emittedAddress target fp home).toNat = homeAddress fp home.toNat := by
  rw [emittedAddress, emittedOffset_exact target distanceFits x86Fits]
  have enough : distance home.toNat ≤ fp := by
    have bound := extent_covers homes padding
    unfold distance
    omega
  have address : (fp : Int) + -(distance home.toNat : Int) = (homeAddress fp home.toNat : Int) := by
    unfold homeAddress
    omega
  rw [address, BitVec.ofInt_natCast, BitVec.toNat_ofNat, Nat.mod_eq_of_lt]
  exact Nat.lt_of_le_of_lt (Nat.sub_le _ _) addressFits

namespace ScalarMemory

abbrev Memory := Nat → UInt8
abbrev Value := BitVec 64

def byteOf (value offset : Nat) : UInt8 := UInt8.ofNat (value / 256^offset)

def readLE (memory : Memory) (address : Nat) : Nat → Nat
  | 0 => 0
  | count + 1 => (memory address).toNat + 256 * readLE memory (address + 1) count

private theorem readLE_congr {left right : Memory} {lpos rpos count : Nat}
    (same : ∀ byte, byte < count → left (lpos + byte) = right (rpos + byte)) :
    readLE left lpos count = readLE right rpos count := by
  induction count generalizing lpos rpos with
  | zero => rfl
  | succ count ih =>
    have head := same 0 (by omega)
    have tail := ih (lpos := lpos + 1) (rpos := rpos + 1) (by
      intro byte within
      simpa only [Nat.add_assoc] using same (1 + byte) (by omega))
    simp only [Nat.add_zero] at head
    rw [readLE, readLE, head, tail]

private theorem readLE_byteOf (value offset count : Nat) :
    readLE (byteOf value) offset count = (value / 256^offset) % 256^count := by
  induction count generalizing offset with
  | zero => simp only [readLE, Nat.pow_zero, Nat.mod_one]
  | succ count ih =>
    rw [readLE, ih]
    change (value / 256^offset) % 256 + 256 * ((value / 256^(offset + 1)) % 256^count) =
      (value / 256^offset) % 256^(count + 1)
    rw [Nat.pow_succ 256 offset, ← Nat.div_div_eq_div_mul,
      (show 256^(count + 1) = 256 * 256^count from Nat.pow_succ'),
      Nat.mod_mul (a := 256) (b := 256^count)]

def store (memory : Memory) (address : Nat) (width : Width) (value : Value) : Memory :=
  fun atByte =>
    if address ≤ atByte ∧ atByte < address + width.bytes then
      byteOf value.toNat (atByte - address)
    else memory atByte

def extend32 (target : Target) (bits : BitVec 32) : Value :=
  if target = .rv64 then bits.signExtend 64 else bits.setWidth 64

def normalize (target : Target) (width : Width) (value : Value) : Value :=
  match width with
  | .narrow => extend32 target (value.setWidth 32)
  | .wide => value

def load (target : Target) (memory : Memory) (address : Nat) (width : Width) : Value :=
  match width with
  | .narrow => extend32 target (BitVec.ofNat 32 (readLE memory address 4))
  | .wide => BitVec.ofNat 64 (readLE memory address 8)

theorem store_byte_outside {memory : Memory} {address byte : Nat} {width : Width} {value : Value}
    (outside : byte < address ∨ address + width.bytes ≤ byte) :
    store memory address width value byte = memory byte := by
  exact ite_eq_right (by omega)

theorem readLE_store_prefix (memory : Memory) (address : Nat) (width : Width) (value : Value)
    {count : Nat} (within : count ≤ width.bytes) :
    readLE (store memory address width value) address count = value.toNat % 256^count := by
  have same : readLE (store memory address width value) address count =
      readLE (byteOf value.toNat) 0 count := readLE_congr (by
    intro byte active
    have inside : address ≤ address + byte ∧ address + byte < address + width.bytes := by omega
    have index : address + byte - address = byte := by omega
    simp only [store, ite_eq_left inside, index, Nat.zero_add])
  rw [same, readLE_byteOf]
  simp

/-- LW restores canonical sign extension on RV64. On x86 and AArch64 the
32-bit destination register zero-extends. The wide case preserves all
64 bits, and a narrow reload can also read a wide store's low word. -/
theorem load_after_store (target : Target) (memory : Memory) (address : Nat)
    (readWidth writeWidth : Width) (value : Value) (within : readWidth.bytes ≤ writeWidth.bytes) :
    load target (store memory address writeWidth value) address readWidth =
      normalize target readWidth value := by
  cases readWidth
  · change 4 ≤ writeWidth.bytes at within
    change extend32 target (BitVec.ofNat 32 (readLE (store memory address writeWidth value) address 4)) =
      extend32 target (value.setWidth 32)
    rw [readLE_store_prefix memory address writeWidth value within]
    congr 1
    apply BitVec.eq_of_toNat_eq
    rw [BitVec.toNat_ofNat, BitVec.toNat_setWidth]
    change (value.toNat % 2^32) % 2^32 = value.toNat % 2^32
    exact Nat.mod_mod _ _
  · change 8 ≤ writeWidth.bytes at within
    change BitVec.ofNat 64 (readLE (store memory address writeWidth value) address 8) = value
    rw [readLE_store_prefix memory address writeWidth value within,
      Nat.mod_eq_of_lt (show value.toNat < 256^8 from value.isLt), BitVec.ofNat_toNat, BitVec.setWidth_eq]

theorem load_ignores_separate_store (target : Target) (memory : Memory) {write read : Nat}
    (readWidth writeWidth : Width) (value : Value)
    (separate : Separate write writeWidth.bytes read readWidth.bytes) :
    load target (store memory write writeWidth value) read readWidth = load target memory read readWidth := by
  have unchanged : readLE (store memory write writeWidth value) read readWidth.bytes =
      readLE memory read readWidth.bytes := readLE_congr (by
    intro byte inside
    exact store_byte_outside (by unfold Separate at separate; omega))
  cases readWidth <;> simp only [Width.bytes] at unchanged <;> simp only [load, unchanged]

theorem distinct_home_load_unchanged (target : Target) (memory : Memory)
    {fp homes padding write read : Nat} (allocated : extent homes padding ≤ fp)
    (wActive : write < homes) (rActive : read < homes) (distinct : write ≠ read)
    (readWidth writeWidth : Width) (value : Value) :
    load target (store memory (homeAddress fp write) writeWidth value) (homeAddress fp read) readWidth =
      load target memory (homeAddress fp read) readWidth :=
  load_ignores_separate_store target memory readWidth writeWidth value
    (homes_separate allocated wActive rActive distinct writeWidth readWidth)

theorem emitted_load_after_store (target : Target) (memory : Memory)
    {fp homes padding : Nat} {home : BitVec 32}
    (allocated : extent homes padding ≤ fp) (active : home.toNat < homes)
    (addressFits : fp < 2^64) (distanceFits : distance home.toNat < 2^32)
    (x86Fits : target = .x86 → distance home.toNat ≤ 2^31)
    (readWidth writeWidth : Width) (value : Value) (within : readWidth.bytes ≤ writeWidth.bytes) :
    let address := (emittedAddress target fp home).toNat
    (stackPointer fp homes padding ≤ address ∧ address + writeWidth.bytes ≤ fp) ∧
    load target (store memory address writeWidth value) address readWidth =
      normalize target readWidth value := by
  dsimp only
  rw [emittedAddress_exact target allocated active addressFits distanceFits x86Fits]
  exact ⟨home_in_frame allocated active writeWidth, load_after_store target memory _ readWidth writeWidth value within⟩

end ScalarMemory

end Dewdrop.NativeSpill
