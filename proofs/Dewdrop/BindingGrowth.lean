import Std

/-! Nested local-binding cache growth in `self_host/10_frontend/scalar_tape.dew`.
The two callers in `module.dew` and `guards.dew` save the descriptor and
restore it together on return. This model covers the per-bucket undo list,
the separate head/generation/hash arrays, and the active named prefix of the
scope tape. It assumes a fresh nonzero child generation, well-formed tape
rows, and in-range nonoverlapping allocations without arithmetic wrap. -/
namespace Dewdrop.BindingGrowth

abbrev Word := BitVec 32

structure Bucket where
  head : Word
  generation : Word
  hashLow : Word
  hashHigh : Word
  deriving DecidableEq, Repr

abbrev Buckets := Nat → Bucket

structure SavedBucket where
  index : Nat
  previous : Bucket

private def setBucket (table : Buckets) (index : Nat) (bucket : Bucket) : Buckets :=
  fun i => if i = index then bucket else table i

/-- Undo rows are followed newest first, as in `restore_binding_buckets`. -/
def restore (journal : List SavedBucket) (table : Buckets) : Buckets :=
  journal.foldl (fun table saved => setBucket table saved.index saved.previous) table

/-- Observe the last undo write at an index. The oldest entry would win if an
invalid journal contained an index more than once. -/
def savedAt : List SavedBucket → Nat → Option Bucket
  | [], _ => none
  | item :: tail, i => (savedAt tail i).orElse fun _ =>
      if i = item.index then some item.previous else none

theorem restore_at (journal : List SavedBucket) (table : Buckets) (i : Nat) :
    restore journal table i = (savedAt journal i).getD (table i) := by
  induction journal generalizing table with
  | nil => rfl
  | cons item tail ih =>
    change restore tail (setBucket table item.index item.previous) i = _
    rw [ih]
    cases found : savedAt tail i with
    | some _ => simp [savedAt, found]
    | none =>
      simp only [savedAt, found, Option.getD_none]
      change setBucket table item.index item.previous i =
        (if i = item.index then some item.previous else none).getD (table i)
      unfold setBucket
      split <;> rfl

private theorem savedAt_other (journal : List SavedBucket) (i atIndex : Nat)
    (previous : Bucket) (distinct : i ≠ atIndex) :
    savedAt (⟨atIndex, previous⟩ :: journal) i = savedAt journal i := by
  cases found : savedAt journal i <;> simp [savedAt, found, distinct]

structure Session where
  buckets : Buckets
  journal : List SavedBucket

def enter (parent : Buckets) : Session := ⟨parent, []⟩

/-- A nested insert saves a nonempty older-generation bucket on its first
write at that index. Later writes in the same generation keep that undo row. -/
def childWrite (generation : Word) (child : Session) (index : Nat) (bucket : Bucket) : Session :=
  let before := child.buckets index
  let journal := if before.generation ≠ generation ∧ before.generation ≠ 0#32 then
      ⟨index, before⟩ :: child.journal else child.journal
  ⟨setBucket child.buckets index { bucket with generation := generation }, journal⟩

