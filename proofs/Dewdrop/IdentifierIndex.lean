import Dewdrop.IdentifierProbe

/-!
Insertion into the top-level open-addressed symbol table in `self_host/40_driver/module.dew`.
The model indexes physical cells without representing the packed declaration
rows or the split hash-word storage. A probe makes at most one full traversal.
The compiler's mask on a power-of-two capacity implements the modular home
index and wraparound used here.
-/

namespace Dewdrop.IdentifierIndex

open IdentifierLookup (Binding Entry Name)
open IdentifierProbe (Cell scan wrapOrder)

abbrev Table (α : Type) := Nat → Option (Entry α)

def empty : Table α := fun _ => none

def home (hash : Name → UInt64) (capacity : Nat) (name : Name) : Nat :=
  (hash name).toUInt32.toNat % capacity

theorem home_mask (hash : Name → UInt64) (width : Nat) (name : Name) :
    home hash (2 ^ width) name = ((hash name).toUInt32.toNat &&& (2 ^ width - 1)) :=
  (Nat.and_two_pow_sub_one_eq_mod _ _).symm

theorem next_mask (slot width : Nat) :
    (slot + 1) % (2 ^ width) = ((slot + 1) &&& (2 ^ width - 1)) :=
  (Nat.and_two_pow_sub_one_eq_mod _ _).symm

private def cells (table : Table α) (slots : List Nat) : List (Cell α) :=
  slots.map fun index => (table index, index)

private def criterion (hash : Name → UInt64) (name : Name) (entry : Entry α) : Bool :=
  entry.fingerprint == hash name && entry.binding.name == name

def probe (hash : Name → UInt64) (capacity : Nat) (table : Table α) (name : Name) : Option (Cell α) :=
  IdentifierProbe.probe hash name (wrapOrder (cells table (List.range capacity)) (home hash capacity name))

/-- The physical slots visited in a single traversal from `start`. -/
def slots (capacity start : Nat) : List Nat :=
  (List.range capacity).drop start ++ (List.range capacity).take start

private theorem probe_slots (hash : Name → UInt64) (capacity : Nat) (table : Table α) (name : Name) :
    probe hash capacity table name = scan (criterion hash name) (cells table (slots capacity (home hash capacity name))) := by
  unfold probe IdentifierProbe.probe wrapOrder cells slots
  rw [List.map_append, List.map_drop, List.map_take]
  rfl

private theorem mem_slots (capacity start index : Nat) : index ∈ slots capacity start ↔ index < capacity := by
  simp only [slots, List.mem_append]
  rw [or_comm, ← List.mem_append, List.take_append_drop, List.mem_range]

/-- The rotated list agrees with repeated modular advancement before and
    after wrapping. `home` supplies a valid start when capacity is positive. -/
theorem slots_at {capacity start offset : Nat} (validStart : start < capacity) (within : offset < capacity) :
    (slots capacity start)[offset]? = some ((start + offset) % capacity) := by
  have tailLength : ((List.range capacity).drop start).length = capacity - start := by simp
  by_cases inTail : offset < capacity - start
  · have firstPart : offset < ((List.range capacity).drop start).length := by omega
    have noWrap : start + offset < capacity := by omega
    rw [slots, List.getElem?_append_left firstPart, List.getElem?_drop,
      List.getElem?_range noWrap, Nat.mod_eq_of_lt noWrap]
  · have secondPart : ((List.range capacity).drop start).length ≤ offset := by omega
    have inHead : offset - (capacity - start) < start := by omega
    have wraps : capacity ≤ start + offset := by omega
    have withinAfterWrap : start + offset - capacity < capacity := by omega
    rw [slots, List.getElem?_append_right secondPart, tailLength, List.getElem?_take_of_lt inHead,
      List.getElem?_range (by omega : offset - (capacity - start) < capacity),
      Nat.mod_eq_sub_mod wraps, Nat.mod_eq_of_lt withinAfterWrap]
    congr 1
    omega

private def put (table : Table α) (index : Nat) (entry : Entry α) : Table α :=
  fun slot => if slot = index then some entry else table slot

def lookup (hash : Name → UInt64) (capacity : Nat) (table : Table α) (name : Name) : Option α :=
  match probe hash capacity table name with
  | some (some entry, _) => some entry.binding.value
  | _ => none

