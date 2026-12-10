import Dewdrop.RecordSource
import Dewdrop.RecordWasm
import Dewdrop.RecordStorage
import Dewdrop.ScalarTapeDump

/-!
Straight-line production SSA for the checked word-record fragment. The
visible rows identify each allocation by its SSA ID, and the subset has
no handle copies or escapes. Object payloads are modeled as distinct
fresh slots with zeroed words, matching `dd_object` for inline storage.
An activation needs enough free scratch slots and releases its local
objects on return. Physical wrapper execution is checked by RecordArtifact.
-/
namespace Dewdrop.RecordSSA

open ScalarSource

inductive Instr where
  | param (dst index : Nat)
  | constant (dst : Nat) (value : UInt32)
  | binary (dst : Nat) (op : Arithmetic) (left right : Nat)
  | alloc (dst : Nat) (name : String) (words : Nat)
  | store (owner value offset : Nat)
  | load (dst owner offset : Nat)

structure Tape where
  code : List Instr
  result : Nat
  returnId : Nat

structure Layout where
  name : String
  words : Nat

def Layout.ofSchema (schema : RecordSource.Schema) : Layout :=
  ⟨schema.name, schema.fields.length⟩

structure Algebra (α : Type) where
  constant : UInt32 → α
  binary : Arithmetic → α → α → α

inductive Cell (α : Type) where
  | word (value : α)
  | object (fields : List α)

abbrev State (α : Type) := Nat → Option (Cell α)

def blank : State α := fun _ => none

def State.set (state : State α) (dst : Nat) (cell : Cell α) : State α :=
  fun id => if id = dst then some cell else state id

def State.fresh (state : State α) (id : Nat) : Bool := id != 0 && (state id).isNone

def State.define (state : State α) (dst : Nat) (cell : Cell α) : Option (State α) :=
  if state.fresh dst then some (state.set dst cell) else none

def State.word (state : State α) (id : Nat) : Option α :=
  match state id with
  | some (.word value) => some value
  | _ => none

def State.object (state : State α) (id : Nat) : Option (List α) :=
  match state id with
  | some (.object fields) => some fields
  | _ => none

def step (ops : Algebra α) (layout : Layout) (args : List α) (s : State α) : Instr → Option (State α)
  | .param dst index => args[index]?.bind (fun value => s.define dst (.word value))
  | .constant dst value => s.define dst (.word (ops.constant value))
  | .binary dst op left right => do
    let lhs ← s.word left
    let rhs ← s.word right
    s.define dst (.word (ops.binary op lhs rhs))
  | .alloc dst name words =>
    if name = layout.name ∧ words = layout.words ∧ 0 < words ∧ words ≤ 8 then
      s.define dst (.object (List.replicate words (ops.constant 0)))
    else none
  | .store owner value offset => do
    let fields ← s.object owner
    let word ← s.word value
    if offset < fields.length then some (s.set owner (.object (fields.set offset word))) else none
  | .load dst owner offset => do
    let fields ← s.object owner
    let word ← fields[offset]?
    s.define dst (.word word)

/-- At an accepted allocation, all initialized words belong to the fresh
object. Previous scalar bindings and prior objects stay unchanged. -/
theorem alloc_zeroed (ops : Algebra α) (layout : Layout) (args : List α) (state : State α)
    (dst : Nat) (positive : 0 < layout.words) (inline : layout.words ≤ 8)
    (fresh : state.fresh dst = true) :
    ∃ allocated, step ops layout args state (.alloc dst layout.name layout.words) = some allocated ∧
      allocated.object dst = some (List.replicate layout.words (ops.constant 0)) ∧
      ∀ id, id ≠ dst → allocated id = state id := by
  refine ⟨state.set dst (.object (List.replicate layout.words (ops.constant 0))), ?_, ?_, ?_⟩
  · simp [step, positive, inline, State.define, fresh]
  · simp [State.object, State.set]
  · intro id other
    simp [State.set, other]

