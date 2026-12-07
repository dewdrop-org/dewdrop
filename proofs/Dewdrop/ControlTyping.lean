import Dewdrop.ControlTape

/-!
An executable verifier for the scalar control tape. Each block's untrusted
certificate lists the types of its parameters and the registers it needs
from its predecessors. The check follows the instruction order within each
block and verifies each edge after assigning the edge arguments to the
destination parameters. These incoming obligations permit cycles without
assuming that traversal of the CFG terminates.
-/
namespace Dewdrop.ControlTyping

open ControlTape

structure Signature where
  params : List Ty
  result : Ty

abbrev Types := List (Nat × Ty)

structure BlockTypes where
  id : Nat
  params : List Ty
  liveIns : Types

abbrev Certificate := List BlockTypes

def typeAt (types : Types) (id : Nat) : Option Ty :=
  (types.find? (fun pair => pair.1 == id)).map Prod.snd

private def setType (types : Types) (id : Nat) (type : Ty) : Types :=
  (id, type) :: types

def findSpec (certificate : Certificate) (id : Nat) : Option BlockTypes :=
  certificate.find? (fun spec => spec.id == id)

private def binType (operation : BinOp) (left right : Ty) : Option Ty :=
  match left, right, operation with
  | .u32, .u32, .eq | .u32, .u32, .ne | .u32, .u32, .ltU | .u32, .u32, .leU
  | .u32, .u32, .gtU | .u32, .u32, .geU | .bool, .bool, .eq | .bool, .bool, .ne => some .bool
  | .u32, .u32, _ => some .u32
  | _, _, _ => none

def checkInstr (signature : Signature) (types : Types) : Instr → Option Types
  | .param dst index => do
    let type ← signature.params[index]?
    return setType types dst type
  | .const dst value => some (setType types dst value.ty)
  | .bin dst op left right => do
    let lhs ← typeAt types left
    let rhs ← typeAt types right
    let type ← binType op lhs rhs
    return setType types dst type
  | .eqz dst src => do
    let _ ← typeAt types src
    return setType types dst .bool
  | .select dst condition yes no => do
    if typeAt types condition = some .bool then
      let yesType ← typeAt types yes
      if typeAt types no = some yesType then some (setType types dst yesType) else none
    else none
  | .guardZero src => if typeAt types src = some .u32 then some types else none
  | .guardTrue src => if typeAt types src = some .bool then some types else none

def checkBody (signature : Signature) (types : Types) : List Instr → Option Types
  | [] => some types
  | instr :: rest => do
    let next ← checkInstr signature types instr
    checkBody signature next rest

def readTypes (types : Types) : List Nat → Option (List Ty)
  | [] => some []
  | id :: rest => do
    let type ← typeAt types id
    return type :: (← readTypes types rest)

def bindTypes (types : Types) : List Nat → List Ty → Option Types
  | [], [] => some types
  | dst :: params, type :: args => bindTypes (setType types dst type) params args
  | _, _ => none

def blockInput (block : Block) (spec : BlockTypes) : Option Types :=
  bindTypes spec.liveIns block.params spec.params

private def includes (found needed : Types) : Bool :=
  needed.all (fun (id, type) => typeAt found id == some type)

def checkEdge (program : Program) (certificate : Certificate) (types : Types) (edge : Edge) :
    Bool :=
  match findBlock program edge.target, findSpec certificate edge.target, readTypes types edge.args with
  | some dest, some spec, some argTypes =>
    if argTypes != spec.params then false else
      match bindTypes types dest.params argTypes, blockInput dest spec with
      | some found, some needed => includes found needed
      | _, _ => false
  | _, _, _ => false

def checkTerm (signature : Signature) (program : Program) (certificate : Certificate)
    (types : Types) : Term → Bool
  | .jump edge => checkEdge program certificate types edge
  | .branch condition yes no =>
    (typeAt types condition == some .bool) &&
      checkEdge program certificate types yes && checkEdge program certificate types no
  | .ret reg => typeAt types reg == some signature.result
  | .trap _ => true

def checkBlock (signature : Signature) (program : Program) (certificate : Certificate)
    (block : Block) : Bool :=
  match findSpec certificate block.id with
  | none => false
  | some spec =>
    match blockInput block spec with
    | none => false
    | some before =>
      match checkBody signature before block.body with
      | none => false
      | some after => checkTerm signature program certificate after block.terminator