inductive Insertion (α : Type) where
  | inserted (index : Nat) (table : Table α)
  | duplicate (index : Nat)
  | full

/-- Insert only at the first empty slot. A matching spelling, including one
    found after crossing the end of the table, reports a duplicate. -/
def insert (hash : Name → UInt64) (capacity : Nat) (table : Table α) (binding : Binding α) : Insertion α :=
  match probe hash capacity table binding.name with
  | some (none, index) => .inserted index (put table index ⟨binding, hash binding.name⟩)
  | some (some _, index) => .duplicate index
  | none => .full

/-- Every occupied slot is found by probing its own exact name. This excludes
    an empty slot ahead of the entry as well as duplicate spellings. -/
def Reachable (hash : Name → UInt64) (capacity : Nat) (table : Table α) : Prop :=
  ∀ index < capacity, ∀ entry, table index = some entry →
    probe hash capacity table entry.binding.name = some (some entry, index)

def Cached (hash : Name → UInt64) (capacity : Nat) (table : Table α) : Prop :=
  ∀ index < capacity, ∀ entry, table index = some entry →
    entry.fingerprint = hash entry.binding.name

theorem empty_reachable (hash : Name → UInt64) (capacity : Nat) : Reachable hash capacity (empty : Table α) := by
  intro _ _ _ occupied
  cases occupied

theorem empty_cached (hash : Name → UInt64) (capacity : Nat) : Cached hash capacity (empty : Table α) := by
  intro _ _ _ occupied
  cases occupied

private theorem scan_slot {table : Table α} {test : Entry α → Bool} {order : List Nat}
    {cell : Option (Entry α)} {index : Nat} (found : scan test (cells table order) = some (cell, index)) :
    index ∈ order ∧ table index = cell ∧ ∀ entry, cell = some entry → test entry = true := by
  induction order with
  | nil => simp [cells, scan] at found
  | cons first rest ih =>
    cases hfirst : table first with
    | none =>
      simp only [cells, List.map_cons, hfirst, scan, Option.some.injEq, Prod.mk.injEq] at found
      obtain ⟨rfl, rfl⟩ := found
      exact ⟨by simp, hfirst, fun _ impossible => by cases impossible⟩
    | some value =>
      by_cases hit : test value = true
      · simp only [cells, List.map_cons, hfirst, scan, hit, ite_true, Option.some.injEq, Prod.mk.injEq] at found
        obtain ⟨rfl, rfl⟩ := found
        exact ⟨by simp, hfirst, fun _ same => Option.some.inj same ▸ hit⟩
      · have later : scan test (cells table rest) = some (cell, index) := by
          simpa [cells, scan, hit, hfirst] using found
        obtain ⟨member, stored, accepts⟩ := ih later
        exact ⟨List.mem_cons_of_mem _ member, stored, accepts⟩

theorem probe_hit {hash : Name → UInt64} {capacity : Nat} {table : Table α} {name : Name}
    {entry : Entry α} {index : Nat}
    (found : probe hash capacity table name = some (some entry, index)) :
    index < capacity ∧ table index = some entry ∧ entry.binding.name = name := by
  rw [probe_slots] at found
  obtain ⟨member, stored, accepts⟩ := scan_slot found
  have named := (Bool.and_eq_true_iff.mp (accepts entry rfl)).2
  exact ⟨(mem_slots _ _ _).mp member, stored, beq_iff_eq.mp named⟩

theorem probe_empty {hash : Name → UInt64} {capacity : Nat} {table : Table α} {name : Name} {index : Nat}
    (found : probe hash capacity table name = some (none, index)) : index < capacity ∧ table index = none := by
  rw [probe_slots] at found
  obtain ⟨member, stored, _⟩ := scan_slot found
  exact ⟨(mem_slots _ _ _).mp member, stored⟩

