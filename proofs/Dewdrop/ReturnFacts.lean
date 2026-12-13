import Std

/-! Constant-return propagation over direct-call dependencies in
`self_host/20_midend/return_facts.dew`. Facts describe successful returns. The model
uses the exit and call-dependency equations produced by collection.
The emitting pass still executes calls whose successful results it replaces. -/
namespace Dewdrop.ReturnFacts

inductive Fact where
  | unseen
  | exact (bits : UInt64)
  | varying
  deriving DecidableEq, Repr

def Allows : Fact → UInt64 → Prop
  | .unseen, _ => False
  | .exact a, b => a = b
  | .varying, _ => True

def Below (a b : Fact) := ∀ bits, Allows a bits → Allows b bits

theorem below_refl (a : Fact) : Below a a := fun _ h => h

theorem below_trans {a b c : Fact} (h : Below a b) (k : Below b c) : Below a c :=
  fun v hv => k v (h v hv)

def join : Fact → Fact → Fact
  | .unseen, b => b
  | a, .unseen => a
  | .exact a, .exact b => if a = b then .exact a else .varying
  | _, _ => .varying

theorem join_left (a b : Fact) : Below a (join a b) := by
  cases a <;> cases b <;> simp [Below, join, Allows]
  rename_i a b; by_cases h : a = b <;> simp [h]

theorem join_right (a b : Fact) : Below b (join a b) := by
  cases a <;> cases b <;> simp [Below, join, Allows]
  rename_i a b; by_cases h : a = b <;> simp [h]

theorem join_least {a b c : Fact} (h : Below a c) (k : Below b c) : Below (join a b) c := by
  cases a <;> cases b <;> simp only [join] <;> first | assumption | skip
  split
  · exact h
  · cases c with
    | unseen => exact (h _ rfl).elim
    | exact _ => exact absurd ((h _ rfl).symm.trans (k _ rfl)) ‹_›
    | varying => exact fun _ _ => trivial

def rank : Fact → Nat
  | .unseen => 0 | .exact _ => 1 | .varying => 2

theorem changed_increases {a b : Fact} (changed : join a b ≠ a) :
    rank a < rank (join a b) := by
  cases a <;> cases b <;> simp_all [join, rank]
  split at changed <;> simp_all

/-- Module words +6, +7 and +16. A finalized exact fact (2) can be
    imported but only provisional equation rows (3, 4, 5) can be updated. -/
structure Cell where
  tag : UInt32
  bits : UInt64
  deriving DecidableEq, Repr

def Cell.fact (c : Cell) : Fact :=
  if c.tag = 2 || c.tag = 5 then .exact c.bits else if c.tag = 3 then .varying else .unseen

def provisional (f : Fact) (stale : UInt64) : Cell :=
  match f with
  | .unseen => ⟨4, stale⟩ | .exact bits => ⟨5,bits⟩ | .varying => ⟨3,stale⟩

def merge (before incoming : Cell) : Cell :=
  if before.tag = 3 then before
  else if incoming.tag = 3 then {before with tag := 3}
  else if incoming.tag = 2 || incoming.tag = 5 then
    if before.tag = 5 && before.bits != incoming.bits then {before with tag := 3}
    else ⟨5, incoming.bits⟩
  else before

theorem merge_models (f : Fact) (stale : UInt64) (incoming : Cell) :
    (merge (provisional f stale) incoming).fact = join f incoming.fact := by
  obtain ⟨tag, bits⟩ := incoming
  by_cases t2 : tag = 2 <;> by_cases t3 : tag = 3 <;> by_cases t5 : tag = 5 <;>
    cases f <;> simp [merge, provisional, Cell.fact, join, t2, t3, t5] <;>
    try (split <;> simp_all)

def publish (c : Cell) : Cell := {c with tag := if c.tag = 5 then 2 else 3}

theorem publish_exact {c : Cell} (ok : (publish c).tag = 2) :
    c.fact = .exact (publish c).bits := by
  simp [publish] at ok ⊢
  simp [Cell.fact, ok]

abbrev Table := Nat → Fact
abbrev Edges := Nat → List Nat

/-- Edges point from a returned callee to every caller that forwards its result.
    Leaves describe direct exits, including arbitrary results of unmodeled operations. -/
inductive Returns (seed : Table) (users : Edges) : Nat → UInt64 → Prop where
  | localExit {row bits} (possible : Allows (seed row) bits) : Returns seed users row bits
  | callExit {callee caller bits} (edge : caller ∈ users callee)
      (inner : Returns seed users callee bits) : Returns seed users caller bits

