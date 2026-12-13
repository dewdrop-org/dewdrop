import Std

/-! Native allocation rules shared by the weighted GP and YMM passes in
`self_host/30_backends/native_tape.dew` and `native_simd.dew`, the unplaced scalar-home scan
in `native_tape.dew`, and two scratch allocators in `native_vec_loops.dew`.
Packed links, weights, and row intervals enter as decoded lists and endpoints.
The proofs assume the input intervals cover actual live uses and the supplied
register restrictions cover the relevant clobbers. Phi aliasing and general
emitter correctness are separate obligations. -/
namespace Dewdrop.NativeAllocation

structure Interval where
  first : Nat
  last : Nat
  deriving DecidableEq, Repr

def Interval.Ordered (interval : Interval) : Prop := interval.first ≤ interval.last

def Interval.LiveAt (interval : Interval) (row : Nat) : Prop :=
  interval.first ≤ row ∧ row ≤ interval.last

/-- The production test uses closed intervals. Touching endpoints conflict. -/
def Interval.Disjoint (left right : Interval) : Prop :=
  left.last < right.first ∨ right.last < left.first

instance (left right : Interval) : Decidable (left.Disjoint right) :=
  inferInstanceAs (Decidable (_ ∨ _))

theorem disjoint_live_impossible {left right : Interval} {row : Nat}
    (split : left.Disjoint right) (leftLive : left.LiveAt row) (rightLive : right.LiveAt row) : False := by
  obtain ⟨_, _⟩ := leftLive
  obtain ⟨_, _⟩ := rightLive
  rcases split with before | after <;> omega

structure Lease where
  interval : Interval
  pinned : Bool
  deriving DecidableEq, Repr

abbrev Occupancy := Nat → List Lease

/-- For the GP loop, pinned and malformed resident intervals reject reuse.
The volatile and YMM loops have no pinned entries and prefilter malformed
intervals, so the same test specializes to their overlap check. -/
def admits (occupancy : Occupancy) (candidate : Lease) (register : Nat) : Bool :=
  (occupancy register).all fun old =>
    !old.pinned && decide (old.interval.first ≤ old.interval.last) &&
      decide (candidate.interval.Disjoint old.interval)

def Coherent (occupancy : Occupancy) : Prop :=
  ∀ r, (occupancy r).Pairwise (fun left right => left.interval.Disjoint right.interval)

/-- The production scan takes the first acceptable register in its supplied
order. Weight sorting only determines the order of jobs fed to this scan. -/
def firstFit (candidates : List α) (allowed : α → Bool) : Option α := candidates.find? allowed

theorem firstFit_selected (allowed : α → Bool) (candidates : List α) (chosen : α)
    (found : firstFit candidates allowed = some chosen) : chosen ∈ candidates ∧ allowed chosen = true := by
  induction candidates with
  | nil => simp [firstFit] at found
  | cons candidate remaining ih =>
    by_cases good : allowed candidate = true
    · simp [firstFit, good] at found
      subst chosen
      simp [good]
    · have later : firstFit remaining allowed = some chosen := by
        simpa [firstFit, good] using found
      obtain ⟨member, permitted⟩ := ih later
      exact ⟨List.mem_cons_of_mem _ member, permitted⟩

theorem firstFit_none (allowed : α → Bool) (candidates : List α) :
    firstFit candidates allowed = none ↔ ∀ candidate ∈ candidates, allowed candidate = false := by
  induction candidates with
  | nil => simp [firstFit]
  | cons candidate remaining ih =>
    by_cases good : allowed candidate = true
    · simp [firstFit, good]
    · have bad := Bool.eq_false_iff.mpr good
      have skipped : firstFit (candidate :: remaining) allowed = firstFit remaining allowed := by
        simp [firstFit, bad]
      rw [skipped, ih]
      constructor
      · intro accepted item occurrence
        rcases List.mem_cons.mp occurrence with equal | present
        · simpa [equal] using bad
        · exact accepted item present
      · intro accepted item occurrence
        exact accepted item (List.mem_cons_of_mem _ occurrence)

