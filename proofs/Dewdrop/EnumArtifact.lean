import Dewdrop.EnumMatch
import Dewdrop.EnumRepresentation
import Dewdrop.ProductionDecode
import Dewdrop.WasmModule

/-! Translation validation for a checked dense enum constructed from scalar
ingress. The guard, grouped payload binders, and untested final arm are
observed at the named Wasm export. The runtime model assumes a valid checked
scratch context. It interprets the imports affecting its single inline object,
including their stack results and mark/restore behavior. -/
namespace Dewdrop.EnumArtifact

open WasmModule

structure Shape where
  limit : UInt32
  guardedAdd : UInt32
  groupedAdd : UInt32
  finalAdd : UInt32

def fixture : Shape := ⟨10, 70, 30, 50⟩

def exportName : String := "dense"

private def word (value : UInt32) : String := toString value.toNat ++ "u32"

def sourceText (shape : Shape) : String :=
  "enum Choice { First(U32); Second(U32); Third(U32) }\n" ++
  "export fn " ++ exportName ++ "(selector: U32, payload: U32) -> U32 {\n" ++
  "    let subject = if selector == 0u32 { Choice::First(payload) } else if selector == 1u32 { Choice::Second(payload) } else { Choice::Third(payload) };\n" ++
  "    match subject { Third(value) if value < " ++ word shape.limit ++ " => value + " ++
  word shape.guardedAdd ++ "; First(value), Second(value) => value + " ++ word shape.groupedAdd ++
  "; Third(value) => value + " ++ word shape.finalAdd ++ " }\n}\n"

def constructedTag (selector : UInt32) : Fin 3 :=
  if selector = 0 then 0 else if selector = 1 then 1 else 2

private def firstLabel : EnumMatch.Label 3 UInt32 := .complete 0
private def secondLabel : EnumMatch.Label 3 UInt32 := .complete 1
private def thirdLabel : EnumMatch.Label 3 UInt32 := .complete 2

/-- Observe the guard only after the third variant matches. Each arm sees
    the payload bound by its own matched alternative. -/
def sourceMatch (shape : Shape) (subject : EnumMatch.Subject 3 UInt32) : Option UInt32 :=
  if thirdLabel.matches subject && decide (subject.payload < shape.limit) then
    some (subject.payload + shape.guardedAdd)
  else if EnumMatch.labelsMatch [firstLabel, secondLabel] subject then
    some (subject.payload + shape.groupedAdd)
  else if thirdLabel.matches subject then some (subject.payload + shape.finalAdd) else none

def sourceEval (shape : Shape) (selector payload : UInt32) : Option UInt32 :=
  sourceMatch shape ⟨constructedTag selector, payload⟩

private def storedWords (tag : Fin 3) (payload : UInt32) : List UInt32 :=
  (EnumRepresentation.encodeTagged (width := 32) tag [payload.toBitVec]).map UInt32.ofBitVec

theorem storedWords_eq (tag : Fin 3) (payload : UInt32) :
    storedWords tag payload = [UInt32.ofNat tag.val, payload] := by
  simp [storedWords, EnumRepresentation.encodeTagged, UInt32.ofNat]

/-- If both earlier arms reject, the last alternative really is Third.
    A failed guard on Third does not convert the first arm to coverage. -/
theorem finalTag {shape : Shape} {subject : EnumMatch.Subject 3 UInt32}
    (guardRejected : (thirdLabel.matches subject && decide (subject.payload < shape.limit)) = false)
    (groupRejected : EnumMatch.labelsMatch [firstLabel, secondLabel] subject = false) :
    thirdLabel.matches subject = true := by
  let guarded : EnumMatch.Arm 3 UInt32 :=
    ⟨[thirdLabel], some (fun value => decide (value.payload < shape.limit))⟩
  let grouped : EnumMatch.Arm 3 UInt32 := ⟨[firstLabel, secondLabel], none⟩
  have traversed : EnumMatch.RejectedPrefix subject .empty [guarded, grouped] ⟨[1, 0], 2⟩ :=
    .next (after := .empty) (by rfl)
      (by simpa [guarded, EnumMatch.Arm.accepts, EnumMatch.labelsMatch] using guardRejected)
      (.next (by rfl)
        (by simpa [grouped, EnumMatch.Arm.accepts] using groupRejected) .empty)
  exact EnumMatch.omit_last_test_sound (alternatives := []) (result := ⟨[2, 1, 0], 3⟩)
    (by decide) traversed (by rfl) (by rfl) (by decide +kernel)

