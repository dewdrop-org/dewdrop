import Dewdrop.RV64

/-! The ordinary native direct-call path in `native_tape.dew` and entry
copy in `native_machine.dew`, for retained integer-class arguments. The
ordinal counts arguments after erasure. Outgoing storage and the callee's
frame must be allocated, with valid addresses and disjoint private homes. -/
namespace Dewdrop.NativeCallingConvention

inductive Target where
  | x86 | aarch64 | rv64
  deriving DecidableEq, Repr

def registerCount : Target → Nat
  | .x86 => 6
  | .aarch64 | .rv64 => 8

/-- `native_argument` delegates to `x86_argument` in the x86 case.
The caller and callee only use this function below `registerCount`. -/
def argumentRegister : Target → Nat → Nat
  | .x86, index => match index with
    | 0 => 7 | 1 => 6 | 2 => 2 | 3 => 1 | 4 => 8 | _ => 9
  | .aarch64, index => index
  | .rv64, index => 10 + index

inductive Location where
  | register (number : Nat)
  | stack (address : Nat)
  deriving DecidableEq, Repr

structure Counters where
  integers : Nat
  slots : Nat
  deriving DecidableEq, Repr

/-- This is the integer-class branch of the outgoing-size scan, the
outgoing stack pass and the callee's single copy pass. The outgoing
register pass advances the same register counter and ignores stack
arguments. -/
def advance (target : Target) (c : Counters) : Counters :=
  if c.integers < registerCount target then ⟨c.integers + 1, c.slots⟩
  else ⟨c.integers, c.slots + 1⟩

def scan (target : Target) : Nat → Counters
  | 0 => ⟨0, 0⟩
  | n + 1 => advance target (scan target n)

theorem scan_eq (target : Target) (n : Nat) :
    scan target n = ⟨min n (registerCount target), n - registerCount target⟩ := by
  induction n with
  | zero => simp [scan]
  | succ n ih =>
      rw [scan, ih]
      by_cases h : n < registerCount target
      · simp [advance, Nat.min_eq_left (Nat.le_of_lt h), h,
          Nat.min_eq_left (show n + 1 ≤ registerCount target by omega)]
        omega
      · have le : registerCount target ≤ n := by omega
        simp only [advance, Nat.min_eq_right le, Nat.lt_irrefl, ↓reduceIte,
          Nat.min_eq_right (show registerCount target ≤ n + 1 by omega)]
        congr 1
        omega

/-- The two stack-adjustment instructions subtract and add this many bytes.
This is `(spill_slots * 8 + 15) & 0xfffffff0` on reachable sizes. -/
def outgoingBytes (target : Target) (arity : Nat) : Nat :=
  16 * (((scan target arity).slots * 8 + 15) / 16)

def callPush : Target → Nat
  | .x86 => 8
  | .aarch64 | .rv64 => 0

def framePush : Target → Nat
  | .x86 => 8
  | .aarch64 | .rv64 => 16

/-- `before` is SP just before the caller reserves the outgoing area.
`callSP` is SP at the call instruction, following that allocation. -/
def callSP (target : Target) (arity before : Nat) : Nat :=
  before - outgoingBytes target arity

def entrySP (target : Target) (arity before : Nat) : Nat :=
  callSP target arity before - callPush target

def framePointer (target : Target) (arity before : Nat) : Nat :=
  entrySP target arity before - framePush target

def outgoingOffset (slot : Nat) : Nat := slot * 8

def incomingOffset (slot : Nat) : Nat := 16 + slot * 8

theorem frame_header (target : Target) : callPush target + framePush target = 16 := by
  cases target <;> rfl

theorem frame_pointer_eq (target : Target) (arity before : Nat) :
    framePointer target arity before = callSP target arity before - 16 := by
  unfold framePointer entrySP
  rw [Nat.sub_sub, frame_header]

/-- The caller writes stack arguments with the post-allocation SP as base. -/
def callerLocation (target : Target) (arity before ordinal : Nat) : Location :=
  let c := scan target ordinal
  if c.integers < registerCount target then .register (argumentRegister target c.integers)
  else .stack (callSP target arity before + outgoingOffset c.slots)

/-- The callee loads stack arguments with the fixed frame pointer as base. -/
def calleeLocation (target : Target) (arity before ordinal : Nat) : Location :=
  let c := scan target ordinal
  if c.integers < registerCount target then .register (argumentRegister target c.integers)
  else .stack (framePointer target arity before + incomingOffset c.slots)

