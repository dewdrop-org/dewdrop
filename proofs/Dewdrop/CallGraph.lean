import Std

/-! Ordinary direct recursion in `self_host/40_driver/module.dew`, `scalar_wasm.dew`,
`guards.dew`, and `tasks.dew`.

The analyzer records source dependencies before tape optimization. A marked
body is a cutpoint. Its checked wrapper remains in the graph because guard
expressions can run before the depth charge. With no pending ordinary
dependencies, a completed routine needs no recorded incoming edge. The
iterative scan uses its active path to recognize backedges. The graph may
include synthetic signature nodes. Source extraction and pointer provenance
are separate obligations. -/
namespace Dewdrop.CallGraph

abbrev Row := Nat
abbrev Calls := Row → List Row

/-- The order in a list of outgoing calls is immaterial to cycle membership,
    but the DFS follows the order used by the packed forward links. -/
def Edge (calls : Calls) (source to : Row) : Prop := to ∈ calls source

inductive Walk (calls : Calls) : Row → Row → Prop where
  | empty (row : Row) : Walk calls row row
  | append : Walk calls source via → Edge calls via to → Walk calls source to

def CycleAt (calls : Calls) (row : Row) : Prop :=
  ∃ caller, Walk calls row caller ∧ Edge calls caller row

def Acyclic (calls : Calls) : Prop := ∀ row, ¬CycleAt calls row

def markedBit : UInt32 := 536870912

def ordinary (kind signature : UInt32) : Bool :=
  kind < 2 && (signature &&& markedBit) == 0

def maximumWord : UInt32 := UInt32.ofNat (2 ^ 32 - 1)

def wrapperSignature (signature : UInt32) : UInt32 :=
  signature &&& (maximumWord ^^^ markedBit)

def eager (kind signature state depth : UInt32) : Bool :=
  kind != 2 && (signature &&& markedBit) == 0 && state < 2 &&
    (state == 1 || depth < 32)

def keepEdge (kind signature state head : UInt32) : Bool :=
  ordinary kind signature && !(state ≥ 2 && head == 0)

theorem markedBody_excluded (kind signature : UInt32)
    (marked : signature &&& markedBit ≠ 0) : ordinary kind signature = false := by
  simp [ordinary, marked]

theorem guardedWrapper_ordinary {kind signature : UInt32} (defined : kind < 2) :
    ordinary kind (wrapperSignature signature) = true := by
  have removed : (maximumWord ^^^ markedBit) &&& markedBit = 0 := by decide +kernel
  simp [ordinary, wrapperSignature, UInt32.and_assoc, removed, defined]

theorem eager_active_at_limit {kind signature depth : UInt32} (defined : kind ≠ 2)
    (unmarked : signature &&& markedBit = 0) :
    eager kind signature 1 depth = true := by
  simp [eager, defined, unmarked]

theorem eager_unseen_at_limit (kind signature : UInt32) {depth : UInt32}
    (limit : 32 ≤ depth) : eager kind signature 0 depth = false := by
  simp [eager, UInt32.not_lt.mpr limit]

theorem completed_sink_omitted (kind signature : UInt32) {state : UInt32}
    (complete : 2 ≤ state) : keepEdge kind signature state 0 = false := by
  simp [keepEdge, complete]

def lookupU32 (words : Nat → UInt32) (address : UInt32) : UInt32 := words address.toNat

/-- The all-ones declaration kind belongs to a signature node. A routine
    is the source of every edge entering a signature node. -/
def diagnosticRow (calleeKind activeLane callee : UInt32) : UInt32 :=
  if calleeKind = maximumWord then activeLane - 10 else callee

theorem signature_backedge_reports_caller (caller signature : UInt32) :
    diagnosticRow maximumWord (caller + 10) signature = caller := by
  simp [diagnosticRow]