private def definition : Instr → Option Nat
  | .param dst _ | .const dst _ | .bin dst _ _ _ | .eqz dst _ | .select dst _ _ _ => some dst
  | .guardZero _ | .guardTrue _ => none

private def definitions (block : Block) : List Nat :=
  block.params ++ block.body.filterMap definition

def checkEntry (program : Program) (certificate : Certificate) : Bool :=
  match findBlock program program.entry, findSpec certificate program.entry with
  | some block, some spec => block.params.isEmpty && spec.params.isEmpty && spec.liveIns.isEmpty
  | _, _ => false

/-- All block IDs and SSA definitions are unique. Block parameters, unlike
    ordinary operands, receive their values afresh at each entry. -/
def verify (signature : Signature) (program : Program) (certificate : Certificate) : Bool :=
  decide (program.blocks.map (·.id)).Nodup &&
    decide (certificate.map (·.id)).Nodup &&
    decide (program.blocks.flatMap definitions).Nodup &&
    checkEntry program certificate &&
    program.blocks.all (checkBlock signature program certificate)

/-- A dynamic register state contains the values promised by the type
    environment. Other machine registers are irrelevant to the certificate. -/
def RegistersTyped (regs : Registers) (types : Types) : Prop :=
  ∀ id type, typeAt types id = some type →
    ∃ value, lookup regs id = some value ∧ value.ty = type

def ArgsTyped (signature : Signature) (args : List Value) : Prop :=
  args.map Value.ty = signature.params

def StateTyped (program : Program) (certificate : Certificate) (state : State) : Prop :=
  ∃ block spec input,
    findBlock program state.block = some block ∧ findSpec certificate state.block = some spec ∧
      blockInput block spec = some input ∧ RegistersTyped state.regs input

def StepTyped (signature : Signature) (program : Program) (certificate : Certificate) :
    Step → Prop
  | .next state => StateTyped program certificate state
  | .ret value => value.ty = signature.result
  | .trap _ => True
  | .invalid => False

def OutcomeTyped (signature : Signature) : Outcome → Prop
  | .ret value => value.ty = signature.result
  | .trap _ | .timeout => True
  | .invalid => False

private def ResultTyped (post : α → Prop) : Result α → Prop
  | .ok value => post value
  | .trap _ => True
  | .invalid => False

private theorem setTyped {regs : Registers} {types : Types} (typed : RegistersTyped regs types)
    (dst : Nat) (value : Value) :
    RegistersTyped (set regs dst value) (setType types dst value.ty) := by
  intro id type looked
  by_cases dest : dst = id
  · subst id
    have same : value.ty = type := by simpa [typeAt, setType] using looked
    exact ⟨value, lookup_set_same regs dst value, same⟩
  · have before : typeAt types id = some type := by
      simpa [typeAt, setType, dest] using looked
    obtain ⟨other, previous, valueType⟩ := typed id type before
    exact ⟨other, by rwa [lookup_set_other regs dst value id (Ne.symm dest)], valueType⟩

private theorem includes_sound {regs : Registers} {found needed : Types}
    (typed : RegistersTyped regs found) (checked : includes found needed = true) :
    RegistersTyped regs needed := by
  intro id type looked
  obtain ⟨pair, located, sameType⟩ := Option.map_eq_some_iff.mp looked
  have inNeeded := List.mem_of_find?_eq_some located
  have sameId : pair.1 = id := by simpa using List.find?_some located
  have present := (List.all_eq_true.mp checked) pair inNeeded
  change (typeAt found pair.1 == some pair.2) = true at present
  apply typed id type
  simpa [sameId, sameType] using present

private theorem evalBin_typed (op : BinOp) (lhs rhs : Value) (type : Ty)
    (checked : binType op lhs.ty rhs.ty = some type) :
    ResultTyped (fun value => value.ty = type) (evalBin op lhs rhs) := by
  cases lhs <;> cases rhs <;> cases op <;>
    simp [binType, Value.ty] at checked <;>
    simp only [evalBin]
  all_goals first | exact checked | (split <;> first | trivial | exact checked)