/-- An accepted store updates exactly one word of its allocated object. A
scalar loaded before the store is a copied word and retains its old value. -/
theorem store_update (ops : Algebra α) (layout : Layout) (args : List α) (state : State α)
    (owner value offset : Nat) {fields : List α} {word : α}
    (existsObject : state.object owner = some fields) (existsWord : state.word value = some word)
    (inside : offset < fields.length) :
    ∃ stored, step ops layout args state (.store owner value offset) = some stored ∧
      stored.object owner = some (fields.set offset word) ∧
      (fields.set offset word)[offset]? = some word ∧
      ∀ id, id ≠ owner → stored id = state id := by
  refine ⟨state.set owner (.object (fields.set offset word)), ?_, ?_, ?_, ?_⟩
  · simp [step, existsObject, existsWord, inside]
  · simp [State.object, State.set]
  · exact List.getElem?_set_self inside
  · intro id other
    simp [State.set, other]

theorem load_copies (ops : Algebra α) (layout : Layout) (args : List α) (state : State α)
    (dst owner offset : Nat) {fields : List α} {value : α}
    (object : state.object owner = some fields) (read : fields[offset]? = some value)
    (fresh : state.fresh dst = true) :
    ∃ loaded, step ops layout args state (.load dst owner offset) = some loaded ∧
      loaded.word dst = some value ∧ ∀ id, id ≠ dst → loaded id = state id := by
  refine ⟨state.set dst (.word value), ?_, ?_, ?_⟩
  · simp [step, object, read, State.define, fresh]
  · simp [State.word, State.set]
  · intro id other
    simp [State.set, other]

section Backing

open ReferenceStorage (Memory)
open RecordStorage (loadWord storeWord)

/-- Inline data addresses in the checked context. Slots 0 through 63
reserve 256 words each. Later scratch slots reserve eight words each. -/
def inlineBase (context slot : Nat) : Nat :=
  if slot < 64 then context + 16896 + 1024 * slot else context + 82432 + 32 * (slot - 64)

theorem inline_spans_apart (context : Nat) {left right words : Nat}
    (earlier : left < right) (fits : words ≤ 8) :
    inlineBase context left + 4 * words ≤ inlineBase context right := by
  unfold inlineBase
  by_cases shortLeft : left < 64 <;> by_cases shortRight : right < 64 <;>
    simp only [shortLeft, shortRight, ite_true, ite_false] <;> omega

/-- Logical initialized words correspond to their little-endian physical spans. -/
def Realizes (memory : Memory) (base : Nat) (fields : List UInt32) : Prop :=
  ∀ offset value, fields[offset]? = some value → loadWord memory (base + 4 * offset) = value.toBitVec

def zeroInline (memory : Memory) (base words : Nat) : Memory := fun address =>
  if base ≤ address ∧ address < base + 4 * words then 0 else memory address

/-- A newly allocated record observes zero even when its inline backing
previously held other bytes. `dd_object` clears the initialized interval. -/
theorem zeroInline_realizes (memory : Memory) (base words : Nat) :
    Realizes (zeroInline memory base words) base (List.replicate words (0 : UInt32)) := by
  intro offset value found
  have bound : offset < words := by
    have present := (List.getElem?_eq_some_iff.mp found).choose
    simpa using present
  have valueZero : (0 : UInt32) = value := by simpa [List.getElem?_replicate, bound] using found
  subst value
  have zeroWord : loadWord (fun _ => 0) 0 = (0 : UInt32).toBitVec := rfl
  rw [← zeroWord]
  apply RecordStorage.loadWord_congr
  intro byte inside
  have inObject : base ≤ base + 4 * offset + byte ∧ base + 4 * offset + byte < base + 4 * words := by omega
  simp [zeroInline, inObject]

