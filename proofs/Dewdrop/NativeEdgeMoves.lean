import Dewdrop.ControlTape

/-!
Native edge copies at the level of allocated storage homes. The fast
scheduler in `native_scalar_moves` selects the first unblocked move and
saves the last pending move's source on a stall. The fallback in
`native_edge` snapshots ordinary sources, then writes the primary phi
and restores the ordinary snapshots in reverse order.

Equal home IDs denote the same storage. Destination homes are distinct
after allocation, the scratch storage is disjoint from those homes, and
each abstract read and write transfers one complete value. These
physical-home and width conditions are premises of the model.
-/
namespace Dewdrop.NativeEdgeMoves

inductive Source (α : Type) where
  | home (id : Nat)
  | literal (value : α)
  deriving Repr, DecidableEq

def Source.location : Source α → Option Nat
  | .home id => some id
  | .literal _ => none

abbrev Homes (α : Type) := Nat → α

def Source.read (homes : Homes α) : Source α → α
  | .home id => homes id
  | .literal value => value

structure Copy (α : Type) where
  dst : Nat
  src : Source α
  deriving Repr, DecidableEq

def destinations (moves : List (Copy α)) : List Nat := moves.map Copy.dst

def sourceHomes (moves : List (Copy α)) : List Nat :=
  moves.filterMap fun move => move.src.location

def needsMove (move : Copy α) : Bool := move.src.location != some move.dst

def write (homes : Homes α) (dst : Nat) (value : α) : Homes α :=
  fun id => if id = dst then value else homes id

structure State (α : Type) where
  homes : Homes α
  saved : Option (Nat × α)

def State.savedHome (state : State α) : Option Nat := state.saved.map Prod.fst

def State.read (state : State α) : Source α → α
  | .literal value => value
  | .home id =>
    match state.saved with
    | some (home, value) => if id = home then value else state.homes id
    | none => state.homes id

inductive Action (α : Type) where
  | save (home : Nat)
  | copy (move : Copy α)
  deriving Repr, DecidableEq

def execute (state : State α) : Action α → State α
  | .save home => { state with saved := some (home, state.homes home) }
  | .copy move => { state with homes := write state.homes move.dst (state.read move.src) }

def runActions (state : State α) (actions : List (Action α)) : State α :=
  actions.foldl execute state

def ready (saved : Option Nat) (pending : List (Copy α)) (move : Copy α) : Bool :=
  (saved == some move.dst) || !(sourceHomes pending).contains move.dst

private def pick (eligible : β → Bool) : List β → Option (β × List β)
  | [] => none
  | move :: rest =>
    if eligible move then some (move, rest)
    else (pick eligible rest).map fun (selected, remaining) => (selected, move :: remaining)

private theorem pick_some (eligible : β → Bool) (pending : List β) {selected : β}
    {remaining : List β} (chosen : pick eligible pending = some (selected, remaining)) :
    eligible selected = true ∧ List.Perm pending (selected :: remaining) := by
  induction pending generalizing selected remaining with
  | nil => simp [pick] at chosen
  | cons first rest ih =>
    by_cases h : eligible first = true
    · simp only [pick, h, ↓reduceIte, Option.some.injEq, Prod.mk.injEq] at chosen
      obtain ⟨rfl, rfl⟩ := chosen
      exact ⟨h, .refl _⟩
    · simp only [pick, h, Bool.false_eq_true, ↓reduceIte, Option.map_eq_some_iff] at chosen
      obtain ⟨⟨found, later⟩, next, eq⟩ := chosen
      obtain ⟨rfl, rfl⟩ := Prod.mk.inj eq
      obtain ⟨ok, perm⟩ := ih next
      exact ⟨ok, (perm.cons first).trans (.swap _ _ _)⟩

private theorem pick_none (eligible : β → Bool) (pending : List β) :
    pick eligible pending = none ↔ ∀ move ∈ pending, eligible move = false := by
  induction pending with
  | nil => simp [pick]
  | cons first rest ih =>
    by_cases readyNow : eligible first = true <;> simp [pick, readyNow, ih]