private theorem evalInstr_typed (signature : Signature) (args : List Value)
    (argsTyped : ArgsTyped signature args) (regs : Registers) (types after : Types)
    (instr : Instr) (typed : RegistersTyped regs types)
    (checked : checkInstr signature types instr = some after) :
    ResultTyped (fun result => RegistersTyped result after) (evalInstr args regs instr) := by
  cases instr with
  | param dst index =>
    cases param : signature.params[index]? with
    | none => simp [checkInstr, param] at checked
    | some type =>
      have argType : (args[index]?).map Value.ty = some type := by
        rw [← List.getElem?_map, show args.map Value.ty = signature.params from argsTyped]
        exact param
      obtain ⟨value, found, valueType⟩ := Option.map_eq_some_iff.mp argType
      simp [checkInstr, param] at checked
      subst after
      simpa [evalInstr, found, ResultTyped, valueType] using setTyped typed dst value
  | const dst value =>
    simp [checkInstr] at checked
    subst after
    simpa [evalInstr, ResultTyped] using setTyped typed dst value
  | bin dst op left right =>
    cases lhs : typeAt types left with
    | none => simp [checkInstr, lhs] at checked
    | some lhsType =>
      cases rhs : typeAt types right with
      | none => simp [checkInstr, lhs, rhs] at checked
      | some rhsType =>
        cases output : binType op lhsType rhsType with
        | none => simp [checkInstr, lhs, rhs, output] at checked
        | some outputType =>
          simp [checkInstr, lhs, rhs, output] at checked
          subst after
          obtain ⟨leftValue, leftFound, leftType⟩ := typed left lhsType lhs
          obtain ⟨rightValue, rightFound, rightType⟩ := typed right rhsType rhs
          have good := evalBin_typed op leftValue rightValue outputType
            (by simpa [leftType, rightType] using output)
          cases evaluated : evalBin op leftValue rightValue with
          | invalid => simp [evaluated, ResultTyped] at good
          | trap _ => simp [evalInstr, leftFound, rightFound, evaluated, ResultTyped]
          | ok value =>
            have valueType : value.ty = outputType := by simpa [evaluated, ResultTyped] using good
            simpa [evalInstr, leftFound, rightFound, evaluated, ResultTyped, valueType]
              using setTyped typed dst value
  | eqz dst src =>
    cases source : typeAt types src with
    | none => simp [checkInstr, source] at checked
    | some type =>
      simp [checkInstr, source] at checked
      subst after
      obtain ⟨value, found, _⟩ := typed src type source
      cases value with
      | u32 number =>
        simpa [evalInstr, found, ResultTyped, Value.ty] using
          setTyped typed dst (.bool (number == 0))
      | bool bit =>
        simpa [evalInstr, found, ResultTyped, Value.ty] using setTyped typed dst (.bool (!bit))
  | select dst condition yes no =>
    by_cases conditionOk : typeAt types condition = some .bool
    · cases positive : typeAt types yes with
      | none => simp [checkInstr, conditionOk, positive] at checked
      | some type =>
        by_cases negative : typeAt types no = some type
        · simp [checkInstr, conditionOk, positive, negative] at checked
          subst after
          obtain ⟨conditionValue, conditionFound, conditionType⟩ := typed condition .bool conditionOk
          obtain ⟨yesValue, yesFound, yesType⟩ := typed yes type positive
          obtain ⟨noValue, noFound, noType⟩ := typed no type negative
          cases conditionValue with
          | u32 _ => cases conditionType
          | bool bit =>
            cases bit
            · simpa [evalInstr, conditionFound, yesFound, noFound, yesType, noType, ResultTyped]
                using setTyped typed dst noValue
            · simpa [evalInstr, conditionFound, yesFound, noFound, yesType, noType, ResultTyped]
                using setTyped typed dst yesValue
        · simp [checkInstr, conditionOk, positive, negative] at checked
    · simp [checkInstr, conditionOk] at checked
  | guardZero src =>
    by_cases operand : typeAt types src = some .u32
    · simp [checkInstr, operand] at checked
      subst after
      obtain ⟨value, found, kind⟩ := typed src .u32 operand
      cases value with
      | bool _ => cases kind
      | u32 _ => simp [evalInstr, found]; split <;> simp [ResultTyped, typed]
    · simp [checkInstr, operand] at checked
  | guardTrue src =>
    by_cases operand : typeAt types src = some .bool
    · simp [checkInstr, operand] at checked
      subst after
      obtain ⟨value, found, kind⟩ := typed src .bool operand
      cases value with
      | u32 _ => cases kind
      | bool bit => cases bit <;> simp [evalInstr, found, ResultTyped, typed]
    · simp [checkInstr, operand] at checked