theorem zeroInline_frame (memory : Memory) (base words address : Nat)
    (outside : address < base ∨ base + 4 * words ≤ address) :
    zeroInline memory base words address = memory address := by
  have other : ¬ (base ≤ address ∧ address < base + 4 * words) := by omega
  simp [zeroInline, other]

/-- Storing a field has the same effect on concrete scratch bytes as
updating the corresponding slot in the SSA object. -/
theorem storeWord_realizes {memory : Memory} {base : Nat} {fields : List UInt32}
    (before : Realizes memory base fields) (offset : Nat) (value : UInt32) :
    Realizes (storeWord memory (base + 4 * offset) value.toBitVec) base (fields.set offset value) := by
  intro index word present
  by_cases same : index = offset
  · subst index
    have inBounds : offset < fields.length := by
      have found := (List.getElem?_eq_some_iff.mp present).choose
      simpa using found
    have isStored : value = word := by simpa [List.getElem?_set_self inBounds] using present
    subst word
    exact RecordStorage.loadWord_storeWord _ _ _
  · rw [List.getElem?_set_ne (Ne.symm same)] at present
    rw [RecordStorage.loadWord_storeWord_other _ _ _ _ (by omega)]
    exact before index word present

end Backing

def steps (ops : Algebra α) (layout : Layout) (args : List α) :
    List Instr → State α → Option (State α)
  | [], s => some s
  | instr :: rest, s => (step ops layout args s instr).bind (steps ops layout args rest)

def finish (tape : Tape) (state : State α) : Option α :=
  if state.fresh tape.returnId then state.word tape.result else none

def run (ops : Algebra α) (layout : Layout) (tape : Tape) (args : List α) : Option α :=
  (steps ops layout args tape.code blank).bind (finish tape)

def Instr.allocates : Instr → Bool
  | .alloc .. => true
  | _ => false

def Tape.scratchSlots (tape : Tape) : Nat := tape.code.countP Instr.allocates

theorem Tape.scratch_prefix_fits (tape : Tape) (prefixCode suffixCode : List Instr)
    (split : tape.code = prefixCode ++ suffixCode) {top : Nat}
    (room : top + tape.scratchSlots ≤ 256) : top + prefixCode.countP Instr.allocates ≤ 256 := by
  simp [Tape.scratchSlots, split, List.countP_append] at room
  omega

theorem Tape.scratch_room_at_alloc (tape : Tape) (prefixCode suffixCode : List Instr)
    (id : Nat) (name : String) (words : Nat)
    (split : tape.code = prefixCode ++ .alloc id name words :: suffixCode) {top : Nat}
    (room : top + tape.scratchSlots ≤ 256) : top + prefixCode.countP Instr.allocates < 256 := by
  simp [Tape.scratchSlots, split, List.countP_append, List.countP_cons, Instr.allocates] at room
  omega

private def Cell.map (f : α → β) : Cell α → Cell β
  | .word value => .word (f value)
  | .object fields => .object (fields.map f)

private def State.map (f : α → β) (s : State α) : State β := fun id => (s id).map (Cell.map f)

private theorem State.set_map (f : α → β) (s : State α) (dst : Nat) (cell : Cell α) :
    State.map f (s.set dst cell) = (State.map f s).set dst (cell.map f) := by
  funext id
  by_cases equal : id = dst <;> simp [State.set, State.map, equal]

private theorem State.fresh_map (f : α → β) (s : State α) (dst : Nat) :
    (State.map f s).fresh dst = s.fresh dst := by
  cases h : s dst <;> simp [State.map, State.fresh, h]

private theorem State.define_map (f : α → β) (s : State α) (dst : Nat) (cell : Cell α) :
    (s.define dst cell).map (State.map f) = (State.map f s).define dst (cell.map f) := by
  simp only [State.define, State.fresh_map]
  split <;> simp [State.set_map]

private theorem State.word_map (f : α → β) (s : State α) (id : Nat) :
    (s.word id).map f = (State.map f s).word id := by
  cases h : s id with
  | none => simp [State.word, State.map, h]
  | some cell => cases cell <;> simp [State.word, State.map, Cell.map, h]

