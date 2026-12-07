import Dewdrop.SourceWindow

/-!
# Production source-table binary search

This models source_at in runtime/driver/sources.dew. The inline first stop
is read at state offset 76, the number of additional records at 24, and the
additional table address at 32. Each additional record has stride 32 and
its U32 stop word is at record offset 12. The loop is shared Dew code.
The Linux scanner wrappers can return cached bytes without a source-table
read; they delegate a miss to the Dew path. There is no separate assembly
binary search to refine.

We assume installed readable records, unchanged during lookup, with ordinary
U32 unsigned arithmetic and zero extension of indices to Address. The table
lookup in the model is checked; the interval invariant proves the production
raw stop read has an index inside that table.
-/

namespace Dewdrop.SourceSearch

open SourceWindow (Corpus Source Word)

def wordMiddle (low high : Word) : Word :=
  low + ((high - low) >>> (1 : Nat))

private theorem subtraction_exact {low high : Word} (ordered : low ≤ high) :
    (high - low).toNat = high.toNat - low.toNat := by
  change low.toNat ≤ high.toNat at ordered
  rw [BitVec.toNat_sub]
  have lowFits := low.isLt
  have highFits := high.isLt
  omega

theorem wordMiddle_exact {low high : Word} (ordered : low ≤ high) :
    (wordMiddle low high).toNat = low.toNat + (high.toNat - low.toNat) / 2 := by
  have lo := low.isLt
  have hi := high.isLt
  have leNat : low.toNat ≤ high.toNat := ordered
  rw [wordMiddle, BitVec.toNat_add, BitVec.toNat_ushiftRight, subtraction_exact ordered,
    Nat.shiftRight_eq_div_pow]
  change (low.toNat + (high.toNat - low.toNat) / 2) % 2^32 = _
  exact Nat.mod_eq_of_lt (by omega)