private theorem scan_hit_preserved {before after : Table α} {test : Entry α → Bool} {order : List Nat}
    {entry : Entry α} {index : Nat}
    (keep : ∀ slot value, before slot = some value → after slot = some value)
    (found : scan test (cells before order) = some (some entry, index)) :
    scan test (cells after order) = some (some entry, index) := by
  induction order with
  | nil => simp [cells, scan] at found
  | cons head rest ih =>
    cases atHead : before head with
    | none => simp [cells, scan, atHead] at found
    | some value =>
      have same := keep head value atHead
      by_cases hit : test value = true
      · simp only [cells, List.map_cons, same, scan, hit, ite_true]
        simpa only [cells, List.map_cons, atHead, scan, hit, ite_true] using found
      · have later : scan test (cells before rest) = some (some entry, index) := by
          simpa [cells, scan, atHead, hit] using found
        simpa [cells, scan, same, hit] using ih later

private theorem scan_insert_hit {table : Table α} {test : Entry α → Bool} {order : List Nat}
    {index : Nat} (entry : Entry α) (accepts : test entry = true)
    (found : scan test (cells table order) = some (none, index)) :
    scan test (cells (put table index entry) order) = some (some entry, index) := by
  have empty := (scan_slot found).2.1
  induction order with
  | nil => simp [cells, scan] at found
  | cons head rest ih =>
    cases atHead : table head with
    | none =>
      have same : head = index := by simpa [cells, scan, atHead] using found
      subst head
      simp [cells, scan, put, accepts]
    | some value =>
      have other : head ≠ index := by intro same; subst head; simp [empty] at atHead
      by_cases hit : test value = true
      · simp [cells, scan, atHead, hit] at found
      · have later : scan test (cells table rest) = some (none, index) := by
          simpa [cells, scan, atHead, hit] using found
        simpa [cells, scan, put, other, atHead, hit] using ih later

/-- Cached hashes merely filter candidates, even across a wrap or a collision. -/
theorem probe_refines_exact (hash : Name → UInt64) (capacity : Nat) (table : Table α) (name : Name)
    (cached : Cached hash capacity table) :
    probe hash capacity table name =
      IdentifierProbe.exactProbe name (wrapOrder (cells table (List.range capacity)) (home hash capacity name)) := by
  apply IdentifierProbe.wrapped_probe_refines
  intro entry _ member
  obtain ⟨slot, fits, same⟩ := List.mem_map.mp member
  exact cached slot (List.mem_range.mp fits) entry (congrArg Prod.fst same)

private theorem keep_when_empty {table : Table α} {index : Nat} (fresh : table index = none)
    (entry : Entry α) (slot : Nat) (value : Entry α) (occupied : table slot = some value) :
    put table index entry slot = some value := by
  by_cases same : slot = index
  · subst slot
    simp [fresh] at occupied
  · simp [put, same, occupied]

private theorem probe_keep {hash : Name → UInt64} {capacity : Nat} {before after : Table α} {name : Name}
    {entry : Entry α} {index : Nat} (keep : ∀ slot value, before slot = some value → after slot = some value)
    (found : probe hash capacity before name = some (some entry, index)) :
    probe hash capacity after name = some (some entry, index) := by
  rw [probe_slots] at found ⊢
  exact scan_hit_preserved keep found

private theorem probe_insert_hit {hash : Name → UInt64} {capacity : Nat} {table : Table α}
    {binding : Binding α} {index : Nat} (found : probe hash capacity table binding.name = some (none, index)) :
    probe hash capacity (put table index ⟨binding, hash binding.name⟩) binding.name =
      some (some ⟨binding, hash binding.name⟩, index) := by
  rw [probe_slots] at found ⊢
  exact scan_insert_hit _ (by simp [criterion]) found

private theorem put_reachable {hash : Name → UInt64} {capacity : Nat} {table : Table α}
    {binding : Binding α} {index : Nat} (reachable : Reachable hash capacity table)
    (found : probe hash capacity table binding.name = some (none, index)) :
    Reachable hash capacity (put table index ⟨binding, hash binding.name⟩) := by
  intro slot fits entry stored
  by_cases same : slot = index
  · subst slot
    have equal : (⟨binding, hash binding.name⟩ : Entry α) = entry := by simpa [put] using stored
    subst entry
    exact probe_insert_hit found
  · have earlier : table slot = some entry := by simpa [put, same] using stored
    exact probe_keep (keep_when_empty (probe_empty found).2 _) (reachable slot fits entry earlier)

