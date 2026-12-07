import Dewdrop.DirectCallSource
import Dewdrop.ProductionDecode
import Dewdrop.WasmModule

/-! Translate-check the freestanding U32 direct-call fragment. Exact sections
bind the signatures and public export indices. The body decoder and stack
interpreter use the actual instruction bytes. Each callee is a closure over
prior functions only, so execution has no recursion-depth fuel. -/
namespace Dewdrop.DirectCallWasm

open ScalarSource (Arithmetic Env)
open DirectCallSource (Algebra Meaning lookup)
open DirectCallSource.Algebra (Hom)
open WasmModule

inductive Op where
  | get (index : Nat)
  | set (index : Nat) (tee : Bool)
  | const (word : UInt32)
  | drop
  | binary (op : Arithmetic)
  | call (target : Nat)

structure Body where
  localCount : Nat
  code : List Op

private def readIndex (make : Nat → Op) (bytes : Bytes) : Option (Op × Bytes) := do
  let (index, tail) ← ProductionWasm.readU32 bytes
  return (make index.toNat, tail)

private def readOp (opcode : Nat) (tail : Bytes) : Option (Op × Bytes) :=
  match opcode with
  | 0x10 => readIndex .call tail
  | 0x1a => some (.drop, tail)
  | 0x20 => readIndex .get tail
  | 0x21 => readIndex (fun i => .set i false) tail
  | 0x22 => readIndex (fun i => .set i true) tail
  | 0x41 => do
    let (word, rest) ← ProductionWasm.readI32 tail
    return (.const word, rest)
  | 0x6a => some (.binary .add, tail)
  | 0x6b => some (.binary .sub, tail)
  | 0x6c => some (.binary .mul, tail)
  | _ => none

private def readCode : Nat → Bytes → Option (List Op)
  | _ + 1, [0x0f, 0x0b] => some []
  | fuel + 1, opcode :: tail => do
    let (op, rest) ← readOp opcode tail
    return op :: (← readCode fuel rest)
  | _, _ => none

/-- Read one complete body, including its locals and its explicit return/end. -/
def decodeBody (raw : Bytes) : Option Body := do
  let (locals, instructions) ← ProductionWasm.readLocals raw
  return ⟨locals.toNat, ← readCode instructions.length instructions⟩

private structure State (α : Type) where
  localLimit : Nat
  localValue : Nat → α
  stack : List α

private def State.map (f : α → β) (s : State α) : State β :=
  ⟨s.localLimit, fun i => f (s.localValue i), s.stack.map f⟩

private abbrev Calls (α : Type) := Nat → List α → Option α

private def step (ops : Algebra α) (arities : List Nat) (call : Calls α) (instruction : Op)
    (s : State α) : Option (State α) :=
  match instruction with
  | .get i =>
    if i < s.localLimit then some {s with stack := s.localValue i :: s.stack} else none
  | .set i tee =>
    match s.stack with
    | word :: tail =>
      if i < s.localLimit then some {s with
        localValue := fun j => if j = i then word else s.localValue j
        stack := if tee then s.stack else tail}
      else none
    | [] => none
  | .const word => some {s with stack := ops.literal word :: s.stack}
  | .drop =>
    match s.stack with
    | _ :: tail => some {s with stack := tail}
    | [] => none
  | .binary op =>
    match s.stack with
    | rhs :: lhs :: tail => some {s with stack := ops.binary op lhs rhs :: tail}
    | _ => none
  | .call target => do
    let arity ← arities[target]?
    if arity ≤ s.stack.length then
      let args := (s.stack.take arity).reverse
      (call target args).map fun result => {s with stack := result :: s.stack.drop arity}
    else none

private def steps (ops : Algebra α) (arities : List Nat) (call : Calls α) :
    List Op → State α → Option (State α)
  | [], state => some state
  | op :: rest, state => (step ops arities call op state).bind (steps ops arities call rest)

structure Function where
  arity : Nat
  body : Body

private def initial (ops : Algebra α) (body : Body) (args : List α) : State α :=
  ⟨args.length + body.localCount, fun i => args[i]?.getD (ops.literal 0), []⟩

/-- Each invocation has new parameter and zero-initialized local storage.
    The explicit return takes the top value, discarding the rest of its stack. -/
def runFunction (ops : Algebra α) (arities : List Nat) (call : Calls α) (fn : Function)
    (args : List α) : Option α :=
  if args.length = fn.arity then
    (steps ops arities call fn.body.code (initial ops fn.body args)).bind fun state => state.stack.head?
  else none