def Closed (users : Edges) (facts : Table) :=
  ∀ callee caller, caller ∈ users callee → Below (facts callee) (facts caller)

theorem closed_sound {seed facts : Table} {users : Edges}
    (covers : ∀ row, Below (seed row) (facts row)) (closed : Closed users facts)
    {row bits} (returned : Returns seed users row bits) : Allows (facts row) bits := by
  induction returned with
  | localExit h => exact covers _ _ h
  | callExit e _ ih => exact closed _ _ e _ ih

structure Work where
  facts : Table
  pending : List Nat

private def update (table : Table) (row : Nat) (fact : Fact) : Table :=
  fun i => if i = row then fact else table i

def relax (incoming : Fact) (s : Work) (row : Nat) : Work :=
  let next := join (s.facts row) incoming
  if next = s.facts row then s else
    ⟨update s.facts row next, if row ∈ s.pending then s.pending else s.pending ++ [row]⟩

private theorem relax_facts (v : Fact) (s : Work) (row i : Nat) :
    (relax v s row).facts i = if i = row then join (s.facts row) v else s.facts i := by
  by_cases same : join (s.facts row) v = s.facts row <;>
    by_cases eq : i = row <;> simp [relax, same, eq, update]

private theorem relax_pending (v : Fact) (s : Work) (row i : Nat) (h : i ∈ s.pending) :
    i ∈ (relax v s row).pending := by
  simp only [relax]; split
  · exact h
  · split <;> simp [h]

structure Advanced (s t : Work) : Prop where
  grows : ∀ i, Below (s.facts i) (t.facts i)
  kept : ∀ i ∈ s.pending, i ∈ t.pending
  changed : ∀ i, t.facts i = s.facts i ∨ i ∈ t.pending

private theorem advance_refl (s : Work) : Advanced s s :=
  ⟨fun _ => below_refl _, fun _ h => h, fun _ => Or.inl rfl⟩

private theorem advance_trans {s t u : Work} (h : Advanced s t) (k : Advanced t u) : Advanced s u :=
  ⟨fun i => below_trans (h.grows i) (k.grows i),
   fun i hi => k.kept i (h.kept i hi),
   fun i => (k.changed i).elim (fun eq => (h.changed i).imp eq.trans (k.kept i)) Or.inr⟩

private theorem relax_advance (v : Fact) (s : Work) (row : Nat) : Advanced s (relax v s row) := by
  refine ⟨fun i => ?_, relax_pending v s row, fun i => ?_⟩
  · rw [relax_facts]; split
    · subst i; exact join_left _ _
    · exact below_refl _
  · by_cases eq : i = row
    · subst i
      by_cases same : join (s.facts row) v = s.facts row <;> simp [relax, same]
      split <;> simp_all
    · exact Or.inl (by simp [relax_facts, eq])

private theorem foldl_preserves {α β : Type} (P : β → Prop) (f : β → α → β) :
    ∀ (xs : List α) (s : β), P s → (∀ w x, P w → x ∈ xs → P (f w x)) → P (xs.foldl f s)
  | [], _, hs, _ => hs
  | x :: rest, s, hs, step =>
    foldl_preserves P f rest (f s x) (step s x hs List.mem_cons_self)
      fun w y hw hy => step w y hw (List.mem_cons_of_mem _ hy)

private theorem batch (v : Fact) (rows : List Nat) (s : Work) :
    let t := rows.foldl (relax v) s
    Advanced s t ∧ ∀ i ∈ rows, Below v (t.facts i) := by
  induction rows generalizing s with
  | nil => exact ⟨advance_refl _, by simp⟩
  | cons r rs ih =>
    let mid := relax v s r
    obtain ⟨h, seen⟩ := ih mid
    refine ⟨advance_trans (relax_advance ..) h, ?_⟩
    intro i hi
    rcases List.mem_cons.mp hi with eq | tail
    · subst i
      exact below_trans (by simpa [mid, relax_facts] using join_right (s.facts r) v) (h.grows r)
    · exact seen _ tail

def Ready (users : Edges) (s : Work) :=
  ∀ i, i ∈ s.pending ∨ ∀ user ∈ users i, Below (s.facts i) (s.facts user)

def pop (users : Edges) (s : Work) : Work :=
  match s.pending with
  | [] => s
  | r :: rest => (users r).foldl (relax (s.facts r)) ⟨s.facts,rest⟩