private theorem put_cached {hash : Name → UInt64} {capacity : Nat} {table : Table α}
    (cached : Cached hash capacity table) (binding : Binding α) (index : Nat) :
    Cached hash capacity (put table index ⟨binding, hash binding.name⟩) := by
  intro slot fits entry stored
  by_cases same : slot = index
  · subst slot
    have equal : (⟨binding, hash binding.name⟩ : Entry α) = entry := by simpa [put] using stored
    subst entry
    rfl
  · exact cached slot fits entry (by simpa [put, same] using stored)

private theorem lookup_of_entry {hash : Name → UInt64} {capacity : Nat} {table : Table α} {name : Name}
    {entry : Entry α} {index : Nat} (reachable : Reachable hash capacity table) (fits : index < capacity)
    (stored : table index = some entry) (named : entry.binding.name = name) :
    lookup hash capacity table name = some entry.binding.value := by
  rw [← named, lookup, reachable index fits entry stored]

private theorem lookup_some {hash : Name → UInt64} {capacity : Nat} {table : Table α} {name : Name} {value : α}
    (found : lookup hash capacity table name = some value) :
    ∃ index < capacity, ∃ entry, table index = some entry ∧ entry.binding.name = name ∧ entry.binding.value = value := by
  cases search : probe hash capacity table name with
  | none => simp [lookup, search] at found
  | some cell =>
    obtain ⟨occupant, index⟩ := cell
    cases occupant with
    | none => simp [lookup, search] at found
    | some entry =>
      obtain ⟨fits, stored, named⟩ := probe_hit search
      exact ⟨index, fits, entry, stored, named, by simpa [lookup, search] using found⟩

private theorem put_lookup {hash : Name → UInt64} {capacity : Nat} {table : Table α}
    {binding : Binding α} {index : Nat} (reachable : Reachable hash capacity table)
    (found : probe hash capacity table binding.name = some (none, index)) (name : Name) :
    lookup hash capacity (put table index ⟨binding, hash binding.name⟩) name =
      if name = binding.name then some binding.value else lookup hash capacity table name := by
  let entry : Entry α := ⟨binding, hash binding.name⟩
  let next := put table index entry
  have nextReachable : Reachable hash capacity next := put_reachable reachable found
  by_cases same : name = binding.name
  · subst name
    simp [lookup, probe_insert_hit found]
  · rw [ite_eq_right same]
    cases previous : lookup hash capacity table name with
    | some value =>
      obtain ⟨slot, fits, old, stored, named, valueEq⟩ := lookup_some previous
      have retained := keep_when_empty (probe_empty found).2 entry slot old stored
      exact (lookup_of_entry nextReachable fits retained named).trans (congrArg some valueEq)
    | none =>
      cases changed : lookup hash capacity next name with
      | none => rfl
      | some value =>
        obtain ⟨slot, fits, current, stored, named, _⟩ := lookup_some changed
        by_cases replaced : slot = index
        · subst slot
          have sameEntry : entry = current := by simpa [next, put] using stored
          subst current
          exact False.elim (same named.symm)
        · have oldStored : table slot = some current := by simpa [next, put, replaced] using stored
          have looked := lookup_of_entry reachable fits oldStored named
          rw [previous] at looked
          cases looked

def Contains (capacity : Nat) (table : Table α) (name : Name) : Prop :=
  ∃ index < capacity, ∃ entry, table index = some entry ∧ entry.binding.name = name

/-- Duplicate detection reports the existing slot exactly when that slot
    holds the spelling being inserted. Hash equality alone is insufficient. -/
theorem duplicate_at_iff {hash : Name → UInt64} {capacity : Nat} {table : Table α}
    (reachable : Reachable hash capacity table) (binding : Binding α) (index : Nat) :
    insert hash capacity table binding = .duplicate index ↔
      index < capacity ∧ ∃ entry, table index = some entry ∧ entry.binding.name = binding.name := by
  constructor
  · intro duplicate
    cases search : probe hash capacity table binding.name with
    | none => simp [insert, search] at duplicate
    | some cell =>
      obtain ⟨occupant, slot⟩ := cell
      cases occupant with
      | none => simp [insert, search] at duplicate
      | some entry =>
        have same : slot = index := by simpa [insert, search] using duplicate
        subst slot
        obtain ⟨fits, stored, named⟩ := probe_hit search
        exact ⟨fits, entry, stored, named⟩
  · intro ⟨fits, entry, stored, named⟩
    have search := reachable index fits entry stored
    rw [named] at search
    simp [insert, search]