private theorem step_map {a : Algebra α} {b : Algebra β} {f : α → β}
    (hom : Hom a b f) (arities : List Nat) {callA : Calls α} {callB : Calls β}
    (callMap : ∀ i args, (callA i args).map f = callB i (args.map f))
    (instr : Op) (s : State α) :
    (step a arities callA instr s).map (State.map f) = step b arities callB instr (s.map f) := by
  cases instr with
  | get i => by_cases fits : i < s.localLimit <;> simp [step, State.map, fits]
  | set i tee =>
    cases h : s.stack with
    | nil => simp [step, State.map, h]
    | cons word tail =>
      by_cases fits : i < s.localLimit <;> cases tee <;> simp [step, State.map, h, fits]
      all_goals funext j; split <;> rfl
  | const word => simp [step, State.map, hom.literal]
  | drop => cases h : s.stack <;> simp [step, State.map, h]
  | binary op =>
    obtain ⟨limit, locals, _ | ⟨rhs, _ | ⟨lhs, tail⟩⟩⟩ := s
    all_goals simp [step, State.map, hom.binary]
  | call target =>
    cases resolved : arities[target]? with
    | none => simp [step, State.map, resolved]
    | some arity =>
      by_cases enough : arity ≤ s.stack.length
      · have related : callB target ((s.stack.map f).take arity).reverse =
            (callA target (s.stack.take arity).reverse).map f := by
          simpa only [List.map_reverse, List.map_take] using (callMap target (s.stack.take arity).reverse).symm
        cases called : callA target (s.stack.take arity).reverse <;>
          simp [step, State.map, resolved, enough, related, called]
      · simp [step, State.map, resolved, enough]

private theorem steps_map {a : Algebra α} {b : Algebra β} {f : α → β}
    (hom : Hom a b f) (arities : List Nat) {callA : Calls α} {callB : Calls β}
    (callMap : ∀ i args, (callA i args).map f = callB i (args.map f))
    (code : List Op) (s : State α) :
    (steps a arities callA code s).map (State.map f) = steps b arities callB code (s.map f) := by
  induction code generalizing s with
  | nil => rfl
  | cons instr rest ih =>
    simp only [steps, ← step_map hom arities callMap]
    cases step a arities callA instr s <;> simp [ih]

private theorem initial_map {a : Algebra α} {b : Algebra β} {f : α → β}
    (hom : Hom a b f) (body : Body) (args : List α) :
    (initial a body args).map f = initial b body (args.map f) := by
  simp only [initial, State.map, List.length_map, List.getElem?_map, List.map_nil,
    State.mk.injEq, true_and, and_true]
  funext i
  cases args[i]? <;> simp [hom.literal]

private theorem runFunction_map {a : Algebra α} {b : Algebra β} {f : α → β}
    (hom : Hom a b f) (arities : List Nat) {callA : Calls α} {callB : Calls β}
    (callMap : ∀ i args, (callA i args).map f = callB i (args.map f))
    (fn : Function) (args : List α) :
    (runFunction a arities callA fn args).map f = runFunction b arities callB fn (args.map f) := by
  by_cases size : args.length = fn.arity
  · simp only [runFunction, List.length_map, size, ↓reduceIte, ← initial_map hom, ← steps_map hom arities callMap]
    cases steps a arities callA fn.body.code (initial a fn.body args) <;> simp [State.map, List.head?_map]
  · simp [runFunction, size]

private def addFunctions (ops : Algebra α) (arities : List Nat) : List (Meaning α) → List Function → List (Meaning α)
  | table, [] => table
  | table, fn :: rest => addFunctions ops arities (table ++ [runFunction ops arities (lookup table) fn]) rest

/-- Each function's evaluation sees only previously installed callees. The
    table of Wasm type arities still governs operand extraction for every call. -/
def evalWith (ops : Algebra α) (arities : List Nat) (functions : List Function)
    (index : Nat) (args : List α) : Option α :=
  lookup (addFunctions ops arities [] functions) index args

private theorem lookup_append (table : List (Meaning α)) (run : List α → Option α) (index : Nat) (args : List α) :
    lookup (table ++ [run]) index args =
      if index < table.length then lookup table index args
      else if index = table.length then run args else none := by
  by_cases earlier : index < table.length
  · simp [lookup, List.getElem?_append_left earlier, earlier]
  · have atLeast := Nat.le_of_not_gt earlier
    by_cases newest : index = table.length
    · simp [lookup, newest]
    · have missing : (table ++ [run])[index]? = none := by
        apply List.getElem?_eq_none
        simp
        omega
      simp [lookup, earlier, newest, missing]

