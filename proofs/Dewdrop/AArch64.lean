import Std

/-! A64 register effects for the move-wide and scalar ADD/SUB immediate
instructions emitted by `self_host/30_backends/aarch64.dew`. The field layouts and
zero-extension rules are from the Arm Architecture Reference Manual. -/
namespace Dewdrop.AArch64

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

macro "check_arm_bits" : tactic =>
  `(tactic| (apply BitVec.eq_of_getLsbD_eq_iff.mpr; apply checkAllBits_sound; simp [checkAllBits, BitVec.getLsbD_ofNat]))

abbrev Word := BitVec 32
abbrev Value := BitVec 64
abbrev Reg := BitVec 5
abbrev Registers := Reg → Value

def encodeMove (keep wide : Bool) (hw : BitVec 2) (imm : BitVec 16) (rd : Reg) : Word :=
  (if keep then 0x72800000#32 else 0x52800000#32) ||| (if wide then 0x80000000#32 else 0#32) |||
    (hw.zeroExtend 32 <<< 21) ||| (imm.zeroExtend 32 <<< 5) ||| rd.zeroExtend 32

def encodeCopy (wide : Bool) (rd rs : Reg) : Word :=
  (if wide then 0xaa0003e0#32 else 0x2a0003e0#32) ||| (rs.zeroExtend 32 <<< 16) ||| rd.zeroExtend 32

/-- `arm_binary_immediate` uses x0 (or w0) for both operands. -/
def encodeAddSub (subtract wide shifted : Bool) (imm : BitVec 12) : Word :=
  (if subtract then 0x51000000#32 else 0x11000000#32) ||| (if wide then 0x80000000#32 else 0#32) |||
    (if shifted then 0x00400000#32 else 0#32) ||| (imm.zeroExtend 32 <<< 10)

private def sf (w : Word) := w.getLsbD 31
private def dest (w : Word) := w.extractLsb' 0 5
private def halfword (w : Word) := w.extractLsb' 21 2
private def moveImm (w : Word) := w.extractLsb' 5 16
private def moveOpcode (w : Word) := w &&& 0x7f800000
private def copyOpcode (w : Word) := w &&& 0x7fe0ffe0
private def copySource (w : Word) := w.extractLsb' 16 5
private def addImm (w : Word) := w.extractLsb' 10 12

inductive Instruction where
  | moveWide (keep wide : Bool) (hw : BitVec 2) (imm : BitVec 16) (rd : Reg)
  | copy (wide : Bool) (rd rs : Reg)
  | addSub (subtract wide shifted : Bool) (imm : BitVec 12)
  deriving DecidableEq

/-- Decode the supported subset, including W-form halfword restrictions.
The ADD/SUB case is limited to the emitter's x0/w0 pair. -/
def decode (w : Word) : Option Instruction :=
  let op := moveOpcode w
  if op = 0x52800000#32 ∨ op = 0x72800000#32 then
    let hw := halfword w
    if sf w || !hw.getLsbD 1 then
      some (.moveWide (op == 0x72800000#32) (sf w) hw (moveImm w) (dest w))
    else none
  else if copyOpcode w = 0x2a0003e0#32 then
    some (.copy (sf w) (dest w) (copySource w))
  else if (op = 0x11000000#32 ∨ op = 0x51000000#32) ∧ w.extractLsb' 0 10 = 0#10 then
    some (.addSub (op == 0x51000000#32) (sf w) (w.getLsbD 22) (addImm w))
  else none

/-- The emitter fields recover for both move-wide opcodes at all register indices. -/
theorem move_fields (keep wide : Bool) (hw : BitVec 2) (imm : BitVec 16) (rd : Reg) :
    let w := encodeMove keep wide hw imm rd
    moveOpcode w = (if keep then 0x72800000#32 else 0x52800000#32) ∧
      sf w = wide ∧ halfword w = hw ∧ moveImm w = imm ∧ dest w = rd := by
  cases keep <;> cases wide <;>
    unfold encodeMove moveOpcode sf halfword moveImm dest <;>
    repeat' apply And.intro
  all_goals first | check_arm_bits | simp

@[simp] theorem decode_move (keep wide : Bool) (hw : BitVec 2) (imm : BitVec 16) (rd : Reg) :
    decode (encodeMove keep wide hw imm rd) =
      if wide || !hw.getLsbD 1 then some (.moveWide keep wide hw imm rd) else none := by
  obtain ⟨op, width, lane, field, dest⟩ := move_fields keep wide hw imm rd
  unfold decode
  simp only [op, width, lane, field, dest]
  cases keep <;> rfl

@[simp] theorem decode_copy (wide : Bool) (rd rs : Reg) :
    decode (encodeCopy wide rd rs) = some (.copy wide rd rs) := by
  let w := encodeCopy wide rd rs
  have fields : moveOpcode w = 0x2a000000#32 ∧ copyOpcode w = 0x2a0003e0#32 ∧
      sf w = wide ∧ dest w = rd ∧ copySource w = rs := by
    cases wide <;> unfold w encodeCopy moveOpcode copyOpcode sf dest copySource <;>
      repeat' apply And.intro
    all_goals first | check_arm_bits | simp
  obtain ⟨op, copy, width, dest, src⟩ := fields
  change decode w = _
  simp [decode, op, copy, width, dest, src]

@[simp] theorem decode_add_sub (subtract wide shifted : Bool) (imm : BitVec 12) :
    decode (encodeAddSub subtract wide shifted imm) = some (.addSub subtract wide shifted imm) := by
  let w := encodeAddSub subtract wide shifted imm
  have fields : moveOpcode w = (if subtract then 0x51000000#32 else 0x11000000#32) ∧
      copyOpcode w ≠ 0x2a0003e0#32 ∧ sf w = wide ∧ w.getLsbD 22 = shifted ∧
      w.extractLsb' 0 10 = 0#10 ∧ addImm w = imm := by
    cases subtract <;> cases wide <;> cases shifted <;>
      unfold w encodeAddSub moveOpcode copyOpcode sf addImm <;> repeat' apply And.intro
    all_goals first
      | check_arm_bits
      | (intro same; have bit := congrArg (fun word : Word => word.getLsbD 29) same
         simp at bit)
      | simp
  obtain ⟨op, copy, width, shift, regs, field⟩ := fields
  change decode w = _
  unfold decode
  simp only [op, width, shift, regs, field]
  cases subtract <;> simp [copy]

def read (regs : Registers) (r : Reg) : Value := if r = 31#5 then 0 else regs r

def write (regs : Registers) (rd : Reg) (value : Value) : Registers :=
  fun r => if r = rd ∧ rd ≠ 31#5 then value else regs r

@[simp] theorem write_zero_register (regs : Registers) (value : Value) :
    write regs 31#5 value = regs := by
  funext r
  simp [write]

private theorem read_write (regs : Registers) (rd : Reg) (value : Value) (writable : rd ≠ 31#5) :
    read (write regs rd value) rd = value := by simp [read, write, writable]

private theorem write_write (regs : Registers) (rd : Reg) (first last : Value) :
    write (write regs rd first) rd last = write regs rd last := by
  funext r
  by_cases selected : r = rd ∧ rd ≠ 31#5 <;> simp [write, selected]

def widthValue (wide : Bool) (value : Value) : Value :=
  if wide then value else (value.truncate 32).zeroExtend 64

private def moveValue (keep wide : Bool) (hw : BitVec 2) (imm : BitVec 16) (old : Value) : Value :=
  let shift := hw.zeroExtend 64 <<< 4
  let inserted := imm.zeroExtend 64 <<< shift
  let preserved := if keep then old &&& ~~~(65535#64 <<< shift) else 0
  widthValue wide (preserved ||| inserted)

def execute (i : Instruction) (regs : Registers) : Registers :=
  match i with
  | .moveWide keep wide hw imm rd => write regs rd (moveValue keep wide hw imm (read regs rd))
  | .copy wide rd rs => write regs rd (widthValue wide (read regs rs))
  | .addSub subtract wide shifted imm =>
    let delta := imm.zeroExtend 64 <<< (if shifted then 12 else 0 : Nat)
    let original := read regs 0#5
    write regs 0#5 (widthValue wide (if subtract then original - delta else original + delta))

def runWords : List Word → Registers → Option Registers
  | [], regs => some regs
  | word :: tail, regs => (decode word).bind fun i => runWords tail (execute i regs)

private def lane (n : Nat) (value : Value) : BitVec 16 := value.extractLsb' (16 * n) 16

private theorem lane_zero_bits (n : Nat) (value : Value) (zero : lane n value = 0#16) :
    checkAllBits (fun i => value.getLsbD (16 * n + i) = false) 16 := by
  have bit (i : Nat) (within : i < 16) : value.getLsbD (16 * n + i) = false := by
    have same := congrArg (fun x : BitVec 16 => x.getLsbD i) zero
    simpa [lane, within] using same
  simp only [checkAllBits]
  repeat' apply And.intro
  all_goals first | exact bit _ (by decide) | trivial

/-- `arm_immediate` starts with MOVZ Wd even when the requested output is
wide, and emits MOVK only for a nonzero halfword. -/
def materialize (wide : Bool) (rd : Reg) (value : Value) : List Word :=
  encodeMove false false 0 (lane 0 value) rd ::
  (if lane 1 value = 0#16 then [] else [encodeMove true false 1 (lane 1 value) rd]) ++
  (if wide ∧ lane 2 value ≠ 0#16 then [encodeMove true true 2 (lane 2 value) rd] else []) ++
  (if wide ∧ lane 3 value ≠ 0#16 then [encodeMove true true 3 (lane 3 value) rd] else [])

/-- The decoded literal sequence writes all 64 bits for a wide value and
zero-extends a narrow value, independently of the old register contents. -/
theorem materialize_correct (wide : Bool) (rd : Reg) (value : Value) (regs : Registers) :
    runWords (materialize wide rd value) regs = some (write regs rd (widthValue wide value)) := by
  by_cases writable : rd ≠ 31#5
  · cases wide <;> by_cases h1 : lane 1 value = 0#16 <;>
      by_cases h2 : lane 2 value = 0#16 <;> by_cases h3 : lane 3 value = 0#16 <;>
      simp [materialize, h1, h2, h3, runWords, execute, read_write _ _ _ writable, write_write] <;>
      apply congrArg (write regs rd)
    all_goals
      try have z1 := lane_zero_bits 1 value h1
      try have z2 := lane_zero_bits 2 value h2
      try have z3 := lane_zero_bits 3 value h3
      unfold moveValue widthValue lane
      check_arm_bits <;> simp_all [checkAllBits]
  · have zero : rd = 31#5 := Classical.byContradiction writable
    subst rd
    cases wide <;> by_cases h1 : lane 1 value = 0#16 <;>
      by_cases h2 : lane 2 value = 0#16 <;> by_cases h3 : lane 3 value = 0#16 <;>
      simp [materialize, h1, h2, h3, runWords, execute]

/-- Accepted constants either fit imm12 directly or fit an imm12 shifted by 12. -/
def fitsAddSub (value : Value) : Prop :=
  value ≤ 4095#64 ∨ (value ≤ 16773120#64 ∧ value &&& 4095#64 = 0#64)

def addSubImmediate (subtract wide : Bool) (value : Value) : Word :=
  let shifted := value > 4095#64
  encodeAddSub subtract wide (decide shifted) ((if shifted then value >>> 12 else value).truncate 12)

private theorem immediate_value (value : Value) (fits : fitsAddSub value) :
    ((if value > 4095#64 then value >>> 12 else value).truncate 12).zeroExtend 64 <<<
      (if decide (value > 4095#64) then 12 else 0 : Nat) = value := by
  have bound := value.isLt
  by_cases shifted : value > 4095#64
  · have large : 4095 < value.toNat := shifted
    obtain small | ⟨upper, aligned⟩ := fits
    · change value.toNat ≤ 4095 at small
      omega
    · change value.toNat ≤ 16773120 at upper
      have divisible : value.toNat % 4096 = 0 := by
        have masked := congrArg BitVec.toNat aligned
        rw [BitVec.toNat_and] at masked
        change value.toNat &&& (2^12 - 1) = 0 at masked
        rw [Nat.and_two_pow_sub_one_eq_mod] at masked
        exact masked
      apply BitVec.eq_of_toNat_eq
      simp [shifted, BitVec.toNat_shiftLeft, BitVec.toNat_ushiftRight,
        Nat.shiftRight_eq_div_pow, Nat.shiftLeft_eq]
      omega
  · have small : ¬ 4095 < value.toNat := shifted
    apply BitVec.eq_of_toNat_eq
    simp [shifted]
    omega

/-- The accepted immediate form wraps at the selected width and places the
result in register x0, the AAPCS64 scalar integer return register. -/
theorem add_sub_immediate_correct (subtract wide : Bool) (value : Value) (regs : Registers)
    (fits : fitsAddSub value) :
    runWords [addSubImmediate subtract wide value] regs =
      some (write regs 0#5 (widthValue wide
        (if subtract then read regs 0#5 - value else read regs 0#5 + value))) := by
  unfold addSubImmediate
  simp only [runWords, decode_add_sub, Option.bind_some, execute, immediate_value value fits]

private theorem widthInput (subtract wide : Bool) (lhs rhs : Value) :
    widthValue wide (if subtract then widthValue wide lhs - rhs else widthValue wide lhs + rhs) =
      widthValue wide (if subtract then lhs - rhs else lhs + rhs) := by
  cases wide
  · cases subtract <;>
      simp [widthValue, BitVec.sub_eq_add_neg, BitVec.setWidth_add _ _ (by decide : 32 ≤ 64)]
  · rfl

/-- Register operations before RET in the two scalar argument fixture leaves. -/
def addSubLeafBody (subtract wide : Bool) (value : Value) : List Word :=
  [encodeCopy true 9 0, encodeCopy wide 0 9, addSubImmediate subtract wide value]

/-- Given the AAPCS64 integer argument in x0, the result before RET is the
wrapping sum or difference in x0. At word width only the low 32 argument bits
participate, and the result is zero-extended. -/
theorem leaf_add_sub_result (subtract wide : Bool) (value : Value) (regs : Registers)
    (fits : fitsAddSub value) :
    (runWords (addSubLeafBody subtract wide value) regs).map (fun after => read after 0#5) =
      some (widthValue wide (if subtract then read regs 0#5 - value else read regs 0#5 + value)) := by
  let afterFirst := write regs 9#5 (read regs 0#5)
  let afterCopies := write afterFirst 0#5 (widthValue wide (read regs 0#5))
  have saved : read afterFirst 9#5 = read regs 0#5 :=
    read_write _ _ _ (by decide)
  have restored : read afterCopies 0#5 = widthValue wide (read regs 0#5) :=
    read_write _ _ _ (by decide)
  have result (n : Value) : read (write afterCopies 0#5 n) 0#5 = n :=
    read_write _ _ _ (by decide)
  have copied : runWords (addSubLeafBody subtract wide value) regs =
      runWords [addSubImmediate subtract wide value] afterCopies := by
    simp only [addSubLeafBody, runWords, decode_copy, Option.bind_some]
    change (decode _).bind (fun i => some (execute i
      (write afterFirst 0#5 (widthValue wide (read afterFirst 9#5))))) =
      (decode _).bind (fun i => some (execute i afterCopies))
    rw [saved]
  rw [copied, add_sub_immediate_correct subtract wide value afterCopies fits]
  simp only [Option.map_some, result, restored, widthInput]

end Dewdrop.AArch64
