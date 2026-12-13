import Std

namespace Dewdrop.ControlTape

/-!
Executable semantics for the visible scalar CFG in `--dump-ir --no-optimize`.
Register and block names are the Nat IDs printed in the dump. Jump arguments
are evaluated in the predecessor environment before any target parameters
are written, matching the block parameters and edge arguments in
`self_host/20_midend/ir_dump.dew`. One step evaluates one block. Backedges use the same
transfer operation as forward jumps, and fuel bounds the number of blocks
evaluated.

The supported fragment has U32 and Bool values, scalar definitions and
guards, and explicit jump, branch, return and trap terminators. Call and
memory instructions, implicit fallthrough, and the conversion from packed
tape rows into this visible CFG have separate semantics. A missing value,
missing block, wrong operand kind or malformed parameter binding gives
`invalid` when the evaluator encounters it.
-/

inductive Ty where
  | u32 | bool
  deriving Repr, DecidableEq

inductive Value where
  | u32 (bits : UInt32)
  | bool (bit : Bool)
  deriving Repr, DecidableEq

def Value.ty : Value → Ty
  | .u32 _ => .u32
  | .bool _ => .bool

abbrev Registers := List (Nat × Value)

def lookup (regs : Registers) (id : Nat) : Option Value :=
  match regs with
  | [] => none
  | (key, value) :: rest => if id = key then some value else lookup rest id

def set (regs : Registers) (id : Nat) (value : Value) : Registers :=
  (id, value) :: regs.filter (fun entry => entry.1 != id)

inductive BinOp where
  | add | sub | mul | divU | remU | and | or | xor | shl | shrU
  | eq | ne | ltU | leU | gtU | geU
  deriving Repr, DecidableEq

inductive Instr where
  | param (dst index : Nat)
  | const (dst : Nat) (value : Value)
  | bin (dst : Nat) (op : BinOp) (left right : Nat)
  | eqz (dst source : Nat)
  | select (dst cond yes no : Nat)
  | guardZero (src : Nat)
  | guardTrue (src : Nat)
  deriving Repr, DecidableEq

structure Edge where
  target : Nat
  args : List Nat
  deriving Repr, DecidableEq

inductive Term where
  | jump (edge : Edge)
  | branch (cond : Nat) (yes no : Edge)
  | ret (value : Nat)
  | trap (reason : Nat)
  deriving Repr, DecidableEq

structure Block where
  id : Nat
  params : List Nat
  body : List Instr
  terminator : Term
  deriving Repr, DecidableEq

structure Program where
  entry : Nat
  blocks : List Block
  deriving Repr, DecidableEq

structure State where
  block : Nat
  regs : Registers
  deriving Repr, DecidableEq

inductive Result (α : Type) where
  | ok (value : α)
  | trap (reason : Nat)
  | invalid
  deriving Repr, DecidableEq

def Result.bind (result : Result α) (next : α → Result β) : Result β :=
  match result with
  | .ok value => next value
  | .trap reason => .trap reason
  | .invalid => .invalid

@[simp] theorem Result.bind_ok (value : α) (next : α → Result β) :
    (Result.ok value).bind next = next value := rfl

@[simp] theorem Result.bind_trap (reason : Nat) (next : α → Result β) :
    (Result.trap reason).bind next = .trap reason := rfl

@[simp] theorem Result.bind_invalid (next : α → Result β) :
    Result.invalid.bind next = .invalid := rfl

inductive Step where
  | next (state : State)
  | ret (value : Value)
  | trap (reason : Nat)
  | invalid
  deriving Repr, DecidableEq

inductive Outcome where
  | ret (value : Value)
  | trap (reason : Nat)
  | invalid
  | timeout
  deriving Repr, DecidableEq