theorem pop_ready (users : Edges) (s : Work) (ok : Ready users s) : Ready users (pop users s) := by
  obtain ⟨f, q⟩ := s
  cases q with
  | nil => exact ok
  | cons r tail =>
    obtain ⟨h, pushed⟩ := batch (f r) (users r) ⟨f,tail⟩
    intro i
    rcases h.changed i with same | p
    · by_cases eq : i = r
      · subst i; exact Or.inr (fun caller edge => same ▸ pushed caller edge)
      · rcases ok i with pending | done
        · exact Or.inl (h.kept i ((List.mem_cons.mp pending).resolve_left eq))
        · exact Or.inr (fun caller edge => same ▸ below_trans (done caller edge) (h.grows caller))
    · exact Or.inl p

inductive Drain (users : Edges) : Work → Work → Prop where
  | finish (s : Work) (empty : s.pending = []) : Drain users s s
  | step (s : Work) {t : Work} (ran : Drain users (pop users s) t) : Drain users s t

theorem drain_closed {users : Edges} {s t : Work} (run : Drain users s t) (ok : Ready users s) :
    Closed users t.facts := by
  induction run with
  | finish s h =>
    intro i j edge
    exact ((ok i).resolve_left (by simp [h])) j edge
  | step s _ ih => exact ih (pop_ready users s ok)

theorem pop_grows (users : Edges) (s : Work) : ∀ i, Below (s.facts i) ((pop users s).facts i) := by
  obtain ⟨facts, queue⟩ := s
  cases queue with
  | nil => exact fun _ => below_refl _
  | cons row rest => exact (batch (facts row) (users row) ⟨facts, rest⟩).1.grows

theorem drain_grows {users : Edges} {s t : Work} (run : Drain users s t) :
    ∀ i, Below (s.facts i) (t.facts i) := by
  induction run with
  | finish => exact fun _ => below_refl _
  | step s _ ih => exact fun i => below_trans (pop_grows users s i) (ih i)

private def credit (rows : List Nat) (facts : Table) : Nat :=
  (rows.map fun row => 2 - rank (facts row)).sum

private theorem rank_bound (fact : Fact) : rank fact ≤ 2 := by cases fact <;> simp [rank]

private theorem relax_rank (v : Fact) (s : Work) (row i : Nat) :
    rank (s.facts i) ≤ rank ((relax v s row).facts i) := by
  rw [relax_facts]; split
  · subst i
    by_cases same : join (s.facts row) v = s.facts row
    · simp [same]
    · exact Nat.le_of_lt (changed_increases same)
  · exact Nat.le_refl _

private theorem relax_credit (v : Fact) (s : Work) (row : Nat) :
    ∀ rows, credit rows (relax v s row).facts ≤ credit rows s.facts
  | [] => Nat.le_refl _
  | i :: rest => by
    have := relax_rank v s row i; have := relax_credit v s row rest
    simp only [credit, List.map_cons, List.sum_cons] at *; omega

private theorem relax_spends (v : Fact) (s : Work) (row : Nat)
    (changed : join (s.facts row) v ≠ s.facts row) :
    ∀ rows, row ∈ rows → credit rows (relax v s row).facts < credit rows s.facts
  | [], h => by simp at h
  | i :: rest, h => by
    rcases List.mem_cons.mp h with rfl | further
    · have := relax_credit v s row rest; have := changed_increases changed
      have := rank_bound (join (s.facts row) v)
      simp only [credit, List.map_cons, List.sum_cons] at *
      rw [relax_facts, ite_eq_left rfl]; omega
    · have := relax_spends v s row changed rest further; have := relax_rank v s row i
      simp only [credit, List.map_cons, List.sum_cons] at *; omega

/-- Each queued row costs one step. Every new enqueue is paid for by a
strictly higher lattice rank at a row in the finite equation list. -/
def capacity (rows : List Nat) (s : Work) : Nat :=
  credit rows s.facts + s.pending.length

private theorem relax_capacity (rows : List Nat) (v : Fact) (s : Work) (row : Nat)
    (member : row ∈ rows) : capacity rows (relax v s row) ≤ capacity rows s := by
  by_cases same : join (s.facts row) v = s.facts row
  · simp [relax, same]
  · have := relax_spends v s row same rows member
    have : (relax v s row).pending.length ≤ s.pending.length + 1 := by
      by_cases already : row ∈ s.pending <;> simp [relax, same, already]
    unfold capacity; omega