private theorem in_sourceHomes {pending : List (Copy α)} {move : Copy α} {home : Nat}
    (member : move ∈ pending) (source : move.src.location = some home) :
    home ∈ sourceHomes pending :=
  List.mem_filterMap.mpr ⟨move, member, source⟩

private theorem stalled (pending : List (Copy α)) (saved : Option Nat)
    (distinct : (destinations pending).Nodup)
    (noneReady : pick (ready saved pending) pending = none) :
    sourceHomes pending ⊆ destinations pending ∧
      (∀ home, saved = some home → home ∉ sourceHomes pending) ∧
      ∀ move ∈ pending, ∃ home, move.src.location = some home := by
  have blocked (move) (h : move ∈ pending) :
      saved ≠ some move.dst ∧ move.dst ∈ sourceHomes pending := by
    simpa [ready, Bool.or_eq_false_iff] using (pick_none _ pending).mp noneReady move h
  have cover : destinations pending ⊆ sourceHomes pending := fun _ h =>
    let ⟨m, hm, eq⟩ := List.mem_map.mp h; eq ▸ (blocked m hm).2
  have lenLe : (sourceHomes pending).length ≤ (destinations pending).length := by
    simpa [destinations, sourceHomes] using List.length_filterMap_le (fun m : Copy α => m.src.location) pending
  have reverse : sourceHomes pending ⊆ destinations pending := by
    intro id occurs
    by_cases belongs : id ∈ destinations pending
    · exact belongs
    have exceeds := (List.nodup_cons.mpr ⟨belongs, distinct⟩).length_le_of_subset
      (fun _ h => (List.mem_cons.mp h).elim (· ▸ occurs) (cover ·))
    simp only [List.length_cons] at exceeds
    omega
  refine ⟨reverse, fun home held used => ?_, fun move member => ?_⟩
  · obtain ⟨m, hm, eq⟩ := List.mem_map.mp (reverse used)
    exact (blocked m hm).1 (eq ▸ held)
  · cases pos : move.src.location with
    | some home => exact ⟨home, rfl⟩
    | none =>
      have short : (sourceHomes pending).length < pending.length :=
        List.length_filterMap_lt_length_iff_exists.mpr ⟨move, member, pos⟩
      have enough := distinct.length_le_of_subset cover
      simp only [destinations, List.length_map] at enough
      omega

private structure Round (α : Type) where
  save : Option Nat
  selected : Copy α
  remaining : List (Copy α)

private def chooseRound (pending : List (Copy α)) (saved : Option Nat) : Option (Round α) :=
  match pick (ready saved pending) pending with
  | some (move, rest) => some ⟨none, move, rest⟩
  | none => do
    let move ← pending.getLast?
    let home ← move.src.location
    let (selected, rest) ← pick (ready (some home) pending) pending
    return ⟨some home, selected, rest⟩

private def Round.actions (round : Round α) : List (Action α) :=
  round.save.toList.map Action.save ++ [.copy round.selected]

private def Round.nextSaved (round : Round α) (old : Option Nat) : Option Nat :=
  round.save.or old

private def Round.capture (round : Round α) (state : State α) : State α :=
  match round.save with
  | some home => execute state (.save home)
  | none => state

private def Round.perform (round : Round α) (state : State α) : State α :=
  execute (round.capture state) (.copy round.selected)

private theorem round_exists (pending : List (Copy α)) (saved : Option Nat)
    (nonempty : pending ≠ []) (distinct : (destinations pending).Nodup) :
    ∃ round, chooseRound pending saved = some round := by
  cases picked : pick (ready saved pending) pending with
  | some pair => exact ⟨⟨none, pair.1, pair.2⟩, by simp [chooseRound, picked]⟩
  | none =>
    have blocked := stalled pending saved distinct picked
    obtain ⟨src, source⟩ := blocked.2.2 _ (List.getLast_mem nonempty)
    obtain ⟨dest, existsDest, same⟩ := List.mem_map.mp
      (blocked.1 (in_sourceHomes (List.getLast_mem nonempty) source))
    cases afterSave : pick (ready (some src) pending) pending with
    | none =>
      have := (pick_none _ pending).mp afterSave dest existsDest
      simp [ready, same] at this
    | some pair =>
      exact ⟨⟨some src, pair.1, pair.2⟩, by
        simp [chooseRound, picked, List.getLast?_eq_some_getLast nonempty, source, afterSave]⟩

