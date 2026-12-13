import Dewdrop.ControlTyping

/-!
Dead scalar definitions on the visible control tape. Dewdrop roots liveness
at observable control and effects in `self_host/10_frontend/scalar_tape.dew`'s
`prune_dead_values`. Its dump performs a further root walk in
`self_host/20_midend/ir_dump.dew`, keeping guards and printing parameter rows.

This pass checks a supplied set of demanded register IDs. Every operand of
every retained instruction, edge, branch, or return must be demanded. It
keeps labels, edge arguments, parameters, and terminators. It can remove a
dead divide or remainder after a successful zero guard in the same block,
provided no intervening assignment overwrites the divisor. It models the
visible scalar rule, with no packed-row relocation or edge-parameter
elimination.
-/
namespace Dewdrop.ControlDCE

open ControlTape ControlTyping

def reads : Instr → List Nat
  | .param _ _ | .const _ _ => []
  | .bin _ _ lhs rhs => [lhs, rhs]
  | .eqz _ src | .guardZero src | .guardTrue src => [src]
  | .select _ condition yes no => [condition, yes, no]

def terminatorReads : Term → List Nat
  | .jump edge => edge.args
  | .branch condition yes no => condition :: (yes.args ++ no.args)
  | .ret id => [id]
  | .trap _ => []

private def destination : Instr → Option Nat
  | .param dst _ | .const dst _ | .bin dst _ _ _ | .eqz dst _ | .select dst _ _ _ => some dst
  | .guardZero _ | .guardTrue _ => none

private def refineNonzero (nonzero : List Nat) (instr : Instr) : List Nat :=
  match instr with
  | .guardZero source => source :: nonzero
  | _ => match destination instr with
    | some dst => nonzero.filter (· != dst)
    | none => nonzero

private def removable (nonzero : List Nat) : Instr → Option Nat
  | .const dst _ | .eqz dst _ | .select dst _ _ _ => some dst
  | .bin dst .divU _ divisor | .bin dst .remU _ divisor =>
    if nonzero.contains divisor then some dst else none
  | .bin dst _ _ _ => some dst
  | .param _ _ | .guardZero _ | .guardTrue _ => none

private def retain (demanded nonzero : List Nat) (instr : Instr) : Bool :=
  match removable nonzero instr with
  | none => true
  | some dst => demanded.contains dst

def optimizeBody (demanded nonzero : List Nat) : List Instr → List Instr
  | [] => []
  | instr :: tail =>
    let rest := optimizeBody demanded (refineNonzero nonzero instr) tail
    if retain demanded nonzero instr then instr :: rest else rest

def optimizeBlock (demanded : List Nat) (block : Block) : Block :=
  { block with body := optimizeBody demanded [] block.body }

def optimize (program : Program) (demanded : List Nat) : Program :=
  { program with blocks := program.blocks.map (optimizeBlock demanded) }

def blockReads (block : Block) : List Nat :=
  block.body.flatMap reads ++ terminatorReads block.terminator

def allReads (program : Program) : List Nat :=
  program.blocks.flatMap blockReads

/-- An untrusted root-liveness computation may propose any demand set.
    Check that all reads remaining after deletion are present in it. -/
def verifyDemand (program : Program) (demanded : List Nat) : Bool :=
  (allReads (optimize program demanded)).all demanded.contains

/-- A conservative choice that removes unused results without needing
    a separate liveness analysis. Supplying a smaller checked demand set
    can remove chains of dependent dead definitions. -/
def eliminateUnused (program : Program) : Program := optimize program (allReads program)

private def Covers (demanded inputs : List Nat) : Prop :=
  ∀ id ∈ inputs, id ∈ demanded

private def Agree (demanded : List Nat) (before after : Registers) : Prop :=
  ∀ id ∈ demanded, lookup before id = lookup after id

private def Nonzero (known : List Nat) (regs : Registers) : Prop :=
  ∀ id ∈ known, ∃ number, lookup regs id = some (.u32 number) ∧ number ≠ 0

private def Related (rel : α → β → Prop) : Result α → Result β → Prop
  | .ok left, .ok right => rel left right
  | .trap left, .trap right => left = right
  | .invalid, .invalid => True
  | _, _ => False

private theorem findBlock_optimize (program : Program) (demanded : List Nat) (id : Nat) :
    findBlock (optimize program demanded) id = (findBlock program id).map (optimizeBlock demanded) := by
  simp only [findBlock, optimize, List.find?_map]
  rfl

