import Std

namespace Dewdrop.ProductionWasm

/-!
An executable model of the Wasm instructions in three checked Dew exports.
The model treats the verified import indices as the scratch and numeric-trap
contracts of `runtime/wasm_host.py`. Scratch storage contents are immaterial
to the bodies, which have no memory accesses or allocation calls.
-/

inductive Op where
  | unreachable
  | br (depth : UInt32)
  | brIf (depth : UInt32)
  | ret
  | call (index : UInt32)
  | drop
  | localGet (index : UInt32)
  | localSet (index : UInt32)
  | localTee (index : UInt32)
  | i32Const (value : UInt32)
  | i32Eqz
  | i32LtU
  | i32DivU

/-- Structured instructions use the empty block type. The conditional form
    has an implicit empty else branch. -/
inductive Code where
  | done
  | next (op : Op) (rest : Code)
  | block (body rest : Code)
  | ifThen (body rest : Code)

structure Function where
  i32Locals : UInt32
  code : Code

inductive Trap where
  | unreachable
  | integerDivideByZero
  | numericTrap (reason : UInt32)
  | invalidScratchMark
  | invalidState
  deriving DecidableEq, Repr

inductive RuntimeCall where
  | mark (top : UInt32)
  | restore (mark : UInt32)
  | numericTrap (reason : UInt32)
  deriving DecidableEq, Repr

inductive Outcome where
  | returned (value : UInt32) (calls : List RuntimeCall)
  | trapped (reason : Trap) (calls : List RuntimeCall)
  deriving DecidableEq, Repr

def Outcome.result : Outcome → Except Trap UInt32
  | .returned value _ => .ok value
  | .trapped reason _ => .error reason

def boolWord (value : Bool) : UInt32 := if value then 1 else 0

structure State where
  stack : List UInt32
  locals : List UInt32
  scratchTop : UInt32
  calls : List RuntimeCall

inductive Flow where
  | normal (state : State)
  | branch (depth : Nat) (state : State)
  | returned (value : UInt32) (state : State)
  | trapped (reason : Trap) (state : State)

def push (s : State) (value : UInt32) : State :=
  { s with stack := value :: s.stack }

def callImport (index : Nat) (s : State) : Flow :=
  match index, s.stack with
  | 0, _ =>
    .normal (push { s with calls := .mark s.scratchTop :: s.calls } s.scratchTop)
  | 1, mark :: rest =>
    let next := { s with stack := rest, calls := .restore mark :: s.calls }
    if mark ≤ s.scratchTop then
      .normal (push { next with scratchTop := mark } 0)
    else .trapped .invalidScratchMark next
  | 2, reason :: rest =>
    .trapped (.numericTrap reason)
      { s with stack := rest, calls := .numericTrap reason :: s.calls }
  | _, _ => .trapped .invalidState s

def writeLocal (index : Nat) (tee : Bool) (s : State) : Flow :=
  match s.stack with
  | value :: rest =>
    if index < s.locals.length then
      .normal { s with locals := s.locals.set index value, stack := if tee then s.stack else rest }
    else .trapped .invalidState s
  | [] => .trapped .invalidState s

def step (op : Op) (s : State) : Flow :=
  match op, s.stack with
  | .unreachable, _ => .trapped .unreachable s
  | .br depth, _ => .branch depth.toNat s
  | .brIf depth, condition :: rest =>
    let next := { s with stack := rest }
    if condition = 0 then .normal next else .branch depth.toNat next
  | .ret, value :: _ => .returned value s
  | .call index, _ => callImport index.toNat s
  | .drop, _ :: rest => .normal { s with stack := rest }
  | .localGet index, _ =>
    match s.locals[index.toNat]? with
    | some value => .normal (push s value)
    | none => .trapped .invalidState s
  | .localSet index, _ => writeLocal index.toNat false s
  | .localTee index, _ => writeLocal index.toNat true s
  | .i32Const value, _ => .normal (push s value)
  | .i32Eqz, value :: rest => .normal (push { s with stack := rest } (boolWord (decide (value = 0))))
  | .i32LtU, right :: left :: rest =>
    .normal (push { s with stack := rest } (boolWord (decide (left < right))))
  | .i32DivU, right :: left :: rest =>
    if right = 0 then .trapped .integerDivideByZero s
    else .normal (push { s with stack := rest } (left / right))
  | _, _ => .trapped .invalidState s