theorem pop_spends (users : Edges) (rows : List Nat)
    (supported : ∀ i j, j ∈ users i → j ∈ rows)
    (s : Work) (notEmpty : s.pending ≠ []) :
    capacity rows (pop users s) < capacity rows s := by
  obtain ⟨facts, _ | ⟨row, rest⟩⟩ := s
  · contradiction
  · have bound := foldl_preserves (fun w => capacity rows w ≤ capacity rows ⟨facts, rest⟩) _
      (users row) ⟨facts, rest⟩ (Nat.le_refl _) fun w u hw hu =>
        Nat.le_trans (relax_capacity rows (facts row) w u (supported row u hu)) hw
    exact Nat.lt_of_le_of_lt bound (by simp [capacity])

def run (users : Edges) : Nat → Work → Work
  | 0, s => s
  | fuel + 1, s => if s.pending.isEmpty then s else run users fuel (pop users s)

theorem run_drains (users : Edges) (rows : List Nat)
    (supported : ∀ i j, j ∈ users i → j ∈ rows) (fuel : Nat) (s : Work)
    (enough : capacity rows s ≤ fuel) : Drain users s (run users fuel s) := by
  induction fuel generalizing s with
  | zero => exact .finish s (List.length_eq_zero_iff.mp (by unfold capacity at enough; omega))
  | succ next ih =>
    by_cases empty : s.pending = []
    · simpa [run, empty] using Drain.finish (users := users) s empty
    · have := pop_spends users rows supported s empty
      simp only [run, List.isEmpty_iff, empty, ite_false]
      exact .step s (ih _ (by omega))

/-- Source equations list their callee dependencies. The production builder
prepends one use for each occurrence, preserving duplicate dependencies. -/
def reverseUsers (rows : List Nat) (depends : Edges) : Edges :=
  fun callee => (rows.flatMap fun caller =>
    ((depends caller).filter (· == callee)).map (fun _ => caller)).reverse

theorem mem_reverseUsers {rows : List Nat} {depends : Edges} {callee caller : Nat} :
    caller ∈ reverseUsers rows depends callee ↔ caller ∈ rows ∧ callee ∈ depends caller := by
  simp only [reverseUsers, List.mem_reverse, List.mem_flatMap, List.mem_map, List.mem_filter, beq_iff_eq]
  exact ⟨fun ⟨_, hr, _, ⟨hd, hdep⟩, rfl⟩ => ⟨hr, hdep ▸ hd⟩,
         fun ⟨hr, hd⟩ => ⟨caller, hr, callee, ⟨hd, rfl⟩, rfl⟩⟩

private def addInitial (caller : Nat) (s : Work) : Work :=
  if s.facts caller = .unseen ∨ caller ∈ s.pending then s
  else {s with pending := s.pending ++ [caller]}

private theorem addInitial_facts (caller : Nat) (s : Work) : (addInitial caller s).facts = s.facts := by
  unfold addInitial; split <;> rfl

private def importCallees (callees : List Nat) (s : Work) (caller : Nat) : Work :=
  callees.foldl (fun current callee => relax (current.facts callee) current caller) s

/-- Scan one caller's dependencies before the dequeue phase. A changed
caller can enter the abstract queue during the scan: no other row enters
until that caller's entire dependency list has been scanned. -/
def seedCaller (depends : Edges) (s : Work) (caller : Nat) : Work :=
  addInitial caller (importCallees (depends caller) s caller)

private theorem importCallees_spec (callees : List Nat) (s : Work) (caller : Nat) :
    let t := importCallees callees s caller
    Advanced s t ∧
    (∀ callee ∈ callees, Below (s.facts callee) (t.facts caller)) ∧
    (∀ i, i ≠ caller → t.facts i = s.facts i) := by
  induction callees generalizing s with
  | nil => exact ⟨advance_refl _, by simp, fun _ _ => rfl⟩
  | cons callee rest ih =>
    let mid := relax (s.facts callee) s caller
    obtain ⟨progress, imported, unchanged⟩ := ih mid
    have grown := relax_advance (s.facts callee) s caller
    refine ⟨advance_trans grown progress, fun input present => ?_, fun i other =>
      (unchanged i other).trans (by simp [mid, relax_facts, other])⟩
    rcases List.mem_cons.mp present with rfl | later
    · exact below_trans (by simpa [mid, relax_facts] using join_right (s.facts caller) (s.facts input))
        (progress.grows caller)
    · exact below_trans (grown.grows input) (imported input later)