private theorem chooseRound_spec {pending : List (Copy α)} {saved : Option Nat}
    {round : Round α} (chosen : chooseRound pending saved = some round) :
    List.Perm pending (round.selected :: round.remaining) ∧
      ready (round.nextSaved saved) pending round.selected = true ∧
      (round.save.isSome → pick (ready saved pending) pending = none) := by
  cases picked : pick (ready saved pending) pending with
  | some pair =>
    obtain rfl : ⟨none, pair.1, pair.2⟩ = round := by simpa [chooseRound, picked] using chosen
    obtain ⟨ok, perm⟩ := pick_some _ _ picked
    exact ⟨perm, ok, by simp⟩
  | none =>
    simp only [chooseRound, picked, Option.bind_eq_bind, Option.bind_eq_some_iff,
      Option.pure_def, Option.some.injEq] at chosen
    obtain ⟨_, _, home, _, ⟨_, _⟩, found, rfl⟩ := chosen
    obtain ⟨ok, perm⟩ := pick_some _ _ found
    exact ⟨perm, ok, fun _ => rfl⟩

private theorem Round.capture_homes (round : Round α) (state : State α) :
    (round.capture state).homes = state.homes := by
  cases eq : round.save <;> simp [Round.capture, eq, execute]

private theorem Round.capture_savedHome (round : Round α) (state : State α) :
    (round.capture state).savedHome = round.nextSaved state.savedHome := by
  cases eq : round.save <;> simp [Round.capture, Round.nextSaved, State.savedHome, eq, execute]

private theorem Round.run_actions (round : Round α) (state : State α) (rest : List (Action α)) :
    runActions state (round.actions ++ rest) = runActions (round.perform state) rest := by
  cases eq : round.save <;> simp [Round.actions, Round.perform, Round.capture, runActions, eq]

private theorem Round.capture_read {round : Round α} {state : State α}
    {pending : List (Copy α)} (distinct : (destinations pending).Nodup)
    (chosen : chooseRound pending state.savedHome = some round)
    {move : Copy α} (member : move ∈ pending) :
    (round.capture state).read move.src = state.read move.src := by
  cases saveEq : round.save with
  | none => simp [Round.capture, saveEq]
  | some captured =>
    have available := (stalled pending state.savedHome distinct
      ((chooseRound_spec chosen).2.2 (by simp [saveEq]))).2.1
    cases sourceEq : move.src with
    | literal _ => rfl
    | home src =>
      have unused : state.savedHome ≠ some src := fun held =>
        available src held (in_sourceHomes member (by simp [sourceEq, Source.location]))
      cases held : state.saved with
      | none => by_cases same : src = captured <;> simp [Round.capture, saveEq, State.read, execute, held, same]
      | some pair =>
        have neq : src ≠ pair.1 := by simpa [State.savedHome, held, eq_comm] using unused
        by_cases same : src = captured
        · subst src; simp [Round.capture, saveEq, State.read, execute, held, neq]
        · simp [Round.capture, saveEq, State.read, execute, held, neq, same]

private theorem copy_preserves_read (state : State α) {pending : List (Copy α)}
    {selected move : Copy α} (allowed : ready state.savedHome pending selected = true)
    (member : move ∈ pending) :
    (execute state (.copy selected)).read move.src = state.read move.src := by
  cases sourceEq : move.src with
  | literal _ => rfl
  | home src =>
    by_cases same : src = selected.dst
    · subst src
      have used : selected.dst ∈ sourceHomes pending :=
        in_sourceHomes member (by simp [sourceEq, Source.location])
      have savedHere : state.savedHome = some selected.dst := by simpa [ready, used] using allowed
      cases held : state.saved with
      | none => simp [State.savedHome, held] at savedHere
      | some pair =>
        have eq : pair.1 = selected.dst := by simpa [State.savedHome, held] using savedHere
        simp [State.read, execute, held, eq]
    · cases held : state.saved <;> simp [State.read, execute, held, write, same]

