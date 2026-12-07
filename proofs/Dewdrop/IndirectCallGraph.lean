import Dewdrop.CallGraph

/-!
A graph for checked calls with first-class function pointers. Signature keys
denote exact interned signatures, including execution and safety flags. Each
unknown site of a signature uses the same intermediate vertex. Its incoming
edges represent invocation sites, and its outgoing edges represent compatible
address-taken targets. A known invocation uses its exact target directly.

The bounded exact target scan represents normalized address, rebrand, and
select rows. CFG merges use the pointer value produced by the predecessor's
typed moves and dispatch through the signature summary.

The pointer model covers closed typed values, including parameter, result,
and field transfers through typed slots. Its invariants depend on extracting
the right sites, signatures, and ordinary/marked classifications, and on
admitting only transitions that preserve pointer provenance. A raw or foreign
pointer needs a separate provenance contract before it can enter this model.
-/
namespace Dewdrop.IndirectCallGraph

open CallGraph (Row Calls Edge Walk CycleAt Acyclic)

abbrev Signature := Nat
abbrev Slot := Nat
abbrev SlotTypes := Slot → Option Signature
abbrev PointerStore := Slot → Option Row

inductive Site where
  | address (target : Row)
  | direct (target : Row)
  | known (target : Row)
  | unknown (signature : Signature) (operand : Slot)
  deriving DecidableEq, Repr

structure Program where
  signatureOf : Row → Signature
  cutpoint : Row → Bool
  addressTaken : List Row
  sites : Row → List Site

/-- The numeric stores use `none` for an empty pointer option or slot.
A live value names a body whose address can be produced at that signature. -/
def Provenance (program : Program) (signature : Signature) (target : Row) : Prop :=
  target ∈ program.addressTaken ∧ program.signatureOf target = signature

def ValidStore (program : Program) (types : SlotTypes) (store : PointerStore) : Prop :=
  ∀ slot signature target, types slot = some signature → store slot = some target →
    Provenance program signature target

theorem emptyStore_valid (program : Program) (types : SlotTypes) :
    ValidStore program types (fun _ => none) := fun _ _ _ _ h => nomatch h

private def assign (destination : Slot) (value : Option Row) (store : PointerStore) : PointerStore :=
  fun slot => if slot = destination then value else store slot

private theorem assign_valid {program : Program} {types : SlotTypes} {store : PointerStore}
    (valid : ValidStore program types store) (destination : Slot) (value : Option Row)
    (replaced : ∀ signature target, types destination = some signature → value = some target →
      Provenance program signature target) :
    ValidStore program types (assign destination value store) := by
  intro slot signature target typed read
  by_cases same : slot = destination
  · subst slot; exact replaced signature target typed (by simpa [assign] using read)
  · exact valid slot signature target typed (by simpa [assign, same] using read)

private theorem transfer_valid {program : Program} {types : SlotTypes}
    {source current : PointerStore} (fromValid : ValidStore program types source)
    (toValid : ValidStore program types current)
    {input output : Slot} {signature : Signature}
    (inputType : types input = some signature) (outputType : types output = some signature) :
    ValidStore program types (assign output (source input) current) :=
  assign_valid toValid output _ fun _ target atOut stored =>
    Option.some.inj (outputType.symm.trans atOut) ▸ fromValid input signature target inputType stored

structure Move where
  output : Slot
  input : Slot
  deriving DecidableEq, Repr

inductive Flow where
  | take (output : Slot) (target : Row)
  | transfer (move : Move)
  | select (output yes no : Slot) (condition : Bool)
  | clear (output : Slot)
  | parallel (moves : List Move)

/-- Slots describe typed storage locations. Transfers also cover passing an
argument, receiving a result, storing or loading a field, and wrapping a
live pointer in an option. Parallel moves read the predecessor's values. -/
private def parallel (moves : List Move) (before : PointerStore) : PointerStore :=
  moves.foldl (fun current move => assign move.output (before move.input) current) before

