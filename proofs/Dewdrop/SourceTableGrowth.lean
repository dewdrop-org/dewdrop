import Dewdrop.SourceAdmission
import Dewdrop.AxiomAudit

/-!
Growth of the 32-byte extra-source table in `runtime/driver/state.dew`
and its use by `make_source` in `runtime/driver/sources.dew`. The first
source is inline. Installed mappings and successful fresh allocations are
assumed to supply disjoint backing of their declared extents. Storage below
models bytes relative to those mappings. The copy bounds justify reading and
writing only those portions of the mappings. Row initialization occurs after
successful growth, and the model concerns the resulting installed state.
-/

namespace Dewdrop.SourceTableGrowth

open SourceWindow (Corpus Source)

def stride : Nat := 32

def required (used : Nat) : Nat := (used + 1) * stride

def capacity (level : Nat) : Nat := 2 ^ (16 + level)

def extent : Option Nat → Nat
  | none => 0
  | some level => capacity level

def firstLevel : Option Nat → Nat
  | none => 0
  | some level => level + 1

@[simp] theorem capacity_initial : capacity 0 = 65536 := rfl

theorem capacity_double (level : Nat) : capacity (level + 1) = 2 * capacity level := by
  unfold capacity
  rw [← Nat.add_assoc, Nat.pow_succ, Nat.mul_comm]

theorem capacity_upper {level : Nat} (bound : level ≤ 21) : capacity level ≤ 2 ^ 37 := by
  exact Nat.pow_le_pow_right (by decide) (by omega : 16 + level ≤ 37)

theorem first_extent_exact (old : Option Nat) :
    capacity (firstLevel old) = if extent old = 0 then 65536 else 2 * extent old := by
  cases old with
  | none => rfl
  | some level =>
    have positive : capacity level ≠ 0 := Nat.ne_of_gt (Nat.pow_pos (by decide))
    simp [firstLevel, extent, positive, capacity_double]

/-- Each continuing iteration executes exactly one doubling that fits U64. -/
inductive Doubling (need : Nat) : Nat → Nat → Prop where
  | stop {start} (fits : need ≤ capacity start) : Doubling need start start
  | again {start final} (short : capacity start < need) (fits : capacity (start + 1) < 2 ^ 64)
      (rest : Doubling need (start + 1) final) : Doubling need start final

theorem Doubling.first_fit {need start final : Nat} (run : Doubling need start final) :
    start ≤ final ∧ need ≤ capacity final ∧
      ∀ level, start ≤ level → level < final → capacity level < need := by
  induction run with
  | stop fits => exact ⟨Nat.le_refl _, fits, fun _ low high => by omega⟩
  | @again start final short _ _ ih =>
    refine ⟨by omega, ih.2.1, ?_⟩
    intro level low high
    by_cases equal : level = start
    · exact equal ▸ short
    · exact ih.2.2 level (by omega) high

theorem Doubling.deterministic {need start left right : Nat}
    (a : Doubling need start left) (b : Doubling need start right) : left = right := by
  obtain ⟨leftLow, leftFits, leftSmall⟩ := a.first_fit
  obtain ⟨rightLow, rightFits, rightSmall⟩ := b.first_fit
  by_cases unequal : left = right
  · exact unequal
  exfalso
  rcases Nat.lt_or_gt_of_ne unequal with before | after
  · exact (Nat.not_lt_of_ge leftFits) (rightSmall left leftLow before)
  · exact (Nat.not_lt_of_ge rightFits) (leftSmall right rightLow after)

private theorem doubling_until (need start fuel : Nat)
    (tier : start + fuel ≤ 21) (fits : need ≤ capacity (start + fuel)) :
    ∃ final, final ≤ start + fuel ∧ Doubling need start final := by
  induction fuel generalizing start with
  | zero => exact ⟨start, by omega, .stop (by simpa using fits)⟩
  | succ fuel ih =>
    by_cases enough : need ≤ capacity start
    · exact ⟨start, by omega, .stop enough⟩
    · have sum : start + 1 + fuel = start + (fuel + 1) := by omega
      obtain ⟨final, bound, rest⟩ := ih (start + 1) (by rwa [sum]) (by rwa [sum])
      have wordFit := capacity_upper (level := start + 1) (by omega)
      exact ⟨final, by omega, .again (Nat.lt_of_not_ge enough) (by omega) rest⟩

/-- Bounded source counts reach the exact first sufficient extent. -/
theorem doubling_exists {need start : Nat} (tier : start ≤ 21) (fits : need ≤ 2 ^ 37) :
    ∃ final, final ≤ 21 ∧ Doubling need start final := by
  have sum : start + (21 - start) = 21 := by omega
  obtain ⟨final, bound, run⟩ := doubling_until need start (21 - start)
    (by omega) (by rw [sum]; exact fits)
  exact ⟨final, by omega, run⟩

