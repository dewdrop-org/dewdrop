import Dewdrop.RecordWasm
import Dewdrop.RecordStorage

/-! The checked Wasm record validator's concrete field backing. The runtime
uses the ordinary fixed-word slot selected by a live handle, with contents
at base + 4 * index (aggregates.dew: dd_object, dd_get, dd_set). This model
takes the live slot's base as input. Allocation zeroes the initialized
extent, and restoration drops its accessible extent without erasing bytes.
Scratch ownership and address-space mapping are caller obligations. -/
namespace Dewdrop.RecordFieldMemory

open ReferenceStorage (Memory)
open RecordStorage (loadWord storeWord)
open RecordWasm (Phase Value Op Body FrameResult concreteAlgebra)

def address (base index : Nat) : Nat := base + 4 * index

def getField (memory : Memory) (base index : Nat) : UInt32 :=
  UInt32.ofBitVec (loadWord memory (address base index))

def setField (memory : Memory) (base index : Nat) (value : UInt32) : Memory :=
  storeWord memory (address base index) value.toBitVec

def zeroFields (memory : Memory) (base count : Nat) : Memory :=
  fun byte => if base ≤ byte ∧ byte < address base count then 0 else memory byte

theorem field_address_fits {base index count limit : Nat} (backing : address base count ≤ limit)
    (inside : index < count) : address base index + 4 ≤ limit := by
  unfold address at *
  omega

theorem runtime_address (base : BitVec 64) (index : UInt32)
    (mapped : address base.toNat index.toNat + 4 ≤ 2^32) :
    (base + RegionCopy.wordBytes index.toBitVec).toNat = address base.toNat index.toNat := by
  rw [BitVec.toNat_add, RegionCopy.wordBytes_value]
  change (address base.toNat index.toNat) % 2^64 = address base.toNat index.toNat
  exact Nat.mod_eq_of_lt (by omega)

theorem setField_same (memory : Memory) (base index : Nat) (value : UInt32) :
    getField (setField memory base index value) base index = value := by
  simp [getField, setField, RecordStorage.loadWord_storeWord]

theorem setField_other (memory : Memory) (base index other : Nat) (value : UInt32)
    (different : other ≠ index) :
    getField (setField memory base index value) base other = getField memory base other := by
  unfold getField setField
  rw [RecordStorage.loadWord_storeWord_other]
  unfold address
  omega

theorem setField_byte (memory : Memory) (base index : Nat) (value : UInt32) (byte : Fin 4) :
    setField memory base index value (address base index + byte.val) =
      value.toBitVec.extractLsb' (8 * byte.val) 8 :=
  RecordStorage.storeWord_byte memory (address base index) value.toBitVec byte

theorem setField_outside (memory : Memory) (base index : Nat) (value : UInt32) {byte : Nat}
    (outside : byte < address base index ∨ address base index + 4 ≤ byte) :
    setField memory base index value byte = memory byte :=
  RecordStorage.storeWord_outside memory (address base index) value.toBitVec outside

theorem zeroFields_inside (memory : Memory) (base count : Nat) {byte : Nat}
    (inside : base ≤ byte ∧ byte < address base count) :
    zeroFields memory base count byte = 0 := by
  simp [zeroFields, inside]

theorem zeroFields_outside (memory : Memory) (base count : Nat) {byte : Nat}
    (outside : byte < base ∨ address base count ≤ byte) :
    zeroFields memory base count byte = memory byte := by
  have outsideRange : ¬(base ≤ byte ∧ byte < address base count) := by omega
  simp [zeroFields, outsideRange]

theorem zeroFields_get (memory : Memory) (base count index : Nat) (inside : index < count) :
    getField (zeroFields memory base count) base index = 0 := by
  have zero : loadWord (zeroFields memory base count) (address base index) = loadWord (fun _ => 0) 0 := by
    apply RecordStorage.loadWord_congr
    intro byte inWord
    apply zeroFields_inside
    unfold address
    omega
  rw [getField, zero]
  rfl

/-- Decode an active extent from physical bytes, in declaration-word order. -/
def readFields (memory : Memory) (base count : Nat) : List UInt32 :=
  List.ofFn fun index : Fin count => getField memory base index.val

@[simp] theorem readFields_length (memory : Memory) (base count : Nat) :
    (readFields memory base count).length = count := by simp [readFields]