deriving instance DecidableEq for ProductionWasm.Op

private inductive Op where
  | core (op : ProductionWasm.Op)
  | eq | add
  deriving DecidableEq

private inductive Code where
  | done
  | next (op : Op) (rest : Code)
  | block (body rest : Code)
  deriving DecidableEq

private structure Function where
  locals : Nat
  code : Code
  deriving DecidableEq

private def readIndex (op : UInt32 → ProductionWasm.Op) (bytes : Bytes) : Option (Op × Bytes) := do
  let (index, tail) ← ProductionWasm.readU32 bytes
  return (.core (op index), tail)

private def readOp (opcode : Nat) (rest : Bytes) : Option (Op × Bytes) :=
  match opcode with
  | 0x00 => some (.core .unreachable, rest)
  | 0x0c => readIndex .br rest
  | 0x0d => readIndex .brIf rest
  | 0x0f => some (.core .ret, rest)
  | 0x10 => readIndex .call rest
  | 0x1a => some (.core .drop, rest)
  | 0x20 => readIndex .localGet rest
  | 0x21 => readIndex .localSet rest
  | 0x22 => readIndex .localTee rest
  | 0x41 => do
    let (value, tail) ← ProductionWasm.readI32 rest
    return (.core (.i32Const value), tail)
  | 0x45 => some (.core .i32Eqz, rest)
  | 0x46 => some (.eq, rest)
  | 0x49 => some (.core .i32LtU, rest)
  | 0x6a => some (.add, rest)
  | _ => none

private def readCode : Nat → Bytes → Option (Code × Bytes)
  | _ + 1, 0x0b :: rest => some (.done, rest)
  | fuel + 1, 0x02 :: 0x40 :: rest => do
    let (body, afterBody) ← readCode fuel rest
    let (tail, remaining) ← readCode fuel afterBody
    return (.block body tail, remaining)
  | fuel + 1, byte :: rest => do
    let (op, afterOp) ← readOp byte rest
    let (tail, remaining) ← readCode fuel afterOp
    return (.next op tail, remaining)
  | _, _ => none

private def decode (raw : Bytes) : Option Function := do
  let (locals, bytes) ← ProductionWasm.readLocals raw
  let (code, []) ← readCode bytes.length bytes | none
  return ⟨locals.toNat, code⟩

private structure State where
  core : ProductionWasm.State
  object : Option (UInt32 × List UInt32) := none

private inductive Flow where
  | normal (state : State) | branch (depth : Nat) (state : State)
  | returned (word : UInt32) (state : State) | invalid

private def State.stack (s : State) : List UInt32 := s.core.stack

private def State.withStack (s : State) (stack : List UInt32) : State :=
  { s with core := { s.core with stack } }

private def coreFlow (s : State) : ProductionWasm.Flow → Flow
  | .normal core => .normal { s with core }
  | .branch depth core => .branch depth { s with core }
  | .returned value core => .returned value { s with core }
  | .trapped .. => .invalid

/-- The inline non-arena allocation returns the prior scratch top as its
    handle. Its two fields start at zero. Existing runtime slots are outside
    this activation's writable object; get/set must use its own live handle. -/