theorem firstFit_earliest (allowed : α → Bool) (earlier later : List α) (chosen : α)
    (skipped : ∀ candidate ∈ earlier, allowed candidate = false) (accepted : allowed chosen = true) :
    firstFit (earlier ++ chosen :: later) allowed = some chosen := by
  induction earlier with
  | nil => simp [firstFit, accepted]
  | cons candidate rest ih =>
    have head := skipped candidate (List.mem_cons_self ..)
    have tail := ih (fun item member => skipped item (List.mem_cons_of_mem _ member))
    simpa [firstFit, head] using tail

/-- A rejected home keeps its earlier spill assignment or is marked for the
subsequent spill-home pass. No resident interval is evicted. -/
inductive Decision where
  | register (reg : Nat)
  | spill
  deriving DecidableEq, Repr

private def addLease (occupancy : Occupancy) (reg : Nat) (candidate : Lease) : Occupancy :=
  fun next => if next = reg then candidate :: occupancy next else occupancy next

def eligible (reservable : Nat → Bool) (occupancy : Occupancy) (candidate : Lease) (reg : Nat) : Bool :=
  reservable reg && admits occupancy candidate reg

def assign (candidates : List Nat) (reservable : Nat → Bool) (occupancy : Occupancy)
    (candidate : Lease) : Decision × Occupancy :=
  match firstFit candidates (eligible reservable occupancy candidate) with
  | some reg => (.register reg, addLease occupancy reg candidate)
  | none => (.spill, occupancy)

theorem admits_resident {occupancy : Occupancy} {candidate old : Lease} {reg : Nat}
    (admitted : admits occupancy candidate reg = true) (resident : old ∈ occupancy reg) :
    old.pinned = false ∧ old.interval.Ordered ∧ candidate.interval.Disjoint old.interval := by
  have test := List.all_eq_true.mp admitted old resident
  simpa [Interval.Ordered, and_assoc] using test

theorem assign_register (candidates : List Nat) (reservable : Nat → Bool) (occupancy : Occupancy)
    (candidate : Lease) (reg : Nat)
    (decision : (assign candidates reservable occupancy candidate).1 = .register reg) :
    reg ∈ candidates ∧ reservable reg = true ∧ admits occupancy candidate reg = true := by
  unfold assign at decision
  split at decision
  · rename_i chosen selected
    simp only [Decision.register.injEq] at decision
    subst chosen
    obtain ⟨member, fits⟩ := firstFit_selected _ _ _ selected
    have allowed : reservable reg = true ∧ admits occupancy candidate reg = true := by
      simpa [eligible] using fits
    exact ⟨member, allowed.1, allowed.2⟩
  · contradiction

/-- Failure preserves the entire occupancy and implies that every candidate
was rejected by the register-specific restriction or by a live resident. -/
theorem assign_spill (candidates : List Nat) (reservable : Nat → Bool) (occupancy : Occupancy)
    (candidate : Lease) (decision : (assign candidates reservable occupancy candidate).1 = .spill) :
    (assign candidates reservable occupancy candidate).2 = occupancy ∧
      ∀ reg ∈ candidates, eligible reservable occupancy candidate reg = false := by
  unfold assign at *
  split at decision
  · contradiction
  · rename_i failed
    exact ⟨rfl, (firstFit_none _ _).mp failed⟩

