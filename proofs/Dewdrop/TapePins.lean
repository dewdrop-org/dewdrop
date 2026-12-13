import Dewdrop.TapeCompaction

/-!
The pin pass of `compact_cached_tape` in `self_host/40_driver/module.dew`. Its array
has a zeroed header slot and one zeroed slot for each initialized body row.
An eligible address sets its existing slot to one. The pass does not
mutate the source rows. Relocation overwrites the position array later.
-/
namespace Dewdrop.TapePins

open TapeSpecial (Row emptyRow)
open TapeCompaction (address inputDemands planRows build)

abbrev Positions := Array UInt32

/-- The source's binding and barrier metadata rows can be pinned, as can a
    tombstone with all six payload words zero. -/
def compactable (row : Row) : Bool :=
  [2, 37, 39, 45, 57, 58].contains row.op || row == emptyRow 27

/-- The payload comparison agrees with the production OR of the six
    unsigned words (U32's conversion to Nat commutes with OR). -/
theorem zero_tombstone_test (row : Row) :
    row.op = 27 ∧ (row.left ||| row.right ||| row.f3 ||| row.f4 ||| row.f5 ||| row.ty) = 0 ↔
      row = emptyRow 27 := by
  cases row
  simp [emptyRow, TapeSpecial.scalar, Nat.or_eq_zero_iff, and_assoc]

def init (rows : List Row) : Positions := Array.replicate (rows.length + 1) 0

/-- The guarded lookup is at word address `word`, excluding both the header
    and the one-past-end sentinel. The list index omits the header. -/
def Eligible (rows : List Row) (word : Nat) : Prop :=
  7 ≤ word ∧ word < address rows.length ∧ word % 7 = 0 ∧
    ((rows[word / 7 - 1]?).map compactable).getD false = true

instance (rows : List Row) (word : Nat) : Decidable (Eligible rows word) := by
  unfold Eligible
  infer_instance

def pin (rows : List Row) (positions : Positions) (word : Nat) : Positions :=
  if Eligible rows word then positions.setIfInBounds (word / 7) 1 else positions

theorem init_size (rows : List Row) : (init rows).size = address rows.length / 7 := by
  simp [init, address]

theorem pin_size (rows : List Row) (positions : Positions) (word : Nat) :
    (pin rows positions word).size = positions.size := by
  unfold pin
  split <;> simp

theorem eligible_inside {rows : List Row} {word : Nat} (good : Eligible rows word) :
    word / 7 < (init rows).size := by
  have hi := good.2.1
  simp only [init_size, address]
  unfold address at hi
  omega

/-- Certify that the successful path of the passive array model makes a
    bounded write, exactly like the live positions borrow. -/
theorem pin_checked_write {rows : List Row} {word : Nat} {positions : Positions}
    (extent : positions.size = (init rows).size) (good : Eligible rows word) :
    pin rows positions word = positions.set (word / 7) 1 (extent ▸ eligible_inside good) := by
  simp [pin, good, Array.setIfInBounds, extent, eligible_inside good]

theorem pin_header (rows : List Row) (positions : Positions) (word : Nat) :
    (pin rows positions word)[0]? = positions[0]? := by
  unfold pin
  split
  · rename_i good
    have positive : word / 7 ≠ 0 := by have low := good.1; omega
    simp [positive]
  · rfl

theorem eligible_address {rows : List Row} {i : Nat} {row : Row} (read : rows[i]? = some row) :
    Eligible rows (address i) ↔ compactable row = true := by
  obtain ⟨inside, _⟩ := List.getElem?_eq_some_iff.mp read
  have low : 7 ≤ address i := by unfold address; omega
  have high : address i < address rows.length := by unfold address; omega
  simp [Eligible, address, show 7 ≤ (i + 1) * 7 from low,
    show (i + 1) * 7 < (rows.length + 1) * 7 from high, read]

theorem pin_get {rows : List Row} {positions : Positions} {i word : Nat} {row : Row}
    (extent : positions.size = (init rows).size) (read : rows[i]? = some row) :
    (pin rows positions word)[i + 1]? =
      if word = address i ∧ compactable row = true then some 1 else positions[i + 1]? := by
  by_cases matching : word = address i
  · subst word
    by_cases good : compactable row = true
    · have allowed := (eligible_address read).mpr good
      rw [pin_checked_write extent allowed, Array.getElem?_set]
      simp [address, good]
    · have rejected : ¬Eligible rows (address i) := fun allowed => good ((eligible_address read).mp allowed)
      simp [pin, rejected, good]
  · by_cases allowed : Eligible rows word
    · have otherSlot : word / 7 ≠ i + 1 := by
        intro same
        apply matching
        have aligned := allowed.2.2.1
        unfold address
        omega
      rw [pin_checked_write extent allowed, Array.getElem?_set]
      simp [matching, otherSlot]
    · simp [pin, allowed, matching]

/-- The pin driver only writes a constant one, so the order of a call
    result hint relative to other selected links cannot change any slot. -/
def applyDemands (rows : List Row) (positions : Positions) (demands : List Nat) : Positions :=
  demands.foldl (pin rows) positions

theorem applyDemands_size (rows : List Row) (positions : Positions) (demands : List Nat) :
    (applyDemands rows positions demands).size = positions.size := by
  induction demands generalizing positions with
  | nil => rfl
  | cons word rest ih =>
    change (applyDemands rows (pin rows positions word) rest).size = positions.size
    rw [ih, pin_size]

theorem applyDemands_get {rows : List Row} {positions : Positions} {demands : List Nat}
    {i : Nat} {row : Row} (extent : positions.size = (init rows).size) (read : rows[i]? = some row) :
    (applyDemands rows positions demands)[i + 1]? =
      if address i ∈ demands ∧ compactable row = true then some 1 else positions[i + 1]? := by
  induction demands generalizing positions with
  | nil => simp [applyDemands]
  | cons word rest ih =>
    change (applyDemands rows (pin rows positions word) rest)[i + 1]? = _
    rw [ih ((pin_size rows positions word).trans extent), pin_get extent read]
    by_cases eligibleRow : compactable row = true
    · by_cases later : address i ∈ rest
      · simp [eligibleRow, later]
      · simp [eligibleRow, later, eq_comm]
    · simp [eligibleRow]

def pins (header : Row) (result : Nat) (rows : List Row) : Positions :=
  applyDemands rows (init rows) (inputDemands header result rows)

theorem applyDemands_header (rows : List Row) (positions : Positions) (demands : List Nat) :
    (applyDemands rows positions demands)[0]? = positions[0]? := by
  induction demands generalizing positions with
  | nil => rfl
  | cons word rest ih =>
    change (applyDemands rows (pin rows positions word) rest)[0]? = positions[0]?
    rw [ih, pin_header]

theorem pins_header (header : Row) (result : Nat) (rows : List Row) :
    (pins header result rows)[0]? = some 0 := by
  rw [pins, applyDemands_header]
  simp [init]

theorem pins_size (header : Row) (result : Nat) (rows : List Row) :
    (pins header result rows).size = address rows.length / 7 := by
  rw [pins, applyDemands_size, init_size]

theorem pins_get {header : Row} {result i : Nat} {row : Row} {rows : List Row}
    (read : rows[i]? = some row) :
    (pins header result rows)[i + 1]? =
      some (if address i ∈ inputDemands header result rows ∧ compactable row = true then 1 else 0) := by
  obtain ⟨inside, _⟩ := List.getElem?_eq_some_iff.mp read
  rw [pins, applyDemands_get rfl read]
  have size : i + 1 < rows.length + 1 := by omega
  simp only [init, Array.getElem?_replicate, size, ↓reduceIte]
  split <;> rfl

theorem tombstone_pinned_iff {header : Row} {result i : Nat} {rows : List Row}
    (read : rows[i]? = some (emptyRow 27)) :
    (pins header result rows)[i + 1]? = some 1 ↔ address i ∈ inputDemands header result rows := by
  rw [pins_get read]
  have dead : compactable (emptyRow 27) = true := by decide
  by_cases present : address i ∈ inputDemands header result rows <;> simp [present, dead]

/-- On all readable slots the Boolean planner input is one exactly when
    the physical position word is nonzero. -/
def pinned (positions : Positions) (index : Nat) : Bool :=
  (positions[index + 1]?.getD 0) != 0

theorem pinned_tombstone {header : Row} {result i : Nat} {rows : List Row}
    (read : rows[i]? = some (emptyRow 27)) :
    pinned (pins header result rows) i = (inputDemands header result rows).contains (address i) := by
  have dead : compactable (emptyRow 27) = true := by decide
  by_cases present : address i ∈ inputDemands header result rows <;>
    simp [pinned, pins_get read, dead, present]

/-- Reading the actual zero/one positions words yields the same entire
    greedy plan as the declared-demand predicate. Non-tombstone metadata
    may have its own pin bits, with no effect on zero-run selection. -/
theorem planRows_pins_eq_build (header : Row) (result : Nat) (rows : List Row) :
    planRows (pinned (pins header result rows)) rows.length 0 rows = build header result rows := by
  unfold build
  apply TapeCompaction.planRows_congr_zeroRows
  intro i read
  simpa only [Nat.zero_add] using pinned_tombstone (header := header) (result := result) read

end Dewdrop.TapePins
