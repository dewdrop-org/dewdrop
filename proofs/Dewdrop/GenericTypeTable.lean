import Dewdrop.GenericTypes

/-!
`grow_type_instances` in `self_host/10_frontend/generic_types.dew` appends a fresh
zero-filled table, visits the old slots in increasing order, and reinserts
each row from its cached hash by taking the first empty slot. The old
table, template rows, and argument storage keep their offsets. Publishing
the new table changes the two table header words.
-/

namespace Dewdrop.GenericTypeTable

open GenericTypes

def capacity (width : Nat) : Nat := 2 ^ width

def mask (width : Nat) : Word := UInt32.ofNat (capacity width - 1)

private theorem capacity_pos (width : Nat) : 0 < capacity width := Nat.two_pow_pos width

private theorem capacity_fits (width : Nat) (fits : width < 32) : capacity width < UInt32.size :=
  Nat.pow_lt_pow_right (by decide) fits

private theorem toNat_of_small {n : Nat} (fits : n < UInt32.size) : (UInt32.ofNat n).toNat = n :=
  UInt32.toNat_ofNat' ▸ Nat.mod_eq_of_lt fits

theorem masked_index (width : Nat) (fits : width < 32) (hash : Word) :
    (hash &&& mask width).toNat = hash.toNat % capacity width := by
  rw [UInt32.toNat_and, mask, toNat_of_small (Nat.lt_of_le_of_lt (Nat.sub_le _ _) (capacity_fits width fits))]
  exact Nat.and_two_pow_sub_one_eq_mod _ _

theorem next_index (width : Nat) (fits : width < 32) (slot : Word) (inside : slot.toNat < capacity width) :
    ((slot + 1) &&& mask width).toNat = (slot.toNat + 1) % capacity width := by
  rw [masked_index width fits, UInt32.toNat_add]
  have sumFits : slot.toNat + 1 < UInt32.size := by have := capacity_fits width fits; omega
  rw [show (1 : UInt32).toNat = 1 from rfl, Nat.mod_eq_of_lt sumFits]

private theorem offset_to_hole (cap first hole : Nat) (firstFits : first < cap) (holeFits : hole < cap) :
    ∃ offset < cap, (first + offset) % cap = hole := by
  by_cases ordered : first ≤ hole
  · refine ⟨hole - first, by omega, ?_⟩
    rw [show first + (hole - first) = hole by omega, Nat.mod_eq_of_lt holeFits]
  · refine ⟨cap - first + hole, by omega, ?_⟩
    rw [show first + (cap - first + hole) = hole + cap by omega, Nat.add_mod_right, Nat.mod_eq_of_lt holeFits]

private theorem walk_reaches_hole (accept : Entry → Bool) (table : Table) (width : Nat) (fits : width < 32)
    (fuel distance : Nat) (start : Word) (startFits : start.toNat < capacity width) (enough : distance < fuel)
    (hole : table (UInt32.ofNat ((start.toNat + distance) % capacity width)) = none) :
    ∃ slot, walk accept table (mask width) fuel start = some slot := by
  induction fuel generalizing distance start with
  | zero => omega
  | succ fuel ih =>
    cases distance with
    | zero =>
      have same : UInt32.ofNat (start.toNat % capacity width) = start := by
        rw [Nat.mod_eq_of_lt startFits, UInt32.ofNat_toNat]
      rw [Nat.add_zero, same] at hole
      exact ⟨start, by simp [walk, hole]⟩
    | succ distance =>
      cases cell : table start with
      | none => exact ⟨start, by simp [walk, cell]⟩
      | some entry =>
        cases hit : accept entry with
        | true => exact ⟨start, by simp [walk, cell, hit]⟩
        | false =>
          let next := (start + 1) &&& mask width
          have step := next_index width fits start startFits
          have nextFits : next.toNat < capacity width := by
            change ((start + 1) &&& mask width).toNat < capacity width
            rw [step]
            exact Nat.mod_lt _ (capacity_pos width)
          have nextHole : table (UInt32.ofNat ((next.toNat + distance) % capacity width)) = none := by
            dsimp only [next]
            rw [step, Nat.mod_add_mod, show start.toNat + 1 + distance = start.toNat + (distance + 1) by omega]
            exact hole
          simpa [walk, cell, hit, next] using ih distance next nextFits (by omega) nextHole