def evalBin (op : BinOp) (left right : Value) : Result Value :=
  match left, right with
  | .u32 a, .u32 b =>
    match op with
    | .add => .ok (.u32 (a + b))
    | .sub => .ok (.u32 (a - b))
    | .mul => .ok (.u32 (a * b))
    | .divU => if b = 0 then .trap 0 else .ok (.u32 (a / b))
    | .remU => if b = 0 then .trap 0 else .ok (.u32 (a % b))
    | .and => .ok (.u32 (a &&& b))
    | .or => .ok (.u32 (a ||| b))
    | .xor => .ok (.u32 (a ^^^ b))
    | .shl => .ok (.u32 (a <<< (b &&& 31)))
    | .shrU => .ok (.u32 (a >>> (b &&& 31)))
    | .eq => .ok (.bool (a == b))
    | .ne => .ok (.bool (a != b))
    | .ltU => .ok (.bool (decide (a < b)))
    | .leU => .ok (.bool (decide (a ≤ b)))
    | .gtU => .ok (.bool (decide (b < a)))
    | .geU => .ok (.bool (decide (b ≤ a)))
  | .bool a, .bool b =>
    match op with
    | .eq => .ok (.bool (a == b))
    | .ne => .ok (.bool (a != b))
    | _ => .invalid
  | _, _ => .invalid

def evalInstr (args : List Value) (regs : Registers) (instr : Instr) : Result Registers :=
  match instr with
  | .param dst index =>
    match args[index]? with
    | some value => .ok (set regs dst value)
    | none => .invalid
  | .const dst value => .ok (set regs dst value)
  | .bin dst op left right =>
    match lookup regs left, lookup regs right with
    | some a, some b => (evalBin op a b).bind (fun value => .ok (set regs dst value))
    | _, _ => .invalid
  | .eqz dst source =>
    match lookup regs source with
    | some (.u32 bits) => .ok (set regs dst (.bool (bits == 0)))
    | some (.bool bit) => .ok (set regs dst (.bool (!bit)))
    | none => .invalid
  | .select dst cond yes no =>
    match lookup regs cond, lookup regs yes, lookup regs no with
    | some (.bool condition), some a, some b =>
      if a.ty = b.ty then .ok (set regs dst (if condition then a else b)) else .invalid
    | _, _, _ => .invalid
  | .guardZero src =>
    match lookup regs src with
    | some (.u32 bits) => if bits = 0 then .trap 0 else .ok regs
    | _ => .invalid
  | .guardTrue src =>
    match lookup regs src with
    | some (.bool true) => .ok regs
    | some (.bool false) => .trap 4
    | _ => .invalid

def evalBody (args : List Value) (regs : Registers) : List Instr → Result Registers
  | [] => .ok regs
  | instr :: rest => (evalInstr args regs instr).bind (fun next => evalBody args next rest)

def findBlock (program : Program) (id : Nat) : Option Block :=
  program.blocks.find? (fun block => block.id == id)

def readArgs (regs : Registers) : List Nat → Option (List Value)
  | [] => some []
  | id :: rest => do
    let value ← lookup regs id
    let values ← readArgs regs rest
    pure (value :: values)

def writeParams (regs : Registers) (params : List Nat) (values : List Value) : Option Registers :=
  match params, values with
  | [], [] => some regs
  | id :: params, value :: values => writeParams (set regs id value) params values
  | _, _ => none

def transfer (program : Program) (regs : Registers) (edge : Edge) : Step :=
  match findBlock program edge.target, readArgs regs edge.args with
  | some target, some values =>
    if target.params.Nodup then
      match writeParams regs target.params values with
      | some bound => .next ⟨edge.target, bound⟩
      | none => .invalid
    else .invalid
  | _, _ => .invalid

def evalTerm (program : Program) (regs : Registers) (term : Term) : Step :=
  match term with
  | .jump edge => transfer program regs edge
  | .branch cond yes no =>
    match lookup regs cond with
    | some (.bool bit) => transfer program regs (if bit then yes else no)
    | _ => .invalid
  | .ret id =>
    match lookup regs id with
    | some value => .ret value
    | none => .invalid
  | .trap reason => .trap reason