def step (store : PointerStore) : Flow → PointerStore
  | .take output target => assign output (some target) store
  | .transfer move => assign move.output (store move.input) store
  | .select output yes no condition => assign output (store (if condition then yes else no)) store
  | .clear output => assign output none store
  | .parallel moves => parallel moves store

def Move.Typed (types : SlotTypes) (move : Move) : Prop :=
  ∃ signature, types move.input = some signature ∧ types move.output = some signature

inductive TypedFlow (program : Program) (types : SlotTypes) : Flow → Prop where
  | address {output target signature} (typed : types output = some signature)
      (origin : Provenance program signature target) : TypedFlow program types (.take output target)
  | transfer {move} (typed : move.Typed types) : TypedFlow program types (.transfer move)
  | select {output yes no condition signature} (typed : types output = some signature)
      (yesTyped : types yes = some signature) (noTyped : types no = some signature) :
      TypedFlow program types (.select output yes no condition)
  | clear (output) : TypedFlow program types (.clear output)
  | parallel {moves} (typed : ∀ move ∈ moves, move.Typed types) : TypedFlow program types (.parallel moves)

private theorem moves_valid {program : Program} {types : SlotTypes} {source current : PointerStore}
    (sourceValid : ValidStore program types source) (valid : ValidStore program types current)
    (moves : List Move) (typed : ∀ move ∈ moves, move.Typed types) :
    ValidStore program types
      (moves.foldl (fun target move => assign move.output (source move.input) target) current) := by
  induction moves generalizing current with
  | nil => exact valid
  | cons move tail ih =>
    obtain ⟨signature, inputType, outputType⟩ := typed move (by simp)
    exact ih (transfer_valid sourceValid valid inputType outputType)
      (fun move member => typed move (List.mem_cons_of_mem _ member))

theorem step_preserves {program : Program} {types : SlotTypes} {store : PointerStore} {flow : Flow}
    (valid : ValidStore program types store) (typed : TypedFlow program types flow) :
    ValidStore program types (step store flow) := by
  cases typed with
  | address typed origin =>
    exact assign_valid valid _ _ fun _ _ h1 h2 => by cases h1.symm.trans typed; cases h2; exact origin
  | transfer typed =>
    obtain ⟨_, hi, ho⟩ := typed
    exact transfer_valid valid valid hi ho
  | select typed yesTyped noTyped =>
    exact transfer_valid valid valid (by split <;> assumption) typed
  | clear => exact assign_valid valid _ _ fun _ _ _ h => nomatch h
  | parallel typed => exact moves_valid valid valid _ typed

/-- Typed argument/result moves, stores, copies, and joins can be composed
before looking up the target of a dynamic call. -/
theorem run_preserves {program : Program} {types : SlotTypes}
    (actions : List Flow) (store : PointerStore) (valid : ValidStore program types store)
    (typed : ∀ action ∈ actions, TypedFlow program types action) :
    ValidStore program types (actions.foldl step store) := by
  induction actions generalizing store with
  | nil => exact valid
  | cons action rest ih =>
    exact ih _ (step_preserves valid (typed action (by simp))) (fun a m => typed a (List.mem_cons_of_mem _ m))

/-- Evaluation of the callee at a single invocation site. A known pointer
operand has already been resolved to its unique address. An unknown operand
is read from the typed store at the call's signature. -/
inductive Dispatch (program : Program) (types : SlotTypes) (store : PointerStore) :
    Site → Row → Prop where
  | direct (target : Row) : Dispatch program types store (.direct target) target
  | known (target : Row) : Dispatch program types store (.known target) target
  | unknown {signature operand target} (typed : types operand = some signature)
      (read : store operand = some target) : Dispatch program types store (.unknown signature operand) target

theorem address_has_no_dispatch (program : Program) (types : SlotTypes) (store : PointerStore)
    (address target : Row) : ¬Dispatch program types store (.address address) target :=
  fun h => nomatch h

theorem known_dispatch_exact {program : Program} {types : SlotTypes} {store : PointerStore}
    {known target : Row} (dispatched : Dispatch program types store (.known known) target) :
    target = known := by
  cases dispatched; rfl

