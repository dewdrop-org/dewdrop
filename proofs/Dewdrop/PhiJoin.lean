import Dewdrop.RelationLowering

namespace Dewdrop.PhiJoin

open Dewdrop.ScopeFacts Dewdrop.RelationLowering

/-!
Models the scalar phi in `join_branch_edges` and the opcode-24 to opcode-3
rewrite in `prune_folded_branches` (self_host/10_frontend/control.dew). A finite execution
prefix retains both the incoming transfer row and the destination block.
The simulation allows loops and arbitrary block order. The model
assumes a sound live-block certificate and a correspondence between graph
predecessors and the phi's packed edge rows. It does not verify the production
forward liveness scan, predecessor counts, parallel move lists, mutable phis,
or code emission.
-/

structure Cursor (σ : Type) where
  block : Nat
  incoming : Option Nat
  state : σ

structure Arrival where
  block : Nat
  incoming : Option Nat

inductive Exit where
  | transfer (row : Nat) (operation : Transfer)
  | fallthrough (target : Nat)
  | stop

structure Graph (σ : Type) where
  exits : Nat → Exit
  readBool : σ → Nat → Bool
  enter : σ → Arrival → σ

def Graph.route (graph : Graph σ) (cursor : Cursor σ) : Option Arrival :=
  match graph.exits cursor.block with
  | .transfer row op => (op.successor (graph.readBool cursor.state)).map (fun to => ⟨to, some row⟩)
  | .fallthrough to => some ⟨to, none⟩
  | .stop => none

def Graph.step (graph : Graph σ) (cursor : Cursor σ) : Option (Cursor σ) :=
  (graph.route cursor).map fun arrival => ⟨arrival.block, arrival.incoming, graph.enter cursor.state arrival⟩

/-- An execution path in reverse chronological order, excluding the entry
    cursor. Repeated cursors are allowed, including repeated visits to a loop
    header or repeated traversals of the edited branch. -/
inductive Prefix (graph : Graph σ) (entry : Cursor σ) : List (Cursor σ) → Cursor σ → Prop where
  | start : Prefix graph entry [] entry
  | next {trace prev to} :
      Prefix graph entry trace prev → graph.step prev = some to →
      Prefix graph entry (to :: trace) to

def Reaches (graph : Graph σ) (entry cursor : Cursor σ) : Prop :=
  ∃ trace, Prefix graph entry trace cursor

/-- Equality of steps at the original reachable cursors gives equality of
    all finite prefixes in both directions, including exact arrivals. -/
theorem prefix_iff_of_steps_eq {before after : Graph σ} {entry : Cursor σ}
    (agree : ∀ cursor, Reaches before entry cursor → before.step cursor = after.step cursor)
    {trace : List (Cursor σ)} {cursor : Cursor σ} :
    Prefix before entry trace cursor ↔ Prefix after entry trace cursor := by
  constructor
  · intro path
    induction path with
    | start => exact .start
    | @next trace prev to old step ih =>
      exact .next ih ((agree prev ⟨trace, old⟩).symm.trans step)
  · intro path
    induction path with
    | start => exact .start
    | @next trace prev to _ step ih =>
      exact .next ih ((agree prev ⟨trace, ih⟩).trans step)

/-- Change the branch instruction at one block without changing its tape row
    identity. The successor is computed anew at each visit to that block. -/
def Graph.pruneBranch (graph : Graph σ) (edited : Nat) (literal : Option Nat) : Graph σ :=
  { graph with exits := fun block =>
      if block = edited then
        match graph.exits block with
        | .transfer row op => .transfer row (op.prune literal)
        | other => other
      else graph.exits block }

/-- Connects the previous comparison-fold proof to CFG successors. The
    relation result was established in the cursor's active comparison scope. -/
theorem relation_prune_same_successor {tape : Tape} {values : Values} {head row : Nat}
    {test : Test} (aliases : AliasesSound tape values) (reachable : AtScope tape values head)
    (branch : DirectBranch tape row test) :
    let op := readTransfer tape row
    let readBool := readComparisonBool tape values
    (op.prune (boolLiteral (lowerRelation tape head test))).successor readBool =
      op.successor readBool := by
  have result := prune_relation_branch_preserves aliases reachable branch (fun dst => Outcome.returned dst)
  dsimp only at result ⊢
  unfold Transfer.run at result
  cases h₁ : (readTransfer tape row).successor (readComparisonBool tape values) <;>
    cases h₂ : ((readTransfer tape row).prune (boolLiteral (lowerRelation tape head test))).successor
      (readComparisonBool tape values) <;> simp_all