private theorem State.object_map (f : α → β) (s : State α) (id : Nat) :
    (s.object id).map (List.map f) = (State.map f s).object id := by
  cases h : s id with
  | none => simp [State.object, State.map, h]
  | some cell => cases cell <;> simp [State.object, State.map, Cell.map, h]

private structure Hom (a : Algebra α) (b : Algebra β) (f : α → β) : Prop where
  constant (x : UInt32) : f (a.constant x) = b.constant x
  binary (op : Arithmetic) (x y : α) : f (a.binary op x y) = b.binary op (f x) (f y)

private theorem step_map {a : Algebra α} {b : Algebra β} {f : α → β} (hom : Hom a b f)
    (layout : Layout) (args : List α) (s : State α) (instr : Instr) :
    (step a layout args s instr).map (State.map f) = step b layout (args.map f) (State.map f s) instr := by
  cases instr with
  | param dst index =>
    simp only [step, List.getElem?_map]
    cases args[index]? <;> simp [State.define_map, Cell.map]
  | constant dst value => simp [step, State.define_map, Cell.map, hom.constant]
  | binary dst op left right =>
    simp only [step, ← State.word_map]
    cases s.word left <;> cases s.word right <;> simp [State.define_map, Cell.map, hom.binary]
  | alloc dst name words =>
    simp only [step]
    split <;> simp [State.define_map, Cell.map, hom.constant]
  | store owner value offset =>
    simp only [step, ← State.object_map, ← State.word_map]
    cases s.object owner <;> cases s.word value <;>
      simp [Option.bind, State.set_map, Cell.map, List.map_set]
  | load dst owner offset =>
    simp only [step, ← State.object_map]
    cases s.object owner with
    | none => rfl
    | some fields =>
      cases selected : fields[offset]? <;> simp [selected, State.define_map, Cell.map]

private theorem steps_map {a : Algebra α} {b : Algebra β} {f : α → β} (hom : Hom a b f)
    (layout : Layout) (args : List α) (code : List Instr) (s : State α) :
    (steps a layout args code s).map (State.map f) =
      steps b layout (args.map f) code (State.map f s) := by
  induction code generalizing s with
  | nil => rfl
  | cons first rest ih =>
    simp only [steps, ← step_map hom]
    cases step a layout args s first <;> simp [ih]

private theorem finish_map (f : α → β) (tape : Tape) (s : State α) :
    (finish tape s).map f = finish tape (State.map f s) := by
  simp only [finish, State.fresh_map]
  split <;> simp [State.word_map]

private theorem run_map {a : Algebra α} {b : Algebra β} {f : α → β} (hom : Hom a b f)
    (layout : Layout) (tape : Tape) (args : List α) :
    (run a layout tape args).map f = run b layout tape (args.map f) := by
  have initial : State.map f blank = blank := rfl
  simp only [run, ← initial, ← steps_map hom]
  cases steps a layout args tape.code blank <;> simp [finish_map]

open RecordWasm (Expression)

def symbolicAlgebra : Algebra (Expression arity) := ⟨.constant, Expression.binary⟩

def concreteAlgebra : Algebra UInt32 := ⟨id, Arithmetic.eval⟩

def symbolic (layout : Layout) (tape : Tape) (arity : Nat) : Option (Expression arity) :=
  run symbolicAlgebra layout tape ((List.finRange arity).map Expression.argument)

def execute (layout : Layout) (tape : Tape) (args : List UInt32) : Option UInt32 :=
  run concreteAlgebra layout tape args

theorem symbolic_sound (layout : Layout) (tape : Tape) (args : Env arity) :
    (symbolic layout tape arity).map (Expression.eval args) = execute layout tape args.toList := by
  have hom : Hom symbolicAlgebra concreteAlgebra (Expression.eval args) :=
    ⟨fun _ => rfl, fun op _ _ => by cases op <;> rfl⟩
  rw [symbolic, run_map hom, execute]
  congr 1
  apply List.ext_getElem
  · simp
  · intro i hLeft hRight
    simp [Expression.eval]