def step (program : Program) (args : List Value) (state : State) : Step :=
  match findBlock program state.block with
  | none => .invalid
  | some block =>
    match evalBody args state.regs block.body with
    | .ok regs => evalTerm program regs block.terminator
    | .trap reason => .trap reason
    | .invalid => .invalid

def runFuel : Nat → Program → List Value → State → Outcome
  | 0, _, _, _ => .timeout
  | fuel + 1, program, args, state =>
    match step program args state with
    | .next next => runFuel fuel program args next
    | .ret value => .ret value
    | .trap reason => .trap reason
    | .invalid => .invalid

def run (program : Program) (args : List Value) (fuel : Nat) : Outcome :=
  match findBlock program program.entry with
  | some block =>
    if block.params.isEmpty then runFuel fuel program args ⟨program.entry, []⟩ else .invalid
  | none => .invalid

private theorem lookup_filter_other (regs : Registers) (removed id : Nat) (other : id ≠ removed) :
    lookup (regs.filter (fun pair => pair.1 != removed)) id = lookup regs id := by
  induction regs with
  | nil => rfl
  | cons pair rest ih =>
    obtain ⟨key, value⟩ := pair
    by_cases same : key = removed
    · simp [same, lookup, other, ih]
    · simp [same, lookup, ih]

@[simp] theorem lookup_set_same (regs : Registers) (id : Nat) (value : Value) :
    lookup (set regs id value) id = some value := by simp [set, lookup]

theorem lookup_set_other (regs : Registers) (dst : Nat) (value : Value) (id : Nat)
    (other : id ≠ dst) : lookup (set regs dst value) id = lookup regs id := by
  simpa [set, lookup, other] using lookup_filter_other regs dst id other

theorem lookup_set (regs : Registers) (dst : Nat) (value : Value) (id : Nat) :
    lookup (set regs dst value) id = (if id = dst then some value else lookup regs id) := by
  by_cases same : id = dst
  · subst id
    simp
  · simp [same, lookup_set_other regs dst value id same]

@[simp] theorem Result.bind_assoc (result : Result α) (first : α → Result β)
    (second : β → Result γ) :
    (result.bind first).bind second = result.bind (fun value => (first value).bind second) := by
  cases result <;> rfl

theorem evalBody_append (args : List Value) (regs : Registers) (body tail : List Instr) :
    evalBody args regs (body ++ tail) = (evalBody args regs body).bind (fun next => evalBody args next tail) := by
  induction body generalizing regs with
  | nil => rfl
  | cons instr body ih =>
    simp only [List.cons_append, evalBody, Result.bind_assoc]
    cases evalInstr args regs instr <;> simp [ih]

theorem readArgs_lookup_at {regs : Registers} {ids : List Nat} {values : List Value}
    (read : readArgs regs ids = some values) {index source : Nat}
    (sourceAt : ids[index]? = some source) : values[index]? = lookup regs source := by
  induction ids generalizing values index with
  | nil => simp at sourceAt
  | cons head rest ih =>
    cases first : lookup regs head with
    | none => simp [readArgs, first] at read
    | some value =>
      cases tail : readArgs regs rest with
      | none => simp [readArgs, first, tail] at read
      | some remaining =>
        have result : value :: remaining = values := by simpa [readArgs, first, tail] using read
        subst values
        cases index with
        | zero => simpa using first.symm.trans (congrArg (lookup regs) (by simpa using sourceAt))
        | succ index => exact ih tail (by simpa using sourceAt)

theorem writeParams_preserves_other {regs out : Registers} {params : List Nat} {values : List Value}
    (written : writeParams regs params values = some out) {id : Nat} (outside : id ∉ params) :
    lookup out id = lookup regs id := by
  induction params generalizing regs values with
  | nil =>
    cases values <;> simp [writeParams] at written
    subst out
    rfl
  | cons head params ih =>
    cases values with
    | nil => simp [writeParams] at written
    | cons value values =>
      have remain := ih written (fun mem => outside (List.mem_cons_of_mem _ mem))
      rw [remain]
      exact lookup_set_other _ _ _ _ (fun eq => outside (List.mem_cons.mpr (.inl eq)))