theorem assign_coherent (candidates : List Nat) (reservable : Nat → Bool) (occupancy : Occupancy)
    (candidate : Lease) (coherent : Coherent occupancy) :
    Coherent (assign candidates reservable occupancy candidate).2 := by
  intro r
  unfold assign
  split
  · rename_i chosen found
    obtain ⟨_, fits⟩ := firstFit_selected _ _ _ found
    have allowed : reservable chosen = true ∧ admits occupancy candidate chosen = true := by
      simpa [eligible] using fits
    have available := allowed.2
    by_cases selected : r = chosen
    · subst r
      simpa [addLease, List.pairwise_cons] using
        (show (∀ old ∈ occupancy chosen, candidate.interval.Disjoint old.interval) ∧
            (occupancy chosen).Pairwise (fun left right => left.interval.Disjoint right.interval) from
          ⟨fun _ present => (admits_resident available present).2.2, coherent chosen⟩)
    · simpa [addLease, selected] using coherent r
  · exact coherent r

structure Job where
  interval : Interval
  reservable : Nat → Bool

/-- One fold covers any number of placements, in whatever priority order was
used by the production pass. -/
def assignAll (candidates : List Nat) (jobs : List Job) (initial : Occupancy) : Occupancy :=
  jobs.foldl (fun occupancy job => (assign candidates job.reservable occupancy ⟨job.interval, false⟩).2) initial

theorem assignAll_coherent (candidates : List Nat) (jobs : List Job) (initial : Occupancy)
    (coherent : Coherent initial) : Coherent (assignAll candidates jobs initial) := by
  induction jobs generalizing initial with
  | nil => exact coherent
  | cons job remaining ih =>
    exact ih _ (assign_coherent candidates job.reservable initial ⟨job.interval, false⟩ coherent)

/-- A successful placement does not select the physical index of an earlier
value whose inclusive interval is still live at the write point. -/
theorem assigned_write_no_alias {candidates : List Nat} {reservable : Nat → Bool}
    {occupancy : Occupancy} {candidate old : Lease} {destination other row : Nat}
    (decided : (assign candidates reservable occupancy candidate).1 = .register destination)
    (resident : old ∈ occupancy other) (definitionInRange : candidate.interval.LiveAt row)
    (needed : old.interval.LiveAt row) : destination ≠ other := by
  intro overlap
  subst other
  have available := (assign_register candidates reservable occupancy candidate destination decided).2.2
  exact disjoint_live_impossible (admits_resident available resident).2.2 definitionInRange needed

/-- The scalar remap's `next_free` pass scans the suffix, then retries from
home 1. Used homes and the protected RSI entry at index 9 are skipped. This
models a successful result below `homes`, before lowering a home to storage. -/
def spillHome (homes nextFree : Nat) (used : Nat → Bool) (guardRsi : Bool) : Option Nat :=
  firstFit (List.range' nextFree (homes - nextFree) ++ List.range' 1 (homes - 1))
    (fun home => !used home && !(guardRsi && home == 9))

def markUsed (used : Nat → Bool) (home : Nat) : Nat → Bool :=
  fun i => if i = home then true else used i

theorem spill_home_fresh (homes nextFree : Nat) (used : Nat → Bool) (guardRsi : Bool) (home : Nat)
    (found : spillHome homes nextFree used guardRsi = some home) :
    home < homes ∧ used home = false ∧ (guardRsi = true → home ≠ 9) := by
  obtain ⟨member, allowed⟩ := firstFit_selected _ _ _ found
  have inside : home < homes := by
    rcases List.mem_append.mp member with first | second
    · have bounded := List.mem_range'.mp first
      omega
    · have bounded := List.mem_range'.mp second
      omega
  have flags : used home = false ∧ (guardRsi = false ∨ home ≠ 9) := by simpa using allowed
  refine ⟨inside, flags.1, ?_⟩
  intro guarded
  rcases flags.2 with unguarded | different
  · simp [guarded] at unguarded
  · exact different

/-- Once an unassigned home is reserved, a later successful spill allocation
cannot select it again. -/
theorem subsequent_spill_distinct {homes nextFree : Nat} {used : Nat → Bool}
    {guardRsi : Bool} {reserved later : Nat}
    (found : spillHome homes nextFree (markUsed used reserved) guardRsi = some later) : later ≠ reserved := by
  intro alias
  subst later
  have fresh := (spill_home_fresh homes nextFree (markUsed used reserved) guardRsi reserved found).2.1
  simp [markUsed] at fresh