theorem routine_backedge_reports_callee {kind activeLane callee : UInt32}
    (routine : kind ≠ maximumWord) : diagnosticRow kind activeLane callee = callee := by
  simp [diagnosticRow, routine]

/-- A pending outgoing edge is a target row in word zero and the next edge
    in word one. Routine and signature rows store their head in word ten.
    Zero ends the list, and one is the active-row sentinel. -/
def readEdges (words : Nat → UInt32) : Nat → UInt32 → Option (List Row)
  | 0, head => if head = 0 then some [] else none
  | fuel + 1, head =>
    if head = 0 then some []
    else if head = 1 then none
    else
      (readEdges words fuel (lookupU32 words (head + 1))).map
        (fun tail => (lookupU32 words head).toNat :: tail)

theorem readEdges_link {words : Nat → UInt32} {head old callee : UInt32}
    {fuel : Nat} {tail : List Row}
    (nonnull : head ≠ 0) (notActive : head ≠ 1)
    (targetWord : lookupU32 words head = callee)
    (nextWord : lookupU32 words (head + 1) = old)
    (decoded : readEdges words fuel old = some tail) :
    readEdges words (fuel + 1) head = some (callee.toNat :: tail) := by
  simp [readEdges, nonnull, notActive, targetWord, nextWord, decoded]

/-- A finished body can be certified without retaining its outgoing edges
    when every eligible callee was already certified at its first finish.
    Finish ordinals give a strict decrease between those bodies. -/
def ClosedRank (calls : Calls) (certified : Row → Prop) (rank : Row → Nat) : Prop :=
  ∀ source, certified source → ∀ to, Edge calls source to → certified to ∧ rank to < rank source

theorem ClosedRank.walk {calls : Calls} {certified : Row → Prop} {rank : Row → Nat}
    (closed : ClosedRank calls certified rank) {source to : Row}
    (path : Walk calls source to) (start : certified source) :
    certified to ∧ rank to ≤ rank source := by
  induction path with
  | empty => exact ⟨start, Nat.le_refl _⟩
  | append _ edge ih =>
    obtain ⟨member, before⟩ := ih
    obtain ⟨known, earlier⟩ := closed _ member _ edge
    exact ⟨known, Nat.le_trans (Nat.le_of_lt earlier) before⟩

/-- Certify one more completed routine when all its ordinary callees were
    already certified. Existing ordinals stay fixed. -/
theorem ClosedRank.finish {calls : Calls} {certified : Row → Prop} {rank : Row → Nat}
    (closed : ClosedRank calls certified rank) {row : Row} {ordinal : Nat}
    (new : ¬certified row)
    (earlier : ∀ target, Edge calls row target → certified target ∧ rank target < ordinal) :
    ClosedRank calls (fun target => certified target ∨ target = row)
      (fun target => if target = row then ordinal else rank target) := by
  intro source known target edge
  rcases known with old | same
  · obtain ⟨dependency, decreases⟩ := closed source old target edge
    have oldSource : source ≠ row := fun same => new (same ▸ old)
    have oldTarget : target ≠ row := fun same => new (same ▸ dependency)
    exact ⟨Or.inl dependency, by simpa [oldSource, oldTarget] using decreases⟩
  · subst source
    obtain ⟨dependency, decreases⟩ := earlier target edge
    have oldTarget : target ≠ row := fun same => new (same ▸ dependency)
    exact ⟨Or.inl dependency, by simpa [oldTarget] using decreases⟩

private theorem ClosedRank.noCycle {calls : Calls} {certified : Row → Prop} {rank : Row → Nat}
    (closed : ClosedRank calls certified rank) {row : Row} (start : certified row) :
    ¬ CycleAt calls row := by
  rintro ⟨caller, path, back⟩
  obtain ⟨known, reaches⟩ := closed.walk path start
  have decrease := (closed caller known row back).2
  omega