private def scheduleFuel : Nat → List (Copy α) → Option Nat → Option (List (Action α))
  | _, [], _ => some []
  | 0, _ :: _, _ => none
  | fuel + 1, move :: rest, saved => do
    let round ← chooseRound (move :: rest) saved
    let actions ← scheduleFuel fuel round.remaining (round.nextSaved saved)
    return round.actions ++ actions

private theorem round_destinations {pending : List (Copy α)} {round : Round α}
    (perm : List.Perm pending (round.selected :: round.remaining))
    (distinct : (destinations pending).Nodup) :
    round.selected.dst ∉ destinations round.remaining ∧ (destinations round.remaining).Nodup :=
  List.nodup_cons.mp ((perm.map Copy.dst).nodup distinct)

private theorem scheduleFuel_exists (fuel : Nat) (pending : List (Copy α)) (saved : Option Nat)
    (enough : pending.length ≤ fuel) (distinct : (destinations pending).Nodup) :
    ∃ actions, scheduleFuel fuel pending saved = some actions := by
  induction fuel generalizing pending saved with
  | zero =>
    cases pending with
    | nil => exact ⟨[], rfl⟩
    | cons _ _ => simp at enough
  | succ fuel ih =>
    cases pending with
    | nil => exact ⟨[], rfl⟩
    | cons move rest =>
      obtain ⟨round, chosen⟩ := round_exists (move :: rest) saved (by simp) distinct
      have perm := (chooseRound_spec chosen).1
      have fits : round.remaining.length ≤ fuel := by have := perm.length_eq; simp at this enough; omega
      obtain ⟨restActions, scheduled⟩ := ih _ (round.nextSaved saved) fits (round_destinations perm distinct).2
      exact ⟨round.actions ++ restActions, by simp [scheduleFuel, chosen, scheduled]⟩

/-- Each destination gets the value read from the initial state, and every
other home keeps its initial value. -/
def ParallelResult (initial : State α) (moves : List (Copy α)) (out : Homes α) : Prop :=
  (∀ move ∈ moves, out move.dst = initial.read move.src) ∧
  (∀ home ∉ destinations moves, out home = initial.homes home)

private theorem scheduleFuel_sound (fuel : Nat) (pending : List (Copy α)) (state : State α)
    (distinct : (destinations pending).Nodup) {actions : List (Action α)}
    (scheduled : scheduleFuel fuel pending state.savedHome = some actions) :
    ParallelResult state pending (runActions state actions).homes := by
  induction fuel generalizing pending state actions with
  | zero => cases pending <;> simp_all [scheduleFuel, ParallelResult, runActions]
  | succ fuel ih =>
    cases pending with
    | nil => simp_all [scheduleFuel, ParallelResult, runActions]
    | cons first rest =>
      simp only [scheduleFuel, Option.bind_eq_bind, Option.bind_eq_some_iff,
        Option.pure_def, Option.some.injEq] at scheduled
      obtain ⟨round, chosen, restActions, more, rfl⟩ := scheduled
      rw [Round.run_actions]
      obtain ⟨perm, allowed, _⟩ := chooseRound_spec chosen
      obtain ⟨dstFree, tailDistinct⟩ := round_destinations perm distinct
      have result := ih round.remaining (round.perform state) tailDistinct
        ((round.capture_savedHome state).symm ▸ more)
      refine ⟨fun move member => ?_, fun home outside => ?_⟩
      · rcases List.mem_cons.mp (perm.mem_iff.mp member) with rfl | remaining
        · rw [result.2 _ dstFree]
          simpa only [Round.perform, execute, write, ↓reduceIte] using
            round.capture_read distinct chosen (perm.mem_iff.mpr (by simp))
        · rw [result.1 _ remaining]
          exact (copy_preserves_read (round.capture state)
            (round.capture_savedHome state ▸ allowed) member).trans
            (round.capture_read distinct chosen member)
      · have noDest : home ∉ round.selected.dst :: destinations round.remaining :=
          fun h => outside ((perm.map Copy.dst).mem_iff.mpr h)
        rw [result.2 home (fun h => noDest (List.mem_cons_of_mem _ h))]
        have neq : home ≠ round.selected.dst := fun h => noDest (by simp [h])
        simp [Round.perform, execute, write, neq, round.capture_homes]

