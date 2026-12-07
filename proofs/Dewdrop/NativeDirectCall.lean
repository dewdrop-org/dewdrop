import Dewdrop.NativeArtifactWords
import Dewdrop.NativeLeafRegisters
import Dewdrop.NativeSpillMemory

/-! RV64 execution of an ELF fixture with an already resolved internal call.
The loaded .text is modeled at one aligned, nonwrapping base address. The
caller supplies a live mapped scratch stack window, disjoint from .text,
and an aligned link value. Execution ends at the final returned PC before
fetching the caller's next instruction. -/
namespace Dewdrop.NativeDirectCall

open RV64 (Word Value Reg Registers)
open ReferenceStorage (Memory)
open NativeArtifactWords (decodeWords encodeWords)

inductive Instruction where
  | arithmetic (instruction : RV64.Instruction)
  | loadDouble (destination base : Reg) (displacement : BitVec 12)
  | storeDouble (source base : Reg) (displacement : BitVec 12)
  | auipc (destination : Reg) (high : BitVec 20)
  | jalr (destination base : Reg) (displacement : BitVec 12)
  deriving DecidableEq

def decode (word : Word) : Option Instruction :=
  let destination := word.extractLsb' 7 5
  let source := word.extractLsb' 20 5
  let base := word.extractLsb' 15 5
  let immediate := word.extractLsb' 20 12
  match (word.extractLsb' 0 7).toNat, (word.extractLsb' 12 3).toNat with
  | 3, 3 => some (.loadDouble destination base immediate)
  | 35, 3 => some (.storeDouble source base (word.extractLsb' 25 7 ++ destination))
  | 23, _ => some (.auipc destination (word.extractLsb' 12 20))
  | 103, 0 => some (.jalr destination base immediate)
  | _, _ => (RV64.decode word).map .arithmetic

structure State where
  pc : Value
  regs : Registers
  memory : Memory

def step (instruction : Instruction) (state : State) : Option State :=
  let advance := {state with pc := state.pc + 4}
  let read := RV64.read state.regs
  let write := RV64.write state.regs
  match instruction with
  | .arithmetic instruction => some {advance with regs := RV64.execute instruction state.regs}
  | .loadDouble rd base offset =>
    let address := (read base + offset.signExtend 64).toNat
    some {advance with regs := write rd (NativeSpillMemory.read state.memory address .wide)}
  | .storeDouble source base offset =>
    let address := (read base + offset.signExtend 64).toNat
    some {advance with memory := NativeSpillMemory.write state.memory address .wide (read source)}
  | .auipc rd high => some {advance with regs := write rd (state.pc + ((high.zeroExtend 32) <<< 12).signExtend 64)}
  | .jalr rd base offset =>
    let target := (read base + offset.signExtend 64) &&& ~~~(1#64)
    if NativeLeaf.aligned target then some {state with pc := target, regs := write rd (state.pc + 4)}
    else none

def fetch (base : Value) (words : List Word) (pc : Value) : Option Word :=
  let bytes := pc.toNat - base.toNat
  if base ≤ pc ∧ bytes % 4 = 0 then words[bytes / 4]? else none

def fetchInstruction (code : Value → Option Word) (pc : Value) : Option Instruction :=
  (code pc).bind decode

def run (code : Value → Option Word) : Nat → State → Option State
  | 0, state => some state
  | fuel + 1, state => (fetchInstruction code state.pc).bind fun instruction =>
    (step instruction state).bind (run code fuel)

theorem run_add (code : Value → Option Word) (first rest : Nat) (state : State) :
    run code (first + rest) state = (run code first state).bind (run code rest) := by
  induction first generalizing state with
  | zero => simp [run]
  | succ first ih =>
    simp only [Nat.succ_add, run, Option.bind_assoc]
    cases fetchInstruction code state.pc with
    | none => simp
    | some instruction =>
      cases stepped : step instruction state <;> simp [stepped, ih]

namespace Fixture

def source := "freestanding;\nexport fn call_target(value: U64) -> U64 { value + 7u64 }\nexport fn call_entry(value: U64) -> U64 { call_target(value) + 1u64 }\n"

def callee : List Word := [0x00050293, 0x00728513, 0x00008067]

def caller : List Word :=
  [0xff010113, 0x00113423, 0x00813023, 0x00010413, 0xff010113, 0xfe943c23,
   0x00050493, 0x00048513, 0x00000097, 0xfd4080e7, 0x00150513,
   0xff843483, 0x00040113, 0x00013403, 0x00813083, 0x01010113, 0x00008067]

def words := callee ++ caller

def symbols : List (String × Nat × Nat) :=
  [("call_target", 0, 4 * callee.length), ("call_entry", 4 * callee.length, 4 * caller.length)]

def accepted (file : List UInt8) : Prop :=
  ELFText.extractSummary .riscv64 file = some (encodeWords words, symbols)

def base : Value := 0x10000

def pc (offset : Nat) : Value := base + BitVec.ofNat 64 offset

def entry : Value := pc 12

def resume : Value := pc 52

def image := fetch base words

private def addi (rd rs : Reg) (imm : BitVec 12) : Instruction := .arithmetic (.addi rd rs imm)

private def decoded : List Instruction :=
  [addi 5 10 0, addi 10 5 7, .jalr 0 1 0,
   addi 2 2 0xff0, .storeDouble 1 2 8, .storeDouble 8 2 0, addi 8 2 0,
   addi 2 2 0xff0, .storeDouble 9 8 0xff8, addi 9 10 0, addi 10 9 0,
   .auipc 1 0, .jalr 1 1 0xfd4,
   addi 10 10 1, .loadDouble 9 8 0xff8, addi 2 8 0,
   .loadDouble 8 2 0, .loadDouble 1 2 8, addi 2 2 16, .jalr 0 1 0]

private theorem decodeFixture : words.map decode = decoded.map some := by decide +kernel

private theorem pc_advance (offset increment : Nat) (_within : increment < 80) :
    pc offset + BitVec.ofNat 64 increment = pc (offset + increment) := by
  unfold pc
  rw [BitVec.add_assoc, BitVec.ofNat_add]

private theorem pc_next (offset : Nat) : pc offset + (4 : Value) = pc (offset + 4) :=
  pc_advance offset 4 (by decide)

private theorem neg16 : (0xff0#12).signExtend 64 = -(16#64) := by decide +kernel

private theorem neg8 : (0xff8#12).signExtend 64 = -(8#64) := by decide +kernel

private theorem fetch_pc (offset : Nat) (inside : offset < 80) :
    fetchInstruction image (pc offset) = if offset % 4 = 0 then decoded[offset / 4]? else none := by
  have addr : (pc offset).toNat = base.toNat + offset := by
    simp only [pc, BitVec.toNat_add, BitVec.toNat_ofNat, Nat.reducePow]
    change (65536 + offset % 18446744073709551616) % 18446744073709551616 = 65536 + offset
    omega
  unfold fetchInstruction image fetch
  simp only [BitVec.le_def, addr, Nat.add_sub_cancel_left, Nat.le_add_right, true_and]
  split
  · have related := congrArg (fun items : List (Option Instruction) => items[offset / 4]?) decodeFixture
    simp only [List.getElem?_map] at related
    cases picked : words[offset / 4]? <;> cases checked : decoded[offset / 4]? <;> simp_all
  · rfl

private abbrev Trace := List (Nat × Instruction)

private def trace : Trace → State → Option State
  | [], state => some state
  | (offset, instruction) :: rest, state =>
    if state.pc = pc offset then (step instruction state).bind (trace rest) else none

private def fitsImage (schedule : Trace) : Bool :=
  schedule.all fun (offset, instruction) => decide (fetchInstruction image (pc offset) = some instruction)

private theorem trace_runs (schedule : Trace) (state final : State)
    (valid : fitsImage schedule = true) (observed : trace schedule state = some final) :
    run image schedule.length state = some final := by
  induction schedule generalizing state with
  | nil => exact observed
  | cons item rest ih =>
    rcases item with ⟨offset, instruction⟩
    simp only [fitsImage, List.all_cons, Bool.and_eq_true] at valid
    have fetched : fetchInstruction image (pc offset) = some instruction := of_decide_eq_true valid.1
    by_cases here : state.pc = pc offset
    · cases executed : step instruction state with
      | none => simp [trace, here, executed] at observed
      | some next =>
        have tail : trace rest next = some final := by simpa [trace, here, executed] using observed
        rw [List.length_cons, run, here, fetched, Option.bind_some, executed, Option.bind_some]
        exact ih next valid.2 tail
    · simp [trace, here] at observed

private theorem trace_count_runs (schedule : Trace) (count : Nat) (length : schedule.length = count)
    (state final : State) (valid : fitsImage schedule = true) (observed : trace schedule state = some final) :
    run image count state = some final := by
  rw [← length]
  exact trace_runs schedule state final valid observed

private def straightTrace (offset : Nat) : List Instruction → Trace
  | [] => []
  | instruction :: rest => (offset, instruction) :: straightTrace (offset + 4) rest

private def enterTrace : Trace := straightTrace 12 (decoded.drop 3 |>.take 10)

private def calleeTrace : Trace := straightTrace 0 (decoded.take 3)

private def resumeTrace : Trace := straightTrace 52 (decoded.drop 13)

private theorem enter_first_fits : fitsImage (enterTrace.take 4) = true := by
  simp [fitsImage, enterTrace, straightTrace, decoded, fetch_pc]

private theorem callee_fits : fitsImage calleeTrace = true := by
  simp [fitsImage, calleeTrace, straightTrace, decoded, fetch_pc]

private theorem resume_first_fits : fitsImage (resumeTrace.take 3) = true := by
  simp [fitsImage, resumeTrace, straightTrace, decoded, fetch_pc]

private theorem resume_rest_fits : fitsImage (resumeTrace.drop 3) = true := by
  simp [fitsImage, resumeTrace, straightTrace, decoded, fetch_pc]

private theorem call_target : (pc 44 + 0xffffffffffffffd4#64) &&& 0xfffffffffffffffe#64 = pc 0 := by decide +kernel

private theorem leaf_target : pc 52 &&& 0xfffffffffffffffe#64 = pc 52 := by decide +kernel

private theorem ra_target (ra : Value) (aligned : NativeLeaf.aligned ra) :
    ra &&& ~~~(1#64) = ra := by
  have bitZero := congrArg (fun value : Value => value.getLsbD 0) aligned
  have low : ra.getLsbD 0 = false := by simpa [NativeLeaf.aligned] using bitZero
  apply BitVec.eq_of_getLsbD_eq_iff.mpr
  intro index fits
  by_cases atZero : index = 0
  · subst index
    rw [BitVec.getLsbD_and, low]
    rfl
  · have test : Nat.testBit 1 index = false := by
      apply Bool.eq_false_iff.mpr
      intro set
      exact atZero (Nat.testBit_one_eq_true_iff_self_eq_zero.mp set)
    have one : (1#64).getLsbD index = false := by rw [BitVec.getLsbD_ofNat]; simp [test]
    simp only [BitVec.getLsbD_and, BitVec.getLsbD_not, fits, decide_true,
      one, Bool.not_false, Bool.and_true]

private def framePointer (regs : Registers) : Value := regs 2#5 - 16#64

private def savedPair (regs : Registers) (memory : Memory) : Memory :=
  let fp := framePointer regs
  let saveRA := NativeSpillMemory.write memory (fp + 8#64).toNat .wide (regs 1#5)
  NativeSpillMemory.write saveRA fp.toNat .wide (regs 8#5)

def saved (regs : Registers) (memory : Memory) : Memory :=
  NativeSpillMemory.write (savedPair regs memory) (framePointer regs - 8#64).toNat .wide (regs 9#5)

def beforeCall (regs : Registers) (memory : Memory) : State :=
  ⟨entry, regs, memory⟩

private def frameReady (regs : Registers) (memory : Memory) : State :=
  let fp := framePointer regs
  let current := RV64.write (RV64.write regs 2 fp) 8 fp
  ⟨pc 28, current, savedPair regs memory⟩

private def callRegisters (regs : Registers) : Registers :=
  let fp := framePointer regs
  let framed := RV64.write (RV64.write regs 2#5 fp) 8#5 fp
  let allocated := RV64.write framed 2#5 (fp - 16#64)
  let held := RV64.write allocated 9#5 (regs 10#5)
  RV64.write held 10#5 (regs 10#5)

private def callReady (regs : Registers) (memory : Memory) : State :=
  ⟨pc 44, callRegisters regs, saved regs memory⟩

def atCallee (regs : Registers) (memory : Memory) : State :=
  ⟨pc 0, RV64.write (callRegisters regs) 1 resume, saved regs memory⟩

def afterCallee (regs : Registers) (memory : Memory) : State :=
  let original := atCallee regs memory
  let moved := RV64.write original.regs 5 (regs 10)
  ⟨resume, RV64.write moved 10 (regs 10 + 7), original.memory⟩

private def readyToRestore (regs : Registers) (memory : Memory) : State :=
  let original := afterCallee regs memory
  let result := RV64.write original.regs 10 (regs 10 + 8)
  let restoredS1 := RV64.write result 9 (regs 9)
  ⟨pc 64, RV64.write restoredS1 2 (framePointer regs), original.memory⟩

private def restoreRegisters (regs : Registers) (memory : Memory) : Registers :=
  let fp := RV64.write (readyToRestore regs memory).regs 8#5 (regs 8#5)
  let ra := RV64.write fp 1#5 (regs 1#5)
  RV64.write ra 2#5 (regs 2#5)

def finished (regs : Registers) (memory : Memory) : State :=
  ⟨regs 1#5, restoreRegisters regs memory, saved regs memory⟩

/-- The stack may contain arbitrary prior bytes. Only the caller's live
mapped writable frame, and a naturally aligned entry SP, are required. -/
structure Stack (regs : Registers) (mapped : Nat → Prop) : Prop where
  room : 32 ≤ (regs 2).toNat
  alignedSP : (regs 2).toNat % 16 = 0
  live : ∀ address, (regs 2).toNat - 32 ≤ address → address < (regs 2).toNat → mapped address
  disjointCode : (regs 2).toNat ≤ base.toNat ∨ base.toNat + 4 * words.length ≤ (regs 2).toNat - 32

private theorem spAddress (stack : Value) {distance : Nat} (room : distance ≤ stack.toNat) :
    (stack - BitVec.ofNat 64 distance).toNat = stack.toNat - distance := by
  have fit := Nat.lt_of_le_of_lt room stack.isLt
  have amount : (BitVec.ofNat 64 distance).toNat = distance := Nat.mod_eq_of_lt fit
  rw [BitVec.toNat_sub_of_le (by rwa [BitVec.le_def, amount]), amount]

private theorem resume_aligned : NativeLeaf.aligned (pc 52) := by decide +kernel

private theorem trace_next (offset : Nat) (instruction : Instruction) (rest : Trace) (state next : State)
    (here : state.pc = pc offset) (effect : step instruction state = some next) :
    trace ((offset, instruction) :: rest) state = trace rest next := by
  rw [trace, ite_eq_left here, effect, Option.bind_some]

private theorem sets_frame (regs : Registers) (memory : Memory) :
    run image 4 (beforeCall regs memory) = some (frameReady regs memory) := by
  let fp := framePointer regs
  let pushed := RV64.write regs 2#5 fp
  let savedRA := NativeSpillMemory.write memory (fp + 8#64).toNat .wide (regs 1#5)
  let afterSub : State := ⟨pc 16, pushed, memory⟩
  let afterRA : State := ⟨pc 20, pushed, savedRA⟩
  let afterFP : State := ⟨pc 24, pushed, savedPair regs memory⟩
  have adjust : step (addi 2 2 0xff0) (beforeCall regs memory) = some afterSub := by
    simp [addi, step, RV64.execute, beforeCall, entry, afterSub, pushed, fp, framePointer,
      RV64.read, pc_advance, BitVec.sub_eq_add_neg]
  have saveRA : step (.storeDouble 1 2 8) afterSub = some afterRA := by
    simp [step, afterSub, afterRA, savedRA, pushed, RV64.read, RV64.write, pc_advance]
  have saveFP : step (.storeDouble 8 2 0) afterRA = some afterFP := by
    simp [step, afterRA, afterFP, savedRA, pushed, RV64.read, RV64.write, pc_advance, savedPair, fp]
  have placeFP : step (addi 8 2 0) afterFP = some (frameReady regs memory) := by
    simp [addi, step, RV64.execute, afterFP, pushed, RV64.read, RV64.write, pc_advance, frameReady, fp]
  refine trace_count_runs (enterTrace.take 4) 4 (by decide) _ _ enter_first_fits ?_
  change trace [(12, addi 2 2 0xff0), (16, .storeDouble 1 2 8), (20, .storeDouble 8 2 0), (24, addi 8 2 0)]
      (beforeCall regs memory) = _
  rw [trace_next _ _ _ _ _ rfl adjust, trace_next _ _ _ _ _ rfl saveRA,
    trace_next _ _ _ _ _ rfl saveFP, trace_next _ _ _ _ _ rfl placeFP]
  rfl

private def extendedRegs (regs : Registers) (memory : Memory) : Registers :=
  RV64.write (frameReady regs memory).regs 2#5 (framePointer regs - 16#64)

private def frameExtended (regs : Registers) (memory : Memory) : State :=
  ⟨pc 36, extendedRegs regs memory, saved regs memory⟩

private theorem extend_frame (regs : Registers) (memory : Memory) (fp oldS1 : Value)
    (stackAt : RV64.read regs 2#5 = fp) (frameAt : RV64.read regs 8#5 = fp)
    (s1At : RV64.read regs 9#5 = oldS1) :
    run image 2 ⟨pc 28, regs, memory⟩ =
      some ⟨pc 36, RV64.write regs 2#5 (fp - 16#64),
        NativeSpillMemory.write memory (fp - 8#64).toNat .wide oldS1⟩ := by
  let current := RV64.write regs 2#5 (fp - 16#64)
  let s1 : State := ⟨pc 32, current, memory⟩
  have adjust : step (addi 2 2 0xff0) ⟨pc 28, regs, memory⟩ = some s1 := by
    change some (⟨pc 28 + 4, RV64.write regs 2 (RV64.read regs 2#5 + (0xff0#12).signExtend 64), memory⟩ : State) = _
    rw [pc_next, stackAt, neg16, ← BitVec.sub_eq_add_neg]
    rfl
  have stillFP : RV64.read current 8#5 = fp := by
    simpa [current, RV64.read, RV64.write] using frameAt
  have stillS1 : RV64.read current 9#5 = oldS1 := by
    simpa [current, RV64.read, RV64.write] using s1At
  have store : step (.storeDouble 9 8 0xff8) s1 =
      some ⟨pc 36, current, NativeSpillMemory.write memory (fp - 8#64).toNat .wide oldS1⟩ := by
    change some (⟨pc 32 + 4, current, NativeSpillMemory.write memory
      (RV64.read current 8#5 + (0xff8#12).signExtend 64).toNat .wide (RV64.read current 9#5)⟩ : State) = _
    rw [pc_next, stillFP, stillS1, neg8, ← BitVec.sub_eq_add_neg]
  refine trace_count_runs ((enterTrace.drop 4).take 2) 2 (by decide) _ _ ?_ ?_
  · simp [fitsImage, enterTrace, straightTrace, decoded, fetch_pc]
  · change trace [(28, addi 2 2 0xff0), (32, .storeDouble 9 8 0xff8)] ⟨pc 28, regs, memory⟩ = _
    rw [trace_next _ _ _ _ _ rfl adjust, trace_next _ _ _ _ _ rfl store]
    rfl

private theorem extends_frame (regs : Registers) (memory : Memory) :
    run image 2 (frameReady regs memory) = some (frameExtended regs memory) := by
  have sp : RV64.read (frameReady regs memory).regs 2#5 = framePointer regs := by
    simp [frameReady, RV64.read, RV64.write]
  have fp : RV64.read (frameReady regs memory).regs 8#5 = framePointer regs := by
    simp [frameReady, RV64.read, RV64.write]
  have s1 : RV64.read (frameReady regs memory).regs 9#5 = regs 9#5 := by
    simp [frameReady, RV64.read, RV64.write]
  exact extend_frame (frameReady regs memory).regs (savedPair regs memory) (framePointer regs) (regs 9#5) sp fp s1

private theorem selects_argument (regs : Registers) (memory : Memory) :
    run image 2 (frameExtended regs memory) = some (callReady regs memory) := by
  let g3 := RV64.write (extendedRegs regs memory) 9#5 (regs 10#5)
  let s3 : State := ⟨pc 40, g3, saved regs memory⟩
  have saveArgument : step (addi 9 10 0) (frameExtended regs memory) = some s3 := by
    simp [addi, step, RV64.execute, frameExtended, s3, g3, extendedRegs, frameReady, RV64.read, RV64.write,
      pc_advance]
  have argument : step (addi 10 9 0) s3 = some (callReady regs memory) := by
    simp [addi, step, RV64.execute, s3, g3, extendedRegs, frameReady, callReady, callRegisters,
      RV64.read, RV64.write, pc_advance]
  refine trace_count_runs ((enterTrace.drop 6).take 2) 2 (by decide) _ _ ?_ ?_
  · simp [fitsImage, enterTrace, straightTrace, decoded, fetch_pc]
  · change trace [(36, addi 9 10 0), (40, addi 10 9 0)] (frameExtended regs memory) = _
    rw [trace_next _ _ _ _ _ rfl saveArgument, trace_next _ _ _ _ _ rfl argument]
    rfl

/-- AUIPC forms its PC-relative base. JALR reads that value before
overwriting RA with the address just after the call pair. -/
theorem call_pair (regs : Registers) (memory : Memory) :
    run image 2 ⟨pc 44, regs, memory⟩ = some ⟨pc 0, RV64.write regs 1#5 resume, memory⟩ := by
  let upper : State := ⟨pc 48, RV64.write regs 1#5 (pc 44), memory⟩
  have high : step (.auipc 1 0) ⟨pc 44, regs, memory⟩ = some upper := by
    simp [step, upper, pc_advance]
  have targetAligned : NativeLeaf.aligned (pc 0) := by decide +kernel
  have transfer : step (.jalr 1 1 0xfd4) upper = some ⟨pc 0, RV64.write regs 1#5 resume, memory⟩ := by
    simp [step, upper, RV64.read, RV64.write, call_target, targetAligned, pc_advance, resume]
    exact RV64.write_write _ _ _ _
  refine trace_count_runs (enterTrace.drop 8) 2 (by decide) _ _ ?_ ?_
  · simp [fitsImage, enterTrace, straightTrace, decoded, fetch_pc]
  · change trace [(44, .auipc 1 0), (48, .jalr 1 1 0xfd4)] ⟨pc 44, regs, memory⟩ = _
    rw [trace_next _ _ _ _ _ rfl high, trace_next _ _ _ _ _ rfl transfer]
    rfl

theorem reaches_callee (regs : Registers) (memory : Memory) :
    run image 10 (beforeCall regs memory) = some (atCallee regs memory) := by
  change run image (4 + (2 + (2 + 2))) (beforeCall regs memory) = _
  rw [run_add image 4 (2 + (2 + 2)), sets_frame regs memory, Option.bind_some,
    run_add image 2 (2 + 2), extends_frame regs memory, Option.bind_some,
    run_add image 2 2, selects_argument regs memory, Option.bind_some]
  exact call_pair (callRegisters regs) (saved regs memory)

theorem resumes_caller (regs : Registers) (memory : Memory) :
    run image 3 (atCallee regs memory) = some (afterCallee regs memory) := by
  let incoming := atCallee regs memory
  let moved := RV64.write incoming.regs 5#5 (regs 10#5)
  let result := RV64.write moved 10#5 (regs 10#5 + 7#64)
  let s1 : State := ⟨pc 4, moved, incoming.memory⟩
  let s2 : State := ⟨pc 8, result, incoming.memory⟩
  have argument : step (addi 5 10 0) incoming = some s1 := by
    simp [addi, step, RV64.execute, s1, incoming, moved, atCallee, callRegisters, RV64.read, RV64.write, pc_advance]
  have calleeResult : step (addi 10 5 7) s1 = some s2 := by
    simp [addi, step, RV64.execute, s1, s2, result, moved, RV64.read, RV64.write, pc_advance]
  have returned : step (.jalr 0 1 0) s2 = some (afterCallee regs memory) := by
    simp [step, s2, result, moved, incoming, atCallee, callRegisters, afterCallee, resume,
      RV64.read, RV64.write, leaf_target, resume_aligned]
  refine trace_count_runs calleeTrace 3 (by decide) _ _ callee_fits ?_
  change trace [(0, addi 5 10 0), (4, addi 10 5 7), (8, .jalr 0 1 0)] incoming = _
  rw [trace_next _ _ _ _ _ rfl argument, trace_next _ _ _ _ _ rfl calleeResult,
    trace_next _ _ _ _ _ rfl returned]
  rfl

private theorem frame_slots (regs : Registers) (room : 32 ≤ (regs 2#5).toNat) :
    (framePointer regs + 8#64).toNat = (regs 2#5).toNat - 8 ∧
    (framePointer regs).toNat = (regs 2#5).toNat - 16 ∧
    (framePointer regs - 8#64).toNat = (regs 2#5).toNat - 24 := by
  have raSlot : framePointer regs + 8#64 = regs 2#5 - 8#64 := by
    simp [framePointer, BitVec.sub_eq_add_neg, BitVec.add_assoc]
  have s1Slot : framePointer regs - 8#64 = regs 2#5 - 24#64 := by
    simp [framePointer, BitVec.sub_eq_add_neg, BitVec.add_assoc]
  rw [raSlot, s1Slot, framePointer]
  exact ⟨spAddress _ (by omega), spAddress _ (by omega), spAddress _ (by omega)⟩

/-- Every byte accessed by the three SD/LD pairs is inside the caller's
mapped stack frame. The same addresses are used for the later restores. -/
theorem frame_bytes_mapped {regs : Registers} (stack : Stack regs mapped) {byte : Nat}
    (inside : byte < 8) :
    mapped ((framePointer regs + 8#64).toNat + byte) ∧
    mapped ((framePointer regs).toNat + byte) ∧
    mapped ((framePointer regs - 8#64).toNat + byte) := by
  obtain ⟨ra, fp, s1⟩ := frame_slots regs stack.room
  rw [ra, fp, s1]
  have room : 32 ≤ (regs 2#5).toNat := stack.room
  have live : ∀ address, (regs 2#5).toNat - 32 ≤ address → address < (regs 2#5).toNat → mapped address :=
    stack.live
  exact ⟨live _ (by omega) (by omega), live _ (by omega) (by omega), live _ (by omega) (by omega)⟩

private theorem saved_reads (regs : Registers) (memory : Memory) (room : 32 ≤ (regs 2#5).toNat) :
    let top := (regs 2#5).toNat
    NativeSpillMemory.read (saved regs memory) (top - 8) .wide = regs 1#5 ∧
    NativeSpillMemory.read (saved regs memory) (top - 16) .wide = regs 8#5 ∧
    NativeSpillMemory.read (saved regs memory) (top - 24) .wide = regs 9#5 := by
  let top := (regs 2#5).toNat
  have apartRAFP : NativeSpill.Separate (top - 8) 8 (top - 16) 8 := by
    unfold NativeSpill.Separate
    exact .inr (by omega)
  have apartRAS1 : NativeSpill.Separate (top - 8) 8 (top - 24) 8 := by
    unfold NativeSpill.Separate
    exact .inr (by omega)
  have apartFPS1 : NativeSpill.Separate (top - 16) 8 (top - 24) 8 := by
    unfold NativeSpill.Separate
    exact .inr (by omega)
  obtain ⟨ra, fp, s1⟩ := frame_slots regs room
  simp only [saved, savedPair, ra, fp, s1]
  refine ⟨?_, ?_, NativeSpillMemory.reload _ _ .wide _⟩
  · rw [NativeSpillMemory.disjoint _ apartRAS1, NativeSpillMemory.disjoint _ apartRAFP]
    exact NativeSpillMemory.reload _ _ .wide _
  · rw [NativeSpillMemory.disjoint _ apartFPS1]
    exact NativeSpillMemory.reload _ _ .wide _

private theorem load_step_at (offset : Nat) (regs : Registers) (memory : Memory) (rd rs : Reg)
    (displacement : BitVec 12) {address : Nat} {value : Value}
    (atAddress : (RV64.read regs rs + displacement.signExtend 64).toNat = address)
    (stored : NativeSpillMemory.read memory address .wide = value) :
    step (.loadDouble rd rs displacement) ⟨pc offset, regs, memory⟩ =
      some ⟨pc (offset + 4), RV64.write regs rd value, memory⟩ := by
  change some (⟨pc offset + 4, RV64.write regs rd (NativeSpillMemory.read memory
    (RV64.read regs rs + displacement.signExtend 64).toNat .wide), memory⟩ : State) = _
  rw [pc_next, atAddress, stored]

private theorem prepares_restore (regs : Registers) (memory : Memory) (stack : Stack regs mapped) :
    run image 3 (afterCallee regs memory) = some (readyToRestore regs memory) := by
  let incoming := afterCallee regs memory
  let g1 := RV64.write incoming.regs 10#5 (regs 10#5 + 8#64)
  let g2 := RV64.write g1 9#5 (regs 9#5)
  let s1 : State := ⟨pc 56, g1, saved regs memory⟩
  let s2 : State := ⟨pc 60, g2, saved regs memory⟩
  obtain ⟨_, _, s1Address⟩ := frame_slots regs stack.room
  obtain ⟨_, _, s1Read⟩ := saved_reads regs memory stack.room
  have plusOne : step (addi 10 10 1) incoming = some s1 := by
    simp [addi, step, RV64.execute, incoming, afterCallee, atCallee, callRegisters, resume, g1, s1,
      RV64.read, RV64.write, pc_advance, BitVec.add_assoc]
  have restoreS1 : step (.loadDouble 9 8 0xff8) s1 = some s2 := by
    have fp : RV64.read g1 8#5 = framePointer regs := by
      simp [g1, incoming, afterCallee, atCallee, callRegisters, RV64.read, RV64.write]
    have located : (RV64.read g1 8#5 + (0xff8#12).signExtend 64).toNat = (regs 2#5).toNat - 24 := by
      rw [fp, neg8, ← BitVec.sub_eq_add_neg, s1Address]
    exact load_step_at 56 g1 (saved regs memory) 9 8 0xff8 located s1Read
  have restoreSP : step (addi 2 8 0) s2 = some (readyToRestore regs memory) := by
    simp [addi, step, RV64.execute, readyToRestore, g1, g2, s2, incoming, afterCallee, atCallee, callRegisters,
      RV64.read, RV64.write, pc_advance]
  refine trace_count_runs (resumeTrace.take 3) 3 (by decide) _ _ resume_first_fits ?_
  change trace [(52, addi 10 10 1), (56, .loadDouble 9 8 0xff8), (60, addi 2 8 0)] incoming = _
  rw [trace_next _ _ _ _ _ rfl plusOne, trace_next _ _ _ _ _ rfl restoreS1,
    trace_next _ _ _ _ _ rfl restoreSP]
  rfl

private theorem restores_and_returns (regs : Registers) (memory : Memory) (stack : Stack regs mapped)
    (link : NativeLeaf.aligned (regs 1#5)) :
    run image 4 (readyToRestore regs memory) = some (finished regs memory) := by
  let g0 := (readyToRestore regs memory).regs
  let g1 := RV64.write g0 8#5 (regs 8#5)
  let g2 := RV64.write g1 1#5 (regs 1#5)
  let g3 := RV64.write g2 2#5 (regs 2#5)
  let s1 : State := ⟨pc 68, g1, saved regs memory⟩
  let s2 : State := ⟨pc 72, g2, saved regs memory⟩
  let s3 : State := ⟨pc 76, g3, saved regs memory⟩
  obtain ⟨raAddress, fpAddress, _⟩ := frame_slots regs stack.room
  obtain ⟨raRead, fpRead, _⟩ := saved_reads regs memory stack.room
  have restoreFP : step (.loadDouble 8 2 0) (readyToRestore regs memory) = some s1 := by
    have sp : RV64.read g0 2#5 = framePointer regs := by simp [g0, readyToRestore, RV64.read, RV64.write]
    have located : (RV64.read g0 2#5 + (0#12).signExtend 64).toNat = (regs 2#5).toNat - 16 := by
      rw [sp, show (0#12).signExtend 64 = 0#64 from rfl, BitVec.add_zero, fpAddress]
    exact load_step_at 64 g0 (saved regs memory) 8 2 0 located fpRead
  have restoreRA : step (.loadDouble 1 2 8) s1 = some s2 := by
    have sp : RV64.read g1 2#5 = framePointer regs := by simp [g1, g0, readyToRestore, RV64.read, RV64.write]
    have located : (RV64.read g1 2#5 + (8#12).signExtend 64).toNat = (regs 2#5).toNat - 8 := by
      rw [sp, show (8#12).signExtend 64 = 8#64 from rfl, raAddress]
    exact load_step_at 68 g1 (saved regs memory) 1 2 8 located raRead
  have free : step (addi 2 2 16) s2 = some s3 := by
    simp [addi, step, RV64.execute, g1, g0, g2, g3, s2, s3, readyToRestore, afterCallee, atCallee, callRegisters,
      RV64.read, RV64.write, pc_advance, framePointer, BitVec.sub_eq_add_neg, BitVec.add_assoc]
  have target : (regs 1#5 &&& 0xfffffffffffffffe#64) = regs 1#5 := ra_target _ link
  have returned : step (.jalr 0 1 0) s3 = some (finished regs memory) := by
    simp [step, g2, g3, s3, finished, restoreRegisters, g1, g0, RV64.read, RV64.write, target, link]
  refine trace_count_runs (resumeTrace.drop 3) 4 (by decide) _ _ resume_rest_fits ?_
  change trace [(64, .loadDouble 8 2 0), (68, .loadDouble 1 2 8), (72, addi 2 2 16), (76, .jalr 0 1 0)]
    (readyToRestore regs memory) = _
  rw [trace_next _ _ _ _ _ rfl restoreFP, trace_next _ _ _ _ _ rfl restoreRA,
    trace_next _ _ _ _ _ rfl free, trace_next _ _ _ _ _ rfl returned]
  rfl

theorem returns_to_caller (regs : Registers) (memory : Memory) (stack : Stack regs mapped)
    (link : NativeLeaf.aligned (regs 1#5)) :
    run image 7 (afterCallee regs memory) = some (finished regs memory) := by
  change run image (3 + 4) (afterCallee regs memory) = _
  rw [run_add image 3 4, prepares_restore regs memory stack, Option.bind_some]
  exact restores_and_returns regs memory stack link

theorem correct (regs : Registers) (memory : Memory) (stack : Stack regs mapped)
    (link : NativeLeaf.aligned (regs 1#5)) :
    run image 20 (beforeCall regs memory) = some (finished regs memory) := by
  change run image (10 + (3 + 7)) (beforeCall regs memory) = _
  rw [run_add image 10 (3 + 7), reaches_callee regs memory, Option.bind_some,
    run_add image 3 7, resumes_caller regs memory, Option.bind_some]
  exact returns_to_caller regs memory stack link

theorem return_observation (regs : Registers) (memory : Memory) :
    let after := finished regs memory
    after.pc = regs 1#5 ∧ after.regs 1#5 = regs 1#5 ∧ after.regs 2#5 = regs 2#5 ∧
      after.regs 8#5 = regs 8#5 ∧ after.regs 9#5 = regs 9#5 ∧
      after.regs 10#5 = regs 10#5 + 7 + 1 := by
  simp [finished, restoreRegisters, readyToRestore, afterCallee, atCallee, callRegisters,
    RV64.write, BitVec.add_assoc]

theorem no_other_register_written (regs : Registers) (memory : Memory) {register : Reg}
    (notTemporary : register ≠ 5#5) (notResult : register ≠ 10#5) :
    (finished regs memory).regs register = regs register := by
  by_cases sp : register = 2#5 <;> by_cases fp : register = 8#5 <;>
    by_cases s1 : register = 9#5 <;> by_cases ra : register = 1#5 <;>
    simp [finished, restoreRegisters, readyToRestore, afterCallee, atCallee, callRegisters,
      RV64.write, notTemporary, notResult, sp, fp, s1, ra]

def objectWords (file : List UInt8) : Option (List Word) := do
  let object ← ELFText.extract .riscv64 file
  decodeWords object.text.bytes

theorem object_decodes {file : List UInt8} (checked : accepted file) : objectWords file = some words := by
  obtain ⟨object, extracted, text, _⟩ := ELFText.extractSummary_sound checked
  simp [objectWords, extracted, ← text, NativeArtifactWords.decode_encode]

def runObject (file : List UInt8) (regs : Registers) (memory : Memory) : Option State :=
  (objectWords file).bind fun instructions => run (fetch base instructions) 20 (beforeCall regs memory)

theorem object_correct {file : List UInt8} (checked : accepted file) (regs : Registers) (memory : Memory)
    (stack : Stack regs mapped) (link : NativeLeaf.aligned (regs 1#5)) :
    runObject file regs memory = some (finished regs memory) := by
  rw [runObject, object_decodes checked, Option.bind_some]
  exact correct regs memory stack link

end Fixture
end Dewdrop.NativeDirectCall