private theorem Walk.mapEdges {calls pending : Calls} {source to : Row}
    (path : Walk calls source to) (mapping : ∀ x y, Edge calls x y → Edge pending x y) :
    Walk pending source to := by
  induction path with
  | empty => exact .empty _
  | append _ edge ih => exact .append ih (mapping _ _ edge)

/-- The runtime graph here contains calls between unmarked entries. To use
the recorded graph's acyclicity, each runtime edge must be covered by a
recorded direct edge or by a modeled dynamic target that is itself recorded. -/
theorem runtimeOrdinary_acyclic_of_coverage
    {recorded direct dynamic runtimeOrdinary : Calls} (acyclic : Acyclic recorded)
    (classifies : ∀ source target, Edge runtimeOrdinary source target →
      Edge direct source target ∨ Edge dynamic source target)
    (directCovered : ∀ source target, Edge direct source target → Edge recorded source target)
    (dynamicCovered : ∀ source target, Edge dynamic source target → Edge recorded source target) :
    Acyclic runtimeOrdinary := by
  have covered (source target : Row) (edge : Edge runtimeOrdinary source target) :
      Edge recorded source target :=
    (classifies source target edge).elim (directCovered source target) (dynamicCovered source target)
  intro row cycle
  obtain ⟨caller, path, back⟩ := cycle
  exact acyclic row ⟨caller, path.mapEdges covered, covered caller row back⟩

private theorem retainedWalk {calls pending : Calls} {certified : Row → Prop} {rank : Row → Nat}
    (known : ClosedRank calls certified rank)
    (dropped : ∀ x y, Edge calls x y → (Edge pending x y ∨ certified y))
    {source to : Row} (path : Walk calls source to) (uncertified : ¬certified to) :
    Walk pending source to := by
  induction path with
  | empty => exact .empty _
  | @append via to path edge ih =>
    have prior : ¬certified via := fun h => uncertified (known via h to edge).1
    refine .append (ih prior) ?_
    exact (dropped via to edge).resolve_right uncertified

/-- Dropping an incoming edge to a completed acyclic component preserves
    every cycle, even when the original graph has duplicate call edges. -/
theorem omitCertified_cycles {calls pending : Calls} {certified : Row → Prop} {rank : Row → Nat}
    (known : ClosedRank calls certified rank)
    (dropped : ∀ x y, Edge calls x y → (Edge pending x y ∨ certified y))
    (actual : ∀ x y, Edge pending x y → Edge calls x y) (row : Row) :
    CycleAt pending row ↔ CycleAt calls row := by
  constructor
  · rintro ⟨caller, path, back⟩
    exact ⟨caller, path.mapEdges actual, actual caller row back⟩
  · intro cycle
    have outside : ¬certified row := fun h => known.noCycle h cycle
    obtain ⟨caller, path, back⟩ := cycle
    have callerOutside : ¬certified caller := fun h => outside (known caller h row back).1
    exact ⟨caller, retainedWalk known dropped path callerOutside,
      (dropped caller row back).resolve_right outside⟩

structure Frame where
  row : Row
  todo : List Row

structure State where
  roots : List Row
  cleared : List Row
  active : List Frame

/-- Leaving a frame clears its head. An initially empty head behaves like
    a cleared head. A live frame instead has a head of one. -/
def State.headState (calls : Calls) (state : State) (row : Row) : Bool × Bool :=
  (state.active.any (fun f => f.row == row), state.cleared.contains row || (calls row).isEmpty)

inductive Step where
  | next (state : State)
  | reject (row : Row)
  | accept

/-- One semantic transition of the iterative walker. Frame `todo` is the
    linked-edge cursor content. `active.tail` corresponds to the saved
    pairs of caller slot and next edge in the production scratch array. -/