theorem caller_callee_location (target : Target) (arity before ordinal : Nat)
    (enoughStack : outgoingBytes target arity + 16 ≤ before) :
    calleeLocation target arity before ordinal = callerLocation target arity before ordinal := by
  have base : 16 ≤ callSP target arity before := by unfold callSP; omega
  simp only [calleeLocation, callerLocation]
  by_cases inRegs : (scan target ordinal).integers < registerCount target
  · simp [inRegs]
  · simp only [inRegs, ↓reduceIte]
    rw [frame_pointer_eq]
    congr 1
    unfold outgoingOffset incomingOffset
    omega

theorem caller_location_eq (target : Target) (arity before ordinal : Nat) :
    callerLocation target arity before ordinal =
      if ordinal < registerCount target then .register (argumentRegister target ordinal)
      else .stack (callSP target arity before + outgoingOffset (ordinal - registerCount target)) := by
  unfold callerLocation
  rw [scan_eq]
  by_cases h : ordinal < registerCount target
  · simp [h, Nat.min_eq_left (Nat.le_of_lt h)]
  · simp [h, Nat.min_eq_right (show registerCount target ≤ ordinal by omega)]

private theorem x86_argument_injective :
    ∀ a b : Fin 6, argumentRegister .x86 a.val = argumentRegister .x86 b.val → a = b := by
  decide +kernel

theorem argument_register_injective (target : Target) {left right : Nat}
    (leftReg : left < registerCount target) (rightReg : right < registerCount target)
    (same : argumentRegister target left = argumentRegister target right) : left = right := by
  cases target with
  | x86 =>
    exact congrArg Fin.val (x86_argument_injective ⟨left, leftReg⟩ ⟨right, rightReg⟩ same)
  | aarch64 => exact same
  | rv64 => simp [argumentRegister] at same; exact same

/-- Writing a later argument cannot overwrite the earlier argument's
register or stack word. Byte-range disjointness is shown below. -/
theorem caller_location_injective (target : Target) (arity before : Nat) {left right : Nat}
    (same : callerLocation target arity before left = callerLocation target arity before right) :
    left = right := by
  rw [caller_location_eq, caller_location_eq] at same
  by_cases l : left < registerCount target <;> by_cases r : right < registerCount target
  · simp only [l, r, ↓reduceIte, Location.register.injEq] at same
    exact argument_register_injective target l r same
  · simp [l, r] at same
  · simp [l, r] at same
  · simp [l, r, outgoingOffset] at same
    omega

theorem outgoing_aligned (target : Target) (arity : Nat) :
    outgoingBytes target arity % 16 = 0 := by
  simp [outgoingBytes]

theorem call_stack_alignment (target : Target) (arity before : Nat)
    (aligned : before % 16 = 0) (enoughStack : outgoingBytes target arity ≤ before) :
    callSP target arity before % 16 = 0 ∧
    callSP target arity before + outgoingBytes target arity = before := by
  have padded := outgoing_aligned target arity
  unfold callSP
  omega

theorem slot_bounds (target : Target) (arity ordinal : Nat)
    (valid : ordinal < arity) (onStack : registerCount target ≤ ordinal) :
    outgoingOffset (ordinal - registerCount target) + 8 ≤ outgoingBytes target arity := by
  simp only [outgoingOffset, outgoingBytes, scan_eq]
  omega

theorem stack_words_disjoint (target : Target) (arity before : Nat) {left right : Nat}
    (onStack : registerCount target ≤ left) (ordered : left < right) :
    callSP target arity before + outgoingOffset (left - registerCount target) + 8 ≤
      callSP target arity before + outgoingOffset (right - registerCount target) := by
  unfold outgoingOffset
  omega

/-- At the source limit of 32 retained arguments, all stack displacements
fit RV64's signed twelve-bit immediate and AArch64's scaled twelve-bit field.
The x86 short displacement must be selected only below 128. -/
theorem emitted_offsets_fit (target : Target) (ordinal : Nat)
    (valid : ordinal < 32) (onStack : registerCount target ≤ ordinal) :
    outgoingOffset (ordinal - registerCount target) ≤ 200 ∧
    incomingOffset (ordinal - registerCount target) ≤ 216 ∧
    2 + (ordinal - registerCount target) < 4096 := by
  cases target <;> simp [registerCount] at onStack ⊢ <;>
    simp only [outgoingOffset, incomingOffset] <;> omega