private theorem addFunctions_map {a : Algebra α} {b : Algebra β} {f : α → β}
    (hom : Hom a b f) (arities : List Nat) (functions : List Function)
    (tableA : List (Meaning α)) (tableB : List (Meaning β)) (sizes : tableA.length = tableB.length)
    (mapped : ∀ i args, (lookup tableA i args).map f = lookup tableB i (args.map f)) :
    ∀ i args, (lookup (addFunctions a arities tableA functions) i args).map f =
      lookup (addFunctions b arities tableB functions) i (args.map f) := by
  induction functions generalizing tableA tableB with
  | nil => exact mapped
  | cons fn tail ih =>
    simp only [addFunctions]
    apply ih _ _ (by simp [sizes])
    intro i args
    simp only [lookup_append, ← sizes]
    split
    · exact mapped i args
    · split
      · exact runFunction_map hom arities mapped fn args
      · rfl

theorem evalWith_map {a : Algebra α} {b : Algebra β} {f : α → β}
    (hom : Hom a b f) (arities : List Nat) (functions : List Function) (index : Nat) (args : List α) :
    (evalWith a arities functions index args).map f = evalWith b arities functions index (args.map f) :=
  addFunctions_map hom arities functions [] [] rfl (fun _ _ => rfl) index args

private def arities (program : DirectCallSource.Module) : List Nat := program.map (fun fn => fn.arity.val)

private def prefixSections (program : DirectCallSource.Module) : List Section :=
  let types := (arities program).eraseDups
  let exports := program.zipIdx.filterMap fun (fn, index) =>
    if fn.exported then some (exportEntry fn.name 0 index) else none
  [⟨1, vector (types.map funcType)⟩, ⟨2, vector []⟩,
    ⟨3, vector ((arities program).map (fun arity => uleb (types.idxOf arity)))⟩,
    ⟨5, vector [[0, 1], [0, 1]]⟩,
    ⟨7, vector (exports ++ [exportEntry "memory" 2 0, exportEntry "$application" 2 1])⟩]

/-- Validate the complete container profile before decoding all bodies.
    No host function can be introduced by changing the import table. -/
def decodeModule (wasm : ByteArray) (program : DirectCallSource.Module) : Option (List Function) := do
  let names := (program.filter (·.exported)).map DirectCallSource.Function.name
  if !program.isEmpty && decide ((names ++ ["memory", "$application"]).Nodup) then
    let raw ← extractBodies wasm (prefixSections program) program.length
    let bodies ← raw.mapM decodeBody
    if bodies.length = program.length then
      return ((arities program).zip bodies).map (fun (arity, body) => ⟨arity, body⟩)
    else none
  else none

private inductive Term (arity : Nat) where
  | arg (index : Fin arity)
  | literal (value : UInt32)
  | add (left right : Term arity)
  | sub (left right : Term arity)
  | mul (left right : Term arity)
  deriving DecidableEq

private def Term.binary (op : Arithmetic) (left right : Term arity) : Term arity :=
  match left, right with
  | .literal l, .literal r => .literal (op.eval l r)
  | _, _ =>
    match op with
    | .add => .add left right
    | .sub => .sub left right
    | .mul => .mul left right

private def Term.eval (args : Env arity) : Term arity → UInt32
  | .arg index => args[index.val]
  | .literal word => word
  | .add left right => left.eval args + right.eval args
  | .sub left right => left.eval args - right.eval args
  | .mul left right => left.eval args * right.eval args

private def symbolic : Algebra (Term arity) := ⟨.literal, Term.binary⟩
private def arguments (arity : Nat) : List (Term arity) := (List.finRange arity).map Term.arg

private theorem symbolic_hom (args : Env arity) : Hom symbolic DirectCallSource.wordAlgebra (Term.eval args) :=
  ⟨fun _ => rfl, fun op left right => by cases left <;> cases right <;> cases op <;> rfl⟩

private theorem arguments_map (args : Env arity) : (arguments arity).map (Term.eval args) = args.toList := by
  apply List.ext_getElem
  · simp [arguments]
  · intro i left right
    simp [arguments, Term.eval]

private def checkPosition (program : DirectCallSource.Module) (functions : List Function)
    (fn : DirectCallSource.Function) (position : Nat) : Bool :=
  let args := arguments fn.arity.val
  match evalWith symbolic (arities program) functions position args,
    DirectCallSource.evalWith symbolic program position args with
  | some target, some source => target == source
  | _, _ => false

def checkWasm (wasm : ByteArray) (program : DirectCallSource.Module) : Bool :=
  match decodeModule wasm program with
  | some functions => program.zipIdx.all (fun (fn, position) => checkPosition program functions fn position)
  | none => false

def accepts (source wasm : ByteArray) (program : DirectCallSource.Module) : Bool :=
  DirectCallSource.checkModule source.data.toList program && checkWasm wasm program

/-- Execute a public export using actual decoded bodies. Internal declarations
    are reachable through their numeric call index but have no public name. -/