def advance (calls : Calls) (s : State) : Step :=
  match s.active with
  | [] =>
    match s.roots with
    | [] => .accept
    | row :: roots =>
      let next := { s with roots }
      if (s.headState calls row).2 then .next next
      else .next { next with active := [⟨row, calls row⟩] }
  | ⟨row, []⟩ :: frames =>
    .next { s with active := frames, cleared := row :: s.cleared }
  | ⟨row, callee :: todo⟩ :: frames =>
    let (live, empty) := s.headState calls callee
    if live then .reject callee
    else
      let parent : Frame := ⟨row, todo⟩
      if empty then .next { s with active := parent :: frames }
      else .next { s with active := ⟨callee, calls callee⟩ :: parent :: frames }

inductive ActivePath (calls : Calls) : List Row → Prop where
  | empty : ActivePath calls []
  | start (row : Row) : ActivePath calls [row]
  | enter : Edge calls parent child → ActivePath calls (parent :: outer) →
      ActivePath calls (child :: parent :: outer)

theorem ActivePath.pop {calls : Calls} {row : Row} {frames : List Row}
    (path : ActivePath calls (row :: frames)) : ActivePath calls frames := by
  cases path with
  | start => exact .empty
  | enter _ prior => exact prior

theorem ActivePath.reaches {calls : Calls} {rows : List Row} (path : ActivePath calls rows) :
    ∀ row ∈ rows, ∀ head, rows.head? = some head → Walk calls row head := by
  induction path with
  | empty => simp
  | start => rintro _ h _ h'; simp at h h'; subst h h'; exact .empty _
  | @enter parent _ _ edge _ ih =>
    rintro row h head h'
    simp at h h'; subst h'
    rcases h with rfl | ancestor
    · exact .empty _
    · exact .append (ih row (List.mem_cons.mpr ancestor) parent rfl) edge

def State.Valid (calls : Calls) (state : State) : Prop :=
  ActivePath calls (state.active.map Frame.row) ∧
    ∀ frame ∈ state.active, ∀ target ∈ frame.todo, Edge calls frame.row target

theorem advance_preserves {calls : Calls} {s next : State}
    (valid : s.Valid calls) (progress : advance calls s = .next next) : next.Valid calls := by
  rcases s with ⟨roots, cleared, active⟩
  rcases valid with ⟨path, edges⟩
  unfold advance at progress
  match active with
  | [] =>
    match roots with
    | [] => cases progress
    | row :: rows =>
      dsimp only at progress
      split at progress <;> cases progress
      · exact ⟨.empty, by simp⟩
      · exact ⟨.start _, by simp [Edge]⟩
  | ⟨row, []⟩ :: frames =>
    cases progress
    exact ⟨path.pop, fun f hf => edges f (List.mem_cons_of_mem _ hf)⟩
  | ⟨row, callee :: todo⟩ :: frames =>
    dsimp only at progress
    split at progress
    · cases progress
    · have pending : ∀ target ∈ todo, Edge calls row target :=
        fun t ht => edges _ (.head _) t (.tail _ ht)
      have rest : ∀ f ∈ frames, ∀ t ∈ f.todo, Edge calls f.row t :=
        fun f hf => edges f (.tail _ hf)
      split at progress <;> cases progress
      · refine ⟨path, ?_⟩
        intro f hf
        rcases List.mem_cons.mp hf with rfl | hf
        · exact pending
        · exact rest f hf
      · refine ⟨.enter (edges _ (.head _) callee (.head _)) path, ?_⟩
        intro f hf
        rcases List.mem_cons.mp hf with rfl | hf
        · exact fun _ h => h
        · rcases List.mem_cons.mp hf with rfl | hf
          · exact pending
          · exact rest f hf