theorem outgoing_rounding_fits (target : Target) (arity : Nat) (valid : arity ≤ 32) :
    (scan target arity).slots * 8 + 15 < 2^32 ∧ outgoingBytes target arity ≤ 208 := by
  simp only [scan_eq, outgoingBytes]
  cases target <;> simp only [registerCount] <;> omega

/-- Match the emitter's U32 multiply, addition and low-bit mask, with
an independent numerical alignment formula. -/
theorem outgoing_bytes_word (target : Target) (arity : Fin 33) :
    ((((UInt32.ofNat (scan target arity.val).slots) * 8 + 15) &&& 4294967280).toNat) =
      outgoingBytes target arity.val := by
  cases target <;> revert arity <;> decide +kernel

private def x86Displacement (offset : Nat) : Int :=
  if offset < 128 then (BitVec.ofNat 8 offset).toInt else (BitVec.ofNat 32 offset).toInt

private def armStackLoad (slot : Nat) : BitVec 32 :=
  4181721088 ||| ((BitVec.ofNat 32 (2 + slot)) <<< 10) ||| (29 <<< 5) ||| 9

private def armStackStore (slot : Nat) : BitVec 32 :=
  4177527776 ||| ((BitVec.ofNat 32 slot) <<< 10) ||| 9

private def rvStackLoad (slot : Nat) : BitVec 32 :=
  RV64.encodeI (BitVec.ofNat 32 (incomingOffset slot)) 8 3 6 3

private def rvStackStore (slot : Nat) : BitVec 32 :=
  let disp := BitVec.ofNat 32 (outgoingOffset slot)
  (((disp >>> 5) &&& 127) <<< 25) ||| (6 <<< 20) ||| (2 <<< 15) |||
    (3 <<< 12) ||| ((disp &&& 31) <<< 7) ||| 35