private theorem block_covered (program : Program) (demanded : List Nat) (block : Block)
    (member : block ∈ program.blocks) (verified : verifyDemand program demanded = true) :
    Covers demanded (blockReads (optimizeBlock demanded block)) := by
  intro id read
  have belongs : id ∈ allReads (optimize program demanded) := by
    apply List.mem_flatMap.mpr
    exact ⟨optimizeBlock demanded block, List.mem_map.mpr ⟨block, member, rfl⟩, read⟩
  simpa using (List.all_eq_true.mp verified) id belongs

private theorem optimizeBody_sublist (demanded nonzero : List Nat) (body : List Instr) :
    List.Sublist (optimizeBody demanded nonzero body) body := by
  induction body generalizing nonzero with
  | nil => exact .slnil
  | cons instr tail ih =>
    rw [optimizeBody]
    split
    · exact (ih _).cons_cons instr
    · exact (ih _).cons instr

theorem allReads_certifies_unused (program : Program) :
    verifyDemand program (allReads program) = true := by
  simp only [verifyDemand, List.all_eq_true, List.contains_iff_mem, allReads, optimize,
    List.mem_flatMap, List.mem_map, blockReads, List.mem_append, optimizeBlock]
  rintro id ⟨_, ⟨orig, horig, rfl⟩, ⟨instr, hinstr, hread⟩ | hterm⟩
  · exact ⟨orig, horig, Or.inl ⟨instr, (optimizeBody_sublist _ _ _).subset hinstr, hread⟩⟩
  · exact ⟨orig, horig, Or.inr hterm⟩

private theorem agree_set (demanded : List Nat) (before after : Registers) (dst : Nat)
    (value : Value) (agree : Agree demanded before after) :
    Agree demanded (set before dst value) (set after dst value) := by
  intro id live
  simp [lookup_set, agree id live]

private theorem agree_omit (demanded : List Nat) (before after : Registers) (dst : Nat)
    (value : Value) (dead : dst ∉ demanded) (agree : Agree demanded before after) :
    Agree demanded (set before dst value) after := fun id live => by
  rw [lookup_set_other before dst value id (fun h => dead (h ▸ live))]
  exact agree id live

private def Writes (before after : Registers) : Option Nat → Prop
  | none => after = before
  | some id => ∃ value, after = set before id value

private theorem evalInstr_writes (args : List Value) (regs out : Registers) (instr : Instr)
    (ran : evalInstr args regs instr = .ok out) : Writes regs out (destination instr) := by
  cases instr <;> simp only [evalInstr, destination, Writes] at ran ⊢
  case bin op _ _ =>
    split at ran
    · rename_i a b _ _
      cases h : evalBin op a b <;> simp_all <;> exact ⟨_, ran.symm⟩
    · cases ran
  all_goals repeat (split at ran)
  all_goals simp_all
  all_goals exact ⟨_, ran.symm⟩

private theorem nonzeroAfter_sound (args : List Value) (regs out : Registers)
    (known : List Nat) (instr : Instr) (holds : Nonzero known regs)
    (ran : evalInstr args regs instr = .ok out) :
    Nonzero (refineNonzero known instr) out := by
  have effect := evalInstr_writes args regs out instr ran
  if h : ∃ src, instr = .guardZero src then
    obtain ⟨src, rfl⟩ := h
    have : out = regs := effect
    subst out
    intro id member
    rcases List.mem_cons.mp member with rfl | prev
    · simp only [evalInstr] at ran
      split at ran
      · split at ran
        · cases ran
        · exact ⟨_, ‹_›, ‹_›⟩
      · cases ran
    · exact holds id prev
  else
    have update : refineNonzero known instr = match destination instr with
        | some dst => known.filter (· != dst) | none => known := by
      cases instr <;> simp_all [refineNonzero]
    rw [update]
    cases written : destination instr with
    | none => exact (by simpa [written, Writes] using effect : out = regs) ▸ holds
    | some dst =>
      obtain ⟨value, rfl⟩ : ∃ value, out = set regs dst value := by simpa [written, Writes] using effect
      intro id member
      have ⟨hmem, hne⟩ : id ∈ known ∧ id ≠ dst := by simpa using member
      simpa [lookup_set_other regs dst value id hne] using holds id hmem

private theorem evalBin_ne_trap (operation : BinOp) (left right : Value)
    (safe : ∀ bits, right = .u32 bits → (operation = .divU ∨ operation = .remU) → bits ≠ 0)
    (reason : Nat) : evalBin operation left right ≠ .trap reason := by
  cases left <;> cases right <;> cases operation <;> simp_all [evalBin]