theorem advance_rejects_cycle {calls : Calls} {s : State} {to : Row}
    (valid : s.Valid calls) (rejected : advance calls s = .reject to) : CycleAt calls to := by
  rcases s with ⟨roots, cleared, active⟩
  unfold advance at rejected
  match active with
  | [] =>
    match roots with
    | [] => cases rejected
    | _ :: _ => dsimp only at rejected; split at rejected <;> cases rejected
  | ⟨_, []⟩ :: _ => cases rejected
  | ⟨row, callee :: todo⟩ :: frames =>
    dsimp only at rejected
    split at rejected
    · rename_i live
      cases rejected
      obtain ⟨frame, present, named⟩ := List.any_eq_true.mp live
      have inStack : to ∈ (⟨row, to :: todo⟩ :: frames).map Frame.row :=
        List.mem_map.mpr ⟨frame, present, by simpa using named⟩
      exact ⟨row, valid.1.reaches to inStack row rfl, valid.2 _ (.head _) to (.head _)⟩
    · split at rejected <;> cases rejected

inductive Verdict where
  | accept
  | reject (row : Row)
  deriving DecidableEq

def run (calls : Calls) : Nat → State → Option Verdict
  | 0, _ => none
  | ticks + 1, state =>
    match advance calls state with
    | .next next => run calls ticks next
    | .reject row => some (.reject row)
    | .accept => some .accept

theorem run_rejects_cycle {calls : Calls} {state : State} {fuel row : Nat}
    (valid : state.Valid calls) (rejected : run calls fuel state = some (.reject row)) :
    CycleAt calls row := by
  induction fuel generalizing state with
  | zero => simp [run] at rejected
  | succ fuel ih =>
    cases step : advance calls state with
    | next =>
      apply ih (advance_preserves valid step)
      simpa [run, step] using rejected
    | reject actual =>
      have eq : actual = row := by simpa [run, step] using rejected
      subst actual
      exact advance_rejects_cycle valid step
    | accept => simp [run, step] at rejected

def initial (roots : List Row) : State := ⟨roots, [], []⟩

theorem initial_valid (calls : Calls) (roots : List Row) : (initial roots).Valid calls :=
  ⟨.empty, by simp [initial]⟩

def Cleared (calls : Calls) (done : List Row) (row : Row) : Prop :=
  row ∈ done ∨ calls row = []

private def Available (calls : Calls) (done : List Row) (child : Option Row) (frame : Frame) : Prop :=
  ∀ target, Edge calls frame.row target →
    target ∈ frame.todo ∨ Cleared calls done target ∨ child = some target

/-- An ancestor may have consumed the edge to its live child. Every other
    consumed edge leads to a cleared routine. The top has no live child. -/
private def Frontier (calls : Calls) (done : List Row) :
    Option Row → List Frame → Prop
  | _, [] => True
  | child, frame :: outer =>
    Available calls done child frame ∧ Frontier calls done (some frame.row) outer

private theorem Frontier.transfer {calls : Calls} {done more : List Row} {child next : Option Row}
    {frames : List Frame} (front : Frontier calls done child frames)
    (transfer : ∀ row, Cleared calls done row ∨ child = some row →
      Cleared calls more row ∨ next = some row)
    (widen : ∀ row, Cleared calls done row → Cleared calls more row) :
    Frontier calls more next frames := by
  induction frames generalizing child next with
  | nil => trivial
  | cons frame frames ih =>
    refine ⟨?_, ih front.2 (fun row h => h.imp (widen row) id)⟩
    intro target edge
    exact (front.1 target edge).imp_right (transfer target)

private theorem Available.consume {calls : Calls} {done : List Row} {caller callee : Row}
    {todo : List Row} {child : Option Row}
    (before : Available calls done none ⟨caller, callee :: todo⟩)
    (consumed : Cleared calls done callee ∨ child = some callee) :
    Available calls done child ⟨caller, todo⟩ := by
  intro target edge
  rcases before target edge with pending | done | impossible
  · rcases List.mem_cons.mp pending with rfl | later
    · exact Or.inr consumed
    · exact Or.inl later
  · exact Or.inr (Or.inl done)
  · simp at impossible

abbrev CallStep (calls : Calls) : Row → Row → Prop := fun callee caller => Edge calls caller callee