inductive RuntimeEdge (program : Program) : Row → Row → Prop where
  | invoke {caller target site types store} (present : site ∈ program.sites caller)
      (valid : ValidStore program types store)
      (dispatched : Dispatch program types store site target) : RuntimeEdge program caller target

theorem addressOnly_no_runtime_edge {program : Program} {caller target : Row}
    (onlyAddresses : ∀ site ∈ program.sites caller, ∃ row, site = .address row) :
    ¬RuntimeEdge program caller target := by
  rintro ⟨present, _, dispatched⟩
  obtain ⟨_, rfl⟩ := onlyAddresses _ present
  cases dispatched

/-- The exact scan sees aliases normalized to their source and unfolds
older rebrand and select operands into a finite origin tree. A CFG merge
uses its merged pointer slot, which typed predecessor moves populate. -/
inductive PointerOrigin where
  | address (target : Row)
  | forward (value : PointerOrigin)
  | choose (condition : Bool) (yes no : PointerOrigin)
  | cfgMerge (slot : Slot)
  | opaqueValue (slot : Slot)

def PointerOrigin.eval (store : PointerStore) : PointerOrigin → Option Row
  | .address target => some target
  | .forward value => eval store value
  | .choose condition yes no => if condition then eval store yes else eval store no
  | .cfgMerge slot | .opaqueValue slot => store slot

/-- Examine one pending occurrence per unit of fuel, appending operands
to the worklist. Every leaf must resolve to an address at the call's
signature to use the known path. -/
def exactTargets (program : Program) (signature : Signature) :
    Nat → List PointerOrigin → Option (List Row)
  | _, [] => some []
  | 0, _ :: _ => none
  | fuel + 1, origin :: rest =>
    match origin with
    | .address target =>
      if program.signatureOf target = signature then
        (exactTargets program signature fuel rest).map (target :: ·)
      else none
    | .forward value => exactTargets program signature fuel (rest ++ [value])
    | .choose _ yes no => exactTargets program signature fuel (rest ++ [yes, no])
    | .cfgMerge _ | .opaqueValue _ => none

theorem exactTargets_cover (program : Program) (signature : Signature) (store : PointerStore)
    (fuel : Nat) (pending : List PointerOrigin) (targets : List Row)
    (resolved : exactTargets program signature fuel pending = some targets) :
    ∀ origin ∈ pending, ∀ target, origin.eval store = some target → target ∈ targets := by
  induction fuel generalizing pending targets with
  | zero => cases pending <;> simp [exactTargets] at resolved ⊢
  | succ fuel ih =>
    cases pending with
    | nil => simp
    | cons head rest =>
      intro origin seen target actual
      cases head with
      | address row =>
        simp only [exactTargets] at resolved
        split at resolved
        · obtain ⟨tail, ht, rfl⟩ := Option.map_eq_some_iff.mp resolved
          rcases List.mem_cons.mp seen with rfl | later
          · simp [PointerOrigin.eval] at actual; simp [actual]
          · exact List.mem_cons_of_mem _ (ih rest tail ht origin later target actual)
        · contradiction
      | forward value =>
        rcases List.mem_cons.mp seen with rfl | later
        · exact ih _ _ resolved value (by simp) target actual
        · exact ih _ _ resolved origin (List.mem_append_left _ later) target actual
      | choose cond yes no =>
        rcases List.mem_cons.mp seen with rfl | later
        · cases cond
          · exact ih _ _ resolved no (by simp) target actual
          · exact ih _ _ resolved yes (by simp) target actual
        · exact ih _ _ resolved origin (List.mem_append_left _ later) target actual
      | cfgMerge _ | opaqueValue _ => simp [exactTargets] at resolved