private def call (index : Nat) (s : State) : Flow :=
  match index with
  | 0 => coreFlow s (ProductionWasm.callImport 0 s.core)
  | 1 =>
    match s.stack, s.object with
    | mark :: _, some (handle, _) =>
      if mark = handle then coreFlow { s with object := none } (ProductionWasm.callImport 1 s.core)
      else .invalid
    | _, _ => .invalid
  | 2 =>
    match s.stack, s.object with
    | arena :: count :: rest, none =>
      if arena = 0 ∧ count = 2 ∧ s.core.scratchTop < 256 then
        let handle := s.core.scratchTop
        .normal ⟨{ s.core with stack := handle :: rest, scratchTop := handle + 1 }, some (handle, [0, 0])⟩
      else .invalid
    | _, _ => .invalid
  | 3 =>
    match s.stack, s.object with
    | offset :: handle :: rest, some (allocated, fields) =>
      if handle = allocated then
        match fields[offset.toNat]? with
        | some value => .normal (s.withStack (value :: rest))
        | none => .invalid
      else .invalid
    | _, _ => .invalid
  | 4 =>
    match s.stack, s.object with
    | value :: offset :: handle :: rest, some (allocated, fields) =>
      if handle = allocated ∧ offset.toNat < fields.length then
        .normal { s.withStack (value :: rest) with object := some (allocated, fields.set offset.toNat value) }
      else .invalid
    | _, _ => .invalid
  | _ => .invalid

private def step (op : Op) (s : State) : Flow :=
  match op with
  | .core (.call index) => call index.toNat s
  | .core op => coreFlow s (ProductionWasm.step op s.core)
  | .eq =>
    match s.stack with
    | right :: left :: rest =>
      .normal (s.withStack (ProductionWasm.boolWord (decide (left = right)) :: rest))
    | _ => .invalid
  | .add =>
    match s.stack with
    | right :: left :: rest => .normal (s.withStack ((left + right) :: rest))
    | _ => .invalid

private def leaveBlock (saved : List UInt32) : Flow → Flow
  | .normal next =>
    if next.stack.isEmpty then .normal (next.withStack saved) else .invalid
  | .branch 0 next => .normal (next.withStack saved)
  | .branch (depth + 1) next => .branch depth next
  | result => result

private def run : Code → State → Flow
  | .done, s => .normal s
  | .next op rest, s =>
    match step op s with
    | .normal next => run rest next
    | result => result
  | .block body rest, s =>
    match leaveBlock s.stack (run body (s.withStack [])) with
    | .normal next => run rest next
    | result => result

structure Returned where
  value : UInt32
  scratchTop : UInt32
  trace : List ProductionWasm.RuntimeCall
  deriving DecidableEq, Repr

private def initial (locals : Nat) (selector payload top : UInt32) : State :=
  ⟨⟨[], [selector, payload] ++ List.replicate locals 0, top, []⟩, none⟩

private def execute (fn : Function) (selector payload top : UInt32) : Option Returned :=
  match run fn.code (initial fn.locals selector payload top) with
  | .returned value ⟨s, none⟩ => some ⟨value, s.scratchTop, s.calls.reverse⟩
  | _ => none

private def instructions (ops : List Op) (rest : Code := .done) : Code :=
  ops.foldr .next rest

private def code (ops : List ProductionWasm.Op) (rest : Code := .done) : Code :=
  instructions (ops.map Op.core) rest

private def allocate (tag : UInt32) (destination : UInt32) (rest : Code) : Code :=
  code [.i32Const 2, .i32Const 0, .call 2, .localTee 9,
    .i32Const 0, .i32Const tag, .call 4, .drop,
    .localGet 9, .i32Const 1, .localGet 1, .call 4, .drop, .localGet 9, .localSet destination] rest

private def construct (rest : Code) : Code :=
  .block
    (.block
      (.block
        (.block
          (code [.call 0, .localSet 2, .localGet 0, .i32Eqz, .localTee 9, .i32Eqz, .brIf 0]
            (allocate 0 4 (code [.br 3])))
          (code [.localGet 0, .i32Const 1]
            (.next .eq (code [.localTee 9, .i32Eqz, .brIf 0] (allocate 1 3 (code [.br 1]))))))
        (allocate 2 3 .done))
      (code [.localGet 3, .localSet 4]))
    rest