theorem writeParams_lookup_of_pair {regs out : Registers} {params : List Nat} {values : List Value}
    (written : writeParams regs params values = some out) (distinct : params.Nodup)
    {id : Nat} {value : Value} (paired : (id, value) ∈ List.zip params values) :
    lookup out id = some value := by
  induction params generalizing regs values with
  | nil => simp at paired
  | cons head params ih =>
    cases values with
    | nil => simp at paired
    | cons first remaining =>
      have nodup := List.nodup_cons.mp distinct
      rcases List.mem_cons.mp paired with current | tail
      · obtain ⟨rfl, rfl⟩ := Prod.mk.inj current
        have headWritten : writeParams (set regs id value) params remaining = some out := written
        rw [writeParams_preserves_other headWritten nodup.1]
        exact lookup_set_same _ _ _
      · exact ih written nodup.2 tail

private theorem transfer_bindings {program : Program} {regs : Registers} {edge : Edge}
    {target : Block} {out : State} (found : findBlock program edge.target = some target)
    (transferred : transfer program regs edge = .next out) :
    ∃ values, readArgs regs edge.args = some values ∧ target.params.Nodup ∧
      writeParams regs target.params values = some out.regs ∧ out.block = edge.target := by
  unfold transfer at transferred
  rw [found] at transferred
  cases read : readArgs regs edge.args with
  | none => simp [read] at transferred
  | some values =>
    by_cases distinct : target.params.Nodup
    · cases written : writeParams regs target.params values with
      | none => simp [read, distinct, written] at transferred
      | some bound =>
        have result : State.mk edge.target bound = out := by simpa [read, distinct, written] using transferred
        subst out
        exact ⟨values, rfl, distinct, written, rfl⟩
    · simp [read, distinct] at transferred

/-- A taken edge delivers the source register from the predecessor at the
    same argument index. Sources may name target registers, so this also
    covers a swap and a loop that updates several parameters at once. -/
theorem transfer_simultaneous {program : Program} {regs : Registers} {edge : Edge}
    {target : Block} {out : State} {index param source : Nat}
    (found : findBlock program edge.target = some target)
    (transferred : transfer program regs edge = .next out)
    (parameterAt : target.params[index]? = some param) (argumentAt : edge.args[index]? = some source) :
    lookup out.regs param = lookup regs source := by
  obtain ⟨values, read, distinct, written, _⟩ := transfer_bindings found transferred
  have sourceRead := readArgs_lookup_at read argumentAt
  cases actual : values[index]? with
  | none =>
    have wrong : lookup regs source = none := sourceRead.symm.trans actual
    have sourcesPresent : ∀ ids {values}, readArgs regs ids = some values →
        ∀ id ∈ ids, ∃ v, lookup regs id = some v := by
      intro ids
      induction ids with
      | nil => simp
      | cons first rest ih =>
        intro values read id occurs
        cases stored : lookup regs first with
        | none => simp [readArgs, stored] at read
        | some value =>
          cases tail : readArgs regs rest with
          | none => simp [readArgs, stored, tail] at read
          | some remaining =>
            rcases List.mem_cons.mp occurs with rfl | after
            · exact ⟨value, stored⟩
            · exact ih tail id after
    obtain ⟨value, present⟩ := sourcesPresent edge.args read source (List.mem_of_getElem? argumentAt)
    rw [present] at wrong
    contradiction
  | some value =>
    have zipped : (target.params.zip values)[index]? = some (param, value) :=
      List.getElem?_zip_eq_some.mpr ⟨parameterAt, actual⟩
    rw [writeParams_lookup_of_pair written distinct (List.mem_of_getElem? zipped)]
    exact actual.symm.trans sourceRead

