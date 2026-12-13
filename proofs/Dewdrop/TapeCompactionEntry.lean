import Dewdrop.TapeCompaction

/-!
Entry and exit of `compact_cached_tape` in `self_host/40_driver/module.dew`.
The separate header and body rows represent a whole seven-word-aligned
tape. The preflight reads consecutive zero tombstones before the pin pass.
The compaction plan itself groups only unpinned tombstones.
-/
namespace Dewdrop.TapeCompactionEntry

open TapeSpecial (Row emptyRow)
open TapeCompaction

def debugEnabled (header : Row) : Bool :=
  (header.ty &&& 1073741824) != 0

def earlyBypass (header : Row) (rows : List Row) : Prop :=
  address rows.length < 896 ∨ (header.ty &&& 131072 = 0 ∧ debugEnabled header = false)

instance (header : Row) (rows : List Row) : Decidable (earlyBypass header rows) := by
  unfold earlyBypass
  infer_instance

/-- Start just after the header and stop at the first completed run of
five zero tombstones, or after the last body row. Nonzero payloads reset
the run just like other opcodes. -/
def preflight : Nat → List Row → Nat
  | run, [] => run
  | run, row :: rest =>
    if run < 5 then
      preflight (if row = emptyRow 27 then run + 1 else 0) rest
    else run

theorem preflight_le (run : Nat) (rows : List Row) (counted : run ≤ 5) :
    preflight run rows ≤ 5 := by
  induction rows generalizing run with
  | nil => exact counted
  | cons row rest ih =>
    unfold preflight
    split
    · apply ih
      split <;> omega
    · exact counted

/-- A body whose scanning pass finishes with `dest = end` also exits
without touching the header, result, or links. -/
def activePlan (header : Row) (result : Nat) (rows : List Row) : Option Plan :=
  if earlyBypass header rows then none
  else if preflight 0 rows < 5 then none
  else
    let candidate := build header result rows
    if address candidate.length = address rows.length then none else some candidate

def plan (header : Row) (result : Nat) (rows : List Row) : Plan :=
  (activePlan header result rows).getD (rows.map Piece.keep)

theorem activePlan_small {header : Row} {result : Nat} {rows : List Row}
    (short : address rows.length < 896) : activePlan header result rows = none :=
  by simp [activePlan, show earlyBypass header rows from Or.inl short]

theorem activePlan_unflagged {header : Row} {result : Nat} {rows : List Row}
    (flag : header.ty &&& 131072 = 0) (debug : debugEnabled header = false) :
    activePlan header result rows = none :=
  by simp [activePlan, show earlyBypass header rows from Or.inr ⟨flag, debug⟩]

theorem activePlan_no_run {header : Row} {result : Nat} {rows : List Row}
    (short : preflight 0 rows < 5) : activePlan header result rows = none :=
  by by_cases early : earlyBypass header rows <;> simp [activePlan, early, short]

theorem activePlan_unchanged {header : Row} {result : Nat} {rows : List Row}
    (same : address (build header result rows).length = address rows.length) :
    activePlan header result rows = none :=
  by by_cases early : earlyBypass header rows <;> by_cases short : preflight 0 rows < 5 <;>
    simp [activePlan, early, short, same]

theorem activePlan_eq {header : Row} {result : Nat} {rows : List Row} {p : Plan}
    (selected : activePlan header result rows = some p) : p = build header result rows := by
  unfold activePlan at selected
  split at selected
  · contradiction
  dsimp only at selected
  split at selected
  · contradiction
  split at selected
  · contradiction
  · exact (Option.some.inj selected).symm

theorem plan_bypass {header : Row} {result : Nat} {rows : List Row}
    (skip : activePlan header result rows = none) : plan header result rows = rows.map Piece.keep :=
  by simp [plan, skip]

@[simp] theorem original_keep (rows : List Row) : original (rows.map Piece.keep) = rows := by
  induction rows with
  | nil => rfl
  | cons row rest ih => simpa [original, Piece.source] using ih

@[simp] theorem dest_keep (rows : List Row) (i : Nat) : dest (rows.map Piece.keep) i = i := by
  induction rows generalizing i with
  | nil => rfl
  | cons row rest ih => cases i <;> simp [dest, Piece.source, ih]

theorem kept_keep {rows : List Row} {i : Nat} (inRange : i < rows.length) :
    kept (rows.map Piece.keep) i = true := by
  induction rows generalizing i with
  | nil => simp at inRange
  | cons row rest ih =>
    cases i with
    | zero => rfl
    | succ i => simpa [kept, Piece.source] using ih (i := i) (by simpa using inRange)

@[simp] theorem relocate_keep (rows : List Row) (word : Nat) :
    relocate (rows.map Piece.keep) word = word := by
  simp only [relocate, original_keep, dest_keep]
  split
  · rename_i valid
    have aligned := valid.2.2
    have inBody := valid.1
    unfold address
    omega
  · rfl

@[simp] theorem fixHeader_keep (rows : List Row) (header : Row) :
    fixHeader (rows.map Piece.keep) header = header := by
  cases header
  simp [fixHeader]

theorem fixRow_keep (rows : List Row) (row : Row) (hintFits : row.f5 < 2 ^ 32) :
    fixRow (rows.map Piece.keep) row = row := by
  obtain ⟨op, left, right, f3, f4, f5, ty⟩ := row
  change f5 < 2 ^ 32 at hintFits
  simp only [fixRow, fixField, relocate_keep, ite_self]
  split
  · rename_i tagged
    have top := tagged.2
    congr 1
    omega
  · rfl

