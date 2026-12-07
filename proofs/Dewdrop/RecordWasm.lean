import Dewdrop.ProductionDecode
import Dewdrop.ScalarSource

/-! A checked Wasm activation with the `dd_mark_impl`, `dd_restore`,
    `dd_object`, `dd_get`, and `dd_set` contracts in `aggregates.dew`.
    The caller supplies a valid runtime context and one available scratch
    slot. Eight words fit in every inline slot. Mark and handle tokens both
    represent the incoming scratch top and cannot escape as scalar words. -/
namespace Dewdrop.RecordWasm

open ScalarSource

inductive Op where
  | call (index : Nat)
  | drop
  | localGet (index : Nat)
  | localSet (index : Nat) (tee : Bool)
  | constant (word : UInt32)
  | binary (op : Arithmetic)

structure Body where
  locals : Nat
  code : List Op

private def operand (make : Nat → Op) (bytes : List Nat) : Option (Op × List Nat) := do
  let (index, rest) ← ProductionWasm.readU32 bytes
  return (make index.toNat, rest)

private def decodeOp (opcode : Nat) (rest : List Nat) : Option (Op × List Nat) :=
  match opcode with
  | 0x10 => operand .call rest
  | 0x1a => some (.drop, rest)
  | 0x20 => operand .localGet rest
  | 0x21 => operand (fun i => .localSet i false) rest
  | 0x22 => operand (fun i => .localSet i true) rest
  | 0x41 => do
    let (word, tail) ← ProductionWasm.readI32 rest
    return (.constant word, tail)
  | 0x6a => some (.binary .add, rest)
  | 0x6b => some (.binary .sub, rest)
  | 0x6c => some (.binary .mul, rest)
  | _ => none

private def decodeCode : Nat → List Nat → Option (List Op)
  | _ + 1, [0x0f, 0x0b] => some []
  | fuel + 1, opcode :: bytes => do
    let (op, tail) ← decodeOp opcode bytes
    return op :: (← decodeCode fuel tail)
  | _, _ => none

def decode (bytes : List Nat) : Option Body := do
  let (locals, code) ← ProductionWasm.readLocals bytes
  return ⟨locals.toNat, ← decodeCode code.length code⟩

/-- Small fixed objects fit in the inline backing of any scratch slot. -/
abbrev InlineWords := { count : UInt32 // 0 < count.toNat ∧ count.toNat ≤ 8 }

inductive Phase where
  | initial
  | marked
  | allocated (words : InlineWords)
  | restored (words : InlineWords)

inductive Value (α : Type) where
  | constant (value : UInt32)
  | computed (value : α)
  | mark
  | handle

structure Algebra (α : Type) where
  constant : UInt32 → α
  binary : Arithmetic → α → α → α

def Value.word (algebra : Algebra α) : Value α → Option α
  | .constant word => some (algebra.constant word)
  | .computed word => some word
  | .mark | .handle => none

private def Value.map (eval : α → β) : Value α → Value β
  | .constant value => .constant value
  | .computed value => .computed (eval value)
  | .mark => .mark
  | .handle => .handle

structure State (α : Type) where
  locals : List (Value α)
  stack : List (Value α) := []
  phase : Phase := .initial
  fields : List α := []

private def State.map (eval : α → β) (state : State α) : State β :=
  ⟨state.locals.map (Value.map eval), state.stack.map (Value.map eval),
    state.phase, state.fields.map eval⟩

def push (value : Value α) (state : State α) : State α :=
  {state with stack := value :: state.stack}

def invoke (algebra : Algebra α) (index : Nat) (s : State α) : Option (State α) :=
  match index with
  | 0 =>
    match s.phase with
    | .initial => some (push .mark {s with phase := .marked})
    | _ => none
  | 1 =>
    match s.phase with
    | .allocated words =>
      match s.stack with
      | .mark :: rest => some {s with stack := .constant 0 :: rest, phase := .restored words, fields := []}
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
            fields := List.replicate words.toNat (algebra.constant 0) }
        else none
      | _ => none
    | _ => none
  | 3 =>
    match s.phase with
    | .allocated _ =>
      match s.stack with
      | .constant offset :: .handle :: rest => do
        let word ← s.fields[offset.toNat]?
        return {s with stack := .computed word :: rest}
      | _ => none
    | _ => none
  | 4 =>
    match s.phase with
    | .allocated _ =>
      match s.stack with
      | value :: .constant offset :: .handle :: rest => do
        let word ← value.word algebra
        if offset.toNat < s.fields.length then
          some {s with stack := .computed word :: rest, fields := s.fields.set offset.toNat word}
        else none
      | _ => none
    | _ => none
  | _ => none