def State.initial (homes : Homes α) : State α := ⟨homes, none⟩

@[simp] theorem State.initial_read (homes : Homes α) (src : Source α) :
    (State.initial homes).read src = src.read homes := by
  cases src <;> rfl

private theorem filtered_distinct {moves : List (Copy α)} (distinct : (destinations moves).Nodup) :
    (destinations (moves.filter needsMove)).Nodup :=
  (List.filter_sublist.map Copy.dst).nodup distinct

private theorem same_destination {moves : List (Copy α)} (distinct : (destinations moves).Nodup)
    {one two : Copy α} (memberOne : one ∈ moves) (memberTwo : two ∈ moves)
    (same : one.dst = two.dst) : one = two := by
  induction moves with
  | nil => simp at memberOne
  | cons head rest ih =>
    obtain ⟨outside, tailDistinct⟩ := List.nodup_cons.mp distinct
    rcases List.mem_cons.mp memberOne with rfl | afterOne <;>
      rcases List.mem_cons.mp memberTwo with rfl | afterTwo
    · rfl
    · exact (outside (List.mem_map.mpr ⟨_, afterTwo, same.symm⟩)).elim
    · exact (outside (List.mem_map.mpr ⟨_, afterOne, same⟩)).elim
    · exact ih tailDistinct afterOne afterTwo

private theorem filtered_result {homes out : Homes α} {moves : List (Copy α)}
    (distinct : (destinations moves).Nodup)
    (result : ParallelResult (State.initial homes) (moves.filter needsMove) out) :
    ParallelResult (State.initial homes) moves out := by
  refine ⟨fun move member => ?_, fun home outside =>
    result.2 _ (fun kept => outside ((List.filter_sublist.map Copy.dst).subset kept))⟩
  by_cases req : needsMove move = true
  · exact result.1 _ (List.mem_filter.mpr ⟨member, req⟩)
  have omitted : move.src.location = some move.dst := by simpa [needsMove] using req
  have outside : move.dst ∉ destinations (moves.filter needsMove) := by
    intro assigned
    obtain ⟨other, kept, same⟩ := List.mem_map.mp assigned
    obtain ⟨mOther, kOther⟩ := List.mem_filter.mp kept
    exact req (same_destination distinct mOther member same ▸ kOther)
  rw [result.2 _ outside, State.initial_read]
  cases srcEq : move.src with
  | literal _ => simp [srcEq, Source.location] at omitted
  | home src =>
    obtain rfl : src = move.dst := by simpa [srcEq, Source.location] using omitted
    rfl

/-- Ordered scalar fast-path schedule, starting without a held source. The
64-row bound is a property of the emitter's pending mask. This scheduler also
accepts larger move lists. -/
def schedule (moves : List (Copy α)) : Option (List (Action α)) :=
  let pending := moves.filter needsMove
  scheduleFuel pending.length pending none

theorem schedule_exists (moves : List (Copy α)) (distinct : (destinations moves).Nodup) :
    ∃ actions, schedule moves = some actions :=
  scheduleFuel_exists _ _ _ (Nat.le_refl _) (filtered_distinct distinct)

theorem schedule_sound (homes : Homes α) {moves : List (Copy α)} {actions : List (Action α)}
    (distinct : (destinations moves).Nodup) (scheduled : schedule moves = some actions) :
    ParallelResult (State.initial homes) moves (runActions (State.initial homes) actions).homes :=
  filtered_result distinct (scheduleFuel_sound _ _ _ (filtered_distinct distinct) scheduled)