/-- Any start in a table with a vacancy stops within one full masked walk. -/
theorem walk_stops (accept : Entry → Bool) (table : Table) (width : Nat) (fits : width < 32)
    (start empty : Word) (startFits : start.toNat < capacity width) (emptyFits : empty.toNat < capacity width)
    (vacant : table empty = none) :
    ∃ slot, walk accept table (mask width) (capacity width) start = some slot := by
  obtain ⟨distance, fitsDistance, modulo⟩ :=
    offset_to_hole (capacity width) start.toNat empty.toNat startFits emptyFits
  apply walk_reaches_hole accept table width fits (capacity width) distance start startFits fitsDistance
  simpa [modulo, UInt32.ofNat_toNat] using vacant

theorem probe_stops (table : Table) (width : Nat) (fits : width < 32) (query : Key)
    (empty : Word) (emptyFits : empty.toNat < capacity width) (vacant : table empty = none) :
    ∃ slot, probe table (mask width) (capacity width) query = some slot := by
  refine walk_stops (entryMatches query) table width fits _ empty ?_ emptyFits vacant
  rw [masked_index width fits]
  exact Nat.mod_lt _ (capacity_pos width)

/-- A finite sparse representation of the physical slots. Missing entries
are the zero words in the production table. -/
abbrev Slots := List (Word × Entry)

def cells : Slots → Table
  | [], _ => none
  | (index, entry) :: rest, slot => if slot = index then some entry else cells rest slot

def Visible (table : Table) (entry : Entry) : Prop := ∃ slot, table slot = some entry

def WellFormed (arity : Word → Nat) (width : Nat) (table : Table) : Prop :=
  ∀ slot entry, table slot = some entry →
    slot.toNat < capacity width ∧ entry.row ≠ 0 ∧ entry.valid arity ∧
      probe table (mask width) (capacity width) entry.key = some slot

private theorem cells_occupied_index (slots : Slots) (slot : Word) (entry : Entry)
    (occupied : cells slots slot = some entry) : slot ∈ slots.map Prod.fst := by
  induction slots with
  | nil => simp [cells] at occupied
  | cons head rest ih =>
    obtain ⟨index, value⟩ := head
    by_cases equal : slot = index
    · simp [equal]
    · simp [cells, equal] at occupied
      exact List.mem_cons_of_mem _ (ih occupied)

private theorem vacant_of_space (slots : Slots) (width : Nat) (fits : width < 32)
    (space : slots.length < capacity width) :
    ∃ vacant, vacant.toNat < capacity width ∧ cells slots vacant = none := by
  classical
  apply Classical.byContradiction
  intro full
  have contains : List.range (capacity width) ⊆ slots.map (fun pair => pair.1.toNat) := by
    intro index inRange
    have bounded := List.mem_range.mp inRange
    let slot := UInt32.ofNat index
    have indexExact : slot.toNat = index := toNat_of_small (Nat.lt_trans bounded (capacity_fits width fits))
    cases occupied : cells slots slot with
    | none => exact False.elim (full ⟨slot, indexExact ▸ bounded, occupied⟩)
    | some entry =>
      have inMap := cells_occupied_index slots slot entry occupied
      simpa only [List.map_map, Function.comp_def, indexExact] using List.mem_map_of_mem (f := UInt32.toNat) inMap
  have lengthBound := (List.nodup_range (n := capacity width)).length_le_of_subset contains
  simp only [List.length_range, List.length_map] at lengthBound
  omega

private theorem walk_in_bounds (accept : Entry → Bool) (table : Table) (width : Nat) (fits : width < 32)
    (fuel : Nat) (start slot : Word) (startFits : start.toNat < capacity width)
    (found : walk accept table (mask width) fuel start = some slot) : slot.toNat < capacity width := by
  induction fuel generalizing start with
  | zero => simp [walk] at found
  | succ fuel ih =>
    cases cell : table start with
    | none =>
      have equal : start = slot := by simpa [walk, cell] using found
      exact equal ▸ startFits
    | some entry =>
      by_cases hit : accept entry = true
      · have equal : start = slot := by simpa [walk, cell, hit] using found
        exact equal ▸ startFits
      · apply ih ((start + 1) &&& mask width)
        · rw [masked_index width fits]
          exact Nat.mod_lt _ (capacity_pos width)
        · simpa [walk, cell, hit] using found