private theorem pruneBranch_same_step {graph : Graph σ} {literal : Option Nat}
    {edited row : Nat} {op : Transfer} {cursor : Cursor σ}
    (transfer : graph.exits edited = .transfer row op)
    (agrees : cursor.block = edited →
      (op.prune literal).successor (graph.readBool cursor.state) =
        op.successor (graph.readBool cursor.state)) :
    (graph.pruneBranch edited literal).step cursor = graph.step cursor := by
  by_cases atEdit : cursor.block = edited
  · simp [Graph.step, Graph.route, Graph.pruneBranch, atEdit, transfer, agrees atEdit]
  · simp [Graph.step, Graph.route, Graph.pruneBranch, atEdit]

theorem pruneBranch_prefix_iff {graph : Graph σ} {entry : Cursor σ}
    {edited row : Nat} {op : Transfer} {literal : Option Nat}
    (transfer : graph.exits edited = .transfer row op)
    (soundAtVisits : ∀ cursor, Reaches graph entry cursor → cursor.block = edited →
      (op.prune literal).successor (graph.readBool cursor.state) =
        op.successor (graph.readBool cursor.state))
    {trace : List (Cursor σ)} {cursor : Cursor σ} :
    Prefix graph entry trace cursor ↔ Prefix (graph.pruneBranch edited literal) entry trace cursor :=
  prefix_iff_of_steps_eq (fun cursor reached =>
    (pruneBranch_same_step transfer (soundAtVisits cursor reached)).symm)

private theorem successor_eq_of_read {op : Transfer} {left right : Nat → Bool}
    (same : left op.input = right op.input) : op.successor left = op.successor right := by
  simp [Transfer.successor, same]

private theorem pruned_successor_eq_of_read {op : Transfer} {left right : Nat → Bool}
    (literal : Option Nat) (same : left op.input = right op.input) :
    (op.prune literal).successor left = (op.prune literal).successor right := by
  unfold Transfer.prune
  split
  · cases literal with
    | none => exact successor_eq_of_read same
    | some bits => simp [Transfer.successor]
  · exact successor_eq_of_read same

theorem relation_branch_prefix_iff {graph : Graph σ} {entry : Cursor σ}
    {tape : Tape} {head edited row : Nat} {test : Test}
    (interpret : σ → Values)
    (readBool : ∀ state, graph.readBool state (word tape (row + 1)) =
      readComparisonBool tape (interpret state) (word tape (row + 1)))
    (transfer : graph.exits edited = .transfer row (readTransfer tape row))
    (branch : DirectBranch tape row test)
    (executesInScope : ∀ cursor, Reaches graph entry cursor → cursor.block = edited →
      AtScope tape (interpret cursor.state) head)
    (aliases : ∀ state, AliasesSound tape (interpret state))
    {trace : List (Cursor σ)} {cursor : Cursor σ} :
    Prefix graph entry trace cursor ↔
      Prefix (graph.pruneBranch edited (boolLiteral (lowerRelation tape head test))) entry trace cursor := by
  apply pruneBranch_prefix_iff transfer
  intro atBranch reached thisBlock
  have same := readBool atBranch.state
  change graph.readBool atBranch.state (readTransfer tape row).input =
    readComparisonBool tape (interpret atBranch.state) (readTransfer tape row).input at same
  exact (pruned_successor_eq_of_read _ same).trans
    ((relation_prune_same_successor (aliases _) (executesInScope atBranch reached thisBlock) branch).trans
      (successor_eq_of_read same).symm)

/-- An over-approximation of reachable blocks. Closure can include backward
    edges and fallthrough. The owner property links transfer-row identities
    to the CFG source block. -/
structure LiveCertificate (graph : Graph σ) (entry : Cursor σ) (live : Nat → Prop)
    (owner : Nat → Nat) : Prop where
  entryMarked : live entry.block
  closed : ∀ prev arrival, live prev.block → graph.route prev = some arrival → live arrival.block
  ownership : ∀ prev arrival edge, graph.route prev = some arrival →
    arrival.incoming = some edge → owner edge = prev.block