private def State.Tracked (calls : Calls) (state : State) (row : Row) : Prop :=
  row ∈ state.roots ∨ row ∈ state.active.map Frame.row ∨ Cleared calls state.cleared row

private structure Certified (calls : Calls) (scope : List Row) (state : State) : Prop where
  checked : ∀ row ∈ state.cleared, Acc (CallStep calls) row
  frontier : Frontier calls state.cleared none state.active
  tracked : ∀ row ∈ scope, state.Tracked calls row

private theorem clearAccessible {calls : Calls} {scope : List Row} {state : State}
    (valid : Certified calls scope state) {row : Row} (cleared : Cleared calls state.cleared row) :
    Acc (CallStep calls) row := by
  rcases cleared with present | leaf
  · exact valid.checked row present
  · exact ⟨_, fun _ edge => by simp [Edge, leaf] at edge⟩

private theorem advance_certifies {calls : Calls} {scope : List Row} {state next : State}
    (valid : Certified calls scope state) (progress : advance calls state = .next next) :
    Certified calls scope next := by
  rcases state with ⟨roots, cleared, active⟩
  unfold advance at progress
  match active with
  | [] =>
    match roots with
    | [] => cases progress
    | row :: rows =>
      dsimp only at progress
      split at progress <;> cases progress
      · rename_i seen
        have now : Cleared calls cleared row := by simpa [State.headState, Cleared] using seen
        refine ⟨valid.checked, trivial, fun target member => ?_⟩
        have := valid.tracked target member
        simp [State.Tracked] at this ⊢; grind
      · refine ⟨valid.checked, ⟨fun _ edge => Or.inl edge, trivial⟩, fun target member => ?_⟩
        have := valid.tracked target member
        simp [State.Tracked] at this ⊢; grind
  | ⟨row, []⟩ :: outer =>
    cases progress
    have front := valid.frontier
    have widen : ∀ target, Cleared calls cleared target → Cleared calls (row :: cleared) target := by
      intro target; simp [Cleared]; grind
    have rowSafe : Acc (CallStep calls) row :=
      ⟨row, fun target edge => clearAccessible valid (by simpa [Available] using front.1 target edge)⟩
    refine ⟨?_, front.2.transfer ?_ widen, fun target member => ?_⟩
    · intro target member
      rcases List.mem_cons.mp member with rfl | prev
      · exact rowSafe
      · exact valid.checked target prev
    · rintro target (prev | eq)
      · exact Or.inl (widen target prev)
      · cases eq; exact Or.inl (Or.inl (.head _))
    · have := valid.tracked target member
      simp [State.Tracked, Cleared] at this ⊢; grind
  | ⟨row, callee :: todo⟩ :: outer =>
    dsimp only at progress
    split at progress
    · cases progress
    · have front := valid.frontier
      split at progress <;> cases progress
      · rename_i seen
        have clearedCallee : Cleared calls cleared callee := by
          simpa [State.headState, Cleared] using seen
        exact ⟨valid.checked, ⟨front.1.consume (child := none) (Or.inl clearedCallee), front.2⟩,
          fun target member => by simpa [State.Tracked] using valid.tracked target member⟩
      · refine ⟨valid.checked, ⟨fun _ edge => Or.inl edge, front.1.consume (Or.inr rfl), front.2⟩,
          fun target member => ?_⟩
        have := valid.tracked target member
        simp [State.Tracked] at this ⊢; grind

