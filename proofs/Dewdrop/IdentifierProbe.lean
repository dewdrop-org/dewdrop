import Dewdrop.IdentifierLookup

/-!
The top-level symbol probe scans from its home slot, wraps once, and stops at
the first exact match or empty slot. The model enumerates physical slots in
address order before rotating that order to the home slot. It does not model
storage layout or prove the open-addressing invariant for existing entries.
-/

namespace Dewdrop.IdentifierProbe

open IdentifierLookup (Entry Name)

abbrev Cell (α : Type) := Option (Entry α) × Nat

def scan (criterion : Entry α → Bool) : List (Cell α) → Option (Cell α)
  | [] => none
  | (none, index) :: _ => some (none, index)
  | (some entry, index) :: rest =>
    if criterion entry then some (some entry, index) else scan criterion rest

def probe (hash : Name → UInt64) (name : Name) (cells : List (Cell α)) : Option (Cell α) :=
  scan (fun entry => entry.fingerprint == hash name && entry.binding.name == name) cells

def exactProbe (name : Name) (cells : List (Cell α)) : Option (Cell α) :=
  scan (fun entry => entry.binding.name == name) cells

def cached (hash : Name → UInt64) (cells : List (Cell α)) : Prop :=
  ∀ (entry : Entry α) (index : Nat), (some entry, index) ∈ cells →
    entry.fingerprint = hash entry.binding.name

private theorem probe_refines (hash : Name → UInt64) (name : Name) (cells : List (Cell α))
    (valid : cached hash cells) : probe hash name cells = exactProbe name cells := by
  induction cells with
  | nil => rfl
  | cons cell rest ih =>
    rcases cell with ⟨slot, index⟩
    cases slot with
    | none => rfl
    | some entry =>
      have actual := valid entry index (by simp)
      have agrees : (entry.fingerprint == hash name && entry.binding.name == name) =
          (entry.binding.name == name) := by
        by_cases same : entry.binding.name = name <;> simp [actual, same]
      have tailValid : cached hash rest := fun tail index present => valid tail index (by simp [present])
      change (if entry.fingerprint == hash name && entry.binding.name == name then some (some entry, index)
        else probe hash name rest) =
        (if entry.binding.name == name then some (some entry, index) else exactProbe name rest)
      rw [agrees, ih tailValid]

def wrapOrder (cells : List (Cell α)) (start : Nat) : List (Cell α) :=
  cells.drop start ++ cells.take start

private theorem mem_wrapOrder {cell : Cell α} (cells : List (Cell α)) (start : Nat) :
    cell ∈ wrapOrder cells start ↔ cell ∈ cells := by
  simp only [wrapOrder, List.mem_append]
  rw [or_comm, ← List.mem_append, List.take_append_drop]

/-- The fingerprint filter preserves the exact first result, even when
    different spellings have the same fingerprint or the probe wraps. -/
theorem wrapped_probe_refines (hash : Name → UInt64) (name : Name) (cells : List (Cell α))
    (start : Nat) (valid : cached hash cells) :
    probe hash name (wrapOrder cells start) = exactProbe name (wrapOrder cells start) :=
  probe_refines hash name (wrapOrder cells start) fun entry index present =>
    valid entry index ((mem_wrapOrder cells start).mp present)

private theorem scan_stops (criterion : Entry α → Bool) (cells : List (Cell α))
    (emptyIndex : Nat) (hasEmpty : (none, emptyIndex) ∈ cells) :
    ∃ result, scan criterion cells = some result := by
  induction cells with
  | nil => simp at hasEmpty
  | cons cell rest ih =>
    rcases cell with ⟨slot, index⟩
    cases slot with
    | none => exact ⟨(none, index), rfl⟩
    | some entry =>
      by_cases hit : criterion entry = true
      · exact ⟨(some entry, index), by simp [scan, hit]⟩
      · have later : (none, emptyIndex) ∈ rest := by simpa using hasEmpty
        simpa [scan, hit] using ih later

/-- A table with an empty slot stops within a full traversal. An occupied
    matching slot can stop it earlier. -/
theorem wrapped_probe_stops (hash : Name → UInt64) (name : Name) (cells : List (Cell α))
    (start emptyIndex : Nat) (hasEmpty : (none, emptyIndex) ∈ cells) :
    ∃ result, probe hash name (wrapOrder cells start) = some result :=
  scan_stops _ _ emptyIndex ((mem_wrapOrder cells start).mpr hasEmpty)

end Dewdrop.IdentifierProbe