private theorem walk_empty_selected (table : Table) (mask : Word) (fuel : Nat) (start slot : Word)
    (found : walk (fun _ => false) table mask fuel start = some slot) : table slot = none := by
  induction fuel generalizing start with
  | zero => simp [walk] at found
  | succ fuel ih =>
    cases cell : table start with
    | none =>
      have equal : start = slot := by simpa [walk, cell] using found
      exact equal ▸ cell
    | some entry => exact ih ((start + 1) &&& mask) (by simpa [walk, cell] using found)

private theorem put_keeps (slots : Slots) (slot : Word) (entry : Entry) (fresh : cells slots slot = none)
    (other : Word) (earlier : Entry) (occupied : cells slots other = some earlier) :
    cells ((slot, entry) :: slots) other = some earlier := by
  by_cases equal : other = slot
  · simp [equal, fresh] at occupied
  · simp [cells, equal, occupied]

private theorem walk_keeps_hit (accept : Entry → Bool) (before after : Table) (mask : Word)
    (keep : ∀ index entry, before index = some entry → after index = some entry)
    (fuel : Nat) (start slot : Word) (entry : Entry) (occupied : before slot = some entry)
    (found : walk accept before mask fuel start = some slot) :
    walk accept after mask fuel start = some slot := by
  induction fuel generalizing start with
  | zero => simp [walk] at found
  | succ fuel ih =>
    cases cell : before start with
    | none =>
      have equal : start = slot := by simpa [walk, cell] using found
      simp [equal, occupied] at cell
    | some candidate =>
      by_cases hit : accept candidate = true
      · simpa [walk, keep start candidate cell, hit] using
          (show start = slot by simpa [walk, cell, hit] using found)
      · simpa [walk, keep start candidate cell, hit] using
          ih ((start + 1) &&& mask) (by simpa [walk, cell, hit] using found)

private theorem walk_put_hit (accept : Entry → Bool) (slots : Slots) (mask : Word) (entry : Entry)
    (rejectOld : ∀ index old, cells slots index = some old → accept old = false)
    (acceptNew : accept entry = true)
    (fuel : Nat) (start slot : Word)
    (found : walk (fun _ => false) (cells slots) mask fuel start = some slot) :
    walk accept (cells ((slot, entry) :: slots)) mask fuel start = some slot := by
  have vacant := walk_empty_selected (cells slots) mask fuel start slot found
  induction fuel generalizing start with
  | zero => simp [walk] at found
  | succ fuel ih =>
    cases cell : cells slots start with
    | none =>
      have equal : start = slot := by simpa [walk, cell] using found
      subst start
      simp [walk, cells, acceptNew]
    | some candidate =>
      have earlier := put_keeps slots slot entry vacant start candidate cell
      simp only [walk, earlier, rejectOld start candidate cell, Bool.false_eq_true, ite_false]
      exact ih ((start + 1) &&& mask) (by simpa [walk, cell] using found)

/-- Rehashing uses the old row's stored hash and accepts only a vacancy. -/
def reinsert (width : Nat) (slots : Slots) (entry : Entry) : Option Slots :=
  (walk (fun _ => false) (cells slots) (mask width) (capacity width) (entry.hash &&& mask width)).map
    fun slot => (slot, entry) :: slots