private theorem accept_certifies {calls : Calls} {scope : List Row} {s : State} {fuel : Nat}
    (certified : Certified calls scope s) (accepted : run calls fuel s = some .accept) :
    ∀ row ∈ scope, Acc (CallStep calls) row := by
  induction fuel generalizing s with
  | zero => simp [run] at accepted
  | succ fuel ih =>
    cases step : advance calls s with
    | next next => exact ih (advance_certifies certified step) (by simpa [run, step] using accepted)
    | reject => simp [run, step] at accepted
    | accept =>
      rcases s with ⟨roots, cleared, active⟩
      have empty : active = [] ∧ roots = [] := by
        unfold advance at step
        match active with
        | [] =>
          match roots with
          | [] => exact ⟨rfl, rfl⟩
          | _ :: _ => dsimp only at step; split at step <;> cases step
        | ⟨_, []⟩ :: _ => cases step
        | ⟨_, _ :: _⟩ :: _ =>
          dsimp only at step; split at step <;> try split at step
          all_goals cases step
      rcases empty with ⟨rfl, rfl⟩
      exact fun row member =>
        clearAccessible certified (by simpa [State.Tracked] using certified.tracked row member)

private theorem Walk.appendToTransitive {calls : Calls} {a b c : Row}
    (path : Walk calls a b) (head : Relation.TransGen (CallStep calls) c b) :
    Relation.TransGen (CallStep calls) c a := by
  induction path with
  | empty => exact head
  | append _ edge ih => exact ih (.tail head edge)

private theorem Acc.noSelf {r : α → α → Prop} {row : α} (acc : Acc r row) : ¬ r row row := by
  induction acc with
  | intro row _ ih => intro self; exact ih row self self

/-- Acceptance establishes a well-founded call relation rooted at every
    declaration in the scan, even when a declaration has no public caller. -/
theorem run_accepts_accessible_at_roots {calls : Calls} {roots : List Row} {fuel : Nat}
    (accepted : run calls fuel (initial roots) = some .accept) :
    ∀ row ∈ roots, Acc (CallStep calls) row := by
  have cert : Certified calls roots (initial roots) :=
    ⟨by simp [initial], trivial, fun row member => Or.inl member⟩
  exact accept_certifies cert accepted

theorem accessible_no_cycle {calls : Calls} {row : Row} (acc : Acc (CallStep calls) row) :
    ¬CycleAt calls row := by
  rintro ⟨caller, forward, back⟩
  exact Acc.noSelf acc.transGen (forward.appendToTransitive (.single back))

theorem run_accepts_acyclic_at_roots {calls : Calls} {roots : List Row} {fuel : Nat}
    (accepted : run calls fuel (initial roots) = some .accept) :
    ∀ row ∈ roots, ¬CycleAt calls row := by
  intro row member
  exact accessible_no_cycle (run_accepts_accessible_at_roots accepted row member)

/-- The recorded graph suffices to reject every ordinary cycle. The caller
    supplies the finite declaration scan, covering every nonempty pending
    adjacency list, and the invariant for elided edges. -/
theorem accepted_ordinary_acyclic {calls pending : Calls} {certified : Row → Prop} {rank : Row → Nat}
    {roots : List Row} {fuel : Nat} (known : ClosedRank calls certified rank)
    (dropped : ∀ x y, Edge calls x y → (Edge pending x y ∨ certified y))
    (actual : ∀ x y, Edge pending x y → Edge calls x y)
    (covered : ∀ row, row ∈ roots ∨ pending row = [])
    (accepted : run pending fuel (initial roots) = some .accept) : Acyclic calls := by
  intro row cycle
  have pendingCycle := (omitCertified_cycles known dropped actual row).mpr cycle
  rcases covered row with present | leaf
  · exact run_accepts_acyclic_at_roots accepted row present pendingCycle
  · exact accessible_no_cycle ⟨_, fun _ edge => by simp [Edge, leaf] at edge⟩ pendingCycle

def ring (count : Nat) (row : Row) : List Row :=
  if row < count then [(row + 1) % count] else []

theorem ordinaryRing33_rejected :
    run (ring 33) 100 (initial (List.range 33)) = some (.reject 0) := by decide +kernel

theorem markedRing33_accepted :
    let ordinaryCalls := fun row => if row = 32 ∨ row = 31 then [] else ring 33 row
    run ordinaryCalls 150 (initial (List.range 33)) = some .accept := by decide +kernel

end Dewdrop.CallGraph