private theorem step_route {graph : Graph σ} {prev dst : Cursor σ}
    (transition : graph.step prev = some dst) :
    ∃ arrival, graph.route prev = some arrival ∧
      dst = ⟨arrival.block, arrival.incoming, graph.enter prev.state arrival⟩ := by
  unfold Graph.step at transition
  cases found : graph.route prev with
  | none => simp [found] at transition
  | some arrival =>
    rw [found] at transition
    exact ⟨arrival, rfl, (Option.some.inj transition).symm⟩

theorem LiveCertificate.reached_marked {graph : Graph σ} {entry cursor : Cursor σ}
    {live : Nat → Prop} {owner : Nat → Nat}
    (cert : LiveCertificate graph entry live owner) (reached : Reaches graph entry cursor) :
    live cursor.block := by
  obtain ⟨trace, path⟩ := reached
  induction path with
  | start => exact cert.entryMarked
  | next _ step ih =>
    obtain ⟨arrival, routed, rfl⟩ := step_route step
    exact cert.closed _ arrival ih routed

/-- A reached incoming edge cannot be retired on the ground that its owner
    block is dead. The entry cursor has no incoming edge. -/
theorem LiveCertificate.incoming_marked {graph : Graph σ} {entry cursor : Cursor σ}
    {live : Nat → Prop} {owner : Nat → Nat} {edge : Nat}
    (cert : LiveCertificate graph entry live owner) (entryUnentered : entry.incoming = none)
    (reached : Reaches graph entry cursor) (through : cursor.incoming = some edge) :
    live (owner edge) := by
  obtain ⟨trace, path⟩ := reached
  cases path with
  | start => simp [entryUnentered] at through
  | @next trace prev to old step =>
    obtain ⟨arrival, routed, rfl⟩ := step_route step
    rw [cert.ownership prev arrival edge routed through]
    exact cert.reached_marked ⟨trace, old⟩

/-- Retire outgoing opcode-23 edge rows selected by the dead-region scan. -/
def Graph.retireEdges (graph : Graph σ) (retired : Nat → Bool) : Graph σ :=
  { graph with exits := fun block =>
      match graph.exits block with
      | .transfer row op =>
        if op.opcode = 23 ∧ retired row = true then .stop else .transfer row op
      | exit => exit }

/-- The marked-block certificate suffices to remove edges owned by dead
    blocks. Composing this with branch pruning preserves all prefixes and
    incoming rows in graphs that contain backedges. -/
theorem retireEdges_prefix_iff {graph : Graph σ} {entry cursor : Cursor σ}
    {trace : List (Cursor σ)} {live : Nat → Prop} {owner : Nat → Nat} {retired : Nat → Bool}
    (cert : LiveCertificate graph entry live owner)
    (onlyDead : ∀ edge, retired edge = true → ¬ live (owner edge)) :
    Prefix graph entry trace cursor ↔ Prefix (graph.retireEdges retired) entry trace cursor := by
  apply prefix_iff_of_steps_eq
  intro atBlock reached
  cases exit : graph.exits atBlock.block with
  | stop => simp [Graph.step, Graph.route, Graph.retireEdges, exit]
  | fallthrough target => simp [Graph.step, Graph.route, Graph.retireEdges, exit]
  | transfer row op =>
    have kept : ¬ (op.opcode = 23 ∧ retired row = true) := by
      rintro ⟨isEdge, gone⟩
      have routed : graph.route atBlock = some ⟨op.offset2, some row⟩ := by
        simp [Graph.route, Transfer.successor, exit, isEdge]
      have owned := cert.ownership atBlock _ row routed rfl
      exact onlyDead row gone (owned.symm ▸ cert.reached_marked reached)
    simp [Graph.step, Graph.route, Graph.retireEdges, exit, kept]

structure ScalarValue where
  ty : Nat
  value : Int

def readScalar (tape : Tape) (values : Values) (row : Nat) : ScalarValue :=
  ⟨word tape (row + 6), values row⟩

def PhiInput (tape : Tape) (phi edge : Nat) : Prop :=
  edge ≠ 0 ∧ (edge = word tape (phi + 1) ∨ edge = word tape (phi + 2))

/-- Links installed by `join_branch_edges`: phi +1/+2 name the two edges,
    edge +2 targets the join and edge +6 points back to the phi. The value row
    in edge +1 has the type stored in phi +6. -/