def invoke (wasm : ByteArray) (program : DirectCallSource.Module) (name : String)
    (args : List UInt32) : Option UInt32 := do
  let position ← DirectCallSource.exportIndex program name
  let functions ← decodeModule wasm program
  evalWith DirectCallSource.wordAlgebra (arities program) functions position args

theorem invoke_unexported (wasm : ByteArray) (program : DirectCallSource.Module) (name : String)
    (args : List UInt32) (privateName : DirectCallSource.exportIndex program name = none) :
    invoke wasm program name args = none := by simp [invoke, privateName]

private theorem checkPosition_agrees (program : DirectCallSource.Module) (functions : List Function)
    (fn : DirectCallSource.Function) (position : Nat) (accepted : checkPosition program functions fn position = true) :
    ∃ term, evalWith symbolic (arities program) functions position (arguments fn.arity.val) = some term ∧
      DirectCallSource.evalWith symbolic program position (arguments fn.arity.val) = some term := by
  cases target : evalWith symbolic (arities program) functions position (arguments fn.arity.val) with
  | none => simp [checkPosition, target] at accepted
  | some actual =>
    cases source : DirectCallSource.evalWith symbolic program position (arguments fn.arity.val) with
    | none => simp [checkPosition, target, source] at accepted
    | some required =>
      have same : actual = required := by simpa [checkPosition, target, source, beq_iff_eq] using accepted
      exact ⟨actual, rfl, congrArg some same.symm⟩

private theorem exportIndex_present (program : DirectCallSource.Module) (name : String) (index : Nat)
    (resolved : DirectCallSource.exportIndex program name = some index) : ∃ fn, program[index]? = some fn := by
  unfold DirectCallSource.exportIndex at resolved
  cases found : program.zipIdx.find? (fun (fn, _) => fn.exported && fn.name == name) with
  | none => simp [found] at resolved
  | some item =>
    rcases item with ⟨fn, i⟩
    simp [found] at resolved
    subst index
    exact ⟨fn, List.mem_zipIdx_iff_getElem?.mp (List.mem_of_find?_eq_some found)⟩

/-- Successful artifact validation establishes total returning execution of
    each exported function at every U32 input tuple of its declared arity. -/
theorem checkWasm_sound {wasm : ByteArray} {program : DirectCallSource.Module}
    (accepted : checkWasm wasm program = true) (name : String) (position : Nat)
    (resolved : DirectCallSource.exportIndex program name = some position) :
    ∃ fn, program[position]? = some fn ∧ ∀ args : Env fn.arity.val,
      ∃ value, invoke wasm program name args.toList = some value ∧
        DirectCallSource.invoke program name args.toList = some value := by
  obtain ⟨fn, found⟩ := exportIndex_present program name position resolved
  refine ⟨fn, found, ?_⟩
  intro args
  cases decoded : decodeModule wasm program with
  | none => simp [checkWasm, decoded] at accepted
  | some functions =>
    have checks : program.zipIdx.all (fun (fn, i) => checkPosition program functions fn i) = true := by
      simpa [checkWasm, decoded] using accepted
    have member : (fn, position) ∈ program.zipIdx := List.mem_zipIdx_iff_getElem?.mpr found
    obtain ⟨term, target, source⟩ := checkPosition_agrees program functions fn position
      (List.all_eq_true.mp checks _ member)
    have targetValue := evalWith_map (symbolic_hom args) (arities program) functions position (arguments fn.arity.val)
    have sourceValue := DirectCallSource.evalWith_map (symbolic_hom args) program position (arguments fn.arity.val)
    rw [target, arguments_map] at targetValue
    rw [source, arguments_map] at sourceValue
    refine ⟨term.eval args, ?_, ?_⟩
    · simpa [invoke, decoded, resolved] using targetValue.symm
    · simpa [DirectCallSource.invoke, DirectCallSource.eval, resolved] using sourceValue.symm

def Certificate (source wasm : ByteArray) (program : DirectCallSource.Module) : Prop :=
  (∃ text, DirectCallSource.ModuleSpells program text ∧ source.data.toList = text.toUTF8.data.toList) ∧
  ∀ name position, DirectCallSource.exportIndex program name = some position →
    ∃ fn, program[position]? = some fn ∧ ∀ args : Env fn.arity.val,
      ∃ value, invoke wasm program name args.toList = some value ∧
        DirectCallSource.invoke program name args.toList = some value

theorem accepts_sound {source wasm : ByteArray} {program : DirectCallSource.Module}
    (accepted : accepts source wasm program = true) : Certificate source wasm program := by
  obtain ⟨sourceChecked, wasmChecked⟩ := Bool.and_eq_true_iff.mp accepted
  exact ⟨DirectCallSource.checkModule_sound sourceChecked, checkWasm_sound wasmChecked⟩

end Dewdrop.DirectCallWasm