theorem compact_keep (rows : List Row) (hintsFit : ∀ row ∈ rows, row.f5 < 2 ^ 32) :
    compact (rows.map Piece.keep) = rows := by
  unfold compact
  rw [List.map_map]
  calc
    _ = rows.map id :=
      List.map_congr_left fun row member => fixRow_keep rows row (hintsFit row member)
    _ = rows := List.map_id rows

theorem plan_source (header : Row) (result : Nat) (rows : List Row) :
    original (plan header result rows) = rows := by
  cases selected : activePlan header result rows with
  | none => simp [plan, selected]
  | some p => simpa [plan, selected, activePlan_eq selected] using build_source header result rows

theorem plan_keeps_input {header : Row} {result i : Nat} {rows : List Row}
    (inRange : i < rows.length) (pin : address i ∈ inputDemands header result rows) :
    kept (plan header result rows) i = true := by
  cases selected : activePlan header result rows with
  | none => simpa [plan, selected] using kept_keep inRange
  | some p => simpa [plan, selected, activePlan_eq selected] using build_keeps_input inRange pin

/-- Every declared aligned in-body operand reaches its defining row in
either branch. The demand set includes the result, header links, row
links, and the high-bit-tagged call result hint. -/
theorem plan_fetch {header : Row} {result i : Nat} {rows : List Row} {r : Row}
    (read : rows[i]? = some r) (pin : address i ∈ inputDemands header result rows) :
    let p := plan header result rows
    relocate p (address i) = address (dest p i) ∧
      (compact p)[dest p i]? = some (fixRow p r) := by
  obtain ⟨inside, _⟩ := List.getElem?_eq_some_iff.mp read
  exact relocated_definition (plan_keeps_input inside pin) (by rwa [plan_source])

theorem plan_length_le (header : Row) (result : Nat) (rows : List Row) :
    (plan header result rows).length ≤ rows.length := by
  let p := plan header result rows
  have bound := dest_le p (original p).length
  rw [dest_end, plan_source] at bound
  exact bound

theorem plan_end_le (header : Row) (result : Nat) (rows : List Row) :
    address (plan header result rows).length ≤ address rows.length := by
  have bound := plan_length_le header result rows
  unfold address
  omega

theorem plan_end_fits {header : Row} {result : Nat} {rows : List Row}
    (inputFits : address rows.length < 2 ^ 32) : address (plan header result rows).length < 2 ^ 32 :=
  Nat.lt_of_le_of_lt (plan_end_le header result rows) inputFits

structure Output where
  header : Row
  rows : List Row
  result : Nat
  endWord : Nat
  deriving DecidableEq, Repr

def execute (header : Row) (result : Nat) (rows : List Row) : Output :=
  match activePlan header result rows with
  | none => ⟨header, rows, result, address rows.length⟩
  | some p => ⟨fixHeader p header, compact p, relocate p result, address p.length⟩

theorem execute_bypass {header : Row} {result : Nat} {rows : List Row}
    (skip : activePlan header result rows = none) :
    execute header result rows = ⟨header, rows, result, address rows.length⟩ := by
  simp [execute, skip]

/-- The keep-only plan describes the unmodified output on the physical
domain of U32 hint words. On the active path it describes the rewritten
prefix that is passed to the retained-tape writer. -/
theorem execute_plan (header : Row) (result : Nat) (rows : List Row)
    (hintsFit : ∀ row ∈ rows, row.f5 < 2 ^ 32) :
    let p := plan header result rows
    execute header result rows = ⟨fixHeader p header, compact p, relocate p result, address p.length⟩ := by
  cases selected : activePlan header result rows with
  | none => simp [execute, plan, selected, compact_keep rows hintsFit]
  | some p => simp [execute, plan, selected]

theorem execute_fetch {header : Row} {result i : Nat} {rows : List Row} {r : Row}
    (hintsFit : ∀ row ∈ rows, row.f5 < 2 ^ 32)
    (read : rows[i]? = some r) (pin : address i ∈ inputDemands header result rows) :
    let p := plan header result rows
    let out := execute header result rows
    relocate p (address i) = address (dest p i) ∧
      out.rows[dest p i]? = some (fixRow p r) := by
  rw [execute_plan header result rows hintsFit]
  exact plan_fetch read pin

theorem execute_count (header : Row) (result : Nat) (rows : List Row) :
    (execute header result rows).endWord = address (execute header result rows).rows.length := by
  cases selected : activePlan header result rows <;> simp [execute, selected, compact]

theorem execute_end {header : Row} {result : Nat} {rows : List Row} :
    (execute header result rows).endWord ≤ address rows.length ∧
    (execute header result rows).endWord % 7 = 0 ∧
    7 ≤ (execute header result rows).endWord := by
  cases selected : activePlan header result rows with
  | none => simp only [execute, selected, address]; omega
  | some p =>
    have smaller := plan_end_le header result rows
    simp only [execute, plan, selected, Option.getD_some] at smaller ⊢
    unfold address at *
    omega

theorem execute_end_fits {header : Row} {result : Nat} {rows : List Row}
    (inputFits : address rows.length < 2 ^ 32) : (execute header result rows).endWord < 2 ^ 32 :=
  Nat.lt_of_le_of_lt execute_end.1 inputFits

end Dewdrop.TapeCompactionEntry