structure PackedPhi (tape : Tape) (join phi : Nat) : Prop where
  row : ValidRow tape phi
  opcode : word tape phi = 24
  block : ValidRow tape join
  blockOpcode : word tape join = 21
  inputs : ∀ edge, PhiInput tape phi edge →
    ValidRow tape edge ∧ word tape edge = 23 ∧ word tape (edge + 2) = join ∧
      word tape (edge + 6) = phi ∧ ValidRow tape (word tape (edge + 1)) ∧
      word tape (word tape (edge + 1) + 6) = word tape (phi + 6)
  earlierInput : ∀ edge, PhiInput tape phi edge → word tape (edge + 1) < phi

def readPhi (tape : Tape) (values : Values) (edge : Nat) : ScalarValue :=
  readScalar tape values (word tape (edge + 1))

def activeEdge (tape : Tape) (edge : Nat) : Bool :=
  edge != 0 && word tape edge == 23

/-- The exclusive-live-edge test used by `prune_folded_branches`. -/
def singleEdge (marked : Tape) (phi : Nat) : Option Nat :=
  let yes := word marked (phi + 1)
  let no := word marked (phi + 2)
  let left := activeEdge marked yes
  let right := activeEdge marked no
  if left != right then some (if left then yes else no) else none

private theorem singleEdge_unique {marked : Tape} {phi edge chosen : Nat}
    (selected : singleEdge marked phi = some chosen)
    (candidate : PhiInput marked phi edge) (active : activeEdge marked edge = true) :
    edge = chosen := by
  obtain ⟨_, side⟩ := candidate
  cases hy : activeEdge marked (word marked (phi + 1)) <;>
    cases hn : activeEdge marked (word marked (phi + 2)) <;>
    rcases side with left | right <;> simp_all [singleEdge]

/-- Facts about the tape after edge retirement, before collapsing this phi.
    The marking certificate guarantees that a candidate from a reachable
    owner still has opcode 23. Retained inputs keep their type and source. -/
structure MarkedPhi (before marked : Tape) (phi : Nat) (live : Nat → Prop)
    (owner : Nat → Nat) : Prop where
  first : word marked (phi + 1) = word before (phi + 1)
  second : word marked (phi + 2) = word before (phi + 2)
  ty : word marked (phi + 6) = word before (phi + 6)
  retained : ∀ edge, PhiInput before phi edge → live (owner edge) → word marked edge = 23
  source : ∀ edge, PhiInput before phi edge → word marked edge = 23 →
    word marked (edge + 1) = word before (edge + 1) ∧
    ValidRow marked (word marked (edge + 1)) ∧
    word marked (word marked (edge + 1) + 6) = word before (word before (edge + 1) + 6)

structure AliasRow where
  opcode : Nat
  source : Nat
  ty : Nat

def collapsePhi (marked : Tape) (phi : Nat) : Option AliasRow :=
  (singleEdge marked phi).map fun edge =>
    ⟨3, unalias marked (word marked (edge + 1)), word marked (phi + 6)⟩

def CallHomesBackward (tape : Tape) : Prop :=
  ∀ row, ValidRow tape row → callHome tape row ≤ row

private theorem aliasWalk_le {tape : Tape} {values : Values}
    (aliases : AliasesSound tape values) {fuel row : Nat} (valid : ValidRow tape row) :
    aliasWalk tape fuel row ≤ row := by
  induction fuel generalizing row with
  | zero => exact Nat.le_refl _
  | succ fuel ih =>
    cases follows : followsAlias tape row with
    | false => simp [aliasWalk, follows]
    | true =>
      obtain ⟨inputValid, earlier, _⟩ := aliases.step row valid follows
      simpa [aliasWalk, follows] using Nat.le_trans (ih inputValid) (Nat.le_of_lt earlier)

private theorem unalias_le {tape : Tape} {values : Values}
    (aliases : AliasesSound tape values) (homes : CallHomesBackward tape)
    {row : Nat} (valid : ValidRow tape row) : unalias tape row ≤ row := by
  have fuel : row < tape.size + 1 := by have := valid.2.2; omega
  have rootValid := (aliasWalk_complete aliases valid fuel).1
  exact Nat.le_trans (homes _ rootValid) (aliasWalk_le aliases valid)

/-- A CFG correspondence premise for this particular scalar phi. It rules out
    an unlisted predecessor or an implicit fallthrough to a scalar phi. -/
def JoinEntries (graph : Graph σ) (tape : Tape) (join phi : Nat) : Prop :=
  ∀ prev arrival, graph.route prev = some arrival → arrival.block = join →
    ∃ edge, arrival.incoming = some edge ∧ PhiInput tape phi edge