def step (algebra : Algebra α) (op : Op) (s : State α) : Option (State α) :=
  match op with
  | .call index => invoke algebra index s
  | .drop =>
    match s.stack with
    | _ :: rest => some {s with stack := rest}
    | _ => none
  | .localGet index => s.locals[index]?.map (fun value => push value s)
  | .localSet index tee =>
    match s.stack with
    | value :: rest =>
      if index < s.locals.length then
        some {s with locals := s.locals.set index value, stack := if tee then s.stack else rest}
      else none
    | _ => none
  | .constant word => some (push (.constant word) s)
  | .binary op =>
    match s.stack with
    | rhs :: lhs :: rest => do
      let l ← lhs.word algebra
      let r ← rhs.word algebra
      return {s with stack := .computed (algebra.binary op l r) :: rest}
    | _ => none

def steps (algebra : Algebra α) : List Op → State α → Option (State α)
  | [], state => some state
  | op :: rest, state => (step algebra op state).bind (steps algebra rest)

def finishFrame (algebra : Algebra α) (state : State α) : Option (α × InlineWords) :=
  match state.phase, state.stack with
  | .restored words, [result] => (result.word algebra).map (fun value => (value, words))
  | _, _ => none

private def finish (algebra : Algebra α) (state : State α) : Option α :=
  (finishFrame algebra state).map Prod.fst

def initial (args : List α) (body : Body) : State α :=
  {locals := args.map Value.computed ++ List.replicate body.locals (.constant 0)}

def run (algebra : Algebra α) (body : Body) (args : List α) : Option α :=
  (steps algebra body.code (initial args body)).bind (finish algebra)

private structure Hom (a : Algebra α) (b : Algebra β) (eval : α → β) : Prop where
  constant (x : UInt32) : eval (a.constant x) = b.constant x
  binary (op : Arithmetic) (x y : α) : eval (a.binary op x y) = b.binary op (eval x) (eval y)

private theorem word_map {a : Algebra α} {b : Algebra β} {eval : α → β}
    (hom : Hom a b eval) (value : Value α) :
    (value.word a).map eval = (value.map eval).word b := by
  cases value <;> simp [Value.word, Value.map, hom.constant]

private theorem invoke_map {a : Algebra α} {b : Algebra β} {eval : α → β}
    (hom : Hom a b eval) (index : Nat) (s : State α) :
    (invoke a index s).map (State.map eval) = invoke b index (s.map eval) := by
  obtain ⟨locals, stack, phase, fields⟩ := s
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
      simp only [invoke, State.map, List.map_cons, Value.map]
      split <;> simp [State.map, Value.map, hom.constant]
  · cases phase <;> try rfl
    obtain _ | ⟨head, _ | ⟨next, tail⟩⟩ := stack
    · rfl
    · cases head <;> rfl
    · cases head <;> cases next <;> try rfl
      rename_i offset
      simp only [invoke, State.map, Value.map, List.map_cons, List.getElem?_map]
      cases fields[offset.toNat]? <;> rfl
  · cases phase <;> try rfl
    obtain _ | ⟨head, _ | ⟨next, _ | ⟨token, tail⟩⟩⟩ := stack
    · rfl
    · rfl
    · cases next <;> rfl
    · cases next <;> cases token <;> try rfl
      rename_i offset
      simp only [invoke, State.map, Value.map.eq_1, Value.map.eq_4, List.map_cons,
        List.length_map, ← word_map hom head]
      cases head.word a <;> by_cases fits : offset.toNat < fields.length <;>
        simp [fits, State.map, Value.map]
  · obtain ⟨offset, rfl⟩ := Nat.exists_eq_add_of_le large
    rw [Nat.add_comm 5 offset]
    rfl