private theorem seedCaller_spec (depends : Edges) (s : Work) (caller : Nat) :
    let t := seedCaller depends s caller
    Advanced s t ∧
    (∀ callee ∈ depends caller, Below (s.facts callee) (t.facts caller)) ∧
    (t.facts caller = .unseen ∨ caller ∈ t.pending) ∧
    (∀ i, i ≠ caller → t.facts i = s.facts i) := by
  let mid := importCallees (depends caller) s caller
  obtain ⟨progress, imported, unchanged⟩ := importCallees_spec (depends caller) s caller
  have hAdv : Advanced mid (addInitial caller mid) := by
    unfold addInitial; split
    · exact advance_refl _
    · exact ⟨fun _ => below_refl _, fun _ h => List.mem_append_left _ h, fun _ => Or.inl rfl⟩
  have hQueued : (addInitial caller mid).facts caller = .unseen ∨ caller ∈ (addInitial caller mid).pending := by
    unfold addInitial; split
    · assumption
    · exact Or.inr (by simp)
  unfold seedCaller
  exact ⟨advance_trans progress hAdv, by simpa only [addInitial_facts] using imported,
    hQueued, by simpa only [addInitial_facts] using unchanged⟩

private theorem seed_fold_spec (rows : List Nat) (depends : Edges) (s : Work) :
    let t := rows.foldl (seedCaller depends) s
    Advanced s t ∧
    (∀ caller ∈ rows, ∀ callee ∈ depends caller, Below (s.facts callee) (t.facts caller)) ∧
    (∀ i ∈ rows, t.facts i = .unseen ∨ i ∈ t.pending) ∧
    (∀ i ∉ rows, t.facts i = s.facts i) := by
  induction rows generalizing s with
  | nil => exact ⟨advance_refl _, by simp, by simp, fun _ _ => rfl⟩
  | cons caller rest ih =>
    obtain ⟨first, imported, queued, kept⟩ := seedCaller_spec depends s caller
    obtain ⟨later, received, enqueued, unchanged⟩ := ih (seedCaller depends s caller)
    refine ⟨advance_trans first later, fun row member callee edge => ?_, fun row member => ?_, fun row outside => ?_⟩
    · rcases List.mem_cons.mp member with rfl | inRest
      · exact below_trans (imported callee edge) (later.grows row)
      · exact below_trans (first.grows callee) (received row inRest callee edge)
    · rcases List.mem_cons.mp member with rfl | inRest
      · exact (later.changed row).elim (fun same => queued.imp (same.trans ·) (later.kept row)) Or.inr
      · exact enqueued row inRest
    · exact (unchanged row fun h => outside (List.mem_cons_of_mem _ h)).trans
        (kept row fun h => outside (h ▸ List.mem_cons_self))

def seedWork (rows : List Nat) (depends : Edges) (seed : Table) : Work :=
  rows.foldl (seedCaller depends) ⟨seed, []⟩

theorem initialize_covers (rows : List Nat) (depends : Edges) (seed : Table) :
    ∀ row, Below (seed row) ((seedWork rows depends seed).facts row) :=
  (seed_fold_spec rows depends ⟨seed, []⟩).1.grows

/-- The scan queues every non-bottom equation and imports every finalized
callee before propagation. A bottom equation has no result to propagate. -/
theorem initialize_ready (rows : List Nat) (depends : Edges) (seed : Table) :
    Ready (reverseUsers rows depends) (seedWork rows depends seed) := by
  obtain ⟨_, received, enqueued, outside⟩ := seed_fold_spec rows depends ⟨seed, []⟩
  intro row
  by_cases inside : row ∈ rows
  · rcases enqueued row inside with empty | queued
    · exact Or.inr fun _ _ bits h => by simp [seedWork, empty, Allows] at h
    · exact Or.inl queued
  · refine Or.inr fun caller edge => ?_
    obtain ⟨member, dep⟩ := mem_reverseUsers.mp edge
    simpa [seedWork, outside row inside] using received caller member row dep

def fixedPoint (rows : List Nat) (depends : Edges) (seed : Table) : Work :=
  let s := seedWork rows depends seed
  run (reverseUsers rows depends) (capacity rows s) s

theorem fixedPoint_drains (rows : List Nat) (depends : Edges) (seed : Table) :
    Drain (reverseUsers rows depends) (seedWork rows depends seed) (fixedPoint rows depends seed) :=
  run_drains _ rows (fun _ _ edge => (mem_reverseUsers.mp edge).1) _ _ (Nat.le_refl _)

