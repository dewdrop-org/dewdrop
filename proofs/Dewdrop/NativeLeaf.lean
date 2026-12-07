import Dewdrop.RV64
import Dewdrop.AArch64

/-! Straight-line execution of the witnessed native leaves through their final
return instruction. Executability of the caller's return address, instruction
fetch, and optional control-flow extensions are outside this register model. -/
namespace Dewdrop.NativeLeaf

abbrev Word := BitVec 32
abbrev Value := BitVec 64
abbrev Registers := BitVec 5 → Value
abbrev Observation := Value × Value

/-- Execute the decoded body, then observe the caller PC and ABI result. -/
def runLeaf (body : List Word → Registers → Option Registers)
    (finish : Word → Registers → Option Observation) (words : List Word)
    (regs : Registers) : Option Observation :=
  match words.reverse with
  | [] => none
  | last :: reversedBody => (body reversedBody.reverse regs).bind (finish last)

def aligned (address : Value) : Prop := address &&& 3#64 = 0#64

instance (address : Value) : Decidable (aligned address) :=
  inferInstanceAs (Decidable (_ = _))

private theorem observe {regs : Option Registers} (link result : Registers → Value)
    (pc value : Value) (linkOK : regs.map link = some pc)
    (resultOK : regs.map result = some value) :
    regs.map (fun after => (link after, result after)) = some (pc, value) := by
  cases regs <;> simp_all

private theorem runLeaf_return (body : List Word → Registers → Option Registers)
    (finish : Word → Registers → Option Observation) (code : List Word) (last : Word)
    (regs : Registers) (link result : Registers → Value) (pc value : Value)
    (observed : (body code regs).map (fun after => (link after, result after)) = some (pc, value))
    (transfer : ∀ after, link after = pc → result after = value → finish last after = some (pc, value)) :
    runLeaf body finish (code ++ [last]) regs = some (pc, value) := by
  simp only [runLeaf, List.reverse_append, List.reverse_cons, List.reverse_nil,
    List.nil_append, List.cons_append, List.reverse_reverse]
  cases ran : body code regs with
  | none => simp [ran] at observed
  | some after =>
    simp only [ran, Option.map_some, Option.some.injEq, Prod.mk.injEq] at observed
    simpa only [ran, Option.bind_some] using transfer after observed.1 observed.2