private theorem step_map {a : Algebra α} {b : Algebra β} {eval : α → β}
    (hom : Hom a b eval) (op : Op) (s : State α) :
    (step a op s).map (State.map eval) = step b op (s.map eval) := by
  obtain ⟨locals, stack, phase, fields⟩ := s
  cases op with
  | call index => exact invoke_map hom _ _
  | drop => cases stack <;> rfl
  | constant word => rfl
  | localGet index =>
    simp only [step, State.map, List.getElem?_map]
    cases locals[index]? <;> rfl
  | localSet index tee =>
    cases stack with
    | nil => rfl
    | cons head tail => cases tee <;> simp [step, State.map]
  | binary op =>
    obtain _ | ⟨rhs, _ | ⟨lhs, rest⟩⟩ := stack <;> try rfl
    simp only [step, State.map, List.map_cons, ← word_map hom]
    cases lhs.word a <;> cases rhs.word a <;> simp [State.map, Value.map, hom.binary]

private theorem steps_map {a : Algebra α} {b : Algebra β} {eval : α → β}
    (hom : Hom a b eval) (code : List Op) (s : State α) :
    (steps a code s).map (State.map eval) = steps b code (s.map eval) := by
  induction code generalizing s with
  | nil => rfl
  | cons op rest ih =>
    simp only [steps, ← step_map hom]
    cases step a op s <;> simp [ih]

private theorem finish_map {a : Algebra α} {b : Algebra β} {eval : α → β}
    (hom : Hom a b eval) (s : State α) :
    (finish a s).map eval = finish b (s.map eval) := by
  cases phase : s.phase <;> cases stack : s.stack with
  | cons word rest =>
    cases rest <;> simp [finish, finishFrame, State.map, phase, stack, Option.map_map, Function.comp_def, word_map hom]
  | nil => simp [finish, finishFrame, State.map, phase, stack]

private theorem initial_map (eval : α → β) (body : Body) (args : List α) :
    (initial args body).map eval = initial (args.map eval) body := by
  simp [initial, State.map, Value.map, List.map_map, Function.comp_def]

private theorem run_map {a : Algebra α} {b : Algebra β} {eval : α → β}
    (hom : Hom a b eval) (body : Body) (args : List α) :
    (run a body args).map eval = run b body (args.map eval) := by
  simp only [run, ← initial_map eval, ← steps_map hom]
  cases steps a body.code (initial args body) <;> simp [finish_map hom]

/-- A tree reconstructed from artifact execution, including its own field
    offsets and updates. -/
inductive Expression (arity : Nat) where
  | argument (index : Fin arity)
  | constant (value : UInt32)
  | add (left right : Expression arity)
  | sub (left right : Expression arity)
  | mul (left right : Expression arity)
  deriving DecidableEq

def Expression.binary (op : Arithmetic) : Expression arity → Expression arity → Expression arity :=
  match op with
  | .add => .add
  | .sub => .sub
  | .mul => .mul

def Expression.eval (args : Env arity) : Expression arity → UInt32
  | .argument index => args[index.val]
  | .constant word => word
  | .add left right => left.eval args + right.eval args
  | .sub left right => left.eval args - right.eval args
  | .mul left right => left.eval args * right.eval args

def Expression.ofScalar : Expr arity ty → Option (Expression arity)
  | .arg index => some (.argument index)
  | .literal word => some (.constant word)
  | .binary op left right => do
    let left ← ofScalar left
    let right ← ofScalar right
    return binary op left right
  | _ => none

private theorem word_eval {args : Env arity} {exp : Expr arity .u32} {value : UInt32}
    (encoded : (eval args exp).toOption.map encodeValue = some value) : eval args exp = .ok value := by
  cases h : eval args exp <;> simp [h, Except.toOption, encodeValue] at encoded ⊢
  exact encoded