private theorem removable_writes {known : List Nat} {instr : Instr} {dst : Nat}
    (removed : removable known instr = some dst) : destination instr = some dst := by
  cases instr <;> simp [removable, destination] at removed ⊢ <;> try exact removed
  case bin op =>
    cases op <;> try exact removed
    all_goals split at removed <;> simp_all

private theorem removable_ne_trap (args : List Value) (regs : Registers) (instr : Instr)
    (known : List Nat) (holds : Nonzero known regs) {dst : Nat}
    (removed : removable known instr = some dst) (reason : Nat) :
    evalInstr args regs instr ≠ .trap reason := by
  cases instr with
  | param | guardZero | guardTrue => simp [removable] at removed
  | const => simp [evalInstr]
  | eqz | select =>
    simp only [evalInstr]
    repeat (split <;> try simp)
  | bin _ op _ rhs =>
    simp only [evalInstr]
    split
    · rename_i a b _ rightFound
      have safe bits (rhsValue : b = .u32 bits) (chk : op = .divU ∨ op = .remU) : bits ≠ 0 := by
        have checked : rhs ∈ known := by
          rcases chk with rfl | rfl <;> simp [removable] at removed <;> exact removed.1
        obtain ⟨number, found, nonzero⟩ := holds rhs checked
        rw [rightFound, rhsValue] at found
        exact (by simpa using found : bits = number) ▸ nonzero
      cases h : evalBin op a b with
      | ok _ | invalid => simp
      | trap err => exact absurd h (evalBin_ne_trap op a b safe err)
    · simp

private theorem omitted_target (demanded known : List Nat) (instr : Instr)
    (omitted : retain demanded known instr = false) :
    ∃ dst, removable known instr = some dst ∧ dst ∉ demanded := by
  cases removed : removable known instr with
  | none => simp [retain, removed] at omitted
  | some dst => exact ⟨dst, rfl, by simpa [retain, removed] using omitted⟩

private theorem evalInstr_agrees (demanded : List Nat) (args : List Value)
    (before after : Registers) (instr : Instr)
    (agree : Agree demanded before after) (covered : Covers demanded (reads instr)) :
    Related (Agree demanded) (evalInstr args before instr) (evalInstr args after instr) := by
  have readsEq : ∀ id ∈ reads instr, lookup after id = lookup before id :=
    fun id input => (agree id (covered id input)).symm
  cases instr with
  | param dst index =>
    simp only [evalInstr]
    cases args[index]? with
    | none => trivial
    | some v => exact agree_set demanded before after dst v agree
  | const dst value => exact agree_set demanded before after dst value agree
  | bin dst op left right =>
    simp only [evalInstr, readsEq left (by simp [reads]), readsEq right (by simp [reads])]
    split
    · cases evalBin op _ _ with
      | invalid | trap _ => trivial
      | ok v => exact agree_set demanded before after dst v agree
    · trivial
  | eqz dst src =>
    simp only [evalInstr, readsEq src (by simp [reads])]
    split <;> first | trivial | exact agree_set demanded before after dst _ agree
  | select dst cond yes no =>
    simp only [evalInstr, readsEq cond (by simp [reads]), readsEq yes (by simp [reads]),
      readsEq no (by simp [reads])]
    split
    · split <;> first | trivial | exact agree_set demanded before after dst _ agree
    · trivial
  | guardZero src =>
    simp only [evalInstr, readsEq src (by simp [reads])]
    split
    · split <;> first | trivial | exact agree
    · trivial
  | guardTrue src =>
    simp only [evalInstr, readsEq src (by simp [reads])]
    split <;> first | exact agree | trivial