private def snapshot (homes : Homes α) (moves : List (Copy α)) : List (Nat × α) :=
  moves.map fun move => (move.dst, move.src.read homes)

private def snapshotStack (homes : Homes α) (moves : List (Copy α)) : List (Nat × α) :=
  moves.foldl (fun stack move => (move.dst, move.src.read homes) :: stack) []

private theorem snapshotStack_eq (homes : Homes α) (moves : List (Copy α)) :
    snapshotStack homes moves = (snapshot homes moves).reverse := by
  have go (stack : List (Nat × α)) :
      moves.foldl (fun stack move => (move.dst, move.src.read homes) :: stack) stack =
        (snapshot homes moves).reverse ++ stack := by
    induction moves generalizing stack with
    | nil => simp [snapshot]
    | cons head tail ih => simp [snapshot, ih, List.reverse_cons]
  simpa [snapshotStack] using go []

private def commit (homes : Homes α) (saved : List (Nat × α)) : Homes α :=
  saved.foldl (fun current pair => write current pair.1 pair.2) homes

private theorem commit_preserves_other (homes : Homes α) (saved : List (Nat × α)) {id : Nat}
    (outside : id ∉ saved.map Prod.fst) : commit homes saved id = homes id := by
  induction saved generalizing homes with
  | nil => rfl
  | cons first rest ih =>
    have later := ih (write homes first.1 first.2) (fun occurs => outside (by simp [occurs]))
    have unequal : id ≠ first.1 := fun same => outside (by simp [same])
    simpa [commit, write, unequal] using later

private theorem commit_at (homes : Homes α) (saved : List (Nat × α))
    (distinct : (saved.map Prod.fst).Nodup) {pair : Nat × α} (member : pair ∈ saved) :
    commit homes saved pair.1 = pair.2 := by
  induction saved generalizing homes with
  | nil => simp at member
  | cons first rest ih =>
    obtain ⟨outside, tailDistinct⟩ := List.nodup_cons.mp distinct
    rcases List.mem_cons.mp member with rfl | later
    · have preserved := commit_preserves_other (write homes pair.1 pair.2) rest outside
      simpa [commit, write] using preserved
    · exact ih (write homes first.1 first.2) tailDistinct later

private theorem snapshot_result (homes : Homes α) (moves : List (Copy α)) (saved : List (Nat × α))
    (distinct : (destinations moves).Nodup) (perm : List.Perm (snapshot homes moves) saved) :
    ParallelResult (State.initial homes) moves (commit homes saved) := by
  have destinationsMatch : List.Perm (destinations moves) (saved.map Prod.fst) := by
    simpa [snapshot, destinations, List.map_map, Function.comp_def] using perm.map Prod.fst
  refine ⟨?_, ?_⟩
  · intro move member
    rw [State.initial_read]
    exact commit_at homes saved (destinationsMatch.nodup distinct) <|
      perm.mem_iff.mp (List.mem_map.mpr ⟨move, member, rfl⟩)
  · intro home outside
    exact commit_preserves_other homes saved (fun member => outside (destinationsMatch.mem_iff.mpr member))

/-- The fallback saves each ordinary source in linked-list order. The list
of snapshots models either reserved registers or disjoint spill storage.
The primary move is committed before ordinary moves in reverse order. -/
def fallback (homes : Homes α) (primary : Option (Copy α)) (ordinary : List (Copy α)) : Homes α :=
  let saved := snapshotStack homes (ordinary.filter needsMove)
  let primaryWrite := snapshot homes (primary.toList.filter needsMove)
  commit (commit homes primaryWrite) saved

theorem fallback_sound (homes : Homes α) (primary : Option (Copy α)) (ordinary : List (Copy α))
    (distinct : (destinations (primary.toList ++ ordinary)).Nodup) :
    ParallelResult (State.initial homes) (primary.toList ++ ordinary) (fallback homes primary ordinary) := by
  apply filtered_result distinct
  unfold fallback
  rw [snapshotStack_eq]
  simp only [commit, ← List.foldl_append]
  apply snapshot_result _ _ _ (filtered_distinct distinct)
  simp only [List.filter_append, snapshot, List.map_append]
  exact (List.reverse_perm _).symm.append_left _