theorem reinsert_exact (arity : Word → Nat) (width : Nat) (fits : width < 32) (slots : Slots)
    (entry : Entry) (valid : entry.valid arity) (nonzero : entry.row ≠ 0)
    (wellFormed : WellFormed arity width (cells slots)) (space : slots.length < capacity width)
    (fresh : ∀ old, Visible (cells slots) old → old.key ≠ entry.key) :
    ∃ next, reinsert width slots entry = some next ∧ next.length = slots.length + 1 ∧
      WellFormed arity width (cells next) ∧
      ∀ value, Visible (cells next) value ↔ value = entry ∨ Visible (cells slots) value := by
  obtain ⟨vacant, vacantFits, vacantEmpty⟩ := vacant_of_space slots width fits space
  let start := entry.hash &&& mask width
  have startFits : start.toNat < capacity width := by
    dsimp only [start]
    rw [masked_index width fits]
    exact Nat.mod_lt _ (capacity_pos width)
  obtain ⟨slot, found⟩ :=
    walk_stops (fun _ => false) (cells slots) width fits start vacant startFits vacantFits vacantEmpty
  have slotFits := walk_in_bounds _ (cells slots) width fits _ start slot startFits found
  have empty := walk_empty_selected (cells slots) (mask width) _ start slot found
  let next := (slot, entry) :: slots
  have earlier := put_keeps slots slot entry empty
  have newStored : cells next slot = some entry := by simp [next, cells]
  have inserted : probe (cells next) (mask width) (capacity width) entry.key = some slot := by
    rw [probe, ← valid.2]
    have rejectOld (index : Word) (old : Entry) (stored : cells slots index = some old) :
        entryMatches entry.key old = false := by
      apply Bool.eq_false_iff.mpr
      intro accepted
      exact fresh old ⟨index, stored⟩
        ((entryMatches_iff arity entry.key old valid.1 (wellFormed index old stored).2.2.1).mp accepted)
    exact walk_put_hit _ slots _ entry rejectOld
      ((entryMatches_iff arity entry.key entry valid.1 valid).mpr rfl) _ start slot found
  refine ⟨next, by simp [reinsert, found, next, start], rfl, ?_, ?_⟩
  · intro index value stored
    by_cases equal : index = slot
    · subst index
      rw [newStored] at stored
      cases stored
      exact ⟨slotFits, nonzero, valid, inserted⟩
    · have inOld : cells slots index = some value := by simpa [next, cells, equal] using stored
      obtain ⟨inside, live, cached, hit⟩ := wellFormed index value inOld
      exact ⟨inside, live, cached, walk_keeps_hit _ _ (cells next) _ earlier _ _ index value inOld hit⟩
  · intro value
    constructor
    · rintro ⟨index, stored⟩
      by_cases equal : index = slot
      · subst index
        rw [newStored] at stored
        exact .inl (Option.some.inj stored).symm
      · exact .inr ⟨index, by simpa [next, cells, equal] using stored⟩
    · rintro (rfl | ⟨index, stored⟩)
      · exact ⟨slot, newStored⟩
      · exact ⟨index, earlier index value stored⟩

def reinsertAll (width : Nat) : List Entry → Slots → Option Slots
  | [], slots => some slots
  | entry :: rest, slots => do
    let next ← reinsert width slots entry
    reinsertAll width rest next

private theorem reinsertAll_exact (arity : Word → Nat) (width : Nat) (fits : width < 32)
    (entries : List Entry) (slots : Slots)
    (valid : ∀ entry ∈ entries, entry.valid arity ∧ entry.row ≠ 0)
    (distinct : entries.Pairwise fun left right => left.key ≠ right.key)
    (wellFormed : WellFormed arity width (cells slots))
    (fresh : ∀ entry ∈ entries, ∀ old, Visible (cells slots) old → old.key ≠ entry.key)
    (space : slots.length + entries.length < capacity width) :
    ∃ after, reinsertAll width entries slots = some after ∧ after.length = slots.length + entries.length ∧
      WellFormed arity width (cells after) ∧
      ∀ entry, Visible (cells after) entry ↔ entry ∈ entries ∨ Visible (cells slots) entry := by
  induction entries generalizing slots with
  | nil => exact ⟨slots, rfl, by simp, wellFormed, by simp⟩
  | cons head tail ih =>
    obtain ⟨headValid, headNonzero⟩ := valid head (by simp)
    obtain ⟨next, inserted, count, nextValid, visible⟩ :=
      reinsert_exact arity width fits slots head headValid headNonzero wellFormed (by simp at space; omega)
        (fresh head (by simp))
    obtain ⟨different, tailKeys⟩ := List.pairwise_cons.mp distinct
    have nextFresh (entry : Entry) (member : entry ∈ tail) (old : Entry) (stored : Visible (cells next) old) :
        old.key ≠ entry.key := by
      rcases (visible old).mp stored with rfl | earlier
      · exact different entry member
      · exact fresh entry (List.mem_cons_of_mem _ member) old earlier
    have nextSpace : next.length + tail.length < capacity width := by simp at space; omega
    obtain ⟨after, result, length, finalValid, finalVisible⟩ :=
      ih next (fun entry member => valid entry (List.mem_cons_of_mem _ member)) tailKeys nextValid nextFresh nextSpace
    refine ⟨after, by simp [reinsertAll, inserted, result], by simp; omega, finalValid, ?_⟩
    intro entry
    rw [finalVisible, visible]
    simp only [List.mem_cons]
    constructor
    · rintro (later | rfl | earlier)
      · exact .inl (.inr later)
      · exact .inl (.inl rfl)
      · exact .inr earlier
    · rintro ((rfl | later) | earlier)
      · exact .inr (.inl rfl)
      · exact .inl later
      · exact .inr (.inr earlier)