theorem Expression.ofScalar_sound (args : Env arity) (exp : Expr arity ty)
    (tree : Expression arity) (quoted : ofScalar exp = some tree) :
    (ScalarSource.eval args exp).toOption.map encodeValue = some (tree.eval args) := by
  induction exp generalizing tree with
  | arg index => simp [ofScalar] at quoted; subst tree; rfl
  | literal value => simp [ofScalar] at quoted; subst tree; rfl
  | binary op left right ihL ihR =>
    cases ld : ofScalar left with
    | none => simp [ofScalar, ld] at quoted
    | some l =>
      cases rd : ofScalar right with
      | none => simp [ofScalar, ld, rd] at quoted
      | some r =>
        have translated : binary op l r = tree := by simpa [ofScalar, ld, rd] using quoted
        subst tree
        have leftEval := word_eval (ihL l ld)
        have rightEval := word_eval (ihR r rd)
        cases op <;> rw [ScalarSource.eval, leftEval, rightEval] <;> rfl
  | divide | ite | truth | compare => simp [ofScalar] at quoted

def symbolicAlgebra : Algebra (Expression arity) := ⟨.constant, Expression.binary⟩
def concreteAlgebra : Algebra UInt32 := ⟨id, Arithmetic.eval⟩

def symbolic (arity : Nat) (body : Body) : Option (Expression arity) :=
  run symbolicAlgebra body ((List.finRange arity).map Expression.argument)

def execute (body : Body) (args : List UInt32) : Option UInt32 := run concreteAlgebra body args

def executeBody (raw : List Nat) (args : List UInt32) : Option UInt32 := do
  let body ← decode raw
  execute body args

structure FrameResult where
  value : UInt32
  words : InlineWords

/-- A successful body exposes the inline allocation size carried through its
    actual mark, allocation and restore instructions. -/
def executeBodyFrame (raw : List Nat) (args : List UInt32) : Option FrameResult := do
  let body ← decode raw
  let final ← steps concreteAlgebra body.code (initial args body)
  let (value, words) ← finishFrame concreteAlgebra final
  return ⟨value, words⟩

theorem executeBodyFrame_value (raw : List Nat) (args : List UInt32) :
    (executeBodyFrame raw args).map FrameResult.value = executeBody raw args := by
  cases decoded : decode raw with
  | none => simp [executeBodyFrame, executeBody, decoded]
  | some body =>
    cases executed : steps concreteAlgebra body.code (initial args body) with
    | none => simp [executeBodyFrame, executeBody, decoded, execute, run, executed]
    | some final =>
      cases finished : finishFrame concreteAlgebra final <;>
        simp [executeBodyFrame, executeBody, decoded, execute, run, executed, finish, finished]

theorem symbolic_sound (body : Body) (args : Env arity) :
    (symbolic arity body).map (Expression.eval args) = execute body args.toList := by
  have hom : Hom symbolicAlgebra concreteAlgebra (Expression.eval args) :=
    ⟨fun _ => rfl, fun op _ _ => by cases op <;> rfl⟩
  rw [symbolic, run_map hom, execute]
  congr 1
  apply List.ext_getElem
  · simp
  · intro i hLeft hRight
    simp [Expression.eval]

def checkBody (expected : Expr arity .u32) (raw : List Nat) : Bool :=
  match decode raw, Expression.ofScalar expected with
  | some body, some exp => symbolic arity body == some exp
  | _, _ => false

theorem checkBody_sound (expected : Expr arity .u32) (raw : List Nat)
    (accepted : checkBody expected raw = true) (args : Env arity) :
    executeBody raw args.toList = (ScalarSource.eval args expected).toOption := by
  cases decoded : decode raw with
  | none => simp [checkBody, decoded] at accepted
  | some body =>
    cases quoted : Expression.ofScalar expected with
    | none => simp [checkBody, decoded, quoted] at accepted
    | some tree =>
      have translated : symbolic arity body = some tree := by
        simpa [checkBody, decoded, quoted] using accepted
      have source := word_eval (Expression.ofScalar_sound args expected tree quoted)
      rw [executeBody, decoded, source]
      simpa [translated, Except.toOption] using (symbolic_sound body args).symm

end Dewdrop.RecordWasm