structure ScratchOwner where
  row : Nat
  last : Nat
  deriving DecidableEq, Repr

/-- Both local vector loops accept a vacant owner row or an owner that dies
at or before the current instruction. The F64 DAG pass also excludes either
input register from its fresh search. The integer reducer passes an empty
avoid list and may reuse a dying operand after reading it. -/
def scratchAllowed (owners : Nat → ScratchOwner) (avoid : List Nat) (row reg : Nat) : Bool :=
  !avoid.contains reg && ((owners reg).row == 0 || decide ((owners reg).last ≤ row))

def chooseScratch (registers : List Nat) (owners : Nat → ScratchOwner) (avoid : List Nat)
    (row : Nat) : Option Nat := firstFit registers (scratchAllowed owners avoid row)

def commitScratch (owners : Nat → ScratchOwner) (destination row last : Nat) : Nat → ScratchOwner :=
  fun reg => if reg = destination then ⟨row, last⟩ else owners reg

/-- A chosen slot is in the scratch set, avoids the explicit operands, and
only evicts a vacancy or a value whose last use has already been reached. -/
theorem scratch_evicts_expired {registers : List Nat} {owners : Nat → ScratchOwner}
    {avoid : List Nat} {row destination : Nat}
    (found : chooseScratch registers owners avoid row = some destination) :
    destination ∈ registers ∧ destination ∉ avoid ∧
      ((owners destination).row = 0 ∨ (owners destination).last ≤ row) := by
  obtain ⟨member, accepted⟩ := firstFit_selected _ _ _ found
  exact ⟨member, by simpa [scratchAllowed] using accepted⟩

/-- Commit updates only the selected register. An owner with a strictly
later use cannot be clobbered by that update. -/
theorem scratch_preserves_future {registers : List Nat} {owners : Nat → ScratchOwner}
    {avoid : List Nat} {row destination last liveRegister : Nat}
    (found : chooseScratch registers owners avoid row = some destination)
    (occupied : (owners liveRegister).row ≠ 0) (future : row < (owners liveRegister).last) :
    commitScratch owners destination row last liveRegister = owners liveRegister := by
  have eviction := (scratch_evicts_expired found).2.2
  by_cases same : liveRegister = destination
  · subst liveRegister
    rcases eviction with empty | expired
    · contradiction
    · omega
  · simp [commitScratch, same]

/-- Every scratch candidate is blocked on failure. The production vector
planners can reject the optimization before emitting its instructions. -/
theorem scratch_exhausted (registers : List Nat) (owners : Nat → ScratchOwner)
    (avoid : List Nat) (row : Nat) : chooseScratch registers owners avoid row = none ↔
      ∀ r ∈ registers, scratchAllowed owners avoid row r = false :=
  firstFit_none _ _

structure RdiSite where
  row : Nat
  probe : Bool

private instance (interval : Interval) (row : Nat) : Decidable (interval.LiveAt row) :=
  inferInstanceAs (Decidable (_ ∧ _))

/-- `x86_span_clobbers_rdi` permits a probe at the defining row only when it
is also the exempt origin. Other live clobber sites are blocked. -/
def rdiSiteClobbers (interval : Interval) (origin : Nat) (site : RdiSite) : Bool :=
  if site.probe then decide ((interval.first < site.row ∧ site.row ≤ interval.last) ∨
    (interval.first = site.row ∧ origin ≠ site.row))
  else decide (interval.LiveAt site.row)

def rdiClobber (sites : List RdiSite) (interval : Interval) (origin : Nat) : Bool :=
  sites.any (rdiSiteClobbers interval origin)