theorem wordMiddle_inside {low high : Word} (pending : low < high) :
    low.toNat ≤ (wordMiddle low high).toNat ∧
      (wordMiddle low high).toNat < high.toNat ∧
      (wordMiddle low high + 1#32).toNat = (wordMiddle low high).toNat + 1 := by
  have exactMiddle := wordMiddle_exact (BitVec.le_of_lt pending)
  have ltNat : low.toNat < high.toNat := pending
  have hiFits := high.isLt
  refine ⟨by omega, by omega, ?_⟩
  rw [BitVec.toNat_add]
  change ((wordMiddle low high).toNat + 1) % 2^32 = _
  exact Nat.mod_eq_of_lt (by omega)

theorem wordMiddle_halves {low high : Word} (pending : low < high) :
    (wordMiddle low high).toNat - low.toNat = (high.toNat - low.toNat) / 2 ∧
    high.toNat - (wordMiddle low high + 1#32).toNat ≤ (high.toNat - low.toNat) / 2 := by
  have exactMiddle := wordMiddle_exact (BitVec.le_of_lt pending)
  have ltNat : low.toNat < high.toNat := pending
  obtain ⟨_, _, exactNext⟩ := wordMiddle_inside pending
  omega

abbrev Stops := List Word

def Ordered (table : Stops) : Prop :=
  ∀ i j (iFits : i < table.length) (jFits : j < table.length), i ≤ j →
    table[i]'iFits ≤ table[j]'jFits

structure SearchInvariant (table : Stops) (position low high : Word) : Prop where
  ordered : low.toNat ≤ high.toNat
  highFits : high.toNat ≤ table.length
  rejected : ∀ i (valid : i < table.length), i < low.toNat → table[i]'valid < position
  accepted : ∀ i (valid : i < table.length), high.toNat ≤ i → position ≤ table[i]'valid

structure LowerBound (table : Stops) (position : Word) (index : Nat) : Prop where
  fits : index ≤ table.length
  rejected : ∀ i (valid : i < table.length), i < index → table[i]'valid < position
  accepted : ∀ i (valid : i < table.length), index ≤ i → position ≤ table[i]'valid

theorem SearchInvariant.middle_fits {table : Stops} {position low high : Word}
    (invariant : SearchInvariant table position low high) (pending : low < high) :
    (wordMiddle low high).toNat < table.length :=
  Nat.lt_of_lt_of_le (wordMiddle_inside pending).2.1 invariant.highFits

/-- On a rejected midpoint, every record through it has a stop strictly
below the position. The new lower endpoint is the first unclassified index. -/
theorem SearchInvariant.advance_low {table : Stops} {position low high : Word}
    (sorted : Ordered table) (invariant : SearchInvariant table position low high)
    (pending : low < high)
    (rejected : table[(wordMiddle low high).toNat]'(invariant.middle_fits pending) < position) :
    SearchInvariant table position (wordMiddle low high + 1#32) high := by
  obtain ⟨_, middleBelowHigh, exactNext⟩ := wordMiddle_inside pending
  refine ⟨by omega, invariant.highFits, ?_, invariant.accepted⟩
  intro i valid passed
  have atMostMiddle : i ≤ (wordMiddle low high).toNat := by omega
  exact Nat.lt_of_le_of_lt
    (sorted i _ valid (invariant.middle_fits pending) atMostMiddle) rejected

/-- On an accepted midpoint, it and all later records have stops at or
above the position, including a stop equal to a source separator. -/
theorem SearchInvariant.lower_high {table : Stops} {position low high : Word}
    (sorted : Ordered table) (invariant : SearchInvariant table position low high)
    (pending : low < high)
    (accepted : position ≤ table[(wordMiddle low high).toNat]'(invariant.middle_fits pending)) :
    SearchInvariant table position low (wordMiddle low high) :=
  ⟨(wordMiddle_inside pending).1, Nat.le_of_lt (invariant.middle_fits pending),
    invariant.rejected, fun i valid followed =>
      BitVec.le_trans accepted (sorted _ i (invariant.middle_fits pending) valid followed)⟩

/-- Fuel is only a structural recursion bound. The real loop repeats while
low < high. A call with fuel at least high-low never exhausts it mid-search. -/
def searchLoop (table : Stops) (position : Word) : Nat → Word → Word → Option Word
  | 0, low, high => if low < high then none else some low
  | fuel + 1, low, high =>
    if low < high then do
      let middle := wordMiddle low high
      let stop ← table[middle.toNat]?
      if stop < position then searchLoop table position fuel (middle + 1#32) high
      else searchLoop table position fuel low middle
    else some low

theorem searchLoop_exact {table : Stops} {position low high : Word} {fuel : Nat}
    (sorted : Ordered table) (invariant : SearchInvariant table position low high)
    (enough : high.toNat - low.toNat ≤ fuel) :
    ∃ cut, searchLoop table position fuel low high = some cut ∧ LowerBound table position cut.toNat := by
  induction fuel generalizing low high with
  | zero =>
    have equal : low = high := BitVec.eq_of_toNat_eq (by have := invariant.ordered; omega)
    subst high
    exact ⟨low, by simp [searchLoop, BitVec.lt_irrefl], invariant.highFits,
      invariant.rejected, invariant.accepted⟩
  | succ fuel ih =>
    by_cases pending : low < high
    · have pendingNat : low.toNat < high.toNat := pending
      let middle := wordMiddle low high
      have lookup : table[middle.toNat]? = some (table[middle.toNat]'(invariant.middle_fits pending)) :=
        List.getElem?_eq_getElem (invariant.middle_fits pending)
      obtain ⟨middleAbove, middleBelow, nextExact⟩ := wordMiddle_inside pending
      by_cases rejected : table[middle.toNat]'(invariant.middle_fits pending) < position
      · have next := invariant.advance_low sorted pending rejected
        obtain ⟨cut, found, correct⟩ := ih next (by omega)
        exact ⟨cut, by
          rw [searchLoop, ite_eq_left pending]
          change (do
            let stop ← table[middle.toNat]?
            if stop < position then searchLoop table position fuel (middle + 1#32) high
            else searchLoop table position fuel low middle) = _
          rw [lookup]
          simpa [rejected] using found, correct⟩
      · have next := invariant.lower_high sorted pending (Nat.le_of_not_gt rejected)
        obtain ⟨cut, found, correct⟩ := ih next (by omega)
        exact ⟨cut, by
          rw [searchLoop, ite_eq_left pending]
          change (do
            let stop ← table[middle.toNat]?
            if stop < position then searchLoop table position fuel (middle + 1#32) high
            else searchLoop table position fuel low middle) = _
          rw [lookup]
          simpa [rejected] using found, correct⟩
    · have notLt : ¬low.toNat < high.toNat := pending
      have equal : low = high := BitVec.eq_of_toNat_eq (by have := invariant.ordered; omega)
      subst high
      exact ⟨low, by simp [searchLoop, BitVec.lt_irrefl], invariant.highFits,
        invariant.rejected, invariant.accepted⟩

theorem lowerBound_unique {table : Stops} {position : Word} {a b : Nat}
    (first : LowerBound table position a) (second : LowerBound table position b) : a = b := by
  rcases Nat.lt_trichotomy a b with before | equal | after
  · have valid : a < table.length := Nat.lt_of_lt_of_le before second.fits
    exact False.elim ((Nat.not_le_of_lt (second.rejected a valid before))
      (first.accepted a valid (Nat.le_refl a)))
  · exact equal
  · have valid : b < table.length := Nat.lt_of_lt_of_le after first.fits
    exact False.elim ((Nat.not_le_of_lt (first.rejected b valid after))
      (second.accepted b valid (Nat.le_refl b)))

theorem lowerBound_pastEnd_iff {table : Stops} {position : Word} {cut : Nat}
    (proof : LowerBound table position cut) :
    cut = table.length ↔ ∀ i (valid : i < table.length), table[i]'valid < position := by
  constructor
  · intro onePast i valid
    exact proof.rejected i valid (onePast.symm ▸ valid)
  · intro allBelow
    have noRecord : ¬cut < table.length := by
      intro valid
      exact (Nat.not_le_of_lt (allBelow cut valid)) (proof.accepted cut valid (Nat.le_refl _))
    exact Nat.le_antisymm proof.fits (Nat.le_of_not_gt noRecord)

/-- Applying the inclusive search at position+1 finds the first stop
strictly beyond position, when that successor is representable. -/
theorem lowerBound_successor_strict {table : Stops} {position : Word} {cut : Nat}
    (successorFits : position.toNat + 1 < 2^32)
    (proof : LowerBound table (position + 1#32) cut) (selected : cut < table.length) :
    position < table[cut]'selected ∧
      ∀ i (valid : i < table.length), i < cut → table[i]'valid ≤ position := by
  have wordNext : (position + 1#32).toNat = position.toNat + 1 := by
    rw [BitVec.toNat_add]
    exact Nat.mod_eq_of_lt successorFits
  constructor
  · have accepted := proof.accepted cut selected (Nat.le_refl _)
    change (position + 1#32).toNat ≤ (table[cut]'selected).toNat at accepted
    change position.toNat < (table[cut]'selected).toNat
    omega
  · intro i valid earlier
    have rejected := proof.rejected i valid earlier
    change (table[i]'valid).toNat < (position + 1#32).toNat at rejected
    change (table[i]'valid).toNat ≤ position.toNat
    omega

def wordMin (a b : Word) : Word := if a < b then a else b

theorem wordMin_exact (a b : Word) : (wordMin a b).toNat = min a.toNat b.toNat := by
  by_cases first : a < b
  · have ltNat : a.toNat < b.toNat := first
    simp [wordMin, first, Nat.min_eq_left (Nat.le_of_lt ltNat)]
  · have notLt : ¬a.toNat < b.toNat := first
    simp [wordMin, first, Nat.min_eq_right (Nat.le_of_not_gt notLt)]

inductive RecordIndex where
  | first
  | extra (index : Nat)
  deriving DecidableEq, Repr

def selectRecord (firstStop position : Word) (table : Stops) : Option RecordIndex :=
  let count := BitVec.ofNat 32 table.length
  if position ≤ firstStop ∨ count = 0 then some .first
  else do
    let cut ← searchLoop table position count.toNat 0 count
    return .extra ((wordMin cut (count - 1#32)).toNat)

/-- The search result is the first stop greater than or equal to position.
When the lower bound is the one-past index, clamp to the last record. -/
theorem selectRecord_exact {firstStop position : Word} {table : Stops}
    (sorted : Ordered table) (countFits : table.length < 2^32)
    (afterFirst : firstStop < position) (extra : 0 < table.length) :
    ∃ cut, LowerBound table position cut ∧
      selectRecord firstStop position table = some (.extra (min cut (table.length - 1))) ∧
      min cut (table.length - 1) < table.length := by
  let count := BitVec.ofNat 32 table.length
  have countNat : count.toNat = table.length := Nat.mod_eq_of_lt countFits
  have initial : SearchInvariant table position 0 count := by
    refine ⟨by simp, by omega, ?_, ?_⟩
    · intro i _ impossible
      change i < 0 at impossible
      omega
    · intro i valid atEnd
      omega
  obtain ⟨cut, found, correct⟩ := searchLoop_exact (fuel := count.toNat) sorted initial (by
    change count.toNat - 0 ≤ count.toNat
    omega)
  have nonzero : count ≠ 0 := by
    intro zero
    rw [zero] at countNat
    change 0 = table.length at countNat
    omega
  have enough : (1#32) ≤ count := by
    change 1 ≤ count.toNat
    omega
  refine ⟨cut.toNat, correct, ?_, by omega⟩
  change (if position ≤ firstStop ∨ count = 0 then _ else _) = _
  rw [ite_eq_right (by exact fun either => either.elim (Nat.not_le_of_lt afterFirst) nonzero)]
  change (do
    let cut ← searchLoop table position count.toNat 0 count
    return RecordIndex.extra (wordMin cut (count - 1#32)).toNat) = _
  rw [found]
  change some (RecordIndex.extra (wordMin cut (count - 1#32)).toNat) = _
  rw [wordMin_exact, subtraction_exact enough, countNat]
  rfl

private theorem clamped_index_of_split {table : Stops} {position middleStop : Word}
    {earlier later : Stops} {cut : Nat} (correct : LowerBound table position cut)
    (shape : table = earlier ++ middleStop :: later)
    (passed : ∀ stop ∈ earlier, stop < position)
    (selected : position ≤ middleStop ∨ later = []) :
    min cut (table.length - 1) = earlier.length := by
  subst table
  have valid : earlier.length < (earlier ++ middleStop :: later).length := by simp
  have stopAt : (earlier ++ middleStop :: later)[earlier.length]'valid = middleStop :=
    List.getElem_of_append rfl rfl
  have notTooEarly : earlier.length ≤ cut := by
    by_cases early : cut < earlier.length
    · have cutFits : cut < (earlier ++ middleStop :: later).length := by omega
      have candidate := correct.accepted cut cutFits (Nat.le_refl _)
      rw [List.getElem_append_left early] at candidate
      exact False.elim ((Nat.not_le_of_lt (passed _ (List.getElem_mem early))) candidate)
    · exact Nat.le_of_not_gt early
  rcases selected with accepted | rfl
  · have notTooLate : cut ≤ earlier.length := by
      by_cases late : earlier.length < cut
      · have absent := correct.rejected _ valid late
        rw [stopAt] at absent
        exact False.elim ((Nat.not_le_of_lt absent) accepted)
      · exact Nat.le_of_not_gt late
    have atIndex : cut = earlier.length := Nat.le_antisymm notTooLate notTooEarly
    rw [atIndex, Nat.min_eq_left (by omega)]
  · have lastIndex : (earlier ++ [middleStop]).length - 1 = earlier.length := by simp
    rw [lastIndex, Nat.min_eq_right notTooEarly]

theorem corpus_record_bounds {sources : Corpus} (chain : sources.Chained)
    {source : Source} (member : source ∈ sources.records) :
    sources.first.start ≤ source.start ∧ source.stop ≤ sources.lastStop := by
  induction sources with
  | last only =>
    simp [Corpus.records] at member
    subst source
    exact ⟨Nat.le_refl _, Nat.le_refl _⟩
  | more first tail ih =>
    obtain ⟨next, chained⟩ := chain
    simp only [Corpus.records, List.mem_cons] at member
    rcases member with rfl | inTail
    · exact ⟨Nat.le_refl _, Corpus.first_stop_le_last (sources := .more source tail) ⟨next, chained⟩⟩
    · obtain ⟨begins, ends⟩ := ih chained inTail
      change first.start ≤ source.start ∧ source.stop ≤ tail.lastStop
      unfold Source.stop at next
      exact ⟨by omega, ends⟩

theorem corpus_stop_order {sources : Corpus} (chain : sources.Chained) :
    sources.records.Pairwise (fun left right => left.stop < right.stop) := by
  induction sources with
  | last => simp [Corpus.records]
  | more source tail ih =>
    obtain ⟨next, chained⟩ := chain
    rw [Corpus.records, List.pairwise_cons]
    refine ⟨?_, ih chained⟩
    intro later member
    have starts := (corpus_record_bounds chained member).1
    have after : source.stop < later.start := by omega
    exact Nat.lt_of_lt_of_le after (Nat.le_add_right _ _)

/-- Even consecutive empty files consume one virtual-position separator,
which bounds the record count by the final U32 stop plus one. -/
theorem corpus_cardinality {sources : Corpus} (chain : sources.Chained) :
    sources.first.start + sources.records.length ≤ sources.lastStop + 1 := by
  induction sources with
  | last only =>
    change only.start + 1 ≤ only.stop + 1
    unfold Source.stop
    omega
  | more source tail ih =>
    obtain ⟨next, chained⟩ := chain
    have rest := ih chained
    change source.start + (tail.records.length + 1) ≤ tail.lastStop + 1
    unfold Source.stop at next
    omega

private def stopWord (source : Source) : Word := BitVec.ofNat 32 source.stop

private theorem stopWord_exact {source : Source} (fits : source.stop < 2^32) :
    (stopWord source).toNat = source.stop := Nat.mod_eq_of_lt fits

private theorem stopWord_order {source : Source} (fits : source.stop < 2^32)
    (position : Word) :
    (position ≤ stopWord source ↔ position.toNat ≤ source.stop) ∧
      (stopWord source < position ↔ source.stop < position.toNat) := by
  change
    (position.toNat ≤ (stopWord source).toNat ↔ position.toNat ≤ source.stop) ∧
    ((stopWord source).toNat < position.toNat ↔ source.stop < position.toNat)
  rw [stopWord_exact fits]
  exact ⟨Iff.rfl, Iff.rfl⟩

private theorem stopTable_ordered {sources : Corpus} (chain : sources.Chained)
    (limit : sources.lastStop < 2^32) : Ordered (sources.records.map stopWord) := by
  intro i j iFits jFits ordered
  have iValid : i < sources.records.length := by simpa using iFits
  have jValid : j < sources.records.length := by simpa using jFits
  rw [List.getElem_map, List.getElem_map]
  change (stopWord (sources.records[i]'iValid)).toNat ≤ (stopWord (sources.records[j]'jValid)).toNat
  have iBound := (corpus_record_bounds chain (List.getElem_mem iValid)).2
  have jBound := (corpus_record_bounds chain (List.getElem_mem jValid)).2
  rw [stopWord_exact (by omega), stopWord_exact (by omega)]
  rcases Nat.lt_or_eq_of_le ordered with before | rfl
  · exact Nat.le_of_lt (List.pairwise_iff_getElem.mp (corpus_stop_order chain) i j iValid jValid before)
  · exact Nat.le_refl _

def extraRecords : Corpus → List Source
  | .last _ => []
  | .more _ tail => tail.records

/-- Read the source record selected by the production loop and final clamp. -/
def runtimeSourceAt (sources : Corpus) (position : Word) : Option Source := do
  let chosen ← selectRecord (stopWord sources.first) position ((extraRecords sources).map stopWord)
  match chosen with
  | .first => some sources.first
  | .extra index => (extraRecords sources)[index]?

theorem runtimeSourceAt_eq_sourceAt {sources : Corpus} (wellFormed : sources.WellFormed)
    (position : Word) :
    runtimeSourceAt sources position = some (sources.sourceAt position.toNat) := by
  cases sources with
  | last source =>
    simp [runtimeSourceAt, extraRecords, Corpus.first, selectRecord, Corpus.sourceAt]
  | more first tail =>
    have chain := wellFormed.2.1
    have tailLimit : tail.lastStop < 2^32 := wellFormed.2.2
    have firstStop : first.stop < 2^32 := by
      have firstBound := Corpus.first_stop_le_last chain
      change first.stop ≤ tail.lastStop at firstBound
      omega
    by_cases inFirst : position.toNat ≤ first.stop
    · have test := (stopWord_order firstStop position).1.mpr inFirst
      simp [runtimeSourceAt, extraRecords, Corpus.first, selectRecord,
        Corpus.sourceAt, inFirst, test]
    · have afterFirst := (stopWord_order firstStop position).2.mpr (Nat.lt_of_not_ge inFirst)
      have extraPositive : 0 < tail.records.length := by
        cases tail <;> simp [Corpus.records]
      have countFits : (tail.records.map stopWord).length < 2^32 := by
        have count := corpus_cardinality chain.2
        have next := chain.1
        change tail.first.start = first.stop + 1 at next
        simp only [List.length_map]
        omega
      obtain ⟨cut, correct, picked, _⟩ :=
        selectRecord_exact (stopTable_ordered chain.2 tailLimit) countFits afterFirst
          (by simpa using extraPositive)
      obtain ⟨earlier, later, records, passed, chosen⟩ := tail.sourceAt_lowerBound position.toNat
      let source := tail.sourceAt position.toNat
      have beforeWords : ∀ word ∈ earlier.map stopWord, word < position := by
        intro word member
        obtain ⟨record, before, rfl⟩ := List.mem_map.mp member
        have belongs : record ∈ tail.records := by rw [records]; simp [before]
        have recordBound := (corpus_record_bounds chain.2 belongs).2
        exact (stopWord_order (by omega) position).2.mpr (passed record before)
      have chosenWord : position ≤ stopWord source ∨ later.map stopWord = [] := by
        rcases chosen with atLeast | noneLater
        · have entry : source ∈ tail.records := by rw [records]; simp [source]
          have recordBound := (corpus_record_bounds chain.2 entry).2
          exact Or.inl ((stopWord_order (by omega) position).1.mpr atLeast)
        · exact Or.inr (by rw [noneLater]; rfl)
      have shape : tail.records.map stopWord = earlier.map stopWord ++ stopWord source :: later.map stopWord := by
        rw [records, List.map_append]
        rfl
      have exactIndex := clamped_index_of_split correct shape beforeWords chosenWord
      simp only [List.length_map] at exactIndex picked
      rw [exactIndex] at picked
      have found : tail.records[earlier.length]? = some source := by
        rw [records, List.getElem?_append_right (Nat.le_refl _), Nat.sub_self]
        rfl
      simp only [runtimeSourceAt, Corpus.first, extraRecords, picked, Corpus.sourceAt,
        ite_eq_right inFirst]
      exact found

theorem corpus_sourceAt_member {sources : Corpus} {source : Source} {position : Nat}
    (chain : sources.Chained) (member : source ∈ sources.records)
    (inSpan : source.start ≤ position ∧ position ≤ source.stop) :
    sources.sourceAt position = source := by
  induction sources with
  | last record =>
    simpa [Corpus.records, Corpus.sourceAt, eq_comm] using member
  | more first tail ih =>
    obtain ⟨next, chained⟩ := chain
    simp only [Corpus.records, List.mem_cons] at member
    rcases member with rfl | later
    · simp [Corpus.sourceAt, inSpan.2]
    · have starts := (corpus_record_bounds chained later).1
      have pastFirst : ¬position ≤ first.stop := by
        have inside := inSpan.1
        omega
      simp only [Corpus.sourceAt, ite_eq_right pastFirst]
      exact ih chained later

theorem runtimeSourceAt_inclusive {sources : Corpus} {source : Source} {position : Word}
    (wellFormed : sources.WellFormed) (member : source ∈ sources.records)
    (inSpan : source.start ≤ position.toNat ∧ position.toNat ≤ source.stop) :
    runtimeSourceAt sources position = some source := by
  rw [runtimeSourceAt_eq_sourceAt wellFormed, corpus_sourceAt_member wellFormed.2.1 member inSpan]

/-- The separator position belongs to the preceding record for lookup. The
scanner then uses its special newline branch, including for an empty record. -/
theorem runtime_separator {sources : Corpus} {source : Source}
    (wellFormed : sources.WellFormed) (member : source ∈ sources.records)
    (nonfinal : source.stop < sources.lastStop) :
    runtimeSourceAt sources (stopWord source) = some source ∧
      sources.byte source.stop = some 10 := by
  have fits : source.stop < 2^32 := Nat.lt_trans nonfinal wellFormed.2.2
  have start : source.start ≤ source.stop := Nat.le_add_right _ _
  have atStop := corpus_sourceAt_member wellFormed.2.1 member
    ⟨start, Nat.le_refl _⟩
  constructor
  · rw [runtimeSourceAt_eq_sourceAt wellFormed, stopWord_exact fits, atStop]
  · exact Corpus.byte_separator (by rw [atStop]) nonfinal

private theorem corpus_sourceAt_eof {sources : Corpus} {position : Nat}
    (chain : sources.Chained) (eof : sources.lastStop ≤ position) :
    (sources.sourceAt position).stop = sources.lastStop := by
  induction sources with
  | last => rfl
  | more source tail ih =>
    obtain ⟨next, chained⟩ := chain
    have last := Corpus.first_stop_le_last chained
    change tail.lastStop ≤ position at eof
    have after : ¬position ≤ source.stop := by
      unfold Source.stop at last
      omega
    simp only [Corpus.sourceAt, ite_eq_right after, Corpus.lastStop]
    exact ih chained eof

/-- The one-past lower bound at positions beyond EOF clamps to the last file.
At EOF itself that file's equal stop is accepted. Neither denotes a byte. -/
theorem runtime_eof {sources : Corpus} {position : Word}
    (wellFormed : sources.WellFormed) (eof : sources.lastStop ≤ position.toNat) :
    (runtimeSourceAt sources position).map Source.stop = some sources.lastStop ∧
      sources.byte position.toNat = none := by
  rw [runtimeSourceAt_eq_sourceAt wellFormed]
  exact ⟨congrArg some (corpus_sourceAt_eof wellFormed.2.1 eof), Corpus.byte_eof eof⟩

def stopAddress (tableBase : Nat) (index : Word) : BitVec 64 :=
  BitVec.ofNat 64 tableBase + (index.setWidth 64 <<< (5 : Nat)) + 12#64

/-- The raw stop read uses four bytes inside the selected 32-byte record.
An installed table span prevents loss of bits at the native address width
and, with addressWidth set to 32, at the Wasm raw-address narrowing. -/
theorem stopAddress_in_table {tableBase count addressWidth : Nat} {index : Word}
    (inTable : index.toNat < count) (mapped : tableBase + count * 32 ≤ 2^addressWidth)
    (widthFits : addressWidth ≤ 64) :
    tableBase + index.toNat * 32 + 12 + 4 ≤ tableBase + count * 32 ∧
      ((stopAddress tableBase index).setWidth addressWidth).toNat =
        tableBase + index.toNat * 32 + 12 := by
  have bytes : tableBase + index.toNat * 32 + 12 + 4 ≤ tableBase + count * 32 := by omega
  have limit := Nat.pow_le_pow_right (show 0 < 2 by decide) widthFits
  have indexFits := index.isLt
  refine ⟨bytes, ?_⟩
  simp only [stopAddress, BitVec.toNat_setWidth, BitVec.toNat_add, BitVec.toNat_ofNat,
    BitVec.toNat_shiftLeft, Nat.shiftLeft_eq]
  change ((((tableBase % 2^64 + index.toNat % 2^64 * 32 % 2^64) % 2^64 +
    12) % 2^64) % 2^addressWidth) = _
  rw [Nat.mod_eq_of_lt (show tableBase < 2^64 by omega),
    Nat.mod_eq_of_lt (show index.toNat < 2^64 by omega),
    Nat.mod_eq_of_lt (show index.toNat * 32 < 2^64 by omega),
    Nat.mod_eq_of_lt (show tableBase + index.toNat * 32 < 2^64 by omega),
    Nat.mod_eq_of_lt (show tableBase + index.toNat * 32 + 12 < 2^64 by omega),
    Nat.mod_eq_of_lt (show tableBase + index.toNat * 32 + 12 < 2^addressWidth by omega)]

theorem search_middle_read_in_table {table : Stops} {position low high : Word}
    {tableBase addressWidth : Nat} (invariant : SearchInvariant table position low high)
    (pending : low < high) (mapped : tableBase + table.length * 32 ≤ 2^addressWidth)
    (widthFits : addressWidth ≤ 64) :
    let index := wordMiddle low high
    tableBase + index.toNat * 32 + 12 + 4 ≤ tableBase + table.length * 32 ∧
      ((stopAddress tableBase index).setWidth addressWidth).toNat =
        tableBase + index.toNat * 32 + 12 :=
  stopAddress_in_table (invariant.middle_fits pending) mapped widthFits

private def testSources : Corpus :=
  .more ⟨0, 1, .embedded, fun _ => 7⟩
    (.more ⟨2, 0, .embedded, fun _ => 0⟩ (.last ⟨3, 2, .embedded, fun _ => 9⟩))

/-- Exact stop, empty middle record, next file, final EOF and past EOF. -/
theorem search_boundary_example :
    ([1, 2, 3, 5, 6] : List Word).map
      (fun i => (runtimeSourceAt testSources i).map Source.stop) =
        [some 1, some 2, some 5, some 5, some 5] ∧
      [1, 2, 3, 5, 6].map (fun i => testSources.byte i) =
        [some 10, some 10, some 9, none, none] ∧
      wordMiddle 4294967293#32 4294967295#32 = 4294967294#32 := by decide

end Dewdrop.SourceSearch