theorem reached_phi_input {graph : Graph σ} {entry cursor : Cursor σ}
    {tape : Tape} {join phi : Nat}
    (entries : JoinEntries graph tape join phi) (notEntry : entry.block ≠ join)
    (reached : Reaches graph entry cursor) (atJoin : cursor.block = join) :
    ∃ edge, cursor.incoming = some edge ∧ PhiInput tape phi edge := by
  obtain ⟨trace, path⟩ := reached
  cases path with
  | start => exact (notEntry atJoin).elim
  | @next trace prev to old step =>
    obtain ⟨arrival, routed, rfl⟩ := step_route step
    exact entries prev arrival routed atJoin

/-- A phi collapse on a reachable join reads exactly the old incoming scalar
    including its type tag. Payload and type of the surviving source are
    preserved through the compiler's alias walk. -/
theorem collapsePhi_preserves {graph : Graph σ} {entry cursor : Cursor σ}
    {before marked : Tape} {join phi : Nat} {live : Nat → Prop} {owner : Nat → Nat}
    {values : Values} {alias : AliasRow}
    (cert : LiveCertificate graph entry live owner) (entryUnentered : entry.incoming = none)
    (entries : JoinEntries graph before join phi) (notEntry : entry.block ≠ join)
    (packed : PackedPhi before join phi) (marks : MarkedPhi before marked phi live owner)
    (valueAliases : AliasesSound marked values)
    (typeAliases : AliasesSound marked (fun row => Int.ofNat (word marked (row + 6))))
    (homes : CallHomesBackward marked)
    (reached : Reaches graph entry cursor) (atJoin : cursor.block = join)
    (rewritten : collapsePhi marked phi = some alias) :
    ∃ edge, cursor.incoming = some edge ∧ alias.opcode = 3 ∧
      alias.ty = word before (phi + 6) ∧
      readScalar marked values alias.source = readPhi before values edge ∧
      (readPhi before values edge).ty = alias.ty ∧
      ValidRow marked alias.source ∧ alias.source < phi := by
  obtain ⟨edge, incoming, candidate⟩ := reached_phi_input entries notEntry reached atJoin
  have kept := marks.retained edge candidate (cert.incoming_marked entryUnentered reached incoming)
  have active : activeEdge marked edge = true := by simp [activeEdge, candidate.1, kept]
  have candidateMarked : PhiInput marked phi edge := by
    simpa [PhiInput, marks.first, marks.second] using candidate
  unfold collapsePhi at rewritten
  cases found : singleEdge marked phi with
  | none => simp [found] at rewritten
  | some chosen =>
    rw [found] at rewritten
    have equal := singleEdge_unique found candidateMarked active
    subst chosen
    cases rewritten
    obtain ⟨source, inputValid, inputTy⟩ := marks.source edge candidate kept
    obtain ⟨targetValid, valueEq⟩ := unalias_preserves valueAliases inputValid
    have typeEq := Int.ofNat_inj.mp (unalias_preserves typeAliases inputValid).2
    have declared := (packed.inputs edge candidate).2.2.2.2.2
    have older := packed.earlierInput edge candidate
    have canonicalOlder := unalias_le valueAliases homes inputValid
    refine ⟨edge, incoming, rfl, marks.ty, ?_, ?_, targetValid, ?_⟩
    · unfold readPhi
      simp only [readScalar]
      rw [typeEq, valueEq, inputTy, source]
    · simpa [readPhi, readScalar, marks.ty] using declared
    · change unalias marked (word marked (edge + 1)) < phi
      rw [source] at canonicalOlder ⊢
      exact Nat.lt_of_le_of_lt canonicalOlder older

/-- Observing a phi at block entry. The alias case records the value available
    to later uses of the phi slot, without modeling a copy instruction. -/
def Graph.withPhi (graph : Graph Values) (join phi : Nat)
    (input : Values → Arrival → Option Int) : Graph Values :=
  { graph with enter := fun state arrival =>
      let entered := graph.enter state arrival
      if arrival.block = join then
        match input state arrival with
        | none => entered
        | some value => fun row => if row = phi then value else entered row
      else entered }

def Graph.withIncomingPhi (graph : Graph Values) (tape : Tape) (join phi : Nat) : Graph Values :=
  graph.withPhi join phi (fun state arrival =>
    arrival.incoming.map (fun edge => (readPhi tape state edge).value))