/-- The machine shift agrees with the next tier on every reachable growth
step, including the initial shift of an existing nonzero mapping. -/
theorem shifted_capacity (level : Nat) (bound : level + 1 ≤ 21) :
    BitVec.ofNat 64 (capacity level) <<< 1 = BitVec.ofNat 64 (capacity (level + 1)) := by
  apply BitVec.eq_of_toNat_eq
  have small := capacity_upper (level := level + 1) bound
  have current := capacity_upper (level := level) (by omega)
  simp only [BitVec.toNat_shiftLeft, BitVec.toNat_ofNat, Nat.shiftLeft_eq]
  have next : capacity (level + 1) = capacity level * 2 := by
    rw [capacity_double, Nat.mul_comm]
  simp only [Nat.mod_eq_of_lt (show capacity level < 2 ^ 64 by omega), Nat.reducePow]
  rw [← next]

/-- Fuel is a bound on continuing iterations, with the final guard still
checked when fuel reaches zero. -/
def loopWords (need : BitVec 64) : Nat → BitVec 64 → Option (BitVec 64)
  | 0, current => if current < need then none else some current
  | fuel + 1, current =>
    if current < need then loopWords need fuel (current <<< 1) else some current

private theorem word_lt {a b : Nat} (aFits : a < 2 ^ 64) (bFits : b < 2 ^ 64) :
    BitVec.ofNat 64 a < BitVec.ofNat 64 b ↔ a < b := by
  simp only [BitVec.lt_def, BitVec.toNat_ofNat, Nat.mod_eq_of_lt aFits, Nat.mod_eq_of_lt bFits]

theorem Doubling.loopWords {need start final : Nat} (run : Doubling need start final)
    (bounded : final ≤ 21) (request : need < 2 ^ 64) (fuel : Nat) (enough : final - start ≤ fuel) :
    SourceTableGrowth.loopWords (BitVec.ofNat 64 need) fuel (BitVec.ofNat 64 (capacity start)) =
      some (BitVec.ofNat 64 (capacity final)) := by
  induction run generalizing fuel with
  | @stop level fits =>
    have current := capacity_upper bounded
    have done : ¬ BitVec.ofNat 64 (capacity level) < BitVec.ofNat 64 need :=
      fun short => Nat.not_lt_of_ge fits ((word_lt (by omega) request).mp short)
    cases fuel <;> simp only [SourceTableGrowth.loopWords, done, ↓reduceIte]
  | @again level final short _ rest ih =>
    have range := rest.first_fit.1
    have current := capacity_upper (level := level) (by omega)
    have next : level + 1 ≤ 21 := by omega
    have pending : BitVec.ofNat 64 (capacity level) < BitVec.ofNat 64 need :=
      (word_lt (by omega) request).mpr short
    cases fuel with
    | zero => omega
    | succ fuel =>
      simp only [SourceTableGrowth.loopWords, pending, ↓reduceIte, shifted_capacity level next]
      exact ih bounded fuel (by omega)