/-- An empty cell makes every probe stop within one physical traversal. -/
theorem probe_stops (hash : Name → UInt64) (capacity : Nat) (table : Table α) (name : Name)
    (space : ∃ index < capacity, table index = none) :
    ∃ result, probe hash capacity table name = some result := by
  obtain ⟨hole, fits, empty⟩ := space
  have available : (none, hole) ∈ cells table (List.range capacity) :=
    List.mem_map.mpr ⟨hole, List.mem_range.mpr fits, by simp [empty]⟩
  exact IdentifierProbe.wrapped_probe_stops hash name (cells table (List.range capacity))
    (home hash capacity name) hole available

/-- With a free cell and no existing exact name, insertion finds a slot
    within one traversal. The inserted name becomes visible, and every other
    lookup returns the same result. Both table invariants are preserved. -/
theorem fresh_insert {hash : Name → UInt64} {capacity : Nat} {table : Table α}
    (reachable : Reachable hash capacity table) (cached : Cached hash capacity table)
    (binding : Binding α) (fresh : ¬ Contains capacity table binding.name)
    (space : ∃ index < capacity, table index = none) :
    ∃ index next, insert hash capacity table binding = .inserted index next ∧
      index < capacity ∧ table index = none ∧ next index = some ⟨binding, hash binding.name⟩ ∧
      Reachable hash capacity next ∧ Cached hash capacity next ∧
      ∀ name, lookup hash capacity next name =
        if name = binding.name then some binding.value else lookup hash capacity table name := by
  obtain ⟨⟨occupant, index⟩, search⟩ := probe_stops hash capacity table binding.name space
  cases occupant with
  | some occupied =>
    obtain ⟨indexFits, stored, named⟩ := probe_hit search
    exact False.elim (fresh ⟨index, indexFits, occupied, stored, named⟩)
  | none =>
    obtain ⟨indexFits, unused⟩ := probe_empty search
    refine ⟨index, put table index ⟨binding, hash binding.name⟩, by simp [insert, search], indexFits,
      unused, by simp [put], put_reachable reachable search, put_cached cached binding index, ?_⟩
    exact fun name => put_lookup reachable search name

/-- `index_symbols` removes the two header words and counts 23-word rows. -/
def symbolCount (last : UInt32) : UInt32 := (last - 2) / 23

theorem symbolCount_toNat (last : UInt32) (validEnd : 2 ≤ last) :
    (symbolCount last).toNat = (last.toNat - 2) / 23 := by
  rw [symbolCount, UInt32.toNat_div, UInt32.toNat_sub_of_le _ _ validEnd]
  rfl

theorem symbolCount_wholeRows (last : UInt32) (rows : Nat) (aligned : last.toNat = 2 + 23 * rows) :
    (symbolCount last).toNat = rows := by
  have validEnd : (2 : UInt32) ≤ last := by
    rw [UInt32.le_iff_toNat_le]
    change 2 ≤ last.toNat
    omega
  rw [symbolCount_toNat last validEnd]
  omega

/-- A finite run of the production U32 loop. Each taken iteration records
    that its actual doubling fits in U32. -/
inductive CapacityRun (count : UInt32) : UInt32 → UInt32 → Nat → Prop where
  | stop (capacity : UInt32) (enough : ¬ capacity / 2 < count) : CapacityRun count capacity capacity 0
  | double {capacity result : UInt32} {steps : Nat} (needsMore : capacity / 2 < count)
      (fits : capacity.toNat * 2 < UInt32.size) (rest : CapacityRun count (capacity * 2) result steps) :
      CapacityRun count capacity result (steps + 1)

private theorem capacityPower_fits {exponent : Nat} (bounded : exponent ≤ 29) : 2 ^ exponent < UInt32.size :=
  Nat.lt_of_le_of_lt (Nat.pow_le_pow_right (by decide : 0 < 2) bounded) (by decide : 2 ^ 29 < UInt32.size)