def Graph.withPhiAlias (graph : Graph Values) (join phi : Nat) (alias : AliasRow) : Graph Values :=
  graph.withPhi join phi (fun state _ => some (state alias.source))

/-- The typed alias rewrite preserves all prefixes after branch pruning. The
    input graph can be the result of `pruneBranch`; the previous theorem
    relates its prefixes to the source graph. A loop that later reads the
    joined slot therefore sees the same value on each reachable iteration. -/
theorem collapsePhi_prefix_iff {graph : Graph Values} {entry cursor : Cursor Values}
    {before marked : Tape} {join phi : Nat} {live : Nat → Prop} {owner : Nat → Nat}
    {alias : AliasRow} {trace : List (Cursor Values)}
    (cert : LiveCertificate (graph.withIncomingPhi before join phi) entry live owner)
    (entryUnentered : entry.incoming = none)
    (entries : JoinEntries (graph.withIncomingPhi before join phi) before join phi)
    (notEntry : entry.block ≠ join)
    (packed : PackedPhi before join phi) (marks : MarkedPhi before marked phi live owner)
    (valueAliases : ∀ prev, Reaches (graph.withIncomingPhi before join phi) entry prev →
      AliasesSound marked prev.state)
    (typeAliases : AliasesSound marked (fun row => Int.ofNat (word marked (row + 6))))
    (homes : CallHomesBackward marked) (rewritten : collapsePhi marked phi = some alias) :
    Prefix (graph.withIncomingPhi before join phi) entry trace cursor ↔
      Prefix (graph.withPhiAlias join phi alias) entry trace cursor := by
  let original := graph.withIncomingPhi before join phi
  let replacement := graph.withPhiAlias join phi alias
  have originalRoutes (prev : Cursor Values) : original.route prev = graph.route prev := rfl
  have replacementRoutes (prev : Cursor Values) : replacement.route prev = graph.route prev := rfl
  apply prefix_iff_of_steps_eq
  intro prev reached
  change original.step prev = replacement.step prev
  cases routed : graph.route prev with
  | none => simp [Graph.step, originalRoutes, replacementRoutes, routed]
  | some arrival =>
    by_cases entersJoin : arrival.block = join
    · let dst : Cursor Values := ⟨arrival.block, arrival.incoming, original.enter prev.state arrival⟩
      have stepped : original.step prev = some dst := by simp [Graph.step, originalRoutes, routed, dst]
      have dstReached : Reaches original entry dst := by
        obtain ⟨path, previous⟩ := reached
        exact ⟨dst :: path, .next previous stepped⟩
      obtain ⟨edge, incoming, _, _, same, _⟩ := collapsePhi_preserves cert entryUnentered entries notEntry
        packed marks (valueAliases prev reached) typeAliases homes dstReached entersJoin rewritten
      change arrival.incoming = some edge at incoming
      have payload : prev.state alias.source = (readPhi before prev.state edge).value :=
        congrArg ScalarValue.value same
      unfold Graph.step
      rw [originalRoutes, replacementRoutes, routed]
      simp [original, replacement, Graph.withIncomingPhi, Graph.withPhiAlias,
        Graph.withPhi, entersJoin, incoming, payload]
    · unfold Graph.step
      rw [originalRoutes, replacementRoutes, routed]
      simp [original, replacement, Graph.withIncomingPhi, Graph.withPhiAlias, Graph.withPhi, entersJoin]

/-- A surviving arm's phi value may be aliased, but its arm-only false
    comparison is no certificate for removing a guard on a different
    execution that reaches the join. This is the observable failure if the
    optimizer consults that arm's fact head instead of the restored head. -/
theorem arm_false_fact_cannot_discharge_join_guard {tape : Tape} {values : Values}
    {arm : Nat} {test : Test} {next : Outcome α}
    (armOnly : boolLiteral (lowerRelation tape arm test) = some 0)
    (otherIncoming : test.op.holdsOn (values test.left) (values test.right))
    (continues : next ≠ .trapped 4) :
    (emitPanicGuard (boolLiteral (lowerRelation tape arm test))).run
      (evalComparison values test) next ≠ runSourceGuard (evalComparison values test) next := by
  have triggers : evalComparison values test = true :=
    (test.op.holds_intOrder (values test.left) (values test.right)).mpr otherIncoming
  simpa [armOnly, emitPanicGuard, PanicRow.run, runSourceGuard, triggers] using continues

end Dewdrop.PhiJoin