theorem transfer_preserves_other {program : Program} {regs : Registers} {edge : Edge}
    {target : Block} {out : State} {id : Nat}
    (found : findBlock program edge.target = some target)
    (transferred : transfer program regs edge = .next out)
    (outside : id ∉ target.params) : lookup out.regs id = lookup regs id := by
  obtain ⟨_, _, _, written, _⟩ := transfer_bindings found transferred
  exact writeParams_preserves_other written outside

def Step.finished : Step → Option Outcome
  | .next _ => none
  | .ret value => some (.ret value)
  | .trap reason => some (.trap reason)
  | .invalid => some .invalid

/-- A finite execution to a return, trap or invalid state. A timeout is an
    outcome of the fuelled evaluator, never a terminal CFG step. -/
inductive Finishes (program : Program) (args : List Value) : State → Outcome → Prop where
  | last {state outcome} : (step program args state).finished = some outcome →
      Finishes program args state outcome
  | next {state target outcome} : step program args state = .next target →
      Finishes program args target outcome → Finishes program args state outcome

theorem runFuel_stable {program : Program} {args : List Value} {state : State}
    {fuel more : Nat} {outcome : Outcome} (finished : runFuel fuel program args state = outcome)
    (terminal : outcome ≠ .timeout) (enough : fuel ≤ more) :
    runFuel more program args state = outcome := by
  induction fuel generalizing state more with
  | zero => exact (terminal finished.symm).elim
  | succ fuel ih =>
    cases more with
    | zero => omega
    | succ more =>
      cases first : step program args state with
      | next target =>
        simp only [runFuel, first] at finished ⊢
        exact ih finished (Nat.le_of_succ_le_succ enough)
      | ret value => simpa [runFuel, first] using finished
      | trap reason => simpa [runFuel, first] using finished
      | invalid => simpa [runFuel, first] using finished

theorem finishes_iff_runFuel {program : Program} {args : List Value} {state : State} {outcome : Outcome} :
    Finishes program args state outcome ↔
      ∃ fuel, runFuel fuel program args state = outcome ∧ outcome ≠ .timeout := by
  constructor
  · intro finished
    induction finished with
    | @last state outcome terminal =>
      cases first : step program args state <;>
        simp only [first, Step.finished, Option.some.injEq, reduceCtorEq] at terminal
      all_goals subst outcome; exact ⟨1, by simp [runFuel, first], by intro wrong; cases wrong⟩
    | @next state target outcome transition _ ih =>
      obtain ⟨fuel, completed, terminal⟩ := ih
      exact ⟨fuel + 1, by simpa [runFuel, transition] using completed, terminal⟩
  · rintro ⟨fuel, completed, terminal⟩
    induction fuel generalizing state with
    | zero => exact (terminal completed.symm).elim
    | succ fuel ih =>
      cases first : step program args state with
      | next target => exact .next first (ih (by simpa only [runFuel, first] using completed))
      | ret value => exact .last (by simpa [runFuel, first, Step.finished] using completed)
      | trap reason => exact .last (by simpa [runFuel, first, Step.finished] using completed)
      | invalid => exact .last (by simpa [runFuel, first, Step.finished] using completed)

/-- Two finite evaluations starting at the same register state agree even
    when derived using different fuel bounds or traversing backedges. -/
theorem Finishes.deterministic {program : Program} {args : List Value} {state : State}
    {first second : Outcome} (left : Finishes program args state first)
    (right : Finishes program args state second) : first = second := by
  obtain ⟨leftFuel, leftResult, leftTerminal⟩ := finishes_iff_runFuel.mp left
  obtain ⟨rightFuel, rightResult, rightTerminal⟩ := finishes_iff_runFuel.mp right
  exact (runFuel_stable leftResult leftTerminal (Nat.le_max_left leftFuel rightFuel)).symm.trans
    (runFuel_stable rightResult rightTerminal (Nat.le_max_right leftFuel rightFuel))

end Dewdrop.ControlTape