/-- The old table is read in increasing physical order, skipping zero slots. -/
def snapshot (width : Nat) (table : Table) : List Entry :=
  (List.range (capacity width)).filterMap fun index => table (UInt32.ofNat index)

theorem snapshot_visible (arity : Word → Nat) (width : Nat) (table : Table)
    (valid : WellFormed arity width table) (entry : Entry) :
    entry ∈ snapshot width table ↔ Visible table entry := by
  simp only [snapshot, List.mem_filterMap, List.mem_range, Visible]
  constructor
  · rintro ⟨index, _, present⟩
    exact ⟨UInt32.ofNat index, present⟩
  · rintro ⟨slot, present⟩
    exact ⟨slot.toNat, (valid slot entry present).1, by simpa using present⟩

theorem unique_hit (arity : Word → Nat) (width : Nat) (table : Table) (valid : WellFormed arity width table)
    (left right : Word) (leftEntry rightEntry : Entry) (leftStored : table left = some leftEntry)
    (rightStored : table right = some rightEntry) (same : leftEntry.key = rightEntry.key) :
    left = right ∧ leftEntry = rightEntry := by
  have leftHit := (valid left leftEntry leftStored).2.2.2
  have rightHit := (valid right rightEntry rightStored).2.2.2
  rw [same, rightHit] at leftHit
  have sameSlot := Option.some.inj leftHit.symm
  subst right
  exact ⟨rfl, Option.some.inj (leftStored.symm.trans rightStored)⟩

private theorem snapshot_distinct (arity : Word → Nat) (width : Nat) (fits : width < 32)
    (table : Table) (valid : WellFormed arity width table) :
    (snapshot width table).Pairwise fun left right => left.key ≠ right.key := by
  unfold snapshot
  have ordered : (List.range (capacity width)).Pairwise
      (fun i j => i < j ∧ i < capacity width ∧ j < capacity width) :=
    List.pairwise_lt_range.imp_of_mem fun inLeft inRight before =>
      ⟨before, List.mem_range.mp inLeft, List.mem_range.mp inRight⟩
  refine ordered.filterMap (fun index => table (UInt32.ofNat index)) ?_
  intro left right order leftEntry leftStored rightEntry rightStored same
  have equal := (unique_hit arity width table valid _ _ leftEntry rightEntry leftStored rightStored same).1
  have numeric := congrArg UInt32.toNat equal
  rw [toNat_of_small (Nat.lt_trans order.2.1 (capacity_fits width fits)),
    toNat_of_small (Nat.lt_trans order.2.2 (capacity_fits width fits))] at numeric
  omega

def lookup (width : Nat) (table : Table) (query : Key) : Option Word := do
  let slot ← probe table (mask width) (capacity width) query
  let entry ← table slot
  return entry.row

theorem lookup_iff (arity : Word → Nat) (width : Nat) (table : Table) (valid : WellFormed arity width table)
    (query : Key) (queryValid : query.hasArity arity) (row : Word) :
    lookup width table query = some row ↔
      ∃ entry, Visible table entry ∧ entry.key = query ∧ entry.row = row := by
  constructor
  · intro found
    cases search : probe table (mask width) (capacity width) query with
    | none => simp [lookup, search] at found
    | some slot =>
      cases stored : table slot with
      | none => simp [lookup, search, stored] at found
      | some entry =>
        have correct := probe_hit_key arity table (mask width) (capacity width) query slot entry
          queryValid (valid slot entry stored).2.2.1 search stored
        exact ⟨entry, ⟨slot, stored⟩, correct, by simpa [lookup, search, stored] using found⟩
  · rintro ⟨entry, ⟨slot, stored⟩, rfl, rfl⟩
    simp [lookup, (valid slot entry stored).2.2.2, stored]