private theorem low_bit_clear (address : Value) (ok : aligned address) :
    address &&& ~~~(1#64) = address := by
  have bitZero := congrArg (fun v : Value => v.getLsbD 0) ok
  have zero : address.getLsbD 0 = false := by simpa [aligned] using bitZero
  apply BitVec.eq_of_getLsbD_eq_iff.mpr
  intro i inRange
  by_cases atZero : i = 0
  · subst i
    rw [BitVec.getLsbD_and, zero]
    rfl
  · have test : Nat.testBit 1 i = false := by
      apply Bool.eq_false_iff.mpr
      intro bit
      exact atZero (Nat.testBit_one_eq_true_iff_self_eq_zero.mp bit)
    have one : (1#64).getLsbD i = false := by
      rw [BitVec.getLsbD_ofNat]
      simp [test]
    simp only [BitVec.getLsbD_and, BitVec.getLsbD_not, inRange, decide_true,
      one, Bool.not_false, Bool.and_true]

namespace RV64Fixture

open Dewdrop.RV64

def ret : Word := encodeI 0 1 0 0 103

/-- JALR x0, 0(ra) clears address bit zero and discards its link result.
The modeled call convention supplies four-byte-aligned return addresses. -/
def finish (word : Word) (regs : Registers) : Option Observation :=
  let target := Dewdrop.RV64.read regs 1#5 &&& ~~~(1#64)
  if word = ret ∧ aligned target then some (target, Dewdrop.RV64.read regs 10#5) else none

inductive Export where
  | addImmediate | subWordImmediate | addRegister | subWordRegister
  | smallLiteral | highLiteral | roundedLiteral | belowSmallLiteral
  | wideLiteral | zeroChunkLiteral | maxSignedLiteral | minSignedLiteral

private def wordLiteral (value : Word) : List Word := materialize32 10 value ++ [addiw 10 10 0]

def body : Export → List Word
  | .addImmediate => [addi 5 10 0, addi 10 5 2047]
  | .subWordImmediate => [addi 5 10 0, addiw 10 5 0xfffff800]
  | .addRegister => [addi 5 10 0, addi 6 11 0, binaryAddSub false true 10 5 6]
  | .subWordRegister => [addi 5 10 0, addi 6 11 0, binaryAddSub true false 10 5 6]
  | .smallLiteral => wordLiteral 0xfffff800
  | .highLiteral => wordLiteral 0x80000000
  | .roundedLiteral => wordLiteral 0x7fffffff
  | .belowSmallLiteral => wordLiteral 0xfffff7ff
  | .wideLiteral => materialize64 10 0x0000000100000fff
  | .zeroChunkLiteral => materialize64 10 0x0000000100000000
  | .maxSignedLiteral => materialize64 10 0x7fffffffffffffff
  | .minSignedLiteral => materialize64 10 0x8000000000000000

def code (kind : Export) : List Word := body kind ++ [ret]

inductive Encoding where
  | expanded
  | coalesced

/-- The current RV64 emitter combines the three consecutive chunk shifts
in these two bodies. Earlier objects use the expanded sequence. -/
def bodyFor : Encoding → Export → List Word
  | .coalesced, .maxSignedLiteral => [lui 10 0x8000, slli 10 10 36, addi 10 10 0xffffffff]
  | .coalesced, .minSignedLiteral => [lui 10 0xf8000, slli 10 10 36]
  | _, kind => body kind

def codeFor (encoding : Encoding) (kind : Export) : List Word := bodyFor encoding kind ++ [ret]

/-- Source arithmetic wraps at its declared width. LP64D carries word results
in the sign-extended form even when the Dew return type is U32. -/
def result (kind : Export) (regs : Registers) : Value :=
  let a0 := Dewdrop.RV64.read regs 10#5
  let a1 := Dewdrop.RV64.read regs 11#5
  match kind with
  | .addImmediate => a0 + 2047
  | .subWordImmediate => (a0.truncate 32 - 2048).signExtend 64
  | .addRegister => a0 + a1
  | .subWordRegister => (a0.truncate 32 - a1.truncate 32).signExtend 64
  | .smallLiteral => (0xfffff800#32).signExtend 64
  | .highLiteral => (0x80000000#32).signExtend 64
  | .roundedLiteral => (0x7fffffff#32).signExtend 64
  | .belowSmallLiteral => (0xfffff7ff#32).signExtend 64
  | .wideLiteral => 0x0000000100000fff
  | .zeroChunkLiteral => 0x0000000100000000
  | .maxSignedLiteral => 0x7fffffffffffffff
  | .minSignedLiteral => 0x8000000000000000

private theorem run_append (head tail : List Word) (regs : Registers) :
    runWords (head ++ tail) regs = (runWords head regs).bind (runWords tail) := by
  induction head generalizing regs with
  | nil => rfl
  | cons word rest ih => cases decoded : decode word <;> simp [runWords, decoded, ih]

private theorem replace_chunk_shifts (before after : List Word) (regs : Registers) :
    runWords (before ++ [slli 10 10 36] ++ after) regs =
      runWords (before ++ List.replicate 3 (slli12 10 10) ++ after) regs := by
  have tails : runWords ([slli 10 10 36] ++ after) =
      runWords (List.replicate 3 (slli12 10 10) ++ after) := by
    funext current
    have shifted : runWords [slli 10 10 36] current =
        runWords (List.replicate 3 (slli12 10 10)) current :=
      coalesced_chunk_shifts current 10 2 (by decide)
    rw [run_append [slli 10 10 36] after, run_append (List.replicate 3 (slli12 10 10)) after,
      shifted]
  simp only [List.append_assoc, run_append before, tails]

/-- Both fixture encodings have identical register effects before RET. -/
theorem bodyFor_run (encoding : Encoding) (kind : Export) (regs : Registers) :
    runWords (bodyFor encoding kind) regs = runWords (body kind) regs := by
  cases encoding with
  | expanded => rfl
  | coalesced =>
    cases kind
    case maxSignedLiteral =>
      have legacy : body .maxSignedLiteral =
          [lui 10 0x8000] ++ List.replicate 3 (slli12 10 10) ++ [addi 10 10 0xffffffff] := by decide +kernel
      rw [legacy]
      exact replace_chunk_shifts [lui 10 0x8000] [addi 10 10 0xffffffff] regs
    case minSignedLiteral =>
      have legacy : body .minSignedLiteral =
          [lui 10 0xf8000] ++ List.replicate 3 (slli12 10 10) ++ [] := by decide +kernel
      rw [legacy]
      exact replace_chunk_shifts [lui 10 0xf8000] [] regs
    all_goals rfl

private def readABI (regs : Registers) : Observation := (Dewdrop.RV64.read regs 1#5, Dewdrop.RV64.read regs 10#5)

private theorem literal32 (regs : Registers) (value : Word) :
    (runWords (wordLiteral value) regs).map readABI =
      some (Dewdrop.RV64.read regs 1#5, value.signExtend 64) := by
  have canonical : (value.signExtend 64).setWidth 32 = value := by
    apply BitVec.eq_of_getLsbD_eq_iff.mpr
    intro i bound
    simp only [BitVec.getLsbD_setWidth, BitVec.getLsbD_signExtend, bound,
      show i < 64 by omega, decide_true, Bool.true_and, ite_true]
  simp [wordLiteral, run_append, materialize32_correct, runWords, Dewdrop.RV64.execute,
    add_word_value, readABI, Dewdrop.RV64.read, write, canonical]

private theorem literal64 (regs : Registers) (value : Value) :
    (runWords (materialize64 10 value) regs).map readABI = some (Dewdrop.RV64.read regs 1#5, value) := by
  simp [materialize64_correct, readABI, Dewdrop.RV64.read, write]

private theorem body_correct (kind : Export) (regs : Registers) :
    (runWords (body kind) regs).map readABI = some (Dewdrop.RV64.read regs 1#5, result kind regs) := by
  cases kind
  case addImmediate =>
    simp [body, result, runWords, Dewdrop.RV64.execute, readABI, Dewdrop.RV64.read, write]
  case subWordImmediate =>
    simp [body, result, runWords, Dewdrop.RV64.execute, readABI, Dewdrop.RV64.read, write, add_word_value,
      BitVec.sub_eq_add_neg]
  case addRegister =>
    change (runWords [addi 5 10 0, addi 6 11 0, add 10 5 6] regs).map readABI = _
    simp [result, runWords, Dewdrop.RV64.execute, readABI, Dewdrop.RV64.read, write]
  case subWordRegister =>
    change (runWords [addi 5 10 0, addi 6 11 0, subw 10 5 6] regs).map readABI = _
    simp [result, runWords, Dewdrop.RV64.execute, readABI, Dewdrop.RV64.read, write, sub_word_value]
  all_goals first | exact literal32 _ _ | exact literal64 _ _

theorem correctFor (encoding : Encoding) (kind : Export) (regs : Registers)
    (validRA : aligned (Dewdrop.RV64.read regs 1#5)) :
    runLeaf runWords finish (codeFor encoding kind) regs = some (Dewdrop.RV64.read regs 1#5, result kind regs) := by
  apply runLeaf_return runWords finish (bodyFor encoding kind) ret regs
    (fun after => Dewdrop.RV64.read after 1#5) (fun after => Dewdrop.RV64.read after 10#5)
  · rw [bodyFor_run]
    exact body_correct kind regs
  · intro after link value
    unfold finish
    rw [link, value, low_bit_clear _ validRA]
    simp [validRA]

theorem correct (kind : Export) (regs : Registers) (validRA : aligned (Dewdrop.RV64.read regs 1#5)) :
    runLeaf runWords finish (code kind) regs = some (Dewdrop.RV64.read regs 1#5, result kind regs) :=
  correctFor .expanded kind regs validRA

end RV64Fixture

namespace AArch64Fixture

open Dewdrop.AArch64

def ret : Word := 0xd65f03c0

/-- RET X30 branches to LR and leaves the ABI result in x0. -/
def finish (word : Word) (regs : Registers) : Option Observation :=
  let target := Dewdrop.AArch64.read regs 30#5
  if word = ret ∧ aligned target then some (target, Dewdrop.AArch64.read regs 0#5) else none

inductive Export where
  | zero | oneHalfword | wordLiteral | sparseLiteral | denseLiteral
  | addImmediate | subShiftedImmediate

def body : Export → List Word
  | .zero => materialize true 0 0
  | .oneHalfword => materialize true 0 0xffff
  | .wordLiteral => materialize false 0 0xffff0001
  | .sparseLiteral => materialize true 0 0x8000000000000000
  | .denseLiteral => materialize true 0 0xabcd0123fffffedc
  | .addImmediate => addSubLeafBody false true 4095
  | .subShiftedImmediate => addSubLeafBody true false 0xfff000

def code (kind : Export) : List Word := body kind ++ [ret]

/-- Source arithmetic wraps at its declared width. A W-register write clears
its high 32 bits, so the complete X-register result carries the Dew U32 value. -/
def result (kind : Export) (regs : Registers) : Value :=
  let x0 := Dewdrop.AArch64.read regs 0#5
  match kind with
  | .zero => 0
  | .oneHalfword => 0xffff
  | .wordLiteral => 0xffff0001
  | .sparseLiteral => 0x8000000000000000
  | .denseLiteral => 0xabcd0123fffffedc
  | .addImmediate => x0 + 4095
  | .subShiftedImmediate => (x0.truncate 32 - 0xfff000).zeroExtend 64

private def readABI (regs : Registers) : Observation := (Dewdrop.AArch64.read regs 30#5, Dewdrop.AArch64.read regs 0#5)

private theorem literal (wide : Bool) (regs : Registers) (value : Value) :
    (runWords (materialize wide 0 value) regs).map readABI =
      some (Dewdrop.AArch64.read regs 30#5, widthValue wide value) := by
  simp [materialize_correct, readABI, Dewdrop.AArch64.read, write]

private theorem preservedLR (subtract wide : Bool) (value : Value) (regs : Registers) :
    (runWords (addSubLeafBody subtract wide value) regs).map (fun after => Dewdrop.AArch64.read after 30#5) =
      some (Dewdrop.AArch64.read regs 30#5) := by
  simp [addSubLeafBody, addSubImmediate, runWords, Dewdrop.AArch64.execute, Dewdrop.AArch64.read, write]

private theorem body_correct (kind : Export) (regs : Registers) :
    (runWords (body kind) regs).map readABI = some (Dewdrop.AArch64.read regs 30#5, result kind regs) := by
  cases kind
  case addImmediate =>
    apply observe
    · exact preservedLR false true 4095 regs
    · exact leaf_add_sub_result false true 4095 regs (by unfold fitsAddSub; decide)
  case subShiftedImmediate =>
    apply observe
    · exact preservedLR true false 0xfff000 regs
    · have correct := leaf_add_sub_result true false 0xfff000 regs (by unfold fitsAddSub; decide)
      simpa [body, result, widthValue, BitVec.sub_eq_add_neg,
        BitVec.setWidth_add _ _ (by decide : 32 ≤ 64)] using correct
  all_goals exact literal _ _ _

theorem correct (kind : Export) (regs : Registers) (validLR : aligned (Dewdrop.AArch64.read regs 30#5)) :
    runLeaf runWords finish (code kind) regs = some (Dewdrop.AArch64.read regs 30#5, result kind regs) := by
  apply runLeaf_return runWords finish (body kind) ret regs
    (fun after => Dewdrop.AArch64.read after 30#5) (fun after => Dewdrop.AArch64.read after 0#5)
  · exact body_correct kind regs
  · intro after link value
    simp [finish, link, value, validLR]

end AArch64Fixture
end Dewdrop.NativeLeaf