private theorem capacityPower_toNat {exponent : Nat} (bounded : exponent ≤ 29) :
    (UInt32.ofNat (2 ^ exponent)).toNat = 2 ^ exponent :=
  UInt32.toNat_ofNat_of_lt' (capacityPower_fits bounded)

private theorem capacityNeedsMore (count : UInt32) {exponent : Nat} (bounded : exponent ≤ 29) :
    UInt32.ofNat (2 ^ exponent) / 2 < count ↔ 2 ^ exponent / 2 < count.toNat := by
  rw [UInt32.lt_iff_toNat_lt, UInt32.toNat_div, capacityPower_toNat bounded]
  rfl

private theorem capacityRun_bounded (count : UInt32) (small : count.toNat ≤ 2 ^ 28)
    (remaining exponent : Nat) (budget : exponent + remaining = 29) :
    ∃ steps ≤ remaining,
      CapacityRun count (UInt32.ofNat (2 ^ exponent)) (UInt32.ofNat (2 ^ (exponent + steps))) steps ∧
      count.toNat ≤ 2 ^ (exponent + steps) / 2 := by
  induction remaining generalizing exponent with
  | zero =>
    have final : exponent = 29 := by omega
    subst exponent
    exact ⟨0, Nat.le_refl _, .stop _ (fun guard => (Nat.not_lt_of_ge small)
      ((capacityNeedsMore count (by decide : 29 ≤ 29)).mp guard)), small⟩
  | succ remaining ih =>
    have currentBound : exponent ≤ 29 := by omega
    by_cases more : UInt32.ofNat (2 ^ exponent) / 2 < count
    · have nextBound : exponent + 1 ≤ 29 := by omega
      have noWrap : (UInt32.ofNat (2 ^ exponent)).toNat * 2 < UInt32.size := by
        rw [capacityPower_toNat currentBound, ← Nat.pow_succ]
        exact capacityPower_fits nextBound
      have doubled : UInt32.ofNat (2 ^ exponent) * 2 = UInt32.ofNat (2 ^ (exponent + 1)) := by
        apply UInt32.toNat_inj.mp
        rw [UInt32.toNat_mul, capacityPower_toNat currentBound, capacityPower_toNat nextBound]
        change (2 ^ exponent * 2) % UInt32.size = 2 ^ (exponent + 1)
        rw [← Nat.pow_succ, Nat.mod_eq_of_lt (capacityPower_fits nextBound)]
      obtain ⟨steps, within, run, enough⟩ := ih (exponent + 1) (by omega)
      refine ⟨steps + 1, by omega, ?_, ?_⟩
      · rw [show exponent + (steps + 1) = exponent + 1 + steps by omega]
        exact .double more noWrap (doubled.symm ▸ run)
      · simpa only [show exponent + (steps + 1) = exponent + 1 + steps by omega] using enough
    · have enough := Nat.le_of_not_gt (fun guard => more ((capacityNeedsMore count currentBound).mpr guard))
      exact ⟨0, Nat.zero_le _, .stop _ more, enough⟩

/-- Count occupied physical slots. Entries outside the allocated capacity
    are outside the table view. -/
def occupiedSlots (capacity : Nat) (table : Table α) : List Nat :=
  (List.range capacity).filter fun index => (table index).isSome

private theorem occupied_after_put (table : Table α) (entry : Entry α) (index : Nat) (order : List Nat)
    (distinct : order.Nodup) (visited : index ∈ order) (vacant : table index = none) :
    (order.filter (fun slot => (put table index entry slot).isSome)).length =
      (order.filter (fun slot => (table slot).isSome)).length + 1 := by
  induction order with
  | nil => simp at visited
  | cons slot rest ih =>
    obtain ⟨slotAbsent, restDistinct⟩ := List.nodup_cons.mp distinct
    by_cases atSlot : slot = index
    · subst slot
      have restSame : rest.filter (fun slot => (put table index entry slot).isSome) =
          rest.filter (fun slot => (table slot).isSome) := by
        apply List.filter_congr
        intro i present
        have elsewhere : i ≠ index := fun same => slotAbsent (same ▸ present)
        simp [put, elsewhere]
      have nowPresent : (put table index entry index).isSome = true := by simp [put]
      simp [nowPresent, vacant, restSame]
    · have inRest : index ∈ rest := by simpa [atSlot, Ne.symm atSlot] using visited
      have contribution := ih restDistinct inRest
      have sameSlot : (put table index entry slot).isSome = (table slot).isSome := by simp [put, atSlot]
      cases stored : table slot <;>
        simp [sameSlot, stored, contribution, Nat.add_assoc]