/-- A symbolic run must type-check each use and rebuild the source's pure
expression from the printed allocations, operations and stored words. -/
def checkBody (function : RecordSource.Function schema) (tape : Tape) : Bool :=
  match Expression.ofScalar (RecordSource.lowerExpr function) with
  | some expected => symbolic (Layout.ofSchema schema) tape function.arity.val == some expected
  | none => false

theorem checkBody_sound (function : RecordSource.Function schema) (tape : Tape)
    (accepted : checkBody function tape = true) (args : Env function.arity.val) :
    execute (Layout.ofSchema schema) tape args.toList = some (RecordSource.eval function args) := by
  cases quoted : Expression.ofScalar (RecordSource.lowerExpr function) with
  | none => simp [checkBody, quoted] at accepted
  | some expression =>
    have translated : symbolic (Layout.ofSchema schema) tape function.arity.val = some expression := by
      simpa [checkBody, quoted] using accepted
    have fromSource := Expression.ofScalar_sound args _ _ quoted
    rw [RecordSource.lowerExpr_sound] at fromSource
    rw [← symbolic_sound _ _ args, translated]
    simpa [Except.toOption, encodeValue] using fromSource.symm

theorem checkBody_runs (function : RecordSource.Function schema) (tape : Tape)
    (accepted : checkBody function tape = true) (args : Env function.arity.val) :
    ∃ state, steps concreteAlgebra (Layout.ofSchema schema) args.toList tape.code blank = some state ∧
      finish tape state = some (RecordSource.eval function args) := by
  have evaluates := checkBody_sound function tape accepted args
  unfold execute run at evaluates
  cases executed : steps concreteAlgebra (Layout.ofSchema schema) args.toList tape.code blank with
  | none => simp [executed] at evaluates
  | some state => exact ⟨state, rfl, by simpa [executed] using evaluates⟩

structure Export where
  name : String
  index : Nat
  tape : Tape

open ScalarTapeDump (Stage renderEnvelopeAt sourceFingerprint arithmeticOpcode valueName)

def renderInstr (instruction : Instr) : String :=
  let row := match instruction with
    | .param dst index => valueName dst ++ " = param " ++ toString index
    | .constant dst value => valueName dst ++ " = u32.const " ++ toString value.toNat
    | .binary dst op left right =>
      valueName dst ++ " = " ++ arithmeticOpcode op ++ " " ++ valueName left ++ ", " ++ valueName right
    | .alloc dst name words => valueName dst ++ " = object.alloc " ++ name ++ " words " ++ toString words
    | .store owner value offset => "object.store " ++ valueName owner ++ ", " ++ valueName value ++ ", offset " ++ toString offset
    | .load dst owner offset =>
      valueName dst ++ " = u32.object.load " ++ valueName owner ++ ", offset " ++ toString offset
  "  " ++ row ++ "\n"

def renderExport (entry : Export) : String :=
  "\nfunc " ++ entry.name ++ ":\n\nblock-0:\n" ++ String.join (entry.tape.code.map renderInstr) ++
    "  return " ++ valueName entry.tape.result ++ " ;; " ++ valueName entry.tape.returnId ++ "\n"

def renderReportWithFingerprint (fingerprint : String) (stage : Stage) (exports : List Export) : String :=
  renderEnvelopeAt stage fingerprint (exports.map fun entry => (entry.name, entry.index)) exports.length ++
    String.join (exports.map renderExport)

def renderReport (source : ByteArray) (stage : Stage) (exports : List Export) : String :=
  renderReportWithFingerprint (sourceFingerprint source) stage exports

def reportMatches (source report : ByteArray) (stage : Stage) (exports : List Export) : Bool :=
  decide ((renderReport source stage exports).toUTF8.data = report.data) &&
    decide ((exports.map Export.index).Nodup)