/-- Unwritten indices still have the parent's bucket and no undo row. At an
index tagged with the child generation, a previously nonempty bucket has its
whole tuple in the journal. -/
def Session.Sound (child : Session) (parent : Buckets) (generation : Word) : Prop :=
  ∀ i, if (child.buckets i).generation = generation then
    savedAt child.journal i = (if (parent i).generation = 0#32 then none else some (parent i))
  else child.buckets i = parent i ∧ savedAt child.journal i = none

theorem enter_sound (parent : Buckets) (generation : Word)
    (fresh : ∀ i, (parent i).generation ≠ generation) : (enter parent).Sound parent generation := by
  intro i
  simp [enter, fresh i, savedAt]

theorem childWrite_sound (child : Session) (parent : Buckets) (generation : Word)
    (index : Nat) (bucket : Bucket) (sound : child.Sound parent generation) :
    (childWrite generation child index bucket).Sound parent generation := by
  intro i
  by_cases selected : i = index
  · subst i
    have old := sound index
    by_cases already : (child.buckets index).generation = generation
    · simpa [childWrite, setBucket, already] using old
    · have untouched : child.buckets index = parent index ∧ savedAt child.journal index = none := by
        simpa [already] using old
      have oldGen : (parent index).generation ≠ generation := untouched.1 ▸ already
      by_cases empty : (parent index).generation = 0#32
      · simp [childWrite, setBucket, untouched.1, untouched.2, empty]
      · simp [childWrite, setBucket, untouched.1, untouched.2, empty, oldGen, savedAt]
  · by_cases saved : (child.buckets index).generation ≠ generation ∧
        (child.buckets index).generation ≠ 0#32
    · simpa [childWrite, setBucket, selected, saved, savedAt_other _ _ _ _ selected] using sound i
    · simpa [childWrite, setBucket, selected, saved] using sound i

def childWrites (generation : Word) (child : Session) (edits : List (Nat × Bucket)) : Session :=
  edits.foldl (fun state (index, bucket) => childWrite generation state index bucket) child

theorem childWrites_sound (child : Session) (parent : Buckets) (generation : Word)
    (edits : List (Nat × Bucket)) (sound : child.Sound parent generation) :
    (childWrites generation child edits).Sound parent generation := by
  induction edits generalizing child with
  | nil => exact sound
  | cons edit tail ih => exact ih _ (childWrite_sound child parent generation edit.1 edit.2 sound)

/-- Returning without a grow restores every previously live generation,
including ancestors of the immediate parent. Zero-generation slots remain
invisible to the parent. -/
theorem restore_visible (child : Session) (parent : Buckets) (generation : Word)
    (sound : child.Sound parent generation) (i : Nat) (visible : (parent i).generation ≠ 0#32) :
    restore child.journal child.buckets i = parent i := by
  rw [restore_at]
  have check := sound i
  by_cases touched : (child.buckets i).generation = generation
  · have logged : savedAt child.journal i = some (parent i) := by simpa [touched, visible] using check
    simp [logged]
  · have unchanged : child.buckets i = parent i ∧ savedAt child.journal i = none := by
      simpa [touched] using check
    simp [unchanged.1, unchanged.2]

/-- A lookup only reads the bucket for its current generation. -/
def generationBucket (generation : Word) (bucket : Bucket) : Option Bucket :=
  if bucket.generation = generation then some bucket else none

/-- Replaying the undo rows restores every parent lookup. A previously empty
bucket is either still empty or carries the child tag and stays invisible. -/
theorem restore_parent_lookup (child : Session) (parent : Buckets) (parentGen childGen : Word)
    (parentActive : parentGen ≠ 0#32) (distinct : childGen ≠ parentGen)
    (sound : child.Sound parent childGen) (i : Nat) :
    generationBucket parentGen (restore child.journal child.buckets i) =
      generationBucket parentGen (parent i) := by
  by_cases empty : (parent i).generation = 0#32
  · have observed := sound i
    by_cases written : (child.buckets i).generation = childGen
    · have absent : savedAt child.journal i = none := by simpa [written, empty] using observed
      simp [restore_at, absent, generationBucket, written, distinct, empty, Ne.symm parentActive]
    · have unchanged : child.buckets i = parent i ∧ savedAt child.journal i = none := by
        simpa [written] using observed
      simp [restore_at, unchanged.1, unchanged.2]
  · rw [restore_visible child parent childGen sound i empty]

abbrev Memory := Nat → Word

/-- `module` holds three disjoint backing arrays. The hash array holds two
words per bucket. Each base and the capacity belong to the same descriptor. -/
structure Layout where
  heads : Nat
  generations : Nat
  hashes : Nat
  capacity : Nat

def Layout.stop (layout : Layout) : Nat := layout.hashes + 2 * layout.capacity

def Layout.Ordered (layout : Layout) : Prop :=
  layout.heads + layout.capacity ≤ layout.generations ∧
    layout.generations + layout.capacity ≤ layout.hashes

def allocated (base capacity : Nat) : Layout :=
  ⟨base, base + capacity, base + 2 * capacity, capacity⟩

/-- The three appended arrays start after the old allocation, and the new
hash array has twice as many words as its head array. -/
def growLayout (old : Layout) (moduleLength : Nat) : Layout :=
  allocated moduleLength (2 * old.capacity)

theorem allocated_ordered (base capacity : Nat) : (allocated base capacity).Ordered := by
  change base + capacity ≤ base + capacity ∧ base + capacity + capacity ≤ base + 2 * capacity
  constructor <;> omega

/-- Physical observation of a bucket in the split arrays. -/
def readBucket (memory : Memory) (layout : Layout) (i : Nat) : Bucket :=
  ⟨memory (layout.heads + i), memory (layout.generations + i),
    memory (layout.hashes + 2 * i), memory (layout.hashes + 2 * i + 1)⟩

private def covers (base size address : Nat) : Prop := base ≤ address ∧ address < base + size

private instance (base size address : Nat) : Decidable (covers base size address) :=
  inferInstanceAs (Decidable (_ ∧ _))

/-- Realize a logical table at one descriptor. Outside these ranges the
underlying module words stay as they were. -/
def materialize (memory : Memory) (layout : Layout) (buckets : Buckets) : Memory := fun addr =>
  if covers layout.heads layout.capacity addr then (buckets (addr - layout.heads)).head
  else if covers layout.generations layout.capacity addr then (buckets (addr - layout.generations)).generation
  else if covers layout.hashes (2 * layout.capacity) addr then
    let offset := addr - layout.hashes
    let bucket := buckets (offset / 2)
    if offset % 2 = 0 then bucket.hashLow else bucket.hashHigh
  else memory addr

theorem materialize_read (memory : Memory) (layout : Layout) (buckets : Buckets) (i : Nat)
    (ordered : layout.Ordered) (within : i < layout.capacity) :
    readBucket (materialize memory layout buckets) layout i = buckets i := by
  obtain ⟨headEnd, generationEnd⟩ := ordered
  have head : covers layout.heads layout.capacity (layout.heads + i) := by unfold covers; omega
  have gen : covers layout.generations layout.capacity (layout.generations + i) := by unfold covers; omega
  have hashLo : covers layout.hashes (2 * layout.capacity) (layout.hashes + 2 * i) := by unfold covers; omega
  have hashHi : covers layout.hashes (2 * layout.capacity) (layout.hashes + 2 * i + 1) := by unfold covers; omega
  have pastHeadGen : ¬ covers layout.heads layout.capacity (layout.generations + i) := by unfold covers; omega
  have pastHeadLow : ¬ covers layout.heads layout.capacity (layout.hashes + 2 * i) := by unfold covers; omega
  have pastHeadHigh : ¬ covers layout.heads layout.capacity (layout.hashes + 2 * i + 1) := by unfold covers; omega
  have pastGenLow : ¬ covers layout.generations layout.capacity (layout.hashes + 2 * i) := by unfold covers; omega
  have pastGenHigh : ¬ covers layout.generations layout.capacity (layout.hashes + 2 * i + 1) := by unfold covers; omega
  have lowOffset : layout.hashes + 2 * i - layout.hashes = 2 * i := by omega
  have highOffset : layout.hashes + 2 * i + 1 - layout.hashes = 2 * i + 1 := by omega
  have lowIndex : (2 * i) / 2 = i := by omega
  have highIndex : (2 * i + 1) / 2 = i := by omega
  have even : (2 * i) % 2 = 0 := by omega
  simp [readBucket, materialize, head, gen, hashLo, hashHi, pastHeadGen, pastHeadLow,
    pastHeadHigh, pastGenLow, pastGenHigh, lowOffset, highOffset, lowIndex, highIndex, even]

private theorem materialize_below (memory : Memory) (layout : Layout) (buckets : Buckets)
    (ordered : layout.Ordered) (addr : Nat) (below : addr < layout.heads) :
    materialize memory layout buckets addr = memory addr := by
  obtain ⟨headEnd, generationEnd⟩ := ordered
  have beforeHead : ¬ covers layout.heads layout.capacity addr := by unfold covers; omega
  have beforeGen : ¬ covers layout.generations layout.capacity addr := by unfold covers; omega
  have beforeHash : ¬ covers layout.hashes (2 * layout.capacity) addr := by unfold covers; omega
  simp [materialize, beforeHead, beforeGen, beforeHash]

/-- An appended table cannot change any of the parent bucket's four words. -/
theorem read_before_append (memory : Memory) (old fresh : Layout) (newBuckets : Buckets)
    (oldOrdered : old.Ordered) (freshOrdered : fresh.Ordered) (separate : old.stop ≤ fresh.heads)
    (i : Nat) (inside : i < old.capacity) :
    readBucket (materialize memory fresh newBuckets) old i = readBucket memory old i := by
  obtain ⟨headEnd, generationEnd⟩ := oldOrdered
  unfold Layout.stop at separate
  have headBelow : old.heads + i < fresh.heads := by omega
  have genBelow : old.generations + i < fresh.heads := by omega
  have hashLoBelow : old.hashes + 2 * i < fresh.heads := by omega
  have hashHiBelow : old.hashes + 2 * i + 1 < fresh.heads := by omega
  simp [readBucket, materialize_below memory fresh newBuckets freshOrdered _ headBelow,
    materialize_below memory fresh newBuckets freshOrdered _ genBelow,
    materialize_below memory fresh newBuckets freshOrdered _ hashLoBelow,
    materialize_below memory fresh newBuckets freshOrdered _ hashHiBelow]

/-- Growth replays the undo list in the old descriptor before appending a
larger table. Returning with all four saved descriptor fields restores the
parent observation, regardless of the buckets in the child's new allocation. -/
theorem restore_after_growth (memory : Memory) (old : Layout) (moduleLength : Nat)
    (child : Session) (parent freshBuckets : Buckets) (generation : Word)
    (oldOrdered : old.Ordered) (separate : old.stop ≤ moduleLength)
    (sound : child.Sound parent generation) (i : Nat) (inside : i < old.capacity)
    (visible : (parent i).generation ≠ 0#32) :
    let restored := materialize memory old (restore child.journal child.buckets)
    let fresh := growLayout old moduleLength
    readBucket (materialize restored fresh freshBuckets) old i = parent i := by
  dsimp only
  unfold growLayout
  rw [read_before_append _ old _ freshBuckets oldOrdered (allocated_ordered _ _) separate i inside]
  rw [materialize_read _ old _ i oldOrdered inside, restore_visible child parent generation sound i visible]

/-- The same generation-gated equality holds after growth even at slots
that were empty before entering the child. -/
theorem restore_parent_lookup_after_growth (memory : Memory) (old : Layout) (moduleLength : Nat)
    (child : Session) (parent freshBuckets : Buckets) (parentGen childGen : Word)
    (parentActive : parentGen ≠ 0#32) (distinct : childGen ≠ parentGen)
    (oldOrdered : old.Ordered) (separate : old.stop ≤ moduleLength)
    (sound : child.Sound parent childGen) (i : Nat) (inside : i < old.capacity) :
    let restored := materialize memory old (restore child.journal child.buckets)
    let fresh := growLayout old moduleLength
    generationBucket parentGen (readBucket (materialize restored fresh freshBuckets) old i) =
      generationBucket parentGen (parent i) := by
  dsimp only
  unfold growLayout
  rw [read_before_append _ old _ freshBuckets oldOrdered (allocated_ordered _ _) separate i inside]
  rw [materialize_read _ old _ i oldOrdered inside]
  exact restore_parent_lookup child parent parentGen childGen parentActive distinct sound i

/-- The unchanged-descriptor exit directly replays the undo list. -/
theorem restore_without_growth (memory : Memory) (layout : Layout) (child : Session)
    (parent : Buckets) (generation : Word) (ordered : layout.Ordered)
    (sound : child.Sound parent generation) (i : Nat) (inside : i < layout.capacity)
    (visible : (parent i).generation ≠ 0#32) :
    readBucket (materialize memory layout (restore child.journal child.buckets)) layout i = parent i := by
  rw [materialize_read _ layout _ i ordered inside, restore_visible child parent generation sound i visible]

/-- Unnamed rows and facts are represented by `none`. The tape chain lists
rows newest first, and growth stops after collecting `live` named rows. -/
def collectNamed (live : Nat) (scope : List (Option α)) : List α := (scope.filterMap id).take live

/-- A guard retains the caller's older scope suffix for range facts. When the
active live count is correct, that suffix contributes no bindings to growth. -/
theorem collectNamed_active (inner outer : List (Option α)) (live : Nat)
    (count : live = (inner.filterMap id).length) :
    collectNamed live (inner ++ outer) = inner.filterMap id := by
  simp [collectNamed, count]

private def place (bucket : α → Nat) (table : Nat → List α) (row : α) : Nat → List α :=
  fun i => if bucket row = i then row :: table i else table i

/-- Growth reverses the collected chain, reinserting oldest first. Each
insertion moves the newest row to the front of its bucket. -/
def rehash (bucket : α → Nat) (rows : List α) : Nat → List α :=
  rows.reverse.foldl (place bucket) (fun _ => [])

/-- The rebuilt chain for any bucket preserves the source scope's newest
first order, including the order among distinct spellings with one hash. -/
theorem rehash_order (bucket : α → Nat) (rows : List α) (i : Nat) :
    rehash bucket rows i = rows.filter (fun row => decide (bucket row = i)) := by
  induction rows with
  | nil => rfl
  | cons row tail ih =>
    change (row :: tail).reverse.foldl (place bucket) (fun _ => []) i = _
    rw [List.reverse_cons, List.foldl_append]
    change place bucket (rehash bucket tail) row i = _
    by_cases selected : bucket row = i <;> simp [place, selected, ih]

/-- An index rebuilt from the full taped scope sees exactly the active
bindings assigned to that index, in their original lookup order. -/
theorem rebuild_active_order (bucket : α → Nat) (inner outer : List (Option α)) (live i : Nat)
    (count : live = (inner.filterMap id).length) :
    rehash bucket (collectNamed live (inner ++ outer)) i =
      (inner.filterMap id).filter (fun row => decide (bucket row = i)) := by
  rw [collectNamed_active inner outer live count, rehash_order]

/-- Restoring only the head and generation bases can observe a fresh hash
under an old head. A full descriptor restore observes the saved hash. -/
theorem mixed_hash_base_example :
    let parent := allocated 0 1
    let child := growLayout parent 4
    let memory := materialize (materialize (fun _ => 0) parent (fun _ => ⟨11, 3, 17, 18⟩))
      child (fun _ => ⟨22, 4, 77, 88⟩)
    readBucket memory { parent with hashes := child.hashes } 0 = ⟨11, 3, 77, 88⟩ ∧
      readBucket memory parent 0 = ⟨11, 3, 17, 18⟩ := by decide +kernel

end Dewdrop.BindingGrowth