theorem exactTargets_typed (program : Program) (signature : Signature)
    (fuel : Nat) (pending : List PointerOrigin) (targets : List Row)
    (resolved : exactTargets program signature fuel pending = some targets) :
    ∀ target ∈ targets, program.signatureOf target = signature := by
  induction fuel generalizing pending targets with
  | zero => cases pending <;> simp_all [exactTargets]
  | succ fuel ih =>
    cases pending with
    | nil => simp_all [exactTargets]
    | cons head rest =>
      cases head with
      | address row =>
        simp only [exactTargets] at resolved
        split at resolved
        · obtain ⟨tail, ht, rfl⟩ := Option.map_eq_some_iff.mp resolved
          intro target seen
          rcases List.mem_cons.mp seen with rfl | later
          · assumption
          · exact ih _ _ ht _ later
        · contradiction
      | forward _ | choose _ _ _ => exact ih _ _ resolved
      | cfgMerge _ | opaqueValue _ => simp [exactTargets] at resolved

def pointerSites (program : Program) (signature : Signature) (operand : Slot)
    (origin : PointerOrigin) : List Site :=
  match exactTargets program signature 16 [origin] with
  | some targets => targets.map Site.known
  | none => [.unknown signature operand]

theorem cfgMerge_uses_signature (program : Program) (signature : Signature) (operand merged : Slot) :
    pointerSites program signature operand (.cfgMerge merged) = [.unknown signature operand] := rfl

theorem pointerSites_dispatch {program : Program} {types : SlotTypes} {store : PointerStore}
    {signature : Signature} {operand : Slot} {origin : PointerOrigin} {target : Row}
    (evaluated : origin.eval store = some target) (typed : types operand = some signature)
    (loaded : store operand = some target) :
    ∃ site ∈ pointerSites program signature operand origin, Dispatch program types store site target := by
  cases result : exactTargets program signature 16 [origin] with
  | none => exact ⟨.unknown signature operand, by simp [pointerSites, result], .unknown typed loaded⟩
  | some targets =>
    have mem := exactTargets_cover program signature store 16 [origin] targets result origin (by simp) target evaluated
    exact ⟨.known target, by simp [pointerSites, result, mem], .known target⟩

theorem collected_pointer_runtime_edge {program : Program} {types : SlotTypes} {store : PointerStore}
    {caller target : Row} {signature : Signature} {operand : Slot} {origin : PointerOrigin}
    (recorded : ∀ site ∈ pointerSites program signature operand origin, site ∈ program.sites caller)
    (valid : ValidStore program types store)
    (evaluated : origin.eval store = some target) (typed : types operand = some signature)
    (loaded : store operand = some target) : RuntimeEdge program caller target := by
  obtain ⟨site, collected, dispatched⟩ := pointerSites_dispatch evaluated typed loaded
  exact .invoke (recorded site collected) valid dispatched

/-- Disjoint namespaces for all routine and signature vertices. -/
def routineVertex (row : Nat) : Nat := 2 * row

def signatureVertex (signature : Nat) : Nat := 2 * signature + 1

theorem routineVertex_inj {left right : Nat} (same : routineVertex left = routineVertex right) :
    left = right := by unfold routineVertex at same; omega

theorem signatureVertex_ne_routineVertex (signature row : Nat) :
    signatureVertex signature ≠ routineVertex row := by unfold signatureVertex routineVertex; omega

def siteEdges (program : Program) : Site → List Row
  | .address _ => []
  | .direct target | .known target =>
    if program.cutpoint target then [] else [routineVertex target]
  | .unknown signature _ => [signatureVertex signature]

def routineEdges (program : Program) (caller : Row) : List Row :=
  if program.cutpoint caller then [] else (program.sites caller).flatMap (siteEdges program)

def signatureEdges (program : Program) (signature : Signature) : List Row :=
  ((program.addressTaken.filter fun target =>
    program.signatureOf target == signature && !program.cutpoint target)).map routineVertex

def expanded (program : Program) : Calls :=
  fun vertex =>
    if vertex % 2 = 0 then routineEdges program (vertex / 2)
    else signatureEdges program (vertex / 2)