/-- An empty-type block has its own operand stack. Taking its label discards
    that stack, while an outward branch passes through the label. -/
private def leaveBlock (saved : List UInt32) : Flow → Flow
  | .normal s =>
    if s.stack.isEmpty then .normal { s with stack := saved }
    else .trapped .invalidState s
  | .branch 0 s => .normal { s with stack := saved }
  | .branch (depth + 1) s => .branch depth s
  | flow => flow

def run : Code → State → Flow
  | .done, s => .normal s
  | .next op rest, s =>
    match step op s with
    | .normal next => run rest next
    | flow => flow
  | .block body rest, s =>
    match leaveBlock s.stack (run body { s with stack := [] }) with
    | .normal next => run rest next
    | flow => flow
  | .ifThen body rest, s =>
    match s.stack with
    | condition :: saved =>
      if condition = 0 then run rest { s with stack := saved }
      else
        match leaveBlock saved (run body { s with stack := [] }) with
        | .normal next => run rest next
        | flow => flow
    | [] => .trapped .invalidState s

def finish : Flow → Outcome
  | .returned value s => .returned value s.calls.reverse
  | .normal s =>
    match s.stack with
    | [value] => .returned value s.calls.reverse
    | _ => .trapped .invalidState s.calls.reverse
  | .branch 0 s =>
    match s.stack with
    | value :: _ => .returned value s.calls.reverse
    | [] => .trapped .invalidState s.calls.reverse
  | .branch (_ + 1) s => .trapped .invalidState s.calls.reverse
  | .trapped reason s => .trapped reason s.calls.reverse

/-- Enter an i32-returning Wasm function with the supplied i32 parameters. -/
def execute (function : Function) (args : List UInt32) (scratchTop : UInt32) : Outcome :=
  let initial : State := ⟨[], args ++ List.replicate function.i32Locals.toNat 0, scratchTop, []⟩
  finish (run function.code initial)

def instructions (ops : List Op) (rest : Code := .done) : Code :=
  ops.foldr .next rest

def guardedQuotient (fallback : UInt32) : Function := ⟨3,
  .block
    (.block
      (instructions [.call 0, .localSet 2, .localGet 1, .i32Eqz, .localTee 4,
        .i32Eqz, .brIf 0, .i32Const fallback, .localSet 3, .br 1])
      (instructions [.localGet 0, .localGet 1, .i32DivU, .localTee 4, .localSet 3]))
    (instructions [.localGet 2, .call 1, .drop, .localGet 3, .ret, .unreachable])
  ⟩

def quotient : Function := guardedQuotient 17

def unsignedLt : Function := ⟨1, instructions [
  .call 0, .localSet 2, .localGet 0, .localGet 1, .i32LtU, .localGet 2, .call 1, .drop, .ret]⟩

def divide : Function := ⟨1,
  instructions [.call 0, .localSet 2, .localGet 1, .i32Eqz]
    (.ifThen
      (instructions [.i32Const 0, .call 2, .drop, .unreachable])
      (instructions [.localGet 0, .localGet 1, .i32DivU, .localGet 2, .call 1, .drop, .ret]))
  ⟩

private def encodeUnsigned : Nat → Nat → List Nat
  | 0, _ => []
  | digits + 1, value =>
    if value < 128 then [value]
    else (value % 128 + 128) :: encodeUnsigned digits (value / 128)

private def encodeSigned : Nat → Int → List Nat
  | 0, _ => []
  | digits + 1, value =>
    if -64 ≤ value ∧ value < 64 then [(value % 128).toNat]
    else ((value % 128).toNat + 128) :: encodeSigned digits (value / 128)

private def uleb (value : UInt32) : List Nat :=
  encodeUnsigned 5 value.toNat

private def sleb (value : UInt32) : List Nat :=
  let unsigned : Int := value.toNat
  let signed := if unsigned < 2 ^ 31 then unsigned else unsigned - 2 ^ 32
  encodeSigned 5 signed