theorem capacity_double (width : Nat) : capacity (width + 1) = capacity width * 2 :=
  Nat.pow_succ 2 width

def grow (width : Nat) (table : Table) : Option Slots :=
  reinsertAll (width + 1) (snapshot width table) []

/-- Rehashing preserves the set of live rows and lookup of every arity-correct
key. The doubled allocation still has room even if every old cell was live. -/
theorem grow_preserves (arity : Word → Nat) (width : Nat) (fits : width + 1 < 32) (table : Table)
    (valid : WellFormed arity width table) :
    ∃ after, grow width table = some after ∧ after.length = (snapshot width table).length ∧
      WellFormed arity (width + 1) (cells after) ∧
      (∀ entry, Visible (cells after) entry ↔ Visible table entry) ∧
      (∀ query, query.hasArity arity → lookup (width + 1) (cells after) query = lookup width table query) ∧
      ∃ vacant, vacant.toNat < capacity (width + 1) ∧ cells after vacant = none := by
  have eachValid (entry : Entry) (member : entry ∈ snapshot width table) :
      entry.valid arity ∧ entry.row ≠ 0 := by
    obtain ⟨slot, stored⟩ := (snapshot_visible arity width table valid entry).mp member
    have data := valid slot entry stored
    exact And.intro data.2.2.1 data.2.1
  have count := List.length_filterMap_le (fun i => table (UInt32.ofNat i)) (List.range (capacity width))
  have oldCount : (snapshot width table).length ≤ capacity width := by simpa [snapshot] using count
  have space : ([] : Slots).length + (snapshot width table).length < capacity (width + 1) := by
    rw [capacity_double]
    have positive := capacity_pos width
    simp
    omega
  have initially : WellFormed arity (width + 1) (cells []) := by simp [WellFormed, cells]
  obtain ⟨after, grown, length, nextValid, visible⟩ :=
    reinsertAll_exact arity (width + 1) fits (snapshot width table) [] eachValid
      (snapshot_distinct arity width (by omega) table valid) initially
      (by simp [Visible, cells]) space
  have preserved (entry : Entry) : Visible (cells after) entry ↔ Visible table entry := by
    simpa [Visible, cells, snapshot_visible arity width table valid entry] using visible entry
  refine ⟨after, grown, by simpa using length, nextValid, preserved, ?_, ?_⟩
  · intro query correct
    apply Option.ext
    intro row
    rw [lookup_iff arity (width + 1) _ nextValid query correct row, lookup_iff arity width _ valid query correct row]
    simp only [preserved]
  · exact vacant_of_space after (width + 1) fits (length ▸ space)

/-- The suffix contains the row pointer at each new slot, with zero for
vacancies. This is the final effect of allocating zero words and writing
only the reinserted entries. -/
def rowWords (width : Nat) (table : Table) : List Word :=
  (List.range (capacity width)).map fun index =>
    ((table (UInt32.ofNat index)).map Entry.row).getD 0

/-- The module words retained after growth. Publication overwrites only
`info + 8` and `info + 9`, the active table's base and capacity. -/
def publish (before : List Word) (info width : Nat) (table : Table) : List Word :=
  ((before ++ rowWords width table).set (info + 8) (UInt32.ofNat before.length)).set
    (info + 9) (UInt32.ofNat (capacity width))

theorem publish_old_word (before : List Word) (info width : Nat) (table : Table) (index : Nat)
    (old : index < before.length) (baseHeader : index ≠ info + 8) (sizeHeader : index ≠ info + 9) :
    (publish before info width table)[index]? = before[index]? := by
  rw [publish, List.getElem?_set_ne sizeHeader.symm, List.getElem?_set_ne baseHeader.symm,
    List.getElem?_append_left old]