theorem rdi_safe_site (sites : List RdiSite) (interval : Interval) (origin : Nat) (site : RdiSite)
    (safe : rdiClobber sites interval origin = false) (listed : site ∈ sites)
    (live : interval.LiveAt site.row) :
    site.probe = true ∧ interval.first = site.row ∧ origin = site.row := by
  have clear : rdiSiteClobbers interval origin site = false := by
    unfold rdiClobber at safe
    exact Bool.eq_false_iff.mpr (List.any_eq_false.mp safe site listed)
  by_cases probe : site.probe = true
  · have permitted : ¬ ((interval.first < site.row ∧ site.row ≤ interval.last) ∨
        (interval.first = site.row ∧ origin ≠ site.row)) := by
      simpa [rdiSiteClobbers, probe] using clear
    obtain ⟨start, stop⟩ := live
    have sameRow : interval.first = site.row := by
      by_cases before : interval.first < site.row
      · exact False.elim (permitted (Or.inl ⟨before, stop⟩))
      · omega
    have sameOrigin : origin = site.row := by
      by_cases same : origin = site.row
      · exact same
      · exact False.elim (permitted (Or.inr ⟨sameRow, same⟩))
    exact ⟨probe, sameRow, sameOrigin⟩
  · simp [rdiSiteClobbers, probe, live] at clear

/-- The vector call scan's open interval excludes both endpoint calls.
Endpoint safety is supplied by the surrounding argument and result protocol. -/
def vectorCrossesCall (calls : List Nat) (interval : Interval) : Bool :=
  calls.any (fun call => decide (interval.first < call ∧ call < interval.last))

theorem vector_safe_call {calls : List Nat} {interval : Interval} {call : Nat}
    (safe : vectorCrossesCall calls interval = false) (listed : call ∈ calls) :
    call ≤ interval.first ∨ interval.last ≤ call := by
  have notInside := List.any_eq_false.mp safe call listed
  simp at notInside
  omega

inductive Target where
  | x86_64 | aarch64 | rv64
  deriving DecidableEq, Repr

def savedLimit : Target → Nat
  | .x86_64 | .aarch64 => 5
  | .rv64 => 11

/-- `native_saved` for the ordinary non-leaf path. Leaf remaps, explicit
register tags, and floating-point/vector banks are outside this mapping. -/
def savedRegister : Target → Nat → Nat
  | .x86_64, home => if home = 0 then 3 else 11 + home
  | .aarch64, home => 19 + home
  | .rv64, home => if home = 0 then 9 else 17 + home

inductive Storage where
  | reg (index : Nat)
  | frame (home : Nat)
  deriving DecidableEq, Repr

def ordinaryHome (target : Target) (home : Nat) : Storage :=
  if home < savedLimit target then .reg (savedRegister target home) else .frame home

/-- Ordinary homes are injective within the physical register bank. -/
theorem saved_register_fresh (target : Target) (left right : Nat)
    (same : savedRegister target left = savedRegister target right) : left = right := by
  cases target
  case aarch64 => simp [savedRegister] at same; exact same
  case x86_64 =>
    change (if left = 0 then 3 else 11 + left) = (if right = 0 then 3 else 11 + right) at same
    by_cases lo : left = 0 <;> by_cases hi : right = 0 <;> simp [lo, hi] at same <;> omega
  case rv64 =>
    change (if left = 0 then 9 else 17 + left) = (if right = 0 then 9 else 17 + right) at same
    by_cases lo : left = 0 <;> by_cases hi : right = 0 <;> simp [lo, hi] at same <;> omega

/-- Distinct ordinary homes cannot alias when translated to their register
or frame storage locations. Byte noninterference within the frame is a
separate layout property. -/
theorem ordinary_home_fresh (target : Target) (left right : Nat)
    (same : ordinaryHome target left = ordinaryHome target right) : left = right := by
  unfold ordinaryHome at same
  split at same <;> split at same
  · exact saved_register_fresh target left right (Storage.reg.inj same)
  · contradiction
  · contradiction
  · exact Storage.frame.inj same