private def resultAdd (increment : UInt32) (rest : Code := .done) : Code :=
  code [.i32Const increment]
    (.next .add (code [.localTee 9, .localSet 8] rest))

private def guarded (shape : Shape) : Code :=
  code [.localGet 4, .i32Const 0, .call 3, .localTee 5, .i32Const 2]
    (.next .eq
      (code [.localTee 9, .i32Eqz, .brIf 0, .localGet 4, .i32Const 1, .call 3,
          .localTee 6, .i32Const shape.limit, .i32LtU, .localTee 9, .i32Eqz, .brIf 0, .localGet 6]
        (resultAdd shape.guardedAdd (code [.br 4]))))

private def lower (shape : Shape) : Code :=
  .block
    (.block
      (.block
        (.block
          (construct (guarded shape))
          (code [.localGet 5, .i32Eqz, .localTee 9, .i32Eqz, .brIf 0,
            .localGet 4, .i32Const 1, .call 3, .localTee 9, .localSet 7, .br 1]))
        (code [.localGet 5, .i32Const 1]
          (.next .eq (code [.localTee 9, .i32Eqz, .brIf 1,
            .localGet 4, .i32Const 1, .call 3, .localTee 9, .localSet 7]))))
      (code [.localGet 7] (resultAdd shape.groupedAdd (code [.br 1]))))
    (code [.localGet 4, .i32Const 1, .call 3, .localTee 9] (resultAdd shape.finalAdd))

private def expected (shape : Shape) : Function := ⟨8,
  .block (lower shape) (code [.localGet 2, .call 1, .drop, .localGet 8, .ret, .unreachable])⟩

private def constructed (selector payload top : UInt32) : State :=
  let joinInput := if selector = 0 then 0 else top
  ⟨⟨[], [selector, payload, top, joinInput, top, 0, 0, 0, 0, top], top + 1, [.mark top]⟩,
    some (top, storedWords (constructedTag selector) payload)⟩

set_option maxRecDepth 8192
set_option maxHeartbeats 8000000
private theorem run_construct (selector payload top : UInt32) (rest : Code) (room : top < 256) :
    run (construct rest) (initial 8 selector payload top) = run rest (constructed selector payload top) := by
  by_cases first : selector = 0
  · subst selector
    simp (config := {dsimp := false}) [construct, constructed, constructedTag, storedWords_eq, allocate,
      code, instructions, run, step, call, leaveBlock, coreFlow, initial, State.withStack, State.stack,
      room, ProductionWasm.step, ProductionWasm.writeLocal, ProductionWasm.callImport,
      ProductionWasm.push, ProductionWasm.boolWord]
  · by_cases second : selector = 1
    · subst selector
      simp (config := {dsimp := false}) [construct, constructed, constructedTag, storedWords_eq, allocate,
        code, instructions, run, step, call, leaveBlock, coreFlow, initial, State.withStack, State.stack,
        room, ProductionWasm.step, ProductionWasm.writeLocal, ProductionWasm.callImport,
        ProductionWasm.push, ProductionWasm.boolWord]
    · simp (config := {dsimp := false}) [construct, constructed, constructedTag, storedWords_eq, allocate,
        code, instructions, run, step, call, leaveBlock, coreFlow, initial, State.withStack, State.stack,
        room, ProductionWasm.step, ProductionWasm.writeLocal, ProductionWasm.callImport,
        ProductionWasm.push, ProductionWasm.boolWord, first, second]

private theorem sourceMatch_total (shape : Shape) (subject : EnumMatch.Subject 3 UInt32) :
    (sourceMatch shape subject).isSome = true := by
  unfold sourceMatch
  split
  · rfl
  · rename_i guardMiss
    split
    · rfl
    · rename_i groupMiss
      rw [ite_eq_left (finalTag (Bool.eq_false_iff.mpr guardMiss)
        (Bool.eq_false_iff.mpr groupMiss))]
      rfl

