import Std

/-! Models of the integer encodings used by `self_host/30_backends/riscv64.dew`.
The field layouts and register effects follow the RISC-V unprivileged ISA,
RV32I and RV64I base integer instruction sets. Registers here are five-bit
indices. The encoder callers supply fields at their declared widths. -/
namespace Dewdrop.RV64

/-- Enumerate the finite positions in a field while keeping its bits symbolic. -/
private def checkAllBits (predicate : Nat → Prop) : Nat → Prop
  | 0 => True
  | n + 1 => predicate n ∧ checkAllBits predicate n

private theorem checkAllBits_sound (predicate : Nat → Prop) (n : Nat)
    (checked : checkAllBits predicate n) (i : Nat) (within : i < n) : predicate i := by
  induction n with
  | zero => omega
  | succ n ih =>
    by_cases last : i = n
    · subst i
      exact checked.1
    · exact ih checked.2 (by omega)

macro "rv64_field_bits" : tactic =>
  `(tactic| (apply BitVec.eq_of_getLsbD_eq_iff.mpr;
             apply checkAllBits_sound;
             simp [checkAllBits, BitVec.getLsbD_ofNat]))

abbrev Word := BitVec 32
abbrev Value := BitVec 64
abbrev Reg := BitVec 5
abbrev Registers := Reg → Value

/-- `rv_i`, including its mask on the U32 immediate argument. -/
def encodeI (imm : Word) (rs : Reg) (f3 : BitVec 3) (rd : Reg) (op : BitVec 7) : Word :=
  ((imm &&& 4095) <<< 20) ||| (rs.zeroExtend 32 <<< 15) |||
    (f3.zeroExtend 32 <<< 12) ||| (rd.zeroExtend 32 <<< 7) ||| op.zeroExtend 32

/-- `rv_u`, including its mask on the U32 immediate argument. -/
def encodeU (imm : Word) (rd : Reg) (op : BitVec 7) : Word :=
  ((imm &&& 1048575) <<< 12) ||| (rd.zeroExtend 32 <<< 7) ||| op.zeroExtend 32

/-- `rv_r` with the emitter callers' combined `rd_and_op` argument expanded. -/
def encodeR (f7 : BitVec 7) (rs2 rs1 : Reg) (f3 : BitVec 3) (rd : Reg)
    (op : BitVec 7) : Word :=
  (f7.zeroExtend 32 <<< 25) ||| (rs2.zeroExtend 32 <<< 20) |||
    (rs1.zeroExtend 32 <<< 15) ||| (f3.zeroExtend 32 <<< 12) |||
    ((rd.zeroExtend 32 <<< 7) ||| op.zeroExtend 32)

private def opcode (w : Word) := w.extractLsb' 0 7
private def dest (w : Word) := w.extractLsb' 7 5
private def funct3 (w : Word) := w.extractLsb' 12 3
private def source1 (w : Word) := w.extractLsb' 15 5
private def source2 (w : Word) := w.extractLsb' 20 5
private def funct7 (w : Word) := w.extractLsb' 25 7
private def immI (w : Word) := w.extractLsb' 20 12
private def immU (w : Word) := w.extractLsb' 12 20

/-- Every I-format field can be recovered, including the low 12 bits of any U32 immediate. -/
theorem fields_encodeI (imm : Word) (rs : Reg) (f3 : BitVec 3) (rd : Reg) (op : BitVec 7) :
    let w := encodeI imm rs f3 rd op
    opcode w = op ∧ dest w = rd ∧ funct3 w = f3 ∧ source1 w = rs ∧
      immI w = imm.truncate 12 := by
  unfold encodeI opcode dest funct3 source1 immI
  repeat' apply And.intro
  all_goals rv64_field_bits

/-- Every U-format field can be recovered, including the low 20 bits of any U32 immediate. -/
theorem fields_encodeU (imm : Word) (rd : Reg) (op : BitVec 7) :
    let w := encodeU imm rd op
    opcode w = op ∧ dest w = rd ∧ immU w = imm.truncate 20 := by
  unfold encodeU opcode dest immU
  repeat' apply And.intro
  all_goals rv64_field_bits

/-- Every R-format field can be recovered, including register x31 and field maxima. -/
theorem fields_encodeR (f7 : BitVec 7) (rs2 rs1 : Reg) (f3 : BitVec 3) (rd : Reg)
    (op : BitVec 7) :
    let w := encodeR f7 rs2 rs1 f3 rd op
    opcode w = op ∧ dest w = rd ∧ funct3 w = f3 ∧ source1 w = rs1 ∧
      source2 w = rs2 ∧ funct7 w = f7 := by
  unfold encodeR opcode dest funct3 source1 source2 funct7
  repeat' apply And.intro
  all_goals rv64_field_bits

inductive Instruction where
  | addi (rd rs : Reg) (imm : BitVec 12)
  | addiw (rd rs : Reg) (imm : BitVec 12)
  | slli (rd rs : Reg) (amount : BitVec 6)
  | lui (rd : Reg) (imm : BitVec 20)
  | add (rd rs1 rs2 : Reg)
  | sub (rd rs1 rs2 : Reg)
  | addw (rd rs1 rs2 : Reg)
  | subw (rd rs1 rs2 : Reg)
  deriving DecidableEq

/-- An architectural decoder for the supported subset. Unknown words fail. -/
def decode (w : Word) : Option Instruction :=
  let rd := dest w
  let rs1 := source1 w
  let rs2 := source2 w
  match (opcode w).toNat, (funct3 w).toNat, (funct7 w).toNat with
  | 19, 0, _ => some (.addi rd rs1 (immI w))
  | 19, 1, _ =>
    if (immI w).extractLsb' 6 6 = 0 then some (.slli rd rs1 ((immI w).truncate 6)) else none
  | 27, 0, _ => some (.addiw rd rs1 (immI w))
  | 55, _, _ => some (.lui rd (immU w))
  | 51, 0, 0 => some (.add rd rs1 rs2)
  | 51, 0, 32 => some (.sub rd rs1 rs2)
  | 59, 0, 0 => some (.addw rd rs1 rs2)
  | 59, 0, 32 => some (.subw rd rs1 rs2)
  | _, _, _ => none

def addi (rd rs : Reg) (imm : Word) : Word := encodeI imm rs 0 rd 19

def addiw (rd rs : Reg) (imm : Word) : Word := encodeI imm rs 0 rd 27

def slli (rd rs : Reg) (amount : BitVec 6) : Word := encodeI (amount.zeroExtend 32) rs 1 rd 19

def slli12 (rd rs : Reg) : Word := encodeI 12 rs 1 rd 19

def lui (rd : Reg) (imm : Word) : Word := encodeU imm rd 55

def add (rd rs1 rs2 : Reg) : Word := encodeR 0 rs2 rs1 0 rd 51

def sub (rd rs1 rs2 : Reg) : Word := encodeR 32 rs2 rs1 0 rd 51

def addw (rd rs1 rs2 : Reg) : Word := encodeR 0 rs2 rs1 0 rd 59

def subw (rd rs1 rs2 : Reg) : Word := encodeR 32 rs2 rs1 0 rd 59

/-- `rv_binary_reg` for the ADD and SUB tape opcodes, with the emitter's width selection. -/
def binaryAddSub (subtract wide : Bool) (rd rs1 rs2 : Reg) : Word :=
  encodeR (if subtract then 32 else 0) rs2 rs1 0 rd (if wide then 51 else 59)

@[simp] theorem decode_addi (rd rs : Reg) (imm : Word) :
    decode (addi rd rs imm) = some (.addi rd rs (imm.truncate 12)) := by
  obtain ⟨op, dest, f3, src, bits⟩ := fields_encodeI imm rs 0 rd 19
  unfold addi decode
  rw [op, dest, f3, src, bits]
  rfl

@[simp] theorem decode_addiw (rd rs : Reg) (imm : Word) :
    decode (addiw rd rs imm) = some (.addiw rd rs (imm.truncate 12)) := by
  obtain ⟨op, dest, f3, src, bits⟩ := fields_encodeI imm rs 0 rd 27
  unfold addiw decode
  rw [op, dest, f3, src, bits]
  rfl

@[simp] theorem decode_slli (rd rs : Reg) (amount : BitVec 6) :
    decode (slli rd rs amount) = some (.slli rd rs amount) := by
  obtain ⟨op, dest, f3, src, bits⟩ := fields_encodeI (amount.zeroExtend 32) rs 1 rd 19
  unfold slli decode
  rw [op, dest, f3, src, bits]
  have upper : (((amount.zeroExtend 32).truncate 12).extractLsb' 6 6) = 0 := by rv64_field_bits
  have lower : ((amount.zeroExtend 32).truncate 12).truncate 6 = amount := by rv64_field_bits
  rw [upper, lower]
  rfl

@[simp] theorem decode_slli12 (rd rs : Reg) :
    decode (slli12 rd rs) = some (.slli rd rs 12) := by
  exact decode_slli rd rs 12

@[simp] theorem decode_lui (rd : Reg) (imm : Word) :
    decode (lui rd imm) = some (.lui rd (imm.truncate 20)) := by
  obtain ⟨op, dest, bits⟩ := fields_encodeU imm rd 55
  unfold lui decode
  rw [op, dest, bits]
  rfl

@[simp] theorem decode_add (rd rs1 rs2 : Reg) :
    decode (add rd rs1 rs2) = some (.add rd rs1 rs2) := by
  obtain ⟨op, dest, f3, src1, src2, f7⟩ := fields_encodeR 0 rs2 rs1 0 rd 51
  unfold add decode
  rw [op, dest, f3, src1, src2, f7]
  rfl

@[simp] theorem decode_sub (rd rs1 rs2 : Reg) :
    decode (sub rd rs1 rs2) = some (.sub rd rs1 rs2) := by
  obtain ⟨op, dest, f3, src1, src2, f7⟩ := fields_encodeR 32 rs2 rs1 0 rd 51
  unfold sub decode
  rw [op, dest, f3, src1, src2, f7]
  rfl

@[simp] theorem decode_addw (rd rs1 rs2 : Reg) :
    decode (addw rd rs1 rs2) = some (.addw rd rs1 rs2) := by
  obtain ⟨op, dest, f3, src1, src2, f7⟩ := fields_encodeR 0 rs2 rs1 0 rd 59
  unfold addw decode
  rw [op, dest, f3, src1, src2, f7]
  rfl

@[simp] theorem decode_subw (rd rs1 rs2 : Reg) :
    decode (subw rd rs1 rs2) = some (.subw rd rs1 rs2) := by
  obtain ⟨op, dest, f3, src1, src2, f7⟩ := fields_encodeR 32 rs2 rs1 0 rd 59
  unfold subw decode
  rw [op, dest, f3, src1, src2, f7]
  rfl

def read (regs : Registers) (r : Reg) : Value := if r = 0#5 then 0 else regs r

def write (regs : Registers) (rd : Reg) (value : Value) : Registers :=
  fun r => if r = rd ∧ rd ≠ 0#5 then value else regs r

@[simp] theorem read_zero (regs : Registers) : read regs 0#5 = 0#64 := by simp [read]

@[simp] theorem write_zero (regs : Registers) (value : Value) : write regs 0#5 value = regs := by
  funext r
  simp [write]

theorem read_write (regs : Registers) (rd : Reg) (value : Value) (nonzero : rd ≠ 0#5) :
    read (write regs rd value) rd = value := by simp [read, write, nonzero]

theorem write_write (regs : Registers) (rd : Reg) (first last : Value) :
    write (write regs rd first) rd last = write regs rd last := by
  funext r
  by_cases selected : r = rd ∧ rd ≠ 0#5 <;> simp [write, selected]

/-- Architectural integer register effects. Arithmetic on BitVec wraps at XLEN. -/
def execute (i : Instruction) (regs : Registers) : Registers :=
  let put := write regs
  let get := read regs
  match i with
  | .addi rd rs imm => put rd (get rs + imm.signExtend 64)
  | .addiw rd rs imm => put rd (((get rs + imm.signExtend 64).truncate 32).signExtend 64)
  | .slli rd rs amount => put rd (get rs <<< amount.toNat)
  | .lui rd imm => put rd (((imm.zeroExtend 32) <<< 12).signExtend 64)
  | .add rd rs1 rs2 => put rd (get rs1 + get rs2)
  | .sub rd rs1 rs2 => put rd (get rs1 - get rs2)
  | .addw rd rs1 rs2 => put rd (((get rs1 + get rs2).truncate 32).signExtend 64)
  | .subw rd rs1 rs2 => put rd (((get rs1 - get rs2).truncate 32).signExtend 64)

/-- Sequential execution, stopping on any word outside the decoder's subset. -/
def runWords : List Word → Registers → Option Registers
  | [], regs => some regs
  | word :: tail, regs => (decode word).bind fun i => runWords tail (execute i regs)

private theorem run_chunk_shifts_written (regs : Registers) (rd : Reg) (base : Value) (count : Nat) :
    runWords (List.replicate count (slli12 rd rd)) (write regs rd base) =
      some (write regs rd (base <<< (12 * count))) := by
  induction count generalizing base with
  | zero => simp [runWords]
  | succ count ih =>
    by_cases zero : rd = 0#5
    · subst rd
      have rest : runWords (List.replicate count (slli12 0#5 0#5)) regs = some regs := by
        simpa only [write_zero] using ih base
      simp only [List.replicate_succ, runWords, decode_slli12, Option.bind_some, execute, write_zero, rest]
    · simp only [List.replicate_succ, runWords, decode_slli12, Option.bind_some, execute,
        read_write _ _ _ zero, write_write, ih]
      change some (write regs rd ((base <<< (12 : Nat)) <<< (12 * count))) = _
      rw [← BitVec.shiftLeft_add, show 12 + 12 * count = 12 * (count + 1) by omega]

/-- A nonempty run of 12-bit chunk shifts has the same full register
effect as one shift by their sum, provided the sum fits the six-bit
RV64 immediate. This includes the emitter's pending 12, 24 and 36. -/
theorem coalesced_chunk_shifts (regs : Registers) (rd : Reg) (remaining : Nat)
    (fits : 12 * (remaining + 1) < 64) :
    runWords [slli rd rd (BitVec.ofNat 6 (12 * (remaining + 1)))] regs =
      runWords (List.replicate (remaining + 1) (slli12 rd rd)) regs := by
  have amount : (BitVec.ofNat 6 (12 * (remaining + 1))).toNat = 12 * (remaining + 1) :=
    Nat.mod_eq_of_lt fits
  simp only [List.replicate_succ, runWords, decode_slli, decode_slli12, Option.bind_some, execute,
    run_chunk_shifts_written, amount]
  change some (write regs rd (read regs rd <<< (12 * (remaining + 1)))) =
    some (write regs rd ((read regs rd <<< (12 : Nat)) <<< (12 * remaining)))
  rw [← BitVec.shiftLeft_add, show 12 + 12 * remaining = 12 * (remaining + 1) by omega]

private theorem truncate_signExtended (value : BitVec source) (fits : narrow ≤ wide) :
    (value.signExtend wide).truncate narrow = value.signExtend narrow := by
  apply BitVec.eq_of_getLsbD_eq_iff.mpr
  intro i bound
  change ((value.signExtend wide).setWidth narrow).getLsbD i = _
  simp only [BitVec.getLsbD_setWidth, BitVec.getLsbD_signExtend, bound,
    show i < wide by omega, decide_true, Bool.true_and]

private theorem signedRange {width small : Nat} (value : BitVec width) (fits : small + 1 ≤ width) :
    ((value.truncate (small + 1)).signExtend width = value) ↔
      -(2 : Int) ^ small ≤ value.toInt ∧ value.toInt < 2 ^ small := by
  rw [← BitVec.toInt_inj, BitVec.toInt_signExtend_of_le fits]
  constructor
  · intro same
    rw [← same]
    exact ⟨BitVec.le_toInt _, BitVec.toInt_lt⟩
  · intro ⟨lo, hi⟩
    change (value.setWidth (small + 1)).toInt = value.toInt
    calc
      _ = value.toInt.bmod (2 ^ (small + 1)) := by
        rw [BitVec.toInt_setWidth, BitVec.toInt_eq_toNat_bmod,
          Int.bmod_bmod_of_dvd (Nat.pow_dvd_pow 2 fits)]
      _ = _ := by
        apply Int.bmod_eq_of_le
        · simpa [Nat.pow_succ] using lo
        · rw [Nat.pow_succ]
          push_cast
          omega

/-- ADDI reconstructs every signed 12-bit displacement, including -2048 and 2047. -/
theorem signExtend_imm12 (value : Value) :
    (value.truncate 12).signExtend 64 = value ↔
      value < 2048 ∨ value ≥ 18446744073709549568 := by
  rw [signedRange (small := 11) _ (by decide)]
  simp [BitVec.lt_def, BitVec.le_def, BitVec.toInt_eq_toNat_cond]
  have hi := value.isLt
  split <;> omega

/-- The RV64 signed-32 fit test exactly recognizes canonical word values. -/
theorem signExtend_word (value : Value) :
    (value.truncate 32).signExtend 64 = value ↔
      value < 2147483648 ∨ value ≥ 18446744071562067968 := by
  rw [signedRange (small := 31) _ (by decide)]
  simp [BitVec.lt_def, BitVec.le_def, BitVec.toInt_eq_toNat_cond]
  have hi := value.isLt
  split <;> omega

/-- The immediate form implements wrapping XLEN addition for every encodable delta. -/
theorem add_immediate_correct (regs : Registers) (rd rs : Reg) (value : Value)
    (fits : value < 2048 ∨ value ≥ 18446744073709549568) :
    runWords [addi rd rs (value.truncate 32)] regs =
      some (write regs rd (read regs rs + value)) := by
  have low : (value.truncate 32).truncate 12 = value.truncate 12 :=
    BitVec.setWidth_setWidth_of_le value (by decide)
  simp [runWords, execute, low, (signExtend_imm12 value).mpr fits]

/-- ADDIW ignores the high half of the input and canonicalizes the result. -/
theorem add_word_value (base : Value) (imm : BitVec 12) :
    ((base + imm.signExtend 64).truncate 32).signExtend 64 =
      (base.truncate 32 + imm.signExtend 32).signExtend 64 := by
  change ((base + imm.signExtend 64).setWidth 32).signExtend 64 = _
  rw [BitVec.setWidth_add _ _ (by decide)]
  have same : (imm.signExtend 64).setWidth 32 = imm.signExtend 32 :=
    truncate_signExtended imm (by decide)
  rw [same]

/-- The wrapping U32 range test used by the narrow immediate ALU emitter. -/
theorem narrow_imm12_fits (value : Word) :
    (value.truncate 12).signExtend 32 = value ↔ value + 2048 ≤ 4095 := by
  rw [signedRange (small := 11) _ (by decide)]
  simp [BitVec.le_def, BitVec.toInt_eq_toNat_cond]
  have hi := value.isLt
  split <;> omega

/-- The narrow immediate path wraps to a Dew word before canonicalizing for RV64. -/
theorem add_word_immediate_correct (regs : Registers) (rd rs : Reg) (value : Word)
    (fits : value + 2048 ≤ 4095) :
    runWords [addiw rd rs value] regs =
      some (write regs rd (((read regs rs).truncate 32 + value).signExtend 64)) := by
  simp [runWords, execute, add_word_value, (narrow_imm12_fits value).mpr fits]

private theorem add_word_register_value (lhs rhs : Value) :
    ((lhs + rhs).truncate 32).signExtend 64 =
      (lhs.truncate 32 + rhs.truncate 32).signExtend 64 :=
  congrArg (BitVec.signExtend 64) (BitVec.setWidth_add lhs rhs (by decide))

/-- SUBW wraps at 32 bits and extends the result back to XLEN. -/
theorem sub_word_value (lhs rhs : Value) :
    ((lhs - rhs).truncate 32).signExtend 64 =
      (lhs.truncate 32 - rhs.truncate 32).signExtend 64 := by
  simp only [BitVec.sub_eq_add_neg]
  change ((lhs + -rhs).setWidth 32).signExtend 64 = (lhs.setWidth 32 + -(rhs.setWidth 32)).signExtend 64
  rw [BitVec.setWidth_add _ _ (by decide), BitVec.setWidth_neg_of_le (by decide)]

/-- Register addition and subtraction wrap at the selected Dew width. All
source and destination register indices are allowed, including aliases and x0. -/
theorem binary_add_sub_correct (regs : Registers) (subtract wide : Bool) (rd rs1 rs2 : Reg) :
    let lhs := read regs rs1
    let rhs := read regs rs2
    let result := if wide then
        if subtract then lhs - rhs else lhs + rhs
      else
        let x := lhs.truncate 32
        let y := rhs.truncate 32
        (if subtract then x - y else x + y).signExtend 64
    runWords [binaryAddSub subtract wide rd rs1 rs2] regs = some (write regs rd result) := by
  cases subtract <;> cases wide
  · change runWords [addw rd rs1 rs2] regs = _
    simp [runWords, execute, add_word_register_value]
  · change runWords [add rd rs1 rs2] regs = _
    simp [runWords, execute]
  · change runWords [subw rd rs1 rs2] regs = _
    simp [runWords, execute, sub_word_value]
  · change runWords [sub rd rs1 rs2] regs = _
    simp [runWords, execute]

private def literalUpper (low : Word) : Word := (low + 2048) >>> 12
private def literalLower (low : Word) : Word := low - (literalUpper low <<< 12)

/-- The signed-32 path of `rv_immediate`, with the original U32 wrapping arithmetic. -/
def materialize32 (rd : Reg) (low : Word) : List Word :=
  let canonical := low.signExtend 64
  if canonical < 2048#64 ∨ canonical ≥ 18446744073709549568#64 then
    [addi rd 0 low]
  else
    let lower := literalLower low
    lui rd (literalUpper low) :: (if lower = 0#32 then [] else [addiw rd rd lower])

private theorem literalLower_signed (low : Word) :
    ((literalLower low).truncate 12).signExtend 32 = literalLower low := by
  apply (narrow_imm12_fits _).mpr
  change literalLower low + 2048#32 ≤ 4095#32
  have reordered : literalLower low + 2048#32 = (low + 2048#32) - (literalUpper low <<< 12) := by
    simp only [literalLower, BitVec.sub_eq_add_neg]
    rw [BitVec.add_assoc, BitVec.add_assoc, BitVec.add_comm (-_) (2048#32)]
  rw [reordered]
  have roundedBound : (low + 2048#32).toNat < 4294967296 := (low + 2048#32).isLt
  have upperNat : (literalUpper low <<< 12).toNat = (low + 2048#32).toNat / 4096 * 4096 := by
    simp only [literalUpper, BitVec.toNat_shiftLeft, BitVec.toNat_ushiftRight,
      Nat.shiftLeft_eq, Nat.shiftRight_eq_div_pow]
    change ((low + 2048#32).toNat / 4096 * 4096) % 4294967296 = _
    omega
  have upperLe : literalUpper low <<< 12 ≤ low + 2048#32 := by
    rw [BitVec.le_def, upperNat]
    omega
  rw [BitVec.le_def, BitVec.toNat_sub_of_le upperLe, upperNat]
  change (low + 2048#32).toNat - (low + 2048#32).toNat / 4096 * 4096 ≤ 4095
  omega

private theorem literalUpper_trunc (low : Word) :
    ((literalUpper low).truncate 20).zeroExtend 32 = literalUpper low := by
  apply BitVec.setWidth_setWidth_eq_self
  rw [BitVec.lt_def, BitVec.toNat_twoPow_of_lt (by decide)]
  simp only [literalUpper, BitVec.toNat_ushiftRight, Nat.shiftRight_eq_div_pow]
  have bounded := (low + 2048#32).isLt
  omega

private theorem rounded_literal (low : Word) :
    (literalUpper low <<< 12) + literalLower low = low := by
  rw [literalLower, BitVec.add_comm, BitVec.sub_add_cancel]

/-- Every 32-bit literal is materialized as its sign-extended RV64 value. This
also covers the single-instruction paths, upper-word carry across bit 31,
and writes to x0. -/
theorem materialize32_correct (regs : Registers) (rd : Reg) (low : Word) :
    runWords (materialize32 rd low) regs = some (write regs rd (low.signExtend 64)) := by
  have trunc : (low.signExtend 64).truncate 12 = low.truncate 12 := by
    rw [truncate_signExtended low (by decide), BitVec.signExtend_eq_setWidth_of_le _ (by decide)]
  have high : (((literalUpper low <<< 12).signExtend 64).truncate 32) =
      literalUpper low <<< 12 := by
    rw [truncate_signExtended _ (by decide), BitVec.signExtend_eq]
  unfold materialize32
  by_cases fits : low.signExtend 64 < 2048#64 ∨ low.signExtend 64 ≥ 18446744073709549568#64
  · have ext := (signExtend_imm12 (low.signExtend 64)).mpr fits
    rw [trunc] at ext
    simp [fits, runWords, execute, ext]
  · simp only [ite_eq_right fits]
    by_cases zero : literalLower low = 0#32
    · have eq := rounded_literal low
      rw [zero, BitVec.add_zero] at eq
      simp [zero, runWords, execute, literalUpper_trunc, eq]
    · by_cases rdZero : rd = 0#5
      · subst rd
        simp [zero, runWords, execute]
      · simp [zero, runWords, execute, literalUpper_trunc, add_word_value,
          read_write _ _ _ rdZero, write_write, high, literalLower_signed, rounded_literal]

private def fits32 (value : Value) : Prop :=
  value < 2147483648#64 ∨ value ≥ 18446744071562067968#64

private instance (value : Value) : Decidable (fits32 value) :=
  inferInstanceAs (Decidable (_ ∨ _))

private def chunkLower (value : Value) : Word := value.truncate 32 &&& 4095

private def chunkUpper (value : Value) : Value :=
  let shifted := if value.msb then (value >>> 12) ||| 18442240474082181120 else value >>> 12
  shifted + if chunkLower value ≥ 2048 then 1 else 0

private def replayChunk (rd : Reg) (piece : Word) : List Word :=
  slli12 rd rd :: (if piece = 0#32 then [] else [addi rd rd piece])

private def materialize64Loop (rd : Reg) : Nat → Value → List Word
  | fuel, value =>
    if fits32 value then materialize32 rd (value.truncate 32)
    else match fuel with
      | 0 => []
      | remaining + 1 => materialize64Loop rd remaining (chunkUpper value) ++
          replayChunk rd (chunkLower value)

/-- The wide path of `rv_immediate` with each chunk shift written separately.
Three is sufficient fuel for its loop. -/
def materialize64 (rd : Reg) (value : Value) : List Word := materialize64Loop rd 3 value

private theorem runWords_append (head tail : List Word) (regs : Registers) :
    runWords (head ++ tail) regs = (runWords head regs).bind (runWords tail) := by
  induction head generalizing regs with
  | nil => rfl
  | cons word rest ih =>
    cases found : decode word <;> simp [runWords, found, ih]

/-- The emitter fills the top twelve bits when the input is negative. -/
private theorem signFilledShift_eq (value : Value) :
    (if value.msb then (value >>> 12) ||| 18442240474082181120 else value >>> 12) =
      value.sshiftRight 12 := by
  cases sign : value.msb
  · simp [sign, BitVec.sshiftRight_eq_of_msb_false]
  · change value >>> 12 ||| 18442240474082181120#64 = _
    have mask : 18442240474082181120#64 = ~~~((BitVec.allOnes 52).zeroExtend 64) := by decide
    rw [mask]
    apply BitVec.eq_of_getLsbD_eq_iff.mpr
    intro i bound
    simp only [BitVec.getLsbD_or, BitVec.getLsbD_not, BitVec.getLsbD_ushiftRight,
      BitVec.getLsbD_sshiftRight, BitVec.getLsbD_setWidth, BitVec.getLsbD_allOnes, sign]
    by_cases below : 12 + i < 64
    · simp [below, show ¬64 ≤ i by omega, show i < 52 by omega]
    · simp [below, show ¬64 ≤ i by omega, show ¬ i < 52 by omega, bound]

private theorem chunkLower_nat (value : Value) : (chunkLower value).toNat = value.toNat % 4096 := by
  unfold chunkLower
  simp only [BitVec.toNat_and, BitVec.toNat_setWidth]
  change (value.toNat % 4294967296) &&& (2 ^ 12 - 1) = value.toNat % 4096
  rw [Nat.and_two_pow_sub_one_eq_mod]
  omega

private theorem chunkMod_eq (value : Value) : ((value.toNat % 4096 : Nat) : Int) = value.toInt % 4096 := by
  rw [BitVec.toInt_eq_toNat_cond]
  split <;> omega

/-- A rounded signed quotient leaves a remainder in the signed 12-bit interval. -/
private theorem chunkUpper_int (value : Value) :
    (chunkUpper value).toInt = (value.toInt + 2048) / 4096 := by
  unfold chunkUpper
  rw [signFilledShift_eq, BitVec.toInt_add, BitVec.toInt_sshiftRight, Int.shiftRight_eq_div_pow]
  simp only [BitVec.le_def, chunkLower_nat]
  change (value.toInt / 4096 + (if 2048 ≤ value.toNat % 4096 then 1#64 else 0#64).toInt).bmod
    (2 ^ 64 : Nat) = (value.toInt + 2048) / 4096
  have lowerBound := BitVec.le_toInt value
  have upperBound := @BitVec.toInt_lt 64 value
  have lowBits := chunkMod_eq value
  change -9223372036854775808 ≤ value.toInt at lowerBound
  change value.toInt < 9223372036854775808 at upperBound
  split <;>
    simp <;>
    rw [Int.bmod_eq_of_le] <;>
    omega

private theorem chunkLower_int (value : Value) :
    (((chunkLower value).truncate 12).signExtend 64).toInt = (value.toInt + 2048) % 4096 - 2048 := by
  rw [BitVec.toInt_signExtend_of_le (by decide)]
  have lowerNat : ((chunkLower value).truncate 12).toNat = value.toNat % 4096 := by
    simp [BitVec.toNat_setWidth, chunkLower_nat]
  have lowBits := chunkMod_eq value
  rw [BitVec.toInt_eq_toNat_cond, lowerNat, chunkMod_eq]
  split <;> omega

private theorem chunk_reconstruct (value : Value) :
    (chunkUpper value <<< 12) + ((chunkLower value).truncate 12).signExtend 64 = value := by
  apply BitVec.eq_of_toInt_eq
  rw [BitVec.toInt_add, BitVec.toInt_shiftLeft_eq_toInt_shiftLeft_bmod, Int.shiftLeft_eq,
    chunkUpper_int, chunkLower_int, Int.bmod_add_bmod]
  have reconstruction : (value.toInt + 2048) / 4096 * 4096 +
      ((value.toInt + 2048) % 4096 - 2048) = value.toInt := by omega
  change ((value.toInt + 2048) / 4096 * 4096 +
      ((value.toInt + 2048) % 4096 - 2048)).bmod (2 ^ 64) = value.toInt
  rw [reconstruction]
  apply Int.bmod_eq_of_le
  · exact BitVec.le_toInt value
  · exact BitVec.toInt_lt

private theorem chunks_fit (value : Value) : fits32 (chunkUpper (chunkUpper (chunkUpper value))) := by
  let reduced := chunkUpper (chunkUpper (chunkUpper value))
  have reducedInt : reduced.toInt = (((value.toInt + 2048) / 4096 + 2048) / 4096 + 2048) / 4096 := by
    simp [reduced, chunkUpper_int]
  have hlo := BitVec.le_toInt value
  have hhi := @BitVec.toInt_lt 64 value
  unfold fits32
  change reduced.toNat < 2147483648 ∨ 18446744071562067968 ≤ reduced.toNat
  have hiNat := reduced.isLt
  rw [BitVec.toInt_eq_toNat_cond] at reducedInt
  split at reducedInt <;> omega

private theorem replayChunk_correct (regs : Registers) (rd : Reg) (base : Value) (piece : Word) :
    runWords (replayChunk rd piece) (write regs rd base) =
      some (write regs rd ((base <<< 12) + (piece.truncate 12).signExtend 64)) := by
  by_cases rdZero : rd = 0#5
  · subst rd
    by_cases zero : piece = 0#32 <;> simp [replayChunk, zero, runWords, execute]
  · by_cases zero : piece = 0#32
    · subst piece
      simp [replayChunk, runWords, execute, read_write _ _ _ rdZero, write_write]
    · simp [replayChunk, zero, runWords, execute, read_write _ _ _ rdZero, write_write]

private def upperAfter : Nat → Value → Value
  | 0, value => value
  | fuel + 1, value => upperAfter fuel (chunkUpper value)

private theorem materialize64Loop_correct (fuel : Nat) (rd : Reg) (value : Value)
    (regs : Registers) (terminates : fits32 (upperAfter fuel value)) :
    runWords (materialize64Loop rd fuel value) regs = some (write regs rd value) := by
  induction fuel generalizing value with
  | zero =>
    have fit : fits32 value := terminates
    have ext := (signExtend_word value).mpr fit
    simp [materialize64Loop, fit, materialize32_correct, ext]
  | succ fuel ih =>
    by_cases fit : fits32 value
    · have ext := (signExtend_word value).mpr fit
      simp [materialize64Loop, fit, materialize32_correct, ext]
    · have next : fits32 (upperAfter fuel (chunkUpper value)) := terminates
      simp [materialize64Loop, fit, runWords_append, ih (chunkUpper value) next,
        replayChunk_correct, chunk_reconstruct]

/-- The complete modeled wide sequence writes the original 64-bit literal. -/
theorem materialize64_correct (regs : Registers) (rd : Reg) (value : Value) :
    runWords (materialize64 rd value) regs = some (write regs rd value) :=
  materialize64Loop_correct 3 rd value regs (chunks_fit value)

end Dewdrop.RV64