/-- Slot order from `x86_assign_volatile_gp_homes`, omitting its U32 tag. -/
def x86VolatileRegister (slot : Nat) : Nat := [8, 9, 10, 11, 6, 7][slot]?.getD 16

private theorem volatile_slots (slot : Nat) (within : slot < 6) :
    slot = 0 ∨ slot = 1 ∨ slot = 2 ∨ slot = 3 ∨ slot = 4 ∨ slot = 5 := by omega

/-- Different accepted volatile indices name different physical x86 GP registers. -/
theorem x86_volatile_fresh (left right : Nat) (leftFits : left < 6) (rightFits : right < 6)
    (same : x86VolatileRegister left = x86VolatileRegister right) : left = right := by
  rcases volatile_slots left leftFits with l | l | l | l | l | l <;>
    rcases volatile_slots right rightFits with r | r | r | r | r | r <;>
    subst left <;> subst right <;> simp [x86VolatileRegister] at same ⊢

/-- The ordinary non-leaf x86 home assignments and the volatile remaps use
separate integer register sets. -/
theorem x86_saved_volatile_distinct (home slot : Nat) (within : slot < 6) :
    savedRegister .x86_64 home ≠ x86VolatileRegister slot := by
  have range : 6 ≤ x86VolatileRegister slot ∧ x86VolatileRegister slot ≤ 11 := by
    rcases volatile_slots slot within with atSlot | atSlot | atSlot | atSlot | atSlot | atSlot <;>
      subst slot <;> decide
  change (if home = 0 then 3 else 11 + home) ≠ x86VolatileRegister slot
  split <;> omega

/-- `reg_head[reg]` and `reg_next[home]` use zero for null and `home + 1`
for a resident. The logical walk consumes fuel only for non-null nodes. -/
structure PackedOccupancy where
  head : Nat → Nat
  next : Nat → Nat

def walk (next : Nat → Nat) : Nat → Nat → Option (List Nat)
  | fuel, pointer =>
    if pointer = 0 then some [] else
    match fuel with
    | 0 => none
    | remaining + 1 =>
      (walk next remaining (next (pointer - 1))).map ((pointer - 1) :: ·)

def residents (packed : PackedOccupancy) (reg fuel : Nat) : Option (List Nat) :=
  walk packed.next fuel (packed.head reg)

/-- Only the next words actually visited by a successful walk matter. -/
theorem walk_congr (old changed : Nat → Nat) (fuel pointer : Nat) (homes : List Nat)
    (found : walk old fuel pointer = some homes)
    (same : ∀ home ∈ homes, old home = changed home) : walk changed fuel pointer = some homes := by
  induction fuel generalizing pointer homes with
  | zero =>
    by_cases empty : pointer = 0
    · simpa [walk, empty] using found
    · simp [walk, empty] at found
  | succ remaining ih =>
    by_cases empty : pointer = 0
    · simpa [walk, empty] using found
    · cases tail : walk old remaining (old (pointer - 1)) with
      | none => simp [walk, empty, tail] at found
      | some later =>
        have allHomes : (pointer - 1) :: later = homes := by simpa [walk, empty, tail] using found
        subst homes
        have head := same (pointer - 1) (List.mem_cons_self ..)
        have tailMatches := ih _ _ tail (fun home member => same home (List.mem_cons_of_mem _ member))
        rw [head] at tailMatches
        simp [walk, empty, tailMatches]

def prepend (packed : PackedOccupancy) (reg home : Nat) : PackedOccupancy :=
  ⟨fun i => if i = reg then home + 1 else packed.head i,
   fun i => if i = home then packed.head reg else packed.next i⟩