theorem readFields_get (memory : Memory) (base count index : Nat) :
    (readFields memory base count)[index]? =
      if index < count then some (getField memory base index) else none := by
  by_cases inside : index < count
  · rw [List.getElem?_eq_getElem (by simpa using inside)]
    simp [readFields, inside]
  · have outside : (readFields memory base count).length ≤ index := by simpa using Nat.le_of_not_gt inside
    rw [List.getElem?_eq_none outside, ite_eq_right inside]

theorem readFields_set (memory : Memory) (base count index : Nat) (value : UInt32) :
    readFields (setField memory base index value) base count =
      (readFields memory base count).set index value := by
  apply List.ext_getElem
  · simp
  · intro i left right
    by_cases same : i = index
    · subst i
      simp [readFields, setField_same]
    · rw [List.getElem_set_ne (Ne.symm same)]
      simp [readFields, setField_other, same]

theorem readFields_zero (memory : Memory) (base count : Nat) :
    readFields (zeroFields memory base count) base count = List.replicate count 0 := by
  apply List.ext_getElem
  · simp
  · intro index _ _
    simp [readFields, zeroFields_get]

private def activeWords : Phase → Nat
  | .allocated words => words.val.toNat
  | _ => 0

structure ByteState where
  locals : List (Value UInt32)
  stack : List (Value UInt32) := []
  phase : Phase := .initial
  memory : Memory

def ByteState.abstract (base : Nat) (state : ByteState) : RecordWasm.State UInt32 :=
  ⟨state.locals, state.stack, state.phase, readFields state.memory base (activeWords state.phase)⟩

private def ByteState.push (value : Value UInt32) (state : ByteState) : ByteState :=
  {state with stack := value :: state.stack}

/-- The same import dispatch as RecordWasm.invoke, using bytes for the
allocated fields. The phase and value tags enforce the validator's handle
and mark restrictions independently of raw payload contents. -/
def invokeBytes (base index : Nat) (s : ByteState) : Option ByteState :=
  match index with
  | 0 =>
    match s.phase with
    | .initial => some {s with stack := .mark :: s.stack, phase := .marked}
    | _ => none
  | 1 =>
    match s.phase with
    | .allocated words =>
      match s.stack with
      | .mark :: rest => some {s with stack := .constant 0 :: rest, phase := .restored words}
      | _ => none
    | _ => none
  | 2 =>
    match s.phase with
    | .marked =>
      match s.stack with
      | .constant arena :: .constant words :: rest =>
        if fits : arena = 0 ∧ 0 < words.toNat ∧ words.toNat ≤ 8 then
          some { s with
            stack := .handle :: rest
            phase := .allocated ⟨words, fits.2⟩
            memory := zeroFields s.memory base words.toNat }
        else none
      | _ => none
    | _ => none
  | 3 =>
    match s.phase with
    | .allocated words =>
      match s.stack with
      | .constant offset :: .handle :: rest =>
        if offset.toNat < words.val.toNat then
          some {s with stack := .computed (getField s.memory base offset.toNat) :: rest}
        else none
      | _ => none
    | _ => none
  | 4 =>
    match s.phase with
    | .allocated words =>
      match s.stack with
      | value :: .constant offset :: .handle :: rest => do
        let word ← value.word concreteAlgebra
        if offset.toNat < words.val.toNat then
          some {s with stack := .computed word :: rest, memory := setField s.memory base offset.toNat word}
        else none
      | _ => none
    | _ => none
  | _ => none

