import Dewdrop.NativeDirectCall
import Dewdrop.CallSignature

/-! The checked RV64 indirect-call window in self_host/10_frontend/native_ptr.dew:
integer arguments are moved to ABI registers, the pointer goes to t0, and
JALR writes RA. The source signature is a property of the pointer's
binding, not a dynamic check by JALR. This RV64 profile uses IALIGN=32.
The trap observation describes the faulting instruction before handler
entry, without modeling CSRs or exception delivery. -/
namespace Dewdrop.IndirectCallNative

open RV64 (Reg Registers Value Word)
open NativeDirectCall (Instruction State decode fetch fetchInstruction run)
open ReferenceStorage (Memory)
open NativeArtifactWords (decodeWords encodeWords)

structure Binding where
  address : Value
  signature : CallSignature.Signature
  deriving DecidableEq

/-- Match a typed function pointer to a supplied loaded code binding. -/
def resolve (required : CallSignature.Signature) (bindings : List Binding) (pointer : Value) :
    Option Binding :=
  bindings.find? fun binding => decide (binding.address = pointer ∧ binding.signature = required)

theorem resolve_sound {required : CallSignature.Signature} {bindings : List Binding} {pointer : Value}
    {binding : Binding} (found : resolve required bindings pointer = some binding) :
    binding ∈ bindings ∧ binding.address = pointer ∧ binding.signature = required := by
  have member : binding ∈ bindings := List.mem_of_find?_eq_some found
  have compatible : decide (binding.address = pointer ∧ binding.signature = required) = true :=
    List.find?_some (p := fun candidate : Binding => decide (candidate.address = pointer ∧ candidate.signature = required)) found
  exact ⟨member, of_decide_eq_true compatible⟩