/-- Model `native_edge` at the point where aliases and physical homes have
been resolved. An absent ordinary position is a dead row, which still
occupies a position in the fast path's 64-bit mask. -/
def nativeEdge (homes : Homes α) (primary : Option (Copy α))
    (positions : List (Option (Copy α))) : Option (Homes α) :=
  let ordinary := positions.filterMap id
  if positions.length ≤ 64 ∧ (primary.toList.filter needsMove).isEmpty then
    (schedule ordinary).map fun actions => (runActions (State.initial homes) actions).homes
  else
    some (fallback homes primary ordinary)

theorem nativeEdge_sound (homes : Homes α) (primary : Option (Copy α))
    (positions : List (Option (Copy α)))
    (distinct : (destinations (primary.toList ++ positions.filterMap id)).Nodup) :
    ∃ out, nativeEdge homes primary positions = some out ∧
      ParallelResult (State.initial homes) (primary.toList ++ positions.filterMap id) out := by
  let ordinary := positions.filterMap id
  by_cases fast : positions.length ≤ 64 ∧ (primary.toList.filter needsMove).isEmpty
  · have tailDistinct : (destinations ordinary).Nodup :=
      ((List.sublist_append_right primary.toList ordinary).map Copy.dst).nodup distinct
    obtain ⟨actions, scheduled⟩ := schedule_exists ordinary tailDistinct
    refine ⟨(runActions (State.initial homes) actions).homes,
      by unfold nativeEdge; rw [ite_eq_left fast, show schedule (positions.filterMap id) = some actions from scheduled]; rfl,
      filtered_result distinct ?_⟩
    simpa [List.filter_append, List.isEmpty_iff.mp fast.2, ordinary] using
      scheduleFuel_sound _ _ (State.initial homes) (filtered_distinct tailDistinct) scheduled
  · exact ⟨_, by unfold nativeEdge; rw [ite_eq_right fast], fallback_sound homes primary ordinary distinct⟩

section ControlTapeBridge

/-- A register argument can resolve to an allocated home or an immediate. -/
abbrev TapeSource := Source (Option ControlTape.Value)

/-- Map a CFG edge's source arguments and destination parameters to resolved
homes. The two maps allow allocation to differ across the block boundary. -/
def edgeCopies (resolveSource : Nat → TapeSource) (targetHome : Nat → Nat) (params args : List Nat) :
    List (Copy (Option ControlTape.Value)) :=
  (params.zip args).map fun pair => ⟨targetHome pair.1, resolveSource pair.2⟩

theorem edgeCopies_destinations (resolveSource : Nat → TapeSource) (targetHome : Nat → Nat)
    {params args : List Nat}
    (arity : params.length ≤ args.length) :
    destinations (edgeCopies resolveSource targetHome params args) = params.map targetHome := by
  simpa [destinations, edgeCopies, List.map_map, Function.comp_def] using
    congrArg (List.map targetHome) (List.map_fst_zip arity)

/-- A home-level parallel copy realizes every bound block parameter of a
successful CFG transfer, including on back edges. `realizes` relates the
resolved live sources to the predecessor register map. -/
theorem transfer_parameter_sound {program : ControlTape.Program} {regs : ControlTape.Registers}
    {edge : ControlTape.Edge} {target : ControlTape.Block} {next : ControlTape.State}
    (found : ControlTape.findBlock program edge.target = some target)
    (taken : ControlTape.transfer program regs edge = .next next)
    (resolveSource : Nat → TapeSource) (targetHome : Nat → Nat) {homes out : Homes (Option ControlTape.Value)}
    (realizes : ∀ id ∈ edge.args, (resolveSource id).read homes = ControlTape.lookup regs id)
    (result : ParallelResult (State.initial homes)
      (edgeCopies resolveSource targetHome target.params edge.args) out)
    {index param source : Nat} (parameterAt : target.params[index]? = some param)
    (argumentAt : edge.args[index]? = some source) :
    out (targetHome param) = ControlTape.lookup next.regs param := by
  have member : (param, source) ∈ target.params.zip edge.args :=
    List.mem_of_getElem? (List.getElem?_zip_eq_some.mpr ⟨parameterAt, argumentAt⟩)
  have copied := result.1 ⟨targetHome param, resolveSource source⟩
    (List.mem_map.mpr ⟨(param, source), member, rfl⟩)
  rw [State.initial_read] at copied
  exact copied.trans ((realizes source (List.mem_of_getElem? argumentAt)).trans
    (ControlTape.transfer_simultaneous found taken parameterAt argumentAt).symm)