/-- Each successful declaration insert accounts for one more occupied slot. -/
theorem occupied_after_insert {hash : Name → UInt64} {capacity : Nat} {table after : Table α}
    (binding : Binding α) {index : Nat} (inserted : insert hash capacity table binding = .inserted index after) :
    (occupiedSlots capacity after).length = (occupiedSlots capacity table).length + 1 := by
  cases search : probe hash capacity table binding.name with
  | none => simp [insert, search] at inserted
  | some cell =>
    obtain ⟨occupant, slot⟩ := cell
    cases occupant with
    | some _ => simp [insert, search] at inserted
    | none =>
      have equal : slot = index ∧ put table slot ⟨binding, hash binding.name⟩ = after := by
        simpa [insert, search] using inserted
      obtain ⟨rfl, rfl⟩ := equal
      obtain ⟨fits, vacant⟩ := probe_empty search
      exact occupied_after_put _ _ _ _ List.nodup_range (List.mem_range.mpr fits) vacant

private theorem empty_of_occupied_lt {capacity : Nat} {table : Table α}
    (fewer : (occupiedSlots capacity table).length < capacity) : ∃ index < capacity, table index = none := by
  classical
  by_cases available : ∃ index < capacity, table index = none
  · exact available
  · have full : occupiedSlots capacity table = List.range capacity := by
      apply List.filter_eq_self.mpr
      intro index validIndex
      cases stored : table index with
      | none => exact False.elim (available ⟨index, List.mem_range.mp validIndex, stored⟩)
      | some _ => rfl
    rw [full, List.length_range] at fewer
    exact False.elim (Nat.lt_irrefl _ fewer)

/-- The capacity loop starting at two stops after at most 28 doublings, each
    without U32 wrap. The final power of two can hold all declared symbols
    and still has an empty cell at every occupancy up to the declaration count.
    Allocation of the physical array and its separate hash words is a contract. -/
theorem index_symbols_capacity (last : UInt32) (validEnd : 2 ≤ last) :
    ∃ (capacity : UInt32) (steps : Nat), steps ≤ 28 ∧
      CapacityRun (symbolCount last) 2 capacity steps ∧
      capacity.toNat = 2 ^ (1 + steps) ∧ capacity.toNat < UInt32.size ∧
      2 * (symbolCount last).toNat ≤ capacity.toNat ∧
      ∀ (table : Table α), (occupiedSlots capacity.toNat table).length ≤ (symbolCount last).toNat →
        (∃ index < capacity.toNat, table index = none) ∧
          ∀ (hash : Name → UInt64) (name : Name), ∃ cell, probe hash capacity.toNat table name = some cell := by
  have lastFits := UInt32.toNat_lt_size last
  change last.toNat < 4294967296 at lastFits
  have countFits : (symbolCount last).toNat ≤ 2 ^ 28 := by
    rw [symbolCount_toNat last validEnd]
    omega
  obtain ⟨steps, within, run, enough⟩ := capacityRun_bounded (symbolCount last) countFits 28 1 rfl
  have finalBound : 1 + steps ≤ 29 := by omega
  let capacity := UInt32.ofNat (2 ^ (1 + steps))
  have power : capacity.toNat = 2 ^ (1 + steps) := capacityPower_toNat finalBound
  have atLeastTwo : 2 ≤ capacity.toNat := by
    rw [power]
    exact Nat.pow_le_pow_right (by decide : 0 < 2) (Nat.le_add_right 1 steps)
  have room : 2 * (symbolCount last).toNat ≤ capacity.toNat := by omega
  refine ⟨capacity, steps, within, run, power, UInt32.toNat_lt_size _, room, ?_⟩
  intro table occupied
  have space := empty_of_occupied_lt (show (occupiedSlots capacity.toNat table).length < capacity.toNat by omega)
  exact ⟨space, fun hash name => probe_stops hash capacity.toNat table name space⟩

end Dewdrop.IdentifierIndex