/-- The caller's U32 increment and U64 multiplication are the same request
used by the doubling proof. The maximum admitted extent fits tier 21. -/
theorem source_required {corpus : Corpus} {new : Source} (formed : corpus.WellFormed)
    (adjacent : new.start = corpus.lastStop + 1) (fits : new.stop < 4294967295) :
    let used := BitVec.ofNat 32 (corpus.records.length - 1)
    (used + 1#32).toNat = corpus.records.length ∧
      ((used + 1#32).setWidth 64 * 32#64).toNat = required (corpus.records.length - 1) ∧
      required (corpus.records.length - 1) ≤ 2 ^ 37 := by
  obtain ⟨increment, multiplication⟩ := SourceAdmission.make_source_extent formed adjacent fits
  have card := SourceSearch.corpus_cardinality formed.2.1
  have nonempty : 0 < corpus.records.length := by cases corpus <;> simp [Corpus.records]
  have count : corpus.records.length - 1 + 1 = corpus.records.length := by omega
  unfold Source.stop at fits
  exact ⟨increment, by rw [multiplication, required, count]; rfl,
    by rw [required, count]; unfold stride; omega⟩

theorem copy_count_exact (used : BitVec 32) :
    (used.setWidth 64 * 32#64).toNat = used.toNat * stride := by
  have bound := used.isLt
  simp only [BitVec.toNat_mul, BitVec.toNat_setWidth]
  change ((used.toNat % 2 ^ 64) * 32) % 2 ^ 64 = used.toNat * 32
  rw [Nat.mod_eq_of_lt (show used.toNat < 2 ^ 64 by omega), Nat.mod_eq_of_lt (by omega)]

inductive Reservation (need : Nat) (previous : Option Nat) : Option Nat → Prop where
  | reuse (fits : need ≤ extent previous) : Reservation need previous none
  | new {final} (short : extent previous < need) (bounded : final ≤ 21)
      (loop : Doubling need (firstLevel previous) final) : Reservation need previous (some final)

theorem reservation_exists {need : Nat} (previous : Option Nat)
    (levels : ∀ level, previous = some level → level ≤ 21) (request : need ≤ 2 ^ 37) :
    ∃ planned, Reservation need previous planned := by
  by_cases reuse : need ≤ extent previous
  · exact ⟨none, .reuse reuse⟩
  have start : firstLevel previous ≤ 21 := by
    cases eq : previous with
    | none => decide
    | some level =>
      have possible := levels level eq
      have short : capacity level < need := by simpa only [eq, extent] using Nat.lt_of_not_ge reuse
      simp only [firstLevel]
      by_cases last : level = 21
      · subst level
        change 2 ^ 37 < need at short
        omega
      · omega
  obtain ⟨final, bound, loop⟩ := doubling_exists start request
  exact ⟨some final, .new (Nat.lt_of_not_ge reuse) bound loop⟩

theorem reserve_for_source {corpus : Corpus} {new : Source} (formed : corpus.WellFormed)
    (adjacent : new.start = corpus.lastStop + 1) (fits : new.stop < 4294967295)
    (previous : Option Nat) (levels : ∀ level, previous = some level → level ≤ 21) :
    ∃ plan, Reservation (required (corpus.records.length - 1)) previous plan :=
  reservation_exists previous levels (source_required formed adjacent fits).2.2

/-- The next extra source after filling the initial 2048 slots forces
one capacity step, with the existing 65536 bytes still readable. -/
theorem initial_capacity_boundary :
    Reservation (required 2047) (some 0) none ∧ Reservation (required 2048) (some 0) (some 1) :=
  ⟨.reuse (by decide), .new (by decide) (by decide) (.stop (by decide))⟩

abbrev Bytes := Nat → UInt8

structure Table where
  pointer : UInt64
  level : Option Nat
  used : Nat
  bytes : Bytes

def Table.UsedFits (table : Table) : Prop := table.used * stride ≤ extent table.level

/-- An absent reply represents the zero result from checked_take_scratch. -/
structure Allocation where
  pointer : UInt64
  nonzero : pointer ≠ 0
  bytes : Bytes

def copyPrefix (old fresh : Bytes) (count : Nat) : Bytes :=
  fun offset => if offset < count then old offset else fresh offset

def grow (table : Table) (planned : Option Nat) (allocated : Option Allocation) : Option Table :=
  match planned, allocated with
  | none, _ => some table
  | some _, none => none
  | some level, some fresh =>
    some ⟨fresh.pointer, some level, table.used, copyPrefix table.bytes fresh.bytes (table.used * stride)⟩

/-- On the zero-extent allocation path the used-prefix length is zero,
so this model performs no old-buffer read. -/
theorem copy_count_zero {table : Table} (fits : table.UsedFits) (empty : table.level = none) :
    table.used * stride = 0 := by
  simp [Table.UsedFits, empty, extent] at fits
  exact fits

theorem copy_bounds {used : Nat} {previous final : Option Nat}
    (source : used * stride ≤ extent previous) (target : required used ≤ extent final)
    {row lane : Nat} (old : row < used) (field : lane < stride) :
    row * stride + lane < extent previous ∧ row * stride + lane < extent final := by
  unfold required stride at *
  omega

theorem grow_success {table after : Table} {plan : Option Nat} {allocated : Option Allocation}
    (reserved : Reservation (required table.used) table.level plan)
    (result : grow table plan allocated = some after) :
    required table.used ≤ extent after.level ∧ after.used = table.used ∧
      ∀ offset < table.used * stride, after.bytes offset = table.bytes offset := by
  cases reserved with
  | reuse fits => cases result; exact ⟨fits, rfl, fun _ _ => rfl⟩
  | new short bounded loop =>
    cases allocated with
    | none => contradiction
    | some fresh =>
      cases result
      exact ⟨loop.first_fit.2.1, rfl, fun offset low => ite_eq_left low⟩

theorem grow_old_row {table after : Table} {plan : Option Nat} {allocated : Option Allocation}
    (stored : table.UsedFits) (reserved : Reservation (required table.used) table.level plan)
    (result : grow table plan allocated = some after)
    {row lane : Nat} (old : row < table.used) (field : lane < stride) :
    let offset := row * stride + lane
    offset < extent table.level ∧ offset < extent after.level ∧
      after.bytes offset = table.bytes offset := by
  obtain ⟨space, _, bytes⟩ := grow_success reserved result
  obtain ⟨sourceBound, targetBound⟩ := copy_bounds stored space old field
  refine ⟨sourceBound, targetBound, bytes _ ?_⟩
  unfold stride at *
  omega

/-- Count and row writes occur only after `driver_grow_table` succeeds. -/
def admit (table : Table) (plan : Option Nat) (allocated : Option Allocation)
    (record : Bytes) : Bool × Table :=
  match grow table plan allocated with
  | none => (false, table)
  | some grown =>
    let begin := grown.used * stride
    (true, { grown with
      used := grown.used + 1
      bytes := fun offset =>
        if begin ≤ offset ∧ offset < begin + stride then record (offset - begin)
        else grown.bytes offset })

/-- Allocation failure returns before copying, freeing, publishing, or
incrementing the count. Equality includes the installed byte view. -/
theorem allocation_failure (table : Table) (level : Nat) (record : Bytes) :
    admit table (some level) none record = (false, table) := rfl

theorem admit_success {table after : Table} {plan : Option Nat} {allocated : Option Allocation}
    {record : Bytes} (reserved : Reservation (required table.used) table.level plan)
    (result : admit table plan allocated record = (true, after)) :
    after.UsedFits ∧ after.used = table.used + 1 ∧
      (∀ offset < table.used * stride, after.bytes offset = table.bytes offset) ∧
      ∀ lane < stride, after.bytes (table.used * stride + lane) = record lane := by
  cases grew : grow table plan allocated with
  | none => simp [admit, grew] at result
  | some grown =>
    obtain ⟨fits, count, prior⟩ := grow_success reserved grew
    simp only [admit, grew, Prod.mk.injEq, true_and] at result
    subst after
    refine ⟨by simpa [Table.UsedFits, required, count] using fits, by simp [count], ?_, ?_⟩
    · intro offset low
      have before : ¬ table.used * stride ≤ offset := Nat.not_le_of_gt low
      simpa only [count, before, false_and, ↓reduceIte] using prior offset low
    · intro lane low
      have above : table.used * stride ≤ table.used * stride + lane := by omega
      have within : table.used * stride + lane < table.used * stride + stride := by omega
      simp only [count, above, within, and_self, ↓reduceIte, Nat.add_sub_cancel_left]

/-- A source-record decoder receives just the 32 bytes of its own row. -/
def recordBytes (table : Table) (row : Nat) : Bytes :=
  fun lane => if lane < stride then table.bytes (row * stride + lane) else 0

theorem admit_old_row {table after : Table} {plan : Option Nat} {allocated : Option Allocation}
    {record : Bytes} (reserved : Reservation (required table.used) table.level plan)
    (result : admit table plan allocated record = (true, after)) {row : Nat} (old : row < table.used) :
    recordBytes after row = recordBytes table row := by
  have bytes := (admit_success reserved result).2.2.1
  funext lane
  by_cases field : lane < stride
  · have before : row * stride + lane < table.used * stride := by unfold stride at *; omega
    simp [recordBytes, field, bytes _ before]
  · simp [recordBytes, field]

/-- The same stored extra record still decodes to the owner selected by the
extended source search. Encoding individual fields is a caller contract. -/
theorem retained_record {table after : Table} {plan : Option Nat} {allocated : Option Allocation}
    {record : Bytes} {corpus : Corpus} {new old : Source} {position : SourceWindow.Word} {row : Nat}
    (formed : corpus.WellFormed) (adjacent : new.start = corpus.lastStop + 1)
    (fits : new.stop < 4294967295) (used : table.used = corpus.records.length - 1)
    (previous : corpus.records[row + 1]? = some old)
    (inside : old.start ≤ position.toNat ∧ position.toNat ≤ old.stop)
    (reserved : Reservation (required table.used) table.level plan)
    (result : admit table plan allocated record = (true, after))
    (decode : Bytes → Option Source) (stored : decode (recordBytes table row) = some old) :
    SourceSearch.runtimeSourceAt (SourceAdmission.appendRecord corpus new) position = some old ∧
      decode (recordBytes after row) = some old := by
  obtain ⟨inTable, exactRow⟩ := List.getElem?_eq_some_iff.mp previous
  have member : old ∈ corpus.records := List.mem_iff_getElem.mpr ⟨row + 1, inTable, exactRow⟩
  have rowLive : row < table.used := by omega
  refine ⟨SourceAdmission.append_lookup_old formed adjacent fits member inside, ?_⟩
  rw [admit_old_row reserved result rowLive]
  exact stored

end Dewdrop.SourceTableGrowth

#audit_dewdrop_proofs Dewdrop.SourceTableGrowth