private theorem evalBody_agrees (demanded : List Nat) (args : List Value) (body : List Instr)
    (known : List Nat) (before after : Registers) (agree : Agree demanded before after)
    (nonzero : Nonzero known before)
    (covered : Covers demanded ((optimizeBody demanded known body).flatMap reads))
    (valid : evalBody args before body ≠ .invalid) :
    Related (Agree demanded) (evalBody args before body)
      (evalBody args after (optimizeBody demanded known body)) := by
  induction body generalizing known before after with
  | nil => exact agree
  | cons instr rest ih =>
    cases kept : retain demanded known instr with
    | false =>
      simp only [optimizeBody, kept, Bool.false_eq_true, ↓reduceIte] at covered ⊢
      obtain ⟨dst, removableAt, unused⟩ := omitted_target demanded known instr kept
      cases ran : evalInstr args before instr with
      | invalid => simp [evalBody, ran] at valid
      | trap reason => exact absurd ran (removable_ne_trap args before instr known nonzero removableAt reason)
      | ok next =>
        have write := evalInstr_writes args before next instr ran
        rw [removable_writes removableAt] at write
        obtain ⟨value, rfl⟩ := write
        simpa [evalBody, ran] using ih _ _ _ (agree_omit demanded before after dst value unused agree)
          (nonzeroAfter_sound args before _ known instr nonzero ran) covered
          (by simpa [evalBody, ran] using valid)
    | true =>
      simp only [optimizeBody, kept, ↓reduceIte, List.flatMap_cons] at covered ⊢
      have instrCovered : Covers demanded (reads instr) := fun id h => covered id (List.mem_append_left _ h)
      have restCovered : Covers demanded ((optimizeBody demanded (refineNonzero known instr) rest).flatMap reads) :=
        fun id h => covered id (List.mem_append_right _ h)
      have synchronized := evalInstr_agrees demanded args before after instr agree instrCovered
      cases ran : evalInstr args before instr <;>
        cases reduced : evalInstr args after instr <;>
        simp only [ran, reduced, Related] at synchronized <;>
        try exact False.elim synchronized
      · simpa [evalBody, ran, reduced] using
          ih _ _ _ synchronized (nonzeroAfter_sound args before _ known instr nonzero ran)
            restCovered (by simpa [evalBody, ran] using valid)
      · simp [evalBody, ran, reduced, Related, synchronized]
      · simp [evalBody, ran] at valid

private def RelatedSteps (demanded : List Nat) : Step → Step → Prop
  | .next before, .next after => before.block = after.block ∧ Agree demanded before.regs after.regs
  | .ret before, .ret after => before = after
  | .trap before, .trap after => before = after
  | .invalid, .invalid => True
  | _, _ => False

private def RelatedAssignments (demanded : List Nat) : Option Registers → Option Registers → Prop
  | some before, some after => Agree demanded before after
  | none, none => True
  | _, _ => False

private theorem readArgs_eq (demanded : List Nat) (before after : Registers) (ids : List Nat)
    (agree : Agree demanded before after) (covered : Covers demanded ids) :
    readArgs before ids = readArgs after ids := by
  induction ids with
  | nil => rfl
  | cons id tail ih =>
    have inputs : lookup before id = lookup after id := agree id (covered id (by simp))
    have rest := ih (fun reg used => covered reg (List.mem_cons_of_mem id used))
    simp [readArgs, inputs, rest]

private theorem writeParams_agrees (demanded : List Nat) (before after : Registers)
    (params : List Nat) (values : List Value) (agree : Agree demanded before after) :
    RelatedAssignments demanded (writeParams before params values) (writeParams after params values) := by
  induction params generalizing before after values with
  | nil => cases values <;> first | exact agree | trivial
  | cons id rest ih =>
    cases values with
    | nil => trivial
    | cons value tail => exact ih _ _ _ (agree_set demanded before after id value agree)

private theorem transfer_agrees (program : Program) (demanded : List Nat)
    (before after : Registers) (edge : Edge)
    (agree : Agree demanded before after) (covered : Covers demanded edge.args) :
    RelatedSteps demanded (transfer program before edge)
      (transfer (optimize program demanded) after edge) := by
  simp only [transfer, findBlock_optimize, ← readArgs_eq demanded before after edge.args agree covered]
  cases findBlock program edge.target with
  | none => trivial
  | some target =>
    cases readArgs before edge.args with
    | none => trivial
    | some args =>
      by_cases unique : target.params.Nodup
      · simp [optimizeBlock, unique]
        have assigned := writeParams_agrees demanded before after target.params args agree
        cases first : writeParams before target.params args <;>
          cases second : writeParams after target.params args <;>
          simp_all [RelatedAssignments, RelatedSteps]
      · simp [optimizeBlock, unique, RelatedSteps]

private theorem evalTerm_agrees (program : Program) (demanded : List Nat)
    (before after : Registers) (term : Term)
    (agree : Agree demanded before after) (covered : Covers demanded (terminatorReads term)) :
    RelatedSteps demanded (evalTerm program before term)
      (evalTerm (optimize program demanded) after term) := by
  cases term with
  | jump edge => exact transfer_agrees program demanded before after edge agree covered
  | branch cond yes no =>
    simp only [evalTerm, ← agree cond (covered cond (by simp [terminatorReads]))]
    split
    · rename_i bit heq
      clear heq
      cases bit
      · exact transfer_agrees program demanded before after no agree
          (fun id h => covered id (by simp [terminatorReads, h]))
      · exact transfer_agrees program demanded before after yes agree
          (fun id h => covered id (by simp [terminatorReads, h]))
    · trivial
  | ret id =>
    simp only [evalTerm, ← agree id (covered id (by simp [terminatorReads]))]
    cases lookup before id <;> trivial
  | trap _ => trivial