def Op.encode : Op → List Nat
  | .unreachable => [0x00]
  | .br depth => 0x0c :: uleb depth
  | .brIf depth => 0x0d :: uleb depth
  | .ret => [0x0f]
  | .call index => 0x10 :: uleb index
  | .drop => [0x1a]
  | .localGet index => 0x20 :: uleb index
  | .localSet index => 0x21 :: uleb index
  | .localTee index => 0x22 :: uleb index
  | .i32Const value => 0x41 :: sleb value
  | .i32Eqz => [0x45]
  | .i32LtU => [0x49]
  | .i32DivU => [0x6e]

private def Code.encode : Code → List Nat
  | .done => []
  | .next op rest => op.encode ++ rest.encode
  | .block body rest => [0x02, 0x40] ++ body.encode ++ [0x0b] ++ rest.encode
  | .ifThen body rest => [0x04, 0x40] ++ body.encode ++ [0x0b] ++ rest.encode

/-- Encode the code-section body payload, including locals and the final end. -/
def Function.encode (function : Function) : List Nat :=
  let locals := if function.i32Locals = 0 then [0] else [1] ++ uleb function.i32Locals ++ [0x7f]
  locals ++ function.code.encode ++ [0x0b]

def quotientBytes : List Nat := [
  0x01, 0x03, 0x7f, 0x02, 0x40, 0x02, 0x40, 0x10, 0x00, 0x21, 0x02, 0x20, 0x01, 0x45, 0x22,
  0x04, 0x45, 0x0d, 0x00, 0x41, 0x11, 0x21, 0x03, 0x0c, 0x01, 0x0b, 0x20, 0x00, 0x20, 0x01,
  0x6e, 0x22, 0x04, 0x21, 0x03, 0x0b, 0x20, 0x02, 0x10, 0x01, 0x1a, 0x20, 0x03, 0x0f, 0x00, 0x0b]

def unsignedLtBytes : List Nat := [
  0x01, 0x01, 0x7f, 0x10, 0x00, 0x21, 0x02, 0x20, 0x00, 0x20, 0x01, 0x49, 0x20, 0x02, 0x10,
  0x01, 0x1a, 0x0f, 0x0b]

def divideBytes : List Nat := [
  0x01, 0x01, 0x7f, 0x10, 0x00, 0x21, 0x02, 0x20, 0x01, 0x45, 0x04, 0x40, 0x41, 0x00, 0x10,
  0x02, 0x1a, 0x00, 0x0b, 0x20, 0x00, 0x20, 0x01, 0x6e, 0x20, 0x02, 0x10, 0x01, 0x1a, 0x0f, 0x0b]

theorem quotient_encode : quotient.encode = quotientBytes := rfl
theorem unsignedLt_encode : unsignedLt.encode = unsignedLtBytes := rfl
theorem divide_encode : divide.encode = divideBytes := rfl

theorem guardedQuotient_correct (fallback n d scratchTop : UInt32) :
    execute (guardedQuotient fallback) [n, d] scratchTop =
      .returned (if d = 0 then fallback else n / d) [.mark scratchTop, .restore scratchTop] := by
  by_cases zero : d = 0 <;>
    simp [execute, finish, guardedQuotient, instructions, run, step, callImport, leaveBlock,
      writeLocal, push, boolWord, zero]

theorem quotient_correct (n d scratchTop : UInt32) :
    execute quotient [n, d] scratchTop =
      .returned (if d = 0 then 17 else n / d) [.mark scratchTop, .restore scratchTop] :=
  guardedQuotient_correct 17 n d scratchTop

theorem unsignedLt_correct (n d scratchTop : UInt32) :
    execute unsignedLt [n, d] scratchTop =
      .returned (boolWord (decide (n < d))) [.mark scratchTop, .restore scratchTop] := by
  simp [execute, finish, unsignedLt, instructions, run, step, callImport, writeLocal, push]

theorem divide_correct (n d scratchTop : UInt32) :
    execute divide [n, d] scratchTop =
      if d = 0 then .trapped (.numericTrap 0) [.mark scratchTop, .numericTrap 0]
      else .returned (n / d) [.mark scratchTop, .restore scratchTop] := by
  by_cases zero : d = 0 <;>
    simp [execute, finish, divide, instructions, run, step, callImport, leaveBlock,
      writeLocal, push, boolWord, zero]

end Dewdrop.ProductionWasm