theorem fixedPoint_closed (rows : List Nat) (depends : Edges) (seed : Table) :
    Closed (reverseUsers rows depends) (fixedPoint rows depends seed).facts :=
  drain_closed (fixedPoint_drains rows depends seed) (initialize_ready rows depends seed)

theorem fixedPoint_covers (rows : List Nat) (depends : Edges) (seed : Table) :
    ∀ row, Below (seed row) ((fixedPoint rows depends seed).facts row) :=
  fun row => below_trans (initialize_covers rows depends seed row)
    (drain_grows (fixedPoint_drains rows depends seed) row)

private theorem bounded_relax {bound : Table} {s : Work}
    (bounded : ∀ i, Below (s.facts i) (bound i)) {v : Fact} {row : Nat} (hv : Below v (bound row)) :
    ∀ i, Below ((relax v s row).facts i) (bound i) := fun i => by
  rw [relax_facts]; split
  · subst i; exact join_least (bounded row) hv
  · exact bounded i

/-- Before publication, the queue computes the least closed extension of
the initial facts. Publication can conservatively widen a bottom result. -/
theorem fixedPoint_least (rows : List Nat) (depends : Edges) (seed bound : Table)
    (covers : ∀ i, Below (seed i) (bound i)) (closed : Closed (reverseUsers rows depends) bound) :
    ∀ i, Below ((fixedPoint rows depends seed).facts i) (bound i) := by
  let P (w : Work) := ∀ i, Below (w.facts i) (bound i)
  have hseed : ∀ w caller, P w → caller ∈ rows → P (seedCaller depends w caller) := fun w caller hw hcaller => by
    simpa only [P, seedCaller, addInitial_facts, importCallees] using
      foldl_preserves P _ (depends caller) w hw fun u callee hu hdep =>
        bounded_relax hu (below_trans (hu callee) (closed callee caller (mem_reverseUsers.mpr ⟨hcaller, hdep⟩)))
  have hpop : ∀ w, P w → P (pop (reverseUsers rows depends) w) := by
    rintro ⟨facts, _ | ⟨callee, rest⟩⟩ hw
    · exact hw
    · exact foldl_preserves P _ (reverseUsers rows depends callee) ⟨facts, rest⟩ hw fun u caller hu hedge =>
        bounded_relax hu (below_trans (hw callee) (closed callee caller hedge))
  have hdrain : ∀ {s t}, Drain (reverseUsers rows depends) s t → P s → P t := by
    intro s t h; induction h with
    | finish => exact id
    | step s _ ih => exact fun hs => ih (hpop s hs)
  exact hdrain (fixedPoint_drains rows depends seed) (foldl_preserves P _ rows ⟨seed, []⟩ covers hseed)

/-- Tag 5 becomes exact tag 2. Tag 4 and tag 3 publish tag 3. Words left
behind when a row becomes varying do not contribute to its published fact. -/
def finalize (rows : List Nat) (facts : Table) : Table :=
  fun row => if row ∈ rows then (publish (provisional (facts row) 0)).fact else facts row

theorem finalize_covers (rows : List Nat) (facts : Table) (row : Nat) :
    Below (facts row) (finalize rows facts row) := by
  unfold finalize; split
  · cases facts row <;> simp [publish, provisional, Cell.fact, Below, Allows]
  · exact below_refl _

def solve (rows : List Nat) (depends : Edges) (seed : Table) : Table :=
  finalize rows (fixedPoint rows depends seed).facts

/-- Every finite successful return through the collected direct-call
equations is allowed by the fact published for that routine. -/
theorem solve_sound {rows : List Nat} {depends : Edges} {seed : Table} {row : Nat} {bits : UInt64}
    (returns : Returns seed (reverseUsers rows depends) row bits) :
    Allows (solve rows depends seed row) bits :=
  finalize_covers rows _ row bits
    (closed_sound (fixedPoint_covers rows depends seed) (fixedPoint_closed rows depends seed) returns)

theorem solve_exact_sound {rows : List Nat} {depends : Edges} {seed : Table} {row : Nat}
    {expected bits : UInt64} (published : solve rows depends seed row = .exact expected)
    (returns : Returns seed (reverseUsers rows depends) row bits) : bits = expected := by
  have h := solve_sound returns; rw [published] at h; exact h.symm

end Dewdrop.ReturnFacts