private theorem prepend_old_chain (packed : PackedOccupancy) (reg home fuel pointer : Nat)
    (homes : List Nat) (found : walk packed.next fuel pointer = some homes)
    (fresh : home ∉ homes) : walk (prepend packed reg home).next fuel pointer = some homes := by
  apply walk_congr packed.next _ fuel pointer homes found
  intro i member
  have other : i ≠ home := fun same => fresh (same ▸ member)
  simp [prepend, other]

/-- A new head adds exactly the selected home to that register's chain. This
requires the home to be unassigned, as in the production `remap` prefilter. -/
theorem prepend_residents (packed : PackedOccupancy) (reg home fuel : Nat) (homes : List Nat)
    (found : residents packed reg fuel = some homes) (fresh : home ∉ homes) :
    residents (prepend packed reg home) reg (fuel + 1) = some (home :: homes) := by
  have old := prepend_old_chain packed reg home fuel (packed.head reg) homes found fresh
  have link : (prepend packed reg home).next home = packed.head reg := by simp [prepend]
  have top : (prepend packed reg home).head reg = home + 1 := by simp [prepend]
  simp [residents, top, walk, link, old]

theorem prepend_other_residents (packed : PackedOccupancy) (reg home other fuel : Nat) (homes : List Nat)
    (different : other ≠ reg) (found : residents packed other fuel = some homes) (fresh : home ∉ homes) :
    residents (prepend packed reg home) other fuel = some homes := by
  have old := prepend_old_chain packed reg home fuel (packed.head other) homes found fresh
  have top : (prepend packed reg home).head other = packed.head other := by simp [prepend, different]
  simpa [residents, top] using old

/-- A successful decoding links each physical register chain to its logical
occupancy. A fresh home must be absent from all such decoded chains. -/
def Represents (packed : PackedOccupancy) (lease : Nat → Lease) (occupancy : Occupancy) : Prop :=
  ∀ reg, ∃ fuel homes, residents packed reg fuel = some homes ∧ occupancy reg = homes.map lease

theorem prepend_represents (packed : PackedOccupancy) (lease : Nat → Lease)
    (occupancy : Occupancy) (reg home : Nat) (represented : Represents packed lease occupancy)
    (fresh : ∀ i fuel homes, residents packed i fuel = some homes → home ∉ homes) :
    Represents (prepend packed reg home) lease (addLease occupancy reg (lease home)) := by
  intro i
  obtain ⟨fuel, homes, decoded, exactLease⟩ := represented i
  by_cases chosen : i = reg
  · subst i
    refine ⟨fuel + 1, home :: homes, prepend_residents packed reg home fuel homes decoded (fresh _ _ _ decoded), ?_⟩
    simp [addLease, exactLease]
  · refine ⟨fuel, homes, prepend_other_residents packed reg home i fuel homes chosen decoded (fresh _ _ _ decoded), ?_⟩
    simp [addLease, chosen, exactLease]

/-- Composition for the production linked GP occupancy. After first-fit
chooses a physical register, its writes to the one-based arrays preserve
both the representation and the closed-interval invariant. -/
theorem packed_success_preserves (packed : PackedOccupancy) (lease : Nat → Lease)
    (occupancy : Occupancy) (candidates : List Nat) (reservable : Nat → Bool) (home reg : Nat)
    (represented : Represents packed lease occupancy) (coherent : Coherent occupancy)
    (fresh : ∀ i fuel homes, residents packed i fuel = some homes → home ∉ homes)
    (chosen : firstFit candidates (eligible reservable occupancy (lease home)) = some reg) :
    Represents (prepend packed reg home) lease (assign candidates reservable occupancy (lease home)).2 ∧
      Coherent (assign candidates reservable occupancy (lease home)).2 := by
  constructor
  · simpa [assign, chosen] using prepend_represents packed lease occupancy reg home represented fresh
  · exact assign_coherent candidates reservable occupancy (lease home) coherent

end Dewdrop.NativeAllocation