def jalrTarget (base : Value) (offset : BitVec 12) : Value :=
  (base + offset.signExtend 64) &&& ~~~(1#64)

theorem jalr_clears_low_bit (address : Value) (offset : BitVec 12) :
    (jalrTarget address offset).getLsbD 0 = false := by
  have low : (~~~(1#64)).getLsbD 0 = false := by decide
  rw [jalrTarget, BitVec.getLsbD_and, low, Bool.and_false]

inductive Transfer where
  | entered (state : State)
  | misaligned (target : Value) (before : State)

def Transfer.continue : Transfer → Option State
  | .entered state => some state
  | .misaligned .. => none

/-- With a misaligned target, the fault records the original PC and does
not commit the destination register. -/
def jalr (state : State) (rd rs : Reg) (offset : BitVec 12) : Transfer :=
  let target := jalrTarget (RV64.read state.regs rs) offset
  if NativeLeaf.aligned target then
    .entered {state with pc := target, regs := RV64.write state.regs rd (state.pc + 4)}
  else .misaligned target state

theorem jalr_step (state : State) (rd rs : Reg) (offset : BitVec 12) :
    (jalr state rd rs offset).continue = NativeDirectCall.step (.jalr rd rs offset) state := by
  let target := jalrTarget (RV64.read state.regs rs) offset
  let next := {state with pc := target, regs := RV64.write state.regs rd (state.pc + 4)}
  change (if NativeLeaf.aligned target then Transfer.entered next else .misaligned target state).continue =
    if NativeLeaf.aligned target then some next else none
  split <;> rfl

theorem jalr_entered (state : State) (rd rs : Reg) (offset : BitVec 12) {target : Value}
    (destination : jalrTarget (RV64.read state.regs rs) offset = target)
    (valid : NativeLeaf.aligned target) :
    jalr state rd rs offset =
      .entered {state with pc := target, regs := RV64.write state.regs rd (state.pc + 4)} := by
  unfold jalr
  rw [destination, ite_eq_left valid]

theorem rv64_alignment (address : Value) (offset : BitVec 12) :
    NativeLeaf.aligned (jalrTarget address offset) ↔ (address + offset.signExtend 64).getLsbD 1 = false := by
  unfold NativeLeaf.aligned jalrTarget
  rw [BitVec.and_assoc]
  change ((address + offset.signExtend 64) &&& 2#64 = 0#64) ↔ _
  constructor
  · intro zero
    have bit := congrArg (fun value : Value => value.getLsbD 1) zero
    simpa using bit
  · intro even
    apply BitVec.eq_of_getLsbD_eq_iff.mpr
    intro i _
    by_cases name : i = 1
    · subst i
      rw [BitVec.getLsbD_and, even]
      rfl
    · have bit : (2#64).getLsbD i = false := by
        by_cases low : i = 0
        · subst i
          rfl
        · have atLeast : 2 ≤ i := by omega
          exact Nat.testBit_lt_two_pow (Nat.lt_of_lt_of_le (by decide : 2 < 2^2)
            (Nat.pow_le_pow_right (by decide) atLeast))
      simp only [BitVec.getLsbD_and, bit, Bool.and_false, BitVec.getLsbD_zero]

theorem jalr_misaligned (state : State) (rd rs : Reg) (offset : BitVec 12)
    (oddHalfword : (RV64.read state.regs rs + offset.signExtend 64).getLsbD 1 = true) :
    jalr state rd rs offset = .misaligned (jalrTarget (RV64.read state.regs rs) offset) state := by
  have rejected : ¬ NativeLeaf.aligned (jalrTarget (RV64.read state.regs rs) offset) := by
    rw [rv64_alignment, oddHalfword]
    decide
  simp [jalr, rejected]

namespace Fixture

def source :=
  "freestanding;\nexport fn indirect_target(value: U64) -> U64 { value + 7u64 }\nexport fn indirect_entry(target: fn(U64) -> U64, value: U64) -> U64 { target(value) + 1u64 }\n"

def callee : List Word := [0x00050293, 0x00728513, 0x00008067]

def caller : List Word :=
  [0xff010113, 0x00113423, 0x00813023, 0x00010413, 0xfe010113, 0xfe943c23, 0xff243823,
   0xff343423, 0x00050493, 0x00058913, 0x00090513, 0x00048293, 0x000280e7, 0x00050993,
   0x00198513, 0xff843483, 0xff043903, 0xfe843983, 0x00040113, 0x00013403, 0x00813083,
   0x01010113, 0x00008067]

def words := callee ++ caller

def symbols : List (String × Nat × Nat) :=
  [("indirect_target", 0, 4 * callee.length), ("indirect_entry", 4 * callee.length, 4 * caller.length)]

def accepted (file : List UInt8) : Prop :=
  ELFText.extractSummary .riscv64 file = some (encodeWords words, symbols)

def base : Value := 0x10000

def pc (offset : Nat) : Value := base + BitVec.ofNat 64 offset

def image := fetch base words

def unaryU64 : CallSignature.Signature := ⟨[3], 3⟩

def targetBinding : Binding := ⟨pc 0, unaryU64⟩

def typedPointer (pointer : Value) : Prop :=
  resolve unaryU64 [targetBinding] pointer = some targetBinding

theorem typedPointer_entry {pointer : Value} (typed : typedPointer pointer) : pointer = pc 0 :=
  (resolve_sound typed).2.1.symm

theorem target_is_typed : typedPointer (pc 0) := by unfold typedPointer; decide +kernel

private theorem pc_next (offset : Nat) : pc offset + 4#64 = pc (offset + 4) := by
  unfold pc
  rw [BitVec.add_assoc, BitVec.ofNat_add]

private theorem fetch_index (index : Nat) (inside : index < 26) :
    image (pc (4 * index)) = words[index]? := by
  have addr : (pc (4 * index)).toNat = base.toNat + 4 * index := by
    simp only [pc, BitVec.toNat_add, BitVec.toNat_ofNat, Nat.reducePow]
    change (65536 + (4 * index) % 18446744073709551616) % 18446744073709551616 = 65536 + 4 * index
    omega
  unfold image fetch
  simp only [BitVec.le_def, addr, Nat.add_sub_cancel_left, Nat.le_add_right, true_and]
  have even : (4 * index) % 4 = 0 := by omega
  have quotient : 4 * index / 4 = index := by omega
  simp [even, quotient]

private theorem fetched (index : Nat) (inside : index < 26) (instruction : Instruction)
    (decodes : words[index]?.bind decode = some instruction) :
    fetchInstruction image (pc (4 * index)) = some instruction := by
  unfold fetchInstruction
  rw [fetch_index index inside, decodes]

private theorem step_then (offset fuel : Nat) (instruction : Instruction) (state next final : State)
    (here : state.pc = pc offset)
    (code : fetchInstruction image (pc offset) = some instruction)
    (effect : NativeDirectCall.step instruction state = some next)
    (rest : run image fuel next = some final) :
    run image (fuel + 1) state = some final := by
  rw [run, here, code, Option.bind_some, effect, Option.bind_some]
  exact rest

private def addi (rd rs : Reg) (imm : BitVec 12) : Instruction := .arithmetic (.addi rd rs imm)

private theorem addi_effect (offset : Nat) (regs : Registers) (m : Memory) (rd rs : Reg) (imm : BitVec 12) :
    NativeDirectCall.step (addi rd rs imm) ⟨pc offset, regs, m⟩ =
      some ⟨pc (offset + 4), RV64.write regs rd (RV64.read regs rs + imm.signExtend 64), m⟩ := by
  simp only [addi, NativeDirectCall.step, RV64.execute]
  have advance : pc offset + (4 : Value) = pc (offset + 4) := pc_next offset
  rw [advance]

def begin (regs : Registers) (memory : Memory) : State := ⟨pc 44, regs, memory⟩

private def holdPointer (regs : Registers) : Registers := RV64.write regs 9#5 (RV64.read regs 10#5)
private def holdArgument (regs : Registers) : Registers := RV64.write (holdPointer regs) 18#5 (RV64.read regs 11#5)
private def placeArgument (regs : Registers) : Registers := RV64.write (holdArgument regs) 10#5 (RV64.read regs 11#5)
private def dispatchedRegs (regs : Registers) : Registers := RV64.write (placeArgument regs) 5#5 (RV64.read regs 10#5)

def dispatch (regs : Registers) (memory : Memory) : State := ⟨pc 60, dispatchedRegs regs, memory⟩

def calleeEntry (regs : Registers) (memory : Memory) : State :=
  ⟨pc 0, RV64.write (dispatchedRegs regs) 1#5 (pc 64), memory⟩

private def returnedRegs (regs : Registers) : Registers :=
  let r := RV64.write (dispatchedRegs regs) 1#5 (pc 64)
  RV64.write (RV64.write r 5#5 (RV64.read regs 11#5)) 10#5 (RV64.read regs 11#5 + 7#64)

def continuation (regs : Registers) (memory : Memory) : State := ⟨pc 64, returnedRegs regs, memory⟩

def finished (regs : Registers) (memory : Memory) : State :=
  let result := RV64.read regs 11#5 + 7#64
  ⟨pc 72, RV64.write (RV64.write (returnedRegs regs) 19#5 result) 10#5 (result + 1#64), memory⟩

private theorem setup_target (regs : Registers) : RV64.read (dispatchedRegs regs) 5#5 = RV64.read regs 10#5 :=
  RV64.read_write _ _ _ (by decide)

private theorem setup_argument (regs : Registers) :
    RV64.read (dispatchedRegs regs) 10#5 = RV64.read regs 11#5 := by
  simp [dispatchedRegs, placeArgument, RV64.read, RV64.write]

theorem reaches_dispatch (regs : Registers) (memory : Memory) :
    run image 4 (begin regs memory) = some (dispatch regs memory) := by
  let s1 : State := ⟨pc 48, holdPointer regs, memory⟩
  let s2 : State := ⟨pc 52, holdArgument regs, memory⟩
  let s3 : State := ⟨pc 56, placeArgument regs, memory⟩
  have movePointer : NativeDirectCall.step (addi 9 10 0) (begin regs memory) = some s1 := by
    rw [begin, addi_effect]
    simp [s1, holdPointer]
  have holdWord : NativeDirectCall.step (addi 18 11 0) s1 = some s2 := by
    dsimp only [s1]
    rw [addi_effect]
    simp [s2, holdArgument, holdPointer, RV64.read, RV64.write]
  have moveWord : NativeDirectCall.step (addi 10 18 0) s2 = some s3 := by
    dsimp only [s2]
    rw [addi_effect]
    simp [s3, placeArgument, holdArgument, RV64.read, RV64.write]
  have moveScratch : NativeDirectCall.step (addi 5 9 0) s3 = some (dispatch regs memory) := by
    dsimp only [s3]
    rw [addi_effect]
    simp [dispatch, dispatchedRegs, placeArgument, holdArgument, holdPointer, RV64.read, RV64.write]
  refine step_then 44 3 _ _ _ _ rfl (fetched 11 (by decide) _ (by decide +kernel)) movePointer ?_
  refine step_then 48 2 _ _ _ _ rfl (fetched 12 (by decide) _ (by decide +kernel)) holdWord ?_
  refine step_then 52 1 _ _ _ _ rfl (fetched 13 (by decide) _ (by decide +kernel)) moveWord ?_
  exact step_then 56 0 _ _ _ _ rfl (fetched 14 (by decide) _ (by decide +kernel)) moveScratch rfl

theorem call_is_jalr : fetchInstruction image (pc 60) = some (.jalr 1 5 0) :=
  fetched 15 (by decide) _ (by decide +kernel)

theorem indirect_transfer (regs : Registers) (memory : Memory)
    (typed : typedPointer (RV64.read regs 10#5)) :
    jalr (dispatch regs memory) 1 5 0 = .entered (calleeEntry regs memory) := by
  have target : jalrTarget (RV64.read (dispatch regs memory).regs 5) 0 = pc 0 := by
    change jalrTarget (RV64.read (dispatchedRegs regs) 5#5) 0 = _
    rw [setup_target, typedPointer_entry typed]
    decide +kernel
  have aligned : NativeLeaf.aligned (pc 0) := by decide +kernel
  unfold jalr
  rw [target, ite_eq_left aligned]
  simp [dispatch, calleeEntry, pc_next]

theorem executed_call (regs : Registers) (memory : Memory)
    (typed : typedPointer (RV64.read regs 10#5)) :
    run image 1 (dispatch regs memory) = some (calleeEntry regs memory) := by
  apply step_then 60 0 (.jalr 1 5 0) _ _ _ rfl call_is_jalr _ rfl
  rw [← jalr_step, indirect_transfer regs memory typed]
  rfl

/-- In this profile target bit one causes a fault at the call instruction,
even though bit zero is cleared by JALR. The unmodified state includes RA. -/
theorem actual_call_misaligned (regs : Registers) (memory : Memory)
    (unaligned : (RV64.read regs 10#5).getLsbD 1 = true) :
    jalr (dispatch regs memory) 1 5 0 =
      .misaligned (jalrTarget (RV64.read regs 10#5) 0) (dispatch regs memory) ∧
    run image 1 (dispatch regs memory) = none := by
  have pointer : RV64.read (dispatch regs memory).regs 5 = RV64.read regs 10#5 := setup_target regs
  have low : (0#12).signExtend 64 = 0#64 := rfl
  have bit : (RV64.read (dispatch regs memory).regs 5 + (0#12).signExtend 64).getLsbD 1 = true := by
    rw [pointer, low, BitVec.add_zero, unaligned]
  have fault := jalr_misaligned (dispatch regs memory) 1 5 0 bit
  refine ⟨by simpa only [pointer] using fault, ?_⟩
  rw [run, show (dispatch regs memory).pc = pc 60 from rfl, call_is_jalr,
    Option.bind_some, ← jalr_step, fault]
  rfl

theorem callee_returns_to_continuation (regs : Registers) (memory : Memory) :
    run image 3 (calleeEntry regs memory) = some (continuation regs memory) := by
  let state := calleeEntry regs memory
  let arg := RV64.read regs 11#5
  let r1 := RV64.write state.regs 5#5 arg
  let s1 : State := ⟨pc 4, r1, memory⟩
  let s2 : State := ⟨pc 8, returnedRegs regs, memory⟩
  have argument : RV64.read state.regs 10#5 = arg := by
    change RV64.read (RV64.write (dispatchedRegs regs) 1#5 (pc 64)) 10#5 = _
    simpa [RV64.read, RV64.write, arg] using setup_argument regs
  have moveArg : NativeDirectCall.step (addi 5 10 0) state = some s1 := by
    have canonical : state = ⟨pc 0, state.regs, memory⟩ := rfl
    rw [canonical, addi_effect]
    simp [s1, r1, argument]
  have compute : NativeDirectCall.step (addi 10 5 7) s1 = some s2 := by
    dsimp only [s1]
    rw [addi_effect]
    simp [s2, returnedRegs, r1, state, calleeEntry, arg, RV64.read, RV64.write]
  have target : jalrTarget (pc 64) 0 = pc 64 := by decide +kernel
  have aligned : NativeLeaf.aligned (pc 64) := by decide +kernel
  have returned : NativeDirectCall.step (.jalr 0 1 0) s2 = some (continuation regs memory) := by
    have link : RV64.read s2.regs 1 = pc 64 := by simp [s2, returnedRegs, RV64.read, RV64.write]
    have landing : jalrTarget (RV64.read s2.regs 1) 0 = pc 64 := link ▸ target
    rw [← jalr_step, jalr_entered s2 0 1 0 landing aligned]
    simp [Transfer.continue, s2, continuation]
  refine step_then 0 2 _ _ _ _ rfl (fetched 0 (by decide) _ (by decide +kernel)) moveArg ?_
  refine step_then 4 1 _ _ _ _ rfl (fetched 1 (by decide) _ (by decide +kernel)) compute ?_
  exact step_then 8 0 _ _ _ _ rfl (fetched 2 (by decide) _ (by decide +kernel)) returned rfl

theorem finishes_continuation (regs : Registers) (memory : Memory) :
    run image 2 (continuation regs memory) = some (finished regs memory) := by
  let value := RV64.read regs 11#5 + 7#64
  let mid : State := ⟨pc 68, RV64.write (returnedRegs regs) 19#5 value, memory⟩
  have first : NativeDirectCall.step (addi 19 10 0) (continuation regs memory) = some mid := by
    rw [continuation, addi_effect]
    simp [mid, value, returnedRegs, RV64.read, RV64.write]
  have second : NativeDirectCall.step (addi 10 19 1) mid = some (finished regs memory) := by
    dsimp only [mid]
    rw [addi_effect]
    simp [finished, value, RV64.read, RV64.write]
  refine step_then 64 1 _ _ _ _ rfl (fetched 16 (by decide) _ (by decide +kernel)) first ?_
  exact step_then 68 0 _ _ _ _ rfl (fetched 17 (by decide) _ (by decide +kernel)) second rfl

theorem window_correct (regs : Registers) (memory : Memory)
    (typed : typedPointer (RV64.read regs 10#5)) :
    run image 10 (begin regs memory) = some (finished regs memory) := by
  change run image (4 + (1 + (3 + 2))) (begin regs memory) = _
  rw [NativeDirectCall.run_add image 4 (1 + (3 + 2)), reaches_dispatch, Option.bind_some,
    NativeDirectCall.run_add image 1 (3 + 2), executed_call regs memory typed, Option.bind_some,
    NativeDirectCall.run_add image 3 2, callee_returns_to_continuation, Option.bind_some]
  exact finishes_continuation regs memory

theorem observation (regs : Registers) (memory : Memory) :
    let out := finished regs memory
    out.pc = pc 72 ∧ out.regs 1#5 = pc 64 ∧ out.regs 2#5 = regs 2#5 ∧
      out.regs 10#5 = RV64.read regs 11#5 + 7#64 + 1#64 ∧ out.memory = memory := by
  simp [finished, returnedRegs, dispatchedRegs, placeArgument, holdArgument, holdPointer, RV64.write]

def objectWords (file : List UInt8) : Option (List Word) :=
  (ELFText.extract .riscv64 file).bind fun object => decodeWords object.text.bytes

theorem object_decodes {file : List UInt8} (checked : accepted file) : objectWords file = some words := by
  obtain ⟨object, extracted, text, _⟩ := ELFText.extractSummary_sound checked
  simp [objectWords, extracted, ← text, NativeArtifactWords.decode_encode]

def runObject (file : List UInt8) (regs : Registers) (memory : Memory) : Option State :=
  (objectWords file).bind fun instructions => run (fetch base instructions) 10 (begin regs memory)

theorem object_correct {file : List UInt8} (checked : accepted file) (regs : Registers) (memory : Memory)
    (typed : typedPointer (RV64.read regs 10#5)) :
    runObject file regs memory = some (finished regs memory) := by
  rw [runObject, object_decodes checked, Option.bind_some]
  exact window_correct regs memory typed

theorem object_misaligned {file : List UInt8} (checked : accepted file) (regs : Registers) (memory : Memory)
    (unaligned : (RV64.read regs 10#5).getLsbD 1 = true) :
    jalr (dispatch regs memory) 1 5 0 =
      .misaligned (jalrTarget (RV64.read regs 10#5) 0) (dispatch regs memory) ∧
    runObject file regs memory = none := by
  have fault := actual_call_misaligned regs memory unaligned
  refine ⟨fault.1, ?_⟩
  rw [runObject, object_decodes checked, Option.bind_some]
  change run image (4 + (1 + 5)) (begin regs memory) = none
  rw [NativeDirectCall.run_add image 4 (1 + 5), reaches_dispatch, Option.bind_some,
    NativeDirectCall.run_add image 1 5, fault.2]
  rfl

end Fixture
end Dewdrop.IndirectCallNative