/-- Recover the displacement field of the typed 64-bit stack instruction
emitted for an incoming or outgoing argument. x86 selects the signed
disp8 or disp32 form. ARM scales the immediate by eight. RV loads use I
format, and stores assemble a signed displacement from the S fields. -/
def emittedStackDisplacement (target : Target) (incoming : Bool) (slot : Nat) : Int :=
  match target, incoming with
  | .x86, true => x86Displacement (incomingOffset slot)
  | .x86, false => x86Displacement (outgoingOffset slot)
  | .aarch64, true => Int.ofNat ((armStackLoad slot).extractLsb' 10 12).toNat * 8
  | .aarch64, false => Int.ofNat ((armStackStore slot).extractLsb' 10 12).toNat * 8
  | .rv64, true => ((rvStackLoad slot).extractLsb' 20 12).toInt
  | .rv64, false =>
    let word := rvStackStore slot
    (((word.extractLsb' 25 7) ++ (word.extractLsb' 7 5)) : BitVec 12).toInt

theorem emitted_stack_displacements (target : Target) (slot : Fin 26) :
    emittedStackDisplacement target false slot.val = Int.ofNat (outgoingOffset slot.val) ∧
    emittedStackDisplacement target true slot.val = Int.ofNat (incomingOffset slot.val) := by
  cases target <;> revert slot <;> decide +kernel

theorem decoded_stack_argument_address (target : Target) (arity before ordinal : Nat)
    (valid : ordinal < arity) (maxArity : arity ≤ 32)
    (onStack : registerCount target ≤ ordinal)
    (enoughStack : outgoingBytes target arity + 16 ≤ before) :
    Int.ofNat (framePointer target arity before) +
        emittedStackDisplacement target true (ordinal - registerCount target) =
      Int.ofNat (callSP target arity before) +
        emittedStackDisplacement target false (ordinal - registerCount target) := by
  have limit : ordinal - registerCount target < 26 := by
    cases target <;> simp only [registerCount] at * <;> omega
  have decoded := emitted_stack_displacements target ⟨ordinal - registerCount target, limit⟩
  have base : 16 ≤ callSP target arity before := by unfold callSP; omega
  rw [decoded.1, decoded.2, frame_pointer_eq]
  change Int.ofNat (callSP target arity before - 16 +
      (16 + outgoingOffset (ordinal - registerCount target))) =
    Int.ofNat (callSP target arity before + outgoingOffset (ordinal - registerCount target))
  congr 1
  omega

theorem outgoing_stack_argument_allocated (target : Target) (arity before ordinal : Nat)
    (valid : ordinal < arity) (onStack : registerCount target ≤ ordinal)
    (enoughStack : outgoingBytes target arity ≤ before) :
    let address := callSP target arity before + outgoingOffset (ordinal - registerCount target)
    callSP target arity before ≤ address ∧ address + 8 ≤ before := by
  have slot := slot_bounds target arity ordinal valid onStack
  simp only [callSP]
  omega

/-- The preserved GP data registers of the ordinary Dew ABI. This excludes
SP and the link register, whose continuation roles are handled by the frame. -/
def preservedGP : Target → List Nat
  | .x86 => [3, 5, 12, 13, 14, 15]
  | .aarch64 => [19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29]
  | .rv64 => [8, 9, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27]

/-- The call-clobbered GP data registers. AArch64 x18 is reserved as a
platform register. RV64 x1 and AArch64 x30 carry the return address. -/
def callerSavedGP : Target → List Nat
  | .x86 => [0, 1, 2, 6, 7, 8, 9, 10, 11]
  | .aarch64 => [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17]
  | .rv64 => [5, 6, 7, 10, 11, 12, 13, 14, 15, 16, 17, 28, 29, 30, 31]

theorem preserved_caller_saved_disjoint (target : Target) (reg : Nat)
    (preserved : reg ∈ preservedGP target) : reg ∉ callerSavedGP target := by
  cases target <;> simp [preservedGP, callerSavedGP] at * <;> omega

theorem argument_is_caller_saved (target : Target) (ordinal : Nat)
    (inRegs : ordinal < registerCount target) :
    argumentRegister target ordinal ∈ callerSavedGP target := by
  cases target with
  | x86 =>
    have all : ∀ n : Fin 6, argumentRegister .x86 n.val ∈ callerSavedGP .x86 := by decide +kernel
    exact all ⟨ordinal, inRegs⟩
  | aarch64 => simp [registerCount] at inRegs; simp [argumentRegister, callerSavedGP]; omega
  | rv64 => simp [registerCount] at inRegs; simp [argumentRegister, callerSavedGP]; omega

/-- The ordinary, framed `native_saved` GP homes. Dedicated frameless
allocators use a separate volatile scratch pool. -/
def savedLimit : Target → Nat
  | .x86 | .aarch64 => 5
  | .rv64 => 11

def savedRegister : Target → Nat → Nat
  | .x86, 0 => 3
  | .x86, home => 11 + home
  | .aarch64, home => 19 + home
  | .rv64, 0 => 9
  | .rv64, home => 17 + home

theorem saved_home_is_preserved (target : Target) (home : Nat)
    (inHomes : home < savedLimit target) :
    savedRegister target home ∈ preservedGP target := by
  cases target with
  | x86 =>
    have all : ∀ n : Fin 5, savedRegister .x86 n.val ∈ preservedGP .x86 := by decide +kernel
    exact all ⟨home, inHomes⟩
  | aarch64 => simp [savedLimit] at inHomes; simp [savedRegister, preservedGP]; omega
  | rv64 =>
    have all : ∀ n : Fin 11, savedRegister .rv64 n.val ∈ preservedGP .rv64 := by decide +kernel
    exact all ⟨home, inHomes⟩

theorem caller_argument_separate_from_saved_home (target : Target) (ordinal home : Nat)
    (inRegs : ordinal < registerCount target) (inHomes : home < savedLimit target) :
    argumentRegister target ordinal ≠ savedRegister target home := by
  intro eq
  have h := argument_is_caller_saved target ordinal inRegs
  rw [eq] at h
  exact preserved_caller_saved_disjoint target _ (saved_home_is_preserved target home inHomes) h

/-- The Dew x86 call-clobber verifier stores its GP set in the low half of
`(65535 << 16) | 4039`. The high half names the XMM caller-saved set. -/
theorem x86_caller_saved_mask :
    ∀ reg : Fin 16, Nat.testBit 4039 reg.val = decide (reg.val ∈ callerSavedGP .x86) := by
  decide +kernel

abbrev Word := BitVec 64

/-- Canonical representatives of 32-bit words. The ordinary direct-call
path applies ADDIW 0 on RV64 when required. Already normalized producers
may skip it. On x86 and ARM only the low 32 bits of the payload are used. -/
def encodeWord32 : Target → BitVec 32 → Word
  | .rv64, word => word.signExtend 64
  | .x86, word | .aarch64, word => word.zeroExtend 64

theorem decode_word32 (target : Target) (word : BitVec 32) :
    (encodeWord32 target word).truncate 32 = word := by
  cases target with
  | x86 => simp [encodeWord32]
  | aarch64 => simp [encodeWord32]
  | rv64 =>
    apply BitVec.eq_of_getLsbD_eq_iff.mpr
    intro i inWidth
    change ((word.signExtend 64).setWidth 32).getLsbD i = word.getLsbD i
    simp only [BitVec.getLsbD_setWidth, BitVec.getLsbD_signExtend, inWidth,
      show i < 64 by omega, decide_true, Bool.true_and, ↓reduceIte]

theorem rv64_normalizes_argument (regs : RV64.Registers) (reg : RV64.Reg)
    (nonzero : reg ≠ 0#5) :
    (RV64.runWords [RV64.addiw reg reg 0] regs).map (fun after => RV64.read after reg) =
      some (encodeWord32 .rv64 ((RV64.read regs reg).truncate 32)) := by
  simp [RV64.runWords, RV64.execute, RV64.read_write, nonzero, encodeWord32]

/-- Abstract register file and eight-byte memory cells. Stack accesses are
valid under the allocation contract, and modeled cells are nonoverlapping. -/
abbrev TransferState := Location → Word

def write (state : TransferState) (destination : Location) (value : Word) : TransferState :=
  fun query => if query = destination then value else state query

/-- Execute the writes in logical ordinal order. The physical stack pass
may run first, since all these writes have different destinations. -/
def place (target : Target) (arity before : Nat) (argument : Nat → Word)
    (prior : TransferState) : Nat → TransferState
  | 0 => prior
  | count + 1 => write (place target arity before argument prior count)
      (callerLocation target arity before count) (argument count)

theorem read_placed (target : Target) (arity before : Nat) (argument : Nat → Word)
    (prior : TransferState) (count ordinal : Nat) (placed : ordinal < count)
    (enoughStack : outgoingBytes target arity + 16 ≤ before) :
    place target arity before argument prior count (calleeLocation target arity before ordinal) =
      argument ordinal := by
  rw [caller_callee_location target arity before ordinal enoughStack]
  induction count with
  | zero => omega
  | succ count ih =>
    by_cases same : ordinal = count
    · subst ordinal
      simp [place, write]
    · have different : callerLocation target arity before ordinal ≠
          callerLocation target arity before count :=
        fun eq => same (caller_location_injective target arity before eq)
      simpa [place, write, different] using ih (by omega)

theorem place_preserves_gp (target : Target) (arity before : Nat) (argument : Nat → Word)
    (prior : TransferState) (count reg : Nat) (preserved : reg ∈ preservedGP target) :
    place target arity before argument prior count (.register reg) = prior (.register reg) := by
  induction count with
  | zero => rfl
  | succ ordinal ih =>
    have different : Location.register reg ≠ callerLocation target arity before ordinal := by
      rw [caller_location_eq]
      by_cases inRegs : ordinal < registerCount target
      · simp only [inRegs, ↓reduceIte, ne_eq, Location.register.injEq]
        intro eq
        have volatile := argument_is_caller_saved target ordinal inRegs
        rw [← eq] at volatile
        exact preserved_caller_saved_disjoint target reg preserved volatile
      · simp [inRegs]
    simpa [place, write, different] using ih

theorem read_placed_word32 (target : Target) (arity before : Nat) (argument : Nat → BitVec 32)
    (prior : TransferState) (ordinal : Nat) (valid : ordinal < arity)
    (enoughStack : outgoingBytes target arity + 16 ≤ before) :
    (place target arity before (fun i => encodeWord32 target (argument i)) prior arity
      (calleeLocation target arity before ordinal)).truncate 32 = argument ordinal := by
  rw [read_placed target arity before _ prior arity ordinal valid enoughStack, decode_word32]

theorem read_placed_word64 (target : Target) (arity before : Nat) (argument : Nat → Word)
    (prior : TransferState) (ordinal : Nat) (valid : ordinal < arity)
    (enoughStack : outgoingBytes target arity + 16 ≤ before) :
    place target arity before argument prior arity (calleeLocation target arity before ordinal) =
      argument ordinal :=
  read_placed target arity before argument prior arity ordinal valid enoughStack

end Dewdrop.NativeCallingConvention