/-- With SSA register numbers as the homes, the whole post-edge register
map agrees pointwise, including registers outside the destination list. -/
theorem transfer_lookup_sound {program : ControlTape.Program} {regs : ControlTape.Registers}
    {edge : ControlTape.Edge} {target : ControlTape.Block} {next : ControlTape.State}
    (found : ControlTape.findBlock program edge.target = some target)
    (taken : ControlTape.transfer program regs edge = .next next)
    (arity : target.params.length = edge.args.length)
    {out : Homes (Option ControlTape.Value)}
    (result : ParallelResult (State.initial (ControlTape.lookup regs))
      (edgeCopies Source.home id target.params edge.args) out) : out = ControlTape.lookup next.regs := by
  funext reg
  by_cases belongs : reg ∈ target.params
  · obtain ⟨index, paramAt⟩ := List.mem_iff_getElem?.mp belongs
    cases argAt : edge.args[index]? with
    | none =>
      have := (List.getElem?_eq_some_iff.mp paramAt).choose
      have := List.getElem?_eq_none_iff.mp argAt
      omega
    | some _ => exact transfer_parameter_sound found taken _ _ (fun _ _ => rfl) result paramAt argAt
  · exact (result.2 reg (by simpa [edgeCopies_destinations Source.home id (Nat.le_of_eq arity)] using belongs)).trans
      (ControlTape.transfer_preserves_other found taken belongs).symm

/-- Compose scheduling with CFG argument binding. The emitter can designate
one copy as primary and use any linked row order. The permutation premise
identifies the modeled native requests with the CFG transfer to validate. -/
theorem nativeEdge_transfer {program : ControlTape.Program} {regs : ControlTape.Registers}
    {edge : ControlTape.Edge} {target : ControlTape.Block} {next : ControlTape.State}
    (found : ControlTape.findBlock program edge.target = some target)
    (taken : ControlTape.transfer program regs edge = .next next)
    (resolveSource : Nat → TapeSource) (targetHome : Nat → Nat) (homes : Homes (Option ControlTape.Value))
    (realizes : ∀ id ∈ edge.args, (resolveSource id).read homes = ControlTape.lookup regs id)
    (primary : Option (Copy (Option ControlTape.Value))) (positions : List (Option (Copy (Option ControlTape.Value))))
    (sameCopies : List.Perm (primary.toList ++ positions.filterMap id)
      (edgeCopies resolveSource targetHome target.params edge.args))
    (distinct : (destinations (edgeCopies resolveSource targetHome target.params edge.args)).Nodup) :
    ∃ out, nativeEdge homes primary positions = some out ∧
      ∀ (index param source : Nat), target.params[index]? = some param → edge.args[index]? = some source →
        out (targetHome param) = ControlTape.lookup next.regs param := by
  obtain ⟨out, ran, result⟩ := nativeEdge_sound homes primary positions
    ((sameCopies.map Copy.dst).symm.nodup distinct)
  have corresponds : ParallelResult (State.initial homes)
      (edgeCopies resolveSource targetHome target.params edge.args) out :=
    ⟨fun move occurs => result.1 move (sameCopies.mem_iff.mpr occurs),
      fun home outside => result.2 home (fun member => outside ((sameCopies.map Copy.dst).mem_iff.mp member))⟩
  exact ⟨out, ran, fun _ _ _ => transfer_parameter_sound found taken _ _ realizes corresponds⟩

end ControlTapeBridge

end Dewdrop.NativeEdgeMoves