/-- Every successful concrete import is the abstraction of the corresponding
byte import, with the same result stack and phase. This also accounts for
rejected calls, including offsets outside the allocated extent. -/
theorem invoke_refines (base index : Nat) (s : ByteState) :
    (invokeBytes base index s).map (ByteState.abstract base) =
      RecordWasm.invoke concreteAlgebra index (s.abstract base) := by
  obtain ⟨locals, stack, phase, memory⟩ := s
  rcases (show index = 0 ∨ index = 1 ∨ index = 2 ∨ index = 3 ∨ index = 4 ∨ 5 ≤ index by omega)
    with rfl | rfl | rfl | rfl | rfl | large
  · cases phase <;> rfl
  · cases phase <;> try rfl
    obtain _ | ⟨head, tail⟩ := stack
    · rfl
    · cases head <;> rfl
  · cases phase <;> try rfl
    obtain _ | ⟨head, _ | ⟨next, tail⟩⟩ := stack
    · rfl
    · cases head <;> rfl
    · cases head <;> cases next <;> try rfl
      simp only [invokeBytes, RecordWasm.invoke, ByteState.abstract]
      split <;> simp [ByteState.abstract, activeWords, readFields_zero, concreteAlgebra]
  · cases phase <;> try rfl
    obtain _ | ⟨head, _ | ⟨next, tail⟩⟩ := stack
    · rfl
    · cases head <;> rfl
    · cases head <;> cases next <;> try rfl
      simp only [invokeBytes, RecordWasm.invoke, ByteState.abstract, activeWords, readFields_get]
      split <;> rfl
  · cases phase <;> try rfl
    obtain _ | ⟨head, _ | ⟨next, _ | ⟨token, tail⟩⟩⟩ := stack
    · rfl
    · rfl
    · cases next <;> rfl
    · cases next <;> cases token <;> try rfl
      simp only [invokeBytes, RecordWasm.invoke, ByteState.abstract, activeWords, readFields_length]
      cases head.word concreteAlgebra <;> simp [ByteState.abstract, activeWords, readFields_set]
  · obtain ⟨offset, rfl⟩ := Nat.exists_eq_add_of_le large
    rw [Nat.add_comm 5 offset]
    rfl

def stepBytes (base : Nat) (op : Op) (s : ByteState) : Option ByteState :=
  match op with
  | .call index => invokeBytes base index s
  | .drop =>
    match s.stack with
    | _ :: rest => some {s with stack := rest}
    | _ => none
  | .localGet index => s.locals[index]?.map (fun value => s.push value)
  | .localSet index tee =>
    match s.stack with
    | value :: rest =>
      if index < s.locals.length then
        some {s with locals := s.locals.set index value, stack := if tee then s.stack else rest}
      else none
    | _ => none
  | .constant word => some (s.push (.constant word))
  | .binary op =>
    match s.stack with
    | rhs :: lhs :: rest => do
      let l ← lhs.word concreteAlgebra
      let r ← rhs.word concreteAlgebra
      return {s with stack := .computed (concreteAlgebra.binary op l r) :: rest}
    | _ => none

theorem step_refines (base : Nat) (op : Op) (s : ByteState) :
    (stepBytes base op s).map (ByteState.abstract base) =
      RecordWasm.step concreteAlgebra op (s.abstract base) := by
  obtain ⟨locals, stack, phase, memory⟩ := s
  cases op with
  | call index => exact invoke_refines base index _
  | drop => cases stack <;> rfl
  | constant word => rfl
  | localGet index =>
    simp only [stepBytes, RecordWasm.step, ByteState.abstract]
    cases locals[index]? <;> rfl
  | localSet index tee =>
    cases stack with
    | nil => rfl
    | cons head rest =>
      cases tee <;> simp [stepBytes, RecordWasm.step, ByteState.abstract]
  | binary op =>
    obtain _ | ⟨rhs, _ | ⟨lhs, rest⟩⟩ := stack <;> try rfl
    simp only [stepBytes, RecordWasm.step, ByteState.abstract]
    cases lhs.word concreteAlgebra <;> cases rhs.word concreteAlgebra <;> rfl

def stepsBytes (base : Nat) : List Op → ByteState → Option ByteState
  | [], state => some state
  | op :: rest, state => (stepBytes base op state).bind (stepsBytes base rest)

theorem steps_refine (base : Nat) (code : List Op) (s : ByteState) :
    (stepsBytes base code s).map (ByteState.abstract base) =
      RecordWasm.steps concreteAlgebra code (s.abstract base) := by
  induction code generalizing s with
  | nil => rfl
  | cons op rest ih =>
    simp only [stepsBytes, RecordWasm.steps, ← step_refines]
    cases stepBytes base op s <;> simp [ih]

theorem successful_step_has_bytes (base : Nat) (op : Op) (s : ByteState)
    {next : RecordWasm.State UInt32}
    (success : RecordWasm.step concreteAlgebra op (s.abstract base) = some next) :
    ∃ after, stepBytes base op s = some after ∧ after.abstract base = next :=
  Option.map_eq_some_iff.mp ((step_refines base op s).trans success)