private theorem evalBody_typed (signature : Signature) (args : List Value)
    (argsTyped : ArgsTyped signature args) (body : List Instr) (regs : Registers)
    (types after : Types) (typed : RegistersTyped regs types)
    (checked : checkBody signature types body = some after) :
    ResultTyped (fun result => RegistersTyped result after) (evalBody args regs body) := by
  induction body generalizing regs types with
  | nil =>
    simp [checkBody] at checked
    subst after
    simpa [evalBody, ResultTyped] using typed
  | cons instr rest ih =>
    cases checkedInstr : checkInstr signature types instr with
    | none => simp [checkBody, checkedInstr] at checked
    | some next =>
      have good := evalInstr_typed signature args argsTyped regs types next instr typed checkedInstr
      cases ran : evalInstr args regs instr with
      | invalid => simp [ran, ResultTyped] at good
      | trap _ => simp [evalBody, ran, ResultTyped]
      | ok regs' =>
        have stays : RegistersTyped regs' next := by simpa [ran, ResultTyped] using good
        have restChecked : checkBody signature next rest = some after := by
          simpa [checkBody, checkedInstr] using checked
        simpa [evalBody, ran] using ih regs' next stays restChecked

private theorem lookupArgs_typed (types : Types) (regs : Registers) (typed : RegistersTyped regs types)
    (ids : List Nat) (expected : List Ty) (checked : readTypes types ids = some expected) :
    ∃ values, readArgs regs ids = some values ∧ values.map Value.ty = expected := by
  induction ids generalizing expected with
  | nil =>
    simp [readTypes] at checked
    exact ⟨[], by simp [readArgs], checked.symm⟩
  | cons id tail ih =>
    cases headType : typeAt types id with
    | none => simp [readTypes, headType] at checked
    | some type =>
      cases tailTypes : readTypes types tail with
      | none => simp [readTypes, headType, tailTypes] at checked
      | some rest =>
        have same : type :: rest = expected := by simpa [readTypes, headType, tailTypes] using checked
        obtain ⟨value, found, matching⟩ := typed id type headType
        obtain ⟨values, tailRead, valuesTyped⟩ := ih rest tailTypes
        exact ⟨value :: values, by simp [readArgs, found, tailRead], by simp [matching, valuesTyped, same]⟩

private theorem bindParams_typed (params : List Nat) (args : List Value)
    (types after : Types) (regs : Registers) (typed : RegistersTyped regs types)
    (checked : bindTypes types params (args.map Value.ty) = some after) :
    ∃ next, writeParams regs params args = some next ∧ RegistersTyped next after := by
  induction params generalizing regs types args with
  | nil =>
    cases args with
    | nil =>
      simp [bindTypes] at checked
      subst after
      exact ⟨regs, by simp [writeParams], typed⟩
    | cons _ _ => simp [bindTypes] at checked
  | cons dst tail ih =>
    cases args with
    | nil => simp [bindTypes] at checked
    | cons value rest =>
      have more : bindTypes (setType types dst value.ty) tail (rest.map Value.ty) = some after := by
        simpa [bindTypes] using checked
      obtain ⟨next, ran, preserved⟩ :=
        ih rest (setType types dst value.ty) (set regs dst value) (setTyped typed dst value) more
      exact ⟨next, by simpa [writeParams] using ran, preserved⟩

private theorem blockParams_unique {program : Program} {id : Nat} {block : Block}
    (found : findBlock program id = some block)
    (unique : (program.blocks.flatMap definitions).Nodup) : block.params.Nodup := by
  obtain ⟨before, after, located⟩ := List.mem_iff_append.mp (List.mem_of_find?_eq_some found)
  rw [located, List.flatMap_append, List.flatMap_cons] at unique
  have blockUnique := (List.nodup_append.mp (List.nodup_append.mp unique).2.1).1
  exact (List.nodup_append.mp blockUnique).1