/-- A previously captured range, such as the old slots or an argument
vector, still reads the same words after publication when disjoint from the
two updated header words. -/
theorem publish_preserves_range (before : List Word) (info width : Nat) (table : Table) (first length : Nat)
    (old : first + length ≤ before.length)
    (apart : ∀ offset < length, first + offset ≠ info + 8 ∧ first + offset ≠ info + 9) :
    (List.range length).map (fun offset => (publish before info width table)[first + offset]?) =
      (List.range length).map (fun offset => before[first + offset]?) := by
  apply List.map_congr_left
  intro offset present
  have inside := List.mem_range.mp present
  exact publish_old_word before info width table _ (by omega) (apart offset inside).1 (apart offset inside).2

theorem publish_new_slot (before : List Word) (info width : Nat) (table : Table) (index : Nat)
    (headers : info + 9 < before.length) (inside : index < capacity width) :
    (publish before info width table)[before.length + index]? =
      some (((table (UInt32.ofNat index)).map Entry.row).getD 0) := by
  rw [publish, List.getElem?_set_ne (by omega), List.getElem?_set_ne (by omega),
    List.getElem?_append_right (by omega : before.length ≤ before.length + index)]
  simp [rowWords, List.getElem?_range inside]

theorem publish_headers (before : List Word) (info width : Nat) (table : Table)
    (headers : info + 9 < before.length) :
    (publish before info width table)[info + 8]? = some (UInt32.ofNat before.length) ∧
      (publish before info width table)[info + 9]? = some (UInt32.ofNat (capacity width)) := by
  have firstFits : info + 8 < (before ++ rowWords width table).length := by simp; omega
  have secondFits :
      info + 9 < ((before ++ rowWords width table).set (info + 8) (UInt32.ofNat before.length)).length := by
    simp
    omega
  constructor
  · rw [publish, List.getElem?_set_ne (by omega), List.getElem?_set_self firstFits]
  · exact List.getElem?_set_self secondFits

theorem doubled_capacity_exact (width : Nat) (fits : width + 1 < 32) :
    (UInt32.ofNat (capacity width) * 2).toNat = capacity (width + 1) := by
  have twiceFits : capacity width * 2 < UInt32.size := capacity_double width ▸ capacity_fits _ fits
  rw [UInt32.toNat_mul, toNat_of_small (capacity_fits width (by omega)),
    show (2 : UInt32).toNat = 2 from rfl, Nat.mod_eq_of_lt twiceFits, capacity_double]

theorem appended_address_exact (base count index : Nat) (allocated : base + count ≤ UInt32.size)
    (inside : index < count) :
    (UInt32.ofNat base + UInt32.ofNat index).toNat = base + index := by
  have baseFits : base < UInt32.size := by omega
  have indexFits : index < UInt32.size := by omega
  have sumFits : base + index < UInt32.size := by omega
  rw [UInt32.toNat_add, toNat_of_small baseFits, toNat_of_small indexFits]
  exact Nat.mod_eq_of_lt sumFits

/-- Every old row is found by its original key at an exact physical offset
after appending and publishing the rehashed table. The backing allocator
must be able to represent the exclusive new end and retain the old words. -/
theorem grow_published_row (arity : Word → Nat) (width : Nat) (fits : width + 1 < 32) (table : Table)
    (valid : WellFormed arity width table) (before : List Word) (info : Nat)
    (headers : info + 9 < before.length) (allocated : before.length + capacity (width + 1) < UInt32.size) :
    ∃ after, grow width table = some after ∧
      ∀ entry, Visible table entry →
        ∃ slot, probe (cells after) (mask (width + 1)) (capacity (width + 1)) entry.key = some slot ∧
          (publish before info (width + 1) (cells after))[(UInt32.ofNat before.length + slot).toNat]? =
            some entry.row := by
  obtain ⟨after, grown, _, nextValid, preserved, _, _⟩ := grow_preserves arity width fits table valid
  refine ⟨after, grown, ?_⟩
  intro entry visible
  obtain ⟨slot, stored⟩ := (preserved entry).mpr visible
  obtain ⟨inside, _, _, found⟩ := nextValid slot entry stored
  refine ⟨slot, found, ?_⟩
  have address := appended_address_exact before.length (capacity (width + 1)) slot.toNat
    (Nat.le_of_lt allocated) inside
  rw [UInt32.ofNat_toNat] at address
  rw [address, publish_new_slot before info (width + 1) (cells after) slot.toNat headers inside]
  simp [stored]

end Dewdrop.GenericTypeTable