@[simp] theorem expanded_routine (program : Program) (row : Nat) :
    expanded program (routineVertex row) = routineEdges program row := by
  simp [expanded, routineVertex]

@[simp] theorem expanded_signature (program : Program) (signature : Nat) :
    expanded program (signatureVertex signature) = signatureEdges program signature := by
  have : signatureVertex signature % 2 ≠ 0 ∧ signatureVertex signature / 2 = signature := by
    unfold signatureVertex; omega
  simp [expanded, this.1, this.2]

theorem address_has_no_call_edge (program : Program) (target : Row) :
    siteEdges program (.address target) = [] := rfl

theorem cutpoint_no_successors (program : Program) (row : Row) (cut : program.cutpoint row = true) :
    expanded program (routineVertex row) = [] := by
  simp [routineEdges, cut]

private theorem routine_edge {program : Program} {caller next : Row} {site : Site}
    (openCaller : program.cutpoint caller = false) (present : site ∈ program.sites caller)
    (emitted : next ∈ siteEdges program site) :
    Edge (expanded program) (routineVertex caller) next := by
  simp only [Edge, expanded_routine, routineEdges, openCaller, Bool.false_eq_true, ↓reduceIte, List.mem_flatMap]
  exact ⟨site, present, emitted⟩

theorem signature_edge_iff {program : Program} {signature : Signature} {target : Row} :
    Edge (expanded program) (signatureVertex signature) (routineVertex target) ↔
      Provenance program signature target ∧ program.cutpoint target = false := by
  simp only [Edge, expanded_signature, signatureEdges, List.mem_map, List.mem_filter,
    Bool.and_eq_true, beq_iff_eq, Bool.not_eq_true', Provenance]
  exact ⟨fun ⟨_, ⟨h1, h2, h3⟩, eq⟩ => routineVertex_inj eq ▸ ⟨⟨h1, h2⟩, h3⟩,
    fun ⟨⟨h1, h2⟩, h3⟩ => ⟨target, ⟨h1, h2, h3⟩, rfl⟩⟩

theorem cutpoint_no_incoming {program : Program} {source target : Nat}
    (cut : program.cutpoint target = true) :
    ¬Edge (expanded program) source (routineVertex target) := by
  intro edge
  rcases (show source = routineVertex (source / 2) ∨ source = signatureVertex (source / 2) by
    unfold routineVertex signatureVertex; omega) with routine | signature
  · rw [routine] at edge
    simp only [Edge, expanded_routine, routineEdges] at edge
    split at edge; · contradiction
    obtain ⟨site, _, out⟩ := List.mem_flatMap.mp edge
    cases site with
    | address => contradiction
    | direct callee | known callee =>
      by_cases m : program.cutpoint callee = true
      · simp [siteEdges, m] at out
      · exact m (routineVertex_inj (by simpa [siteEdges, m] using out) ▸ cut)
    | unknown key _ =>
      exact signatureVertex_ne_routineVertex key target (Eq.symm (by simpa [siteEdges] using out))
  · rw [signature] at edge
    exact absurd (signature_edge_iff.mp edge).2 (by simp [cut])

/-- Expand one actual call into a nonempty path. Retaining the last edge
makes it possible to map an entire runtime cycle to a graph cycle. -/
theorem runtime_edge_expands {program : Program} {caller target : Row}
    (runtime : RuntimeEdge program caller target)
    (openCaller : program.cutpoint caller = false) (openTarget : program.cutpoint target = false) :
    ∃ previous, Walk (expanded program) (routineVertex caller) previous ∧
      Edge (expanded program) previous (routineVertex target) := by
  cases runtime with
  | invoke present valid dispatched =>
    cases dispatched with
    | direct _ | known _ =>
      exact ⟨routineVertex caller, .empty _, routine_edge openCaller present (by simp [siteEdges, openTarget])⟩
    | @unknown signature _ _ typed read =>
      exact ⟨signatureVertex signature, .append (.empty _) (routine_edge openCaller present (by simp [siteEdges])),
        signature_edge_iff.mpr ⟨valid _ _ _ typed read, openTarget⟩⟩

private theorem append_path {calls : Calls} {a b c : Row} (first : Walk calls a b) (last : Walk calls b c) :
    Walk calls a c := by
  induction last with
  | empty => exact first
  | append _ edge ih => exact .append ih edge

/-- Filter modeled runtime call transitions to entries between marked bodies. -/
def runtimeOrdinary (program : Program) (runtime : Calls) : Calls :=
  fun caller => if program.cutpoint caller then []
    else (runtime caller).filter fun callee => !program.cutpoint callee

theorem runtimeOrdinary_edge_iff {program : Program} {runtime : Calls} {caller target : Row} :
    Edge (runtimeOrdinary program runtime) caller target ↔
      Edge runtime caller target ∧ program.cutpoint caller = false ∧ program.cutpoint target = false := by
  cases checked : program.cutpoint caller <;> simp [Edge, runtimeOrdinary, checked, List.mem_filter]

theorem expand_runtime_walk {program : Program} {runtime : Calls} {source target : Row}
    (semantics : ∀ caller callee, Edge runtime caller callee → RuntimeEdge program caller callee)
    (path : Walk (runtimeOrdinary program runtime) source target) :
    Walk (expanded program) (routineVertex source) (routineVertex target) := by
  induction path with
  | empty => exact .empty _
  | append _ edge ih =>
    have parts := runtimeOrdinary_edge_iff.mp edge
    obtain ⟨last, segment, back⟩ :=
      runtime_edge_expands (semantics _ _ parts.1) parts.2.1 parts.2.2
    exact .append (append_path ih segment) back

theorem expand_runtime_cycle {program : Program} {runtime : Calls} {row : Row}
    (semantics : ∀ caller callee, Edge runtime caller callee → RuntimeEdge program caller callee)
    (cycle : CycleAt (runtimeOrdinary program runtime) row) :
    CycleAt (expanded program) (routineVertex row) := by
  obtain ⟨last, path, back⟩ := cycle
  have parts := runtimeOrdinary_edge_iff.mp back
  obtain ⟨closing, segment, final⟩ :=
    runtime_edge_expands (semantics last row parts.1) parts.2.1 parts.2.2
  exact ⟨closing, append_path (expand_runtime_walk semantics path) segment, final⟩

/-- A checked cycle consisting entirely of unmarked calls would also close
in the expanded graph. This composes with the existing call-graph DFS
certificate without assuming direct coverage of dynamic invocation edges. -/
theorem runtime_ordinary_acyclic {program : Program} {runtime : Calls}
    (acyclic : Acyclic (expanded program))
    (semantics : ∀ caller callee, Edge runtime caller callee → RuntimeEdge program caller callee) :
    Acyclic (runtimeOrdinary program runtime) :=
  fun row cycle => acyclic (routineVertex row) (expand_runtime_cycle semantics cycle)

private theorem place_walk {first second : Calls} (place : Row → Row)
    (recorded : ∀ a b, Edge first a b → Edge second (place a) (place b))
    {a b : Row} (walk : Walk first a b) : Walk second (place a) (place b) := by
  induction walk with
  | empty => exact .empty _
  | append _ edge ih => exact .append ih (recorded _ _ edge)

private theorem cycle_not_sink {calls : Calls} {row : Row} (quiet : calls row = []) :
    ¬CycleAt calls row := by
  have stays {target : Row} (walk : Walk calls row target) : target = row := by
    induction walk with
    | empty => rfl
    | append _ edge ih => rw [ih] at edge; simp [Edge, quiet] at edge
  rintro ⟨_, path, closes⟩
  rw [stays path] at closes
  simp [Edge, quiet] at closes

/-- The physical graph can place routine and signature vertices at
different row addresses and omit certified edges. Only the routine at
which a runtime cycle closes needs coverage by the root scan. -/
theorem accepted_physical_runtime_ordinary_acyclic
    {program : Program} {runtime full pending : Calls} {roots : List Row} {fuel : Nat}
    {certified : Row → Prop} {rank : Row → Nat} (place : Row → Row)
    (recorded : ∀ a b, Edge (expanded program) a b → Edge full (place a) (place b))
    (known : CallGraph.ClosedRank full certified rank)
    (dropped : ∀ a b, Edge full a b → Edge pending a b ∨ certified b)
    (actual : ∀ a b, Edge pending a b → Edge full a b)
    (covered : ∀ row, CycleAt (runtimeOrdinary program runtime) row →
      place (routineVertex row) ∈ roots ∨ pending (place (routineVertex row)) = [])
    (accepted : CallGraph.run pending fuel (CallGraph.initial roots) = some .accept)
    (semantics : ∀ caller callee, Edge runtime caller callee → RuntimeEdge program caller callee) :
    Acyclic (runtimeOrdinary program runtime) := by
  intro row cycle
  obtain ⟨last, walk, ends⟩ := expand_runtime_cycle semantics cycle
  have placed : CycleAt full (place (routineVertex row)) :=
    ⟨place last, place_walk place recorded walk, recorded _ _ ends⟩
  have present := (CallGraph.omitCertified_cycles known dropped actual _).mpr placed
  rcases covered row cycle with root | quiet
  · exact CallGraph.run_accepts_acyclic_at_roots accepted _ root present
  · exact cycle_not_sink quiet present

/-- Shared signature vertices are reached through caller edges. The root
scan only covers the routine at the start of a possible runtime cycle. -/
theorem accepted_runtime_ordinary_acyclic {program : Program} {runtime : Calls}
    {roots : List Row} {fuel : Nat}
    (covered : ∀ row, CycleAt (runtimeOrdinary program runtime) row →
      routineVertex row ∈ roots ∨ expanded program (routineVertex row) = [])
    (accepted : CallGraph.run (expanded program) fuel (CallGraph.initial roots) = some .accept)
    (semantics : ∀ caller callee, Edge runtime caller callee → RuntimeEdge program caller callee) :
    Acyclic (runtimeOrdinary program runtime) := by
  exact accepted_physical_runtime_ordinary_acyclic id (fun _ _ edge => edge)
    (certified := fun _ => False) (rank := fun _ => 0) (fun _ impossible => impossible.elim)
    (fun _ _ edge => Or.inl edge) (fun _ _ edge => edge) covered accepted semantics

namespace SharedSignatureWitness

private def program : Program where
  signatureOf := fun _ => 0
  cutpoint := fun _ => false
  addressTaken := [1]
  sites := fun row => if row = 0 then [.unknown 0 0] else []

private def roots : List Row := [routineVertex 0, routineVertex 1]

private def runtime : Calls := fun row => if row = 0 then [1] else []

theorem reached_signature_is_not_a_root :
    expanded program (routineVertex 0) = [signatureVertex 0] ∧
    expanded program (signatureVertex 0) = [routineVertex 1] ∧
    signatureVertex 0 ∉ roots := by decide +kernel

theorem accepted : CallGraph.run (expanded program) 10 (CallGraph.initial roots) = some .accept :=
  by decide +kernel

theorem ordinary_runtime_acyclic : Acyclic (runtimeOrdinary program runtime) := by
  refine accepted_runtime_ordinary_acyclic ?_ accepted ?_
  · intro row _
    by_cases h : row = 0
    · exact Or.inl (by simp [h, roots])
    · exact Or.inr (by simp [routineEdges, program, h])
  · intro caller callee edge
    by_cases h : caller = 0
    · subst caller
      obtain rfl : callee = 1 := by simpa [Edge, runtime] using edge
      let types : SlotTypes := fun _ => some 0
      have live := step_preserves (emptyStore_valid program types)
        (.address (output := 0) (target := 1) rfl ⟨by decide +kernel, rfl⟩)
      exact .invoke (site := .unknown 0 0) (by simp [program]) live (.unknown rfl rfl)
    · simp [Edge, runtime, h] at edge

end SharedSignatureWitness

end Dewdrop.IndirectCallGraph