private theorem step_agrees (signature : Signature) (program : Program) (certificate : Certificate)
    (demanded : List Nat) (args : List Value) (before after : State)
    (typed : verify signature program certificate = true)
    (demandVerified : verifyDemand program demanded = true)
    (argTypes : ArgsTyped signature args) (validState : StateTyped program certificate before)
    (place : before.block = after.block) (agree : Agree demanded before.regs after.regs) :
    RelatedSteps demanded (step program args before) (step (optimize program demanded) args after) := by
  have valid := verify_step_not_invalid signature program certificate args before typed argTypes validState
  obtain ⟨block, _, _, found, _, _, _⟩ := validState
  have covers := block_covered program demanded block (List.mem_of_find?_eq_some found) demandVerified
  have validBody : evalBody args before.regs block.body ≠ .invalid :=
    fun invalid => valid (by simp [step, found, invalid])
  have aligned := evalBody_agrees demanded args block.body [] before.regs after.regs agree
    (by simp [Nonzero]) (fun id h => covers id (List.mem_append_left _ h)) validBody
  simp only [step, found, findBlock_optimize, ← place, Option.map_some, optimizeBlock]
  cases ran : evalBody args before.regs block.body <;>
    cases reduced : evalBody args after.regs (optimizeBody demanded [] block.body) <;>
    simp only [ran, reduced, Related] at aligned <;>
    try exact False.elim aligned
  · exact evalTerm_agrees program demanded _ _ block.terminator aligned
      (fun id h => covers id (List.mem_append_right _ h))
  · exact aligned
  · exact absurd ran validBody

private theorem runFuel_agrees (signature : Signature) (program : Program) (certificate : Certificate)
    (demanded : List Nat) (args : List Value) (fuel : Nat) (before after : State)
    (typed : verify signature program certificate = true)
    (demandVerified : verifyDemand program demanded = true)
    (argTypes : ArgsTyped signature args) (validState : StateTyped program certificate before)
    (place : before.block = after.block) (agree : Agree demanded before.regs after.regs) :
    runFuel fuel (optimize program demanded) args after = runFuel fuel program args before := by
  induction fuel generalizing before after with
  | zero => rfl
  | succ fuel ih =>
    have sourceTyping := verify_step_typed signature program certificate args before typed argTypes validState
    have synchronized := step_agrees signature program certificate demanded args before after
      typed demandVerified argTypes validState place agree
    cases ran : step program args before <;>
      cases reduced : step (optimize program demanded) args after <;>
      simp only [ran, reduced, RelatedSteps] at synchronized <;>
      try exact False.elim synchronized
    · simpa [runFuel, ran, reduced] using
        ih _ _ (by simpa [ran, StepTyped] using sourceTyping) synchronized.1 synchronized.2
    · simp [runFuel, ran, reduced, synchronized]
    · simp [runFuel, ran, reduced, synchronized]
    · simp [ran, StepTyped] at sourceTyping

/-- A verified demand set preserves the exact return value, trap reason,
    and block-fuel exhaustion for every well-typed execution. Typing rules
    out missing or mismatched operands in the instructions being removed. -/
theorem optimize_run_eq (signature : Signature) (program : Program) (certificate : Certificate)
    (demanded : List Nat) (args : List Value) (fuel : Nat)
    (typed : verify signature program certificate = true)
    (demandVerified : verifyDemand program demanded = true) (argTypes : ArgsTyped signature args) :
    run (optimize program demanded) args fuel = run program args fuel := by
  have initial := verify_entry_typed signature program certificate typed
  have same := runFuel_agrees signature program certificate demanded args fuel
    ⟨program.entry, []⟩ ⟨program.entry, []⟩ typed demandVerified argTypes initial rfl (fun _ _ => rfl)
  obtain ⟨block, _, _, found, _, _, _⟩ := initial
  simp only [run, show (optimize program demanded).entry = program.entry from rfl,
    findBlock_optimize, found, Option.map_some]
  change (if block.params.isEmpty then _ else _) = (if block.params.isEmpty then _ else _)
  split <;> first | exact same | rfl

theorem eliminateUnused_run_eq (signature : Signature) (program : Program) (certificate : Certificate)
    (args : List Value) (fuel : Nat) (typed : verify signature program certificate = true)
    (argTypes : ArgsTyped signature args) :
    run (eliminateUnused program) args fuel = run program args fuel :=
  optimize_run_eq signature program certificate (allReads program) args fuel typed
    (allReads_certifies_unused program) argTypes

end Dewdrop.ControlDCE