def checkEntries : List (RecordSource.Function schema) → List Export → Bool
  | [], [] => true
  | fn :: tail, entry :: rest =>
    (entry.name == fn.name.spelling && checkBody fn entry.tape) && checkEntries tail rest
  | _, _ => false

def checkPair (source report : ByteArray) (stage : Stage) (program : RecordSource.Module)
    (exports : List Export) : Bool :=
  RecordSource.checkModule source.data.toList program &&
    (reportMatches source report stage exports && checkEntries program.functions exports)

structure Returned where
  value : UInt32
  scratchTop : Nat
  deriving DecidableEq, Repr

/-- Run the selected tape in one scoped activation. Returning a scalar
releases the activation-local object payloads. The incoming top refers to
the caller's scratch storage and must leave room for all local objects. -/
def invoke (program : RecordSource.Module) (exports : List Export) (position : Nat)
    (args : List UInt32) (scratchTop : Nat) : Option Returned := do
  let fn ← program.functions[position]?
  let entry ← exports[position]?
  if args.length = fn.arity.val ∧ scratchTop + entry.tape.scratchSlots ≤ 256 then
    let value ← execute (Layout.ofSchema program.schema) entry.tape args
    return ⟨value, scratchTop⟩
  else none

private theorem checkedEntry (functions : List (RecordSource.Function schema)) (exports : List Export)
    (accepted : checkEntries functions exports = true) (position : Nat) (fn : RecordSource.Function schema)
    (selected : functions[position]? = some fn) :
    ∃ entry, exports[position]? = some entry ∧ entry.name = fn.name.spelling ∧ checkBody fn entry.tape = true := by
  induction functions generalizing exports position with
  | nil => simp at selected
  | cons first rest ih =>
    cases exports with
    | nil => simp [checkEntries] at accepted
    | cons entry tail =>
      obtain ⟨⟨name, body⟩, following⟩ := Bool.and_eq_true_iff.mp accepted |>.imp Bool.and_eq_true_iff.mp id
      cases position with
      | zero =>
        simp at selected
        subst fn
        exact ⟨entry, rfl, beq_iff_eq.mp name, body⟩
      | succ i => exact ih tail following i selected

theorem checkPair_sound {source report : ByteArray} {stage : Stage} {program : RecordSource.Module}
    {exports : List Export} (accepted : checkPair source report stage program exports = true) :
    (∃ text, RecordSource.ModuleSpells program text ∧ source.data.toList = text.toUTF8.data.toList) ∧
    (renderReport source stage exports).toUTF8.data = report.data ∧
    ∀ position (fn : RecordSource.Function program.schema), program.functions[position]? = some fn →
      ∃ entry, exports[position]? = some entry ∧ entry.name = fn.name.spelling ∧
        ∀ (args : Env fn.arity.val) (scratchTop : Nat), scratchTop + entry.tape.scratchSlots ≤ 256 →
          invoke program exports position args.toList scratchTop = some ⟨RecordSource.eval fn args, scratchTop⟩ := by
  have pieces : RecordSource.checkModule source.data.toList program = true ∧
      ((renderReport source stage exports).toUTF8.data = report.data ∧ (exports.map Export.index).Nodup) ∧
      checkEntries program.functions exports = true := by
    simpa only [checkPair, reportMatches, Bool.and_eq_true, decide_eq_true_eq] using accepted
  refine ⟨RecordSource.checkModule_sound pieces.1, pieces.2.1.1, ?_⟩
  intro position fn selected
  obtain ⟨entry, entryAt, name, body⟩ := checkedEntry _ _ pieces.2.2 _ _ selected
  refine ⟨entry, entryAt, name, ?_⟩
  intro args top room
  simp [invoke, selected, entryAt, room, checkBody_sound fn entry.tape body args]

end Dewdrop.RecordSSA