private theorem checkEdge_typed (program : Program) (certificate : Certificate)
    (regs : Registers) (types : Types) (edge : Edge)
    (unique : (program.blocks.flatMap definitions).Nodup)
    (typed : RegistersTyped regs types)
    (checked : checkEdge program certificate types edge = true) :
    ∃ next, transfer program regs edge = .next next ∧ StateTyped program certificate next := by
  cases found : findBlock program edge.target with
  | none => simp [checkEdge, found] at checked
  | some destination =>
    cases certified : findSpec certificate edge.target with
    | none => simp [checkEdge, found, certified] at checked
    | some spec =>
      cases passed : readTypes types edge.args with
      | none => simp [checkEdge, found, certified, passed] at checked
      | some argTypes =>
        by_cases correctArgs : argTypes = spec.params
        · subst argTypes
          cases assigned : bindTypes types destination.params spec.params with
          | none => simp [checkEdge, found, certified, passed, assigned] at checked
          | some finalTypes =>
            cases input : blockInput destination spec with
            | none => simp [checkEdge, found, certified, passed, assigned, input] at checked
            | some expected =>
              have compatible : includes finalTypes expected = true := by
                simpa [checkEdge, found, certified, passed, assigned, input] using checked
              obtain ⟨values, read, same⟩ := lookupArgs_typed types regs typed edge.args spec.params passed
              obtain ⟨bound, written, boundTyped⟩ :=
                bindParams_typed destination.params values types finalTypes regs typed (by simpa [same] using assigned)
              have noDuplicates := blockParams_unique found unique
              refine ⟨⟨edge.target, bound⟩, ?_, destination, spec, expected, found, certified, input, ?_⟩
              · simp [transfer, found, read, written, noDuplicates]
              · exact includes_sound boundTyped compatible
        · simp [checkEdge, found, certified, passed, correctArgs] at checked

private theorem evalTerm_typed (signature : Signature) (program : Program) (certificate : Certificate)
    (regs : Registers) (types : Types) (term : Term)
    (unique : (program.blocks.flatMap definitions).Nodup)
    (typed : RegistersTyped regs types)
    (checked : checkTerm signature program certificate types term = true) :
    StepTyped signature program certificate (evalTerm program regs term) := by
  have transferOk (edge : Edge) (edgeOk : checkEdge program certificate types edge = true) :
      StepTyped signature program certificate (transfer program regs edge) := by
    obtain ⟨next, ran, nextTyped⟩ := checkEdge_typed program certificate regs types edge unique typed edgeOk
    rw [ran]
    exact nextTyped
  cases term with
  | jump edge => exact transferOk edge checked
  | branch condition yes no =>
    simp [checkTerm] at checked
    obtain ⟨conditionValue, found, kind⟩ := typed condition .bool checked.1.1
    cases conditionValue with
    | u32 _ => cases kind
    | bool bit =>
      cases bit
      · simpa [evalTerm, found] using transferOk no checked.2
      · simpa [evalTerm, found] using transferOk yes checked.1.2
  | ret id =>
    have returnType : typeAt types id = some signature.result := by simpa [checkTerm] using checked
    obtain ⟨value, found, kind⟩ := typed id signature.result returnType
    simpa [evalTerm, found, StepTyped] using kind
  | trap _ => trivial

theorem verify_entry_typed (signature : Signature) (program : Program)
    (certificate : Certificate) (verified : verify signature program certificate = true) :
    StateTyped program certificate ⟨program.entry, []⟩ := by
  have entry : checkEntry program certificate = true := by
    simp only [verify, Bool.and_eq_true] at verified
    exact verified.1.2
  cases found : findBlock program program.entry with
  | none => simp [checkEntry, found] at entry
  | some block =>
    cases cert : findSpec certificate program.entry with
    | none => simp [checkEntry, found, cert] at entry
    | some spec =>
      simp [checkEntry, found, cert] at entry
      refine ⟨block, spec, [], found, cert, ?_, ?_⟩
      · simp [blockInput, bindTypes, entry.1.1, entry.1.2, entry.2]
      · simp [RegistersTyped, typeAt]

/-- Every verified step either returns the declared type, traps, or reaches
    a state satisfying the checked destination certificate. -/