private theorem initial_empty (locals : Nat) (selector payload top : UInt32) :
    (initial locals selector payload top).withStack [] = initial locals selector payload top := rfl

private theorem execute_expected (shape : Shape) (selector payload top : UInt32) (room : top < 256) :
    execute (expected shape) selector payload top =
      (sourceEval shape selector payload).map (fun value => ⟨value, top, [.mark top, .restore top]⟩) := by
  have saved : top ≤ top + 1 := by
    rw [UInt32.le_iff_toNat_le, UInt32.toNat_add]
    have topFits : top.toNat + 1 < 2 ^ 32 := by
      have room' : top.toNat < 256 := UInt32.lt_iff_toNat_lt.mp room
      omega
    have one : (1 : UInt32).toNat = 1 := rfl
    rw [one, Nat.mod_eq_of_lt topFits]
    omega
  simp only [execute, expected, lower, run.eq_3, initial_empty, run_construct _ _ _ _ room]
  by_cases first : selector = 0 <;> by_cases second : selector = 1 <;> by_cases low : payload < shape.limit <;>
    simp (config := {dsimp := false}) [run,
      constructed, constructedTag, storedWords_eq, guarded, resultAdd, code, instructions, step, call,
      leaveBlock, coreFlow, initial, State.withStack, State.stack, ProductionWasm.step,
      ProductionWasm.writeLocal, ProductionWasm.callImport, ProductionWasm.push, ProductionWasm.boolWord,
      sourceEval, sourceMatch, firstLabel, secondLabel, thirdLabel, EnumMatch.Label.matches,
      EnumMatch.labelsMatch, *]

private def preamble : List Section :=
  (scalarSections [0, 1, 2, 3]
    [funcImport "mark" 0, funcImport "restore" 1, funcImport "object" 2,
      funcImport "get" 2, funcImport "set" 3]
    [[1, 1, 1]] [exportEntry "$scratch" 2 0]
    [⟨exportName, 2, []⟩]).take 5

private def extract (wasm : ByteArray) : Option Function := do
  let [body] ← extractBodies wasm preamble 1 | none
  decode body

def accepts (shape : Shape) (source wasm : ByteArray) : Bool :=
  decide (source.data = (sourceText shape).toUTF8.data) && decide (extract wasm = some (expected shape))

def invoke (wasm : ByteArray) (name : String) (selector payload top : UInt32) : Option Returned :=
  if name = exportName then (extract wasm).bind (fun body => execute body selector payload top) else none

/-- The exact checked Wasm container and emitted body implement the source
    match for every scalar selector and payload in a valid activation with
    one available scratch slot. The scratch top is restored on return. -/
theorem accepted_pair_sound {shape : Shape} {source wasm : ByteArray}
    (accepted : accepts shape source wasm = true) :
    source = (sourceText shape).toUTF8 ∧
    ∀ selector payload top : UInt32, top < 256 →
      invoke wasm exportName selector payload top =
        (sourceEval shape selector payload).map (fun value => ⟨value, top, [.mark top, .restore top]⟩) ∧
      (sourceEval shape selector payload).isSome = true := by
  obtain ⟨sourceAccepted, codeAccepted⟩ := Bool.and_eq_true_iff.mp accepted
  have exactBytes : source.data = (sourceText shape).toUTF8.data := of_decide_eq_true sourceAccepted
  have decoded : extract wasm = some (expected shape) := of_decide_eq_true codeAccepted
  refine ⟨?_, ?_⟩
  · cases source
    generalize (sourceText shape).toUTF8 = rendered at exactBytes ⊢
    cases rendered
    exact congrArg ByteArray.mk exactBytes
  · intro selector payload top room
    exact ⟨by simpa [invoke, decoded] using execute_expected shape selector payload top room,
      sourceMatch_total shape ⟨constructedTag selector, payload⟩⟩

end Dewdrop.EnumArtifact