private def initialBytes (memory : Memory) (args : List UInt32) (body : Body) : ByteState :=
  {locals := (RecordWasm.initial args body).locals, memory := memory}

private theorem initial_refines (base : Nat) (memory : Memory) (args : List UInt32) (body : Body) :
    (initialBytes memory args body).abstract base = RecordWasm.initial args body := rfl

/-- Execute the same decoded body and phase checks, preserving the final
payload bytes even after the last restore invalidates their logical extent. -/
def executeBodyBytes (base : Nat) (memory : Memory) (raw : List Nat) (args : List UInt32) :
    Option (FrameResult × Memory) := do
  let body ← RecordWasm.decode raw
  let final ← stepsBytes base body.code (initialBytes memory args body)
  let (value, words) ← RecordWasm.finishFrame concreteAlgebra (final.abstract base)
  return (⟨value, words⟩, final.memory)

theorem executeBodyFrame_refines (base : Nat) (memory : Memory) (raw : List Nat) (args : List UInt32) :
    (executeBodyBytes base memory raw args).map Prod.fst = RecordWasm.executeBodyFrame raw args := by
  cases decoded : RecordWasm.decode raw with
  | none => simp [executeBodyBytes, RecordWasm.executeBodyFrame, decoded]
  | some body =>
    have same := steps_refine base body.code (initialBytes memory args body)
    rw [initial_refines] at same
    cases executed : stepsBytes base body.code (initialBytes memory args body) with
    | none =>
      have rejected : RecordWasm.steps concreteAlgebra body.code (RecordWasm.initial args body) = none := by
        simpa [executed] using same.symm
      simp [executeBodyBytes, RecordWasm.executeBodyFrame, decoded, executed, rejected]
    | some final =>
      have interpreted : RecordWasm.steps concreteAlgebra body.code (RecordWasm.initial args body) =
          some (final.abstract base) := by simpa [executed] using same.symm
      cases finished : RecordWasm.finishFrame concreteAlgebra (final.abstract base) with
      | none => simp [executeBodyBytes, RecordWasm.executeBodyFrame, decoded, executed, interpreted, finished]
      | some result =>
        simp [executeBodyBytes, RecordWasm.executeBodyFrame, decoded, executed, interpreted, finished]

/-- The successful checked execution has an execution on byte-backed
memory with the same returned value and allocation size. -/
theorem successful_body_has_bytes (base : Nat) (memory : Memory) (raw : List Nat) (args : List UInt32)
    {result : FrameResult} (success : RecordWasm.executeBodyFrame raw args = some result) :
    ∃ after, executeBodyBytes base memory raw args = some (result, after) := by
  obtain ⟨⟨actual, after⟩, ran, equal⟩ := Option.map_eq_some_iff.mp
    ((executeBodyFrame_refines base memory raw args).trans success)
  change actual = result at equal
  subst actual
  exact ⟨after, ran⟩

theorem executeBody_value_refines (base : Nat) (memory : Memory) (raw : List Nat) (args : List UInt32) :
    (executeBodyBytes base memory raw args).map (fun outcome => outcome.1.value) =
      RecordWasm.executeBody raw args := by
  have same := congrArg (Option.map FrameResult.value) (executeBodyFrame_refines base memory raw args)
  simpa only [Option.map_map, Function.comp_def] using same.trans (RecordWasm.executeBodyFrame_value raw args)

theorem checked_body_has_bytes (base : Nat) (memory : Memory) (raw : List Nat)
    (expected : ScalarSource.Expr arity .u32) (accepted : RecordWasm.checkBody expected raw = true)
    (args : ScalarSource.Env arity) {value : UInt32} (evaluated : ScalarSource.eval args expected = .ok value) :
    ∃ words after, executeBodyBytes base memory raw args.toList = some (⟨value, words⟩, after) := by
  have agrees := (executeBody_value_refines base memory raw args.toList).trans
    (RecordWasm.checkBody_sound expected raw accepted args)
  rw [evaluated] at agrees
  change (executeBodyBytes base memory raw args.toList).map (fun outcome => outcome.1.value) =
    some value at agrees
  obtain ⟨⟨⟨actual, words⟩, after⟩, ran, equal⟩ := Option.map_eq_some_iff.mp agrees
  change actual = value at equal
  subst actual
  exact ⟨words, after, ran⟩

end Dewdrop.RecordFieldMemory