theorem verify_step_typed (signature : Signature) (program : Program)
    (certificate : Certificate) (args : List Value) (state : State)
    (verified : verify signature program certificate = true)
    (argTypes : ArgsTyped signature args) (typed : StateTyped program certificate state) :
    StepTyped signature program certificate (step program args state) := by
  obtain ⟨block, spec, inp, found, certified, input, regsTyped⟩ := typed
  have blockMember := List.mem_of_find?_eq_some found
  have blockId : block.id = state.block := by simpa using List.find?_some found
  simp only [verify, Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at verified
  have blockCheck := verified.2 block blockMember
  rw [← blockId] at certified
  cases checkedBody : checkBody signature inp block.body with
  | none => simp [checkBlock, certified, input, checkedBody] at blockCheck
  | some after =>
    have termCheck : checkTerm signature program certificate after block.terminator = true := by
      simpa [checkBlock, certified, input, checkedBody] using blockCheck
    have bodyOK := evalBody_typed signature args argTypes block.body state.regs inp after regsTyped checkedBody
    cases ran : evalBody args state.regs block.body with
    | invalid => simp [ran, ResultTyped] at bodyOK
    | trap _ => simp [step, found, ran, StepTyped]
    | ok finished =>
      have finalTypes : RegistersTyped finished after := by simpa [ran, ResultTyped] using bodyOK
      simpa [step, found, ran] using
        evalTerm_typed signature program certificate finished after block.terminator
          verified.1.1.2 finalTypes termCheck

theorem verify_step_not_invalid (signature : Signature) (program : Program)
    (certificate : Certificate) (args : List Value) (state : State)
    (verified : verify signature program certificate = true)
    (argTypes : ArgsTyped signature args) (typed : StateTyped program certificate state) :
    step program args state ≠ .invalid := by
  have outcome := verify_step_typed signature program certificate args state verified argTypes typed
  intro invalid
  rw [invalid] at outcome
  exact outcome

theorem verify_runFuel_typed (signature : Signature) (program : Program)
    (certificate : Certificate) (args : List Value) (fuel : Nat) (state : State)
    (verified : verify signature program certificate = true)
    (argTypes : ArgsTyped signature args) (typed : StateTyped program certificate state) :
    OutcomeTyped signature (runFuel fuel program args state) := by
  induction fuel generalizing state with
  | zero => trivial
  | succ fuel ih =>
    have stepOK := verify_step_typed signature program certificate args state verified argTypes typed
    cases advanced : step program args state with
    | invalid => simp [advanced, StepTyped] at stepOK
    | ret _ => simpa [runFuel, advanced, OutcomeTyped, StepTyped] using stepOK
    | trap _ => simp [runFuel, advanced, OutcomeTyped]
    | next next =>
      have nextOK : StateTyped program certificate next := by simpa [advanced, StepTyped] using stepOK
      simpa [runFuel, advanced] using ih next nextOK

/-- Verification excludes malformed execution at any fuel, including any
    finite prefix of a loop. Exhaustion and language traps are permitted. -/
theorem verify_run_typed (signature : Signature) (program : Program)
    (certificate : Certificate) (args : List Value) (fuel : Nat)
    (verified : verify signature program certificate = true) (argTypes : ArgsTyped signature args) :
    OutcomeTyped signature (run program args fuel) := by
  have typed := verify_entry_typed signature program certificate verified
  have runFromEntry := verify_runFuel_typed signature program certificate args fuel _ verified argTypes typed
  have entry : checkEntry program certificate = true := by
    simp only [verify, Bool.and_eq_true] at verified
    exact verified.1.2
  obtain ⟨block, spec, _, found, certified, _, _⟩ := typed
  have noParams : block.params.isEmpty = true := by
    simp [checkEntry, found, certified] at entry
    simpa using entry.1.1
  simpa [run, found, noParams] using runFromEntry

theorem verify_runner_not_invalid (signature : Signature) (program : Program)
    (certificate : Certificate) (args : List Value) (fuel : Nat)
    (verified : verify signature program certificate = true) (argTypes : ArgsTyped signature args) :
    run program args fuel ≠ .invalid := by
  have typed := verify_run_typed signature program certificate args fuel verified argTypes
  intro invalid
  rw [invalid] at typed
  exact typed

end Dewdrop.ControlTyping
