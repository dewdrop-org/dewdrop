import Std

/-!
# Checked scratch element references

This models successful scratch operations within one checked owner context.
It abstracts the slot metadata in `runtime/checked/aggregates.dew` and
`runtime/checked/references.dew`. A reference carries a scratch slot, a
generation, and a logical element index. The lookup result records the current
backing base and that index.

The model assumes correctly typed calls and a fixed element type for each
allocation, so its lengths and indices are in elements of that type. It takes
successful storage growth as a transition, including growth that moves the
base. It abstracts element values, byte-address arithmetic, backing allocation
failures, and context selection or resetting.
Successful trusted in-place replacement is included as an identity change
when the destination was observed. Trusted truncation is outside this model.
-/

namespace Dewdrop.References

abbrev SlotId := Fin 256
abbrev Generation := Fin 16777215

def maxGeneration : Generation := ⟨16777214, by decide⟩

structure Storage where
  base : Nat
  length : Nat
  deriving DecidableEq

structure Reference where
  slot : SlotId
  generation : Generation
  index : Nat

structure Location where
  base : Nat
  index : Nat

structure Slot where
  generation : Generation
  observed : Bool
  storage : Option Storage

namespace Slot

def empty : Slot := ⟨0, false, none⟩

/-- First element-reference or whole-array issuance initializes a zero generation. -/
def observe (s : Slot) : Slot :=
  { s with generation := if s.generation = 0 then 1 else s.generation
           observed := true }

/-- Vacating a slot clears the live identity and retains its generation and observed bit. -/
def release (s : Slot) : Slot :=
  { s with storage := none }

/-- A new allocation or an in-place replacement invalidates an observed identity.
Failure represents generation exhaustion (`checked_trap(0)`). -/
def renew (s : Slot) (storage : Storage) : Option Slot :=
  if s.observed then
    if canAdvance : s.generation.val < maxGeneration.val then
      some ⟨⟨s.generation.val + 1, Nat.succ_lt_succ canAdvance⟩, false, some storage⟩
    else none
  else some ⟨s.generation, false, some storage⟩

/-- The live-key check is expressed as equality of the decoded generations. -/
def resolve (s : Slot) (r : Reference) : Option Location :=
  s.storage.bind fun storage =>
    if s.observed = true ∧ s.generation = r.generation ∧ r.index < storage.length then
      some ⟨storage.base, r.index⟩
    else none

inductive Step : Slot → Slot → Prop where
  | unchanged (s : Slot) : Step s s
  | observe {s : Slot} {storage : Storage} (live : s.storage = some storage) :
      Step s s.observe
  | grow {s : Slot} {before after : Storage} (live : s.storage = some before)
      (keepsPrefix : before.length ≤ after.length) :
      Step s { s with storage := some after }
  | release (s : Slot) : Step s s.release
  | renew {s next : Slot} {storage : Storage} (ok : s.renew storage = some next) :
      Step s next

/-- A generation is past, or its observed allocation has been released. -/
def Retired (s : Slot) (generation : Generation) : Prop :=
  generation.val < s.generation.val ∨
    (generation = s.generation ∧ s.observed = true ∧ s.storage = none)

theorem observed_max_generation_traps {s : Slot} (observed : s.observed = true)
    (atLimit : s.generation = maxGeneration) (storage : Storage) :
    s.renew storage = none := by
  simp only [renew, observed, ite_true, atLimit, dite_eq_right (Nat.lt_irrefl _)]

theorem unobserved_renew_keeps_generation {s : Slot} (unobserved : s.observed = false)
    (storage : Storage) :
    s.renew storage = some ⟨s.generation, false, some storage⟩ := by
  simp [renew, unobserved]

theorem observed_renew_advances {s next : Slot} {storage : Storage}
    (observed : s.observed = true) (ok : s.renew storage = some next) :
    next.generation.val = s.generation.val + 1 := by
  by_cases canAdvance : s.generation.val < maxGeneration.val
  · simp [renew, observed, canAdvance] at ok
    subst next
    rfl
  · simp [renew, observed, canAdvance] at ok

theorem renew_generation_monotone {s next : Slot} {storage : Storage}
    (ok : s.renew storage = some next) :
    s.generation.val ≤ next.generation.val := by
  cases observed : s.observed
  · simp [renew, observed] at ok
    subst next
    exact Nat.le_refl _
  · rw [observed_renew_advances observed ok]
    omega

theorem observe_generation_monotone (s : Slot) :
    s.generation.val ≤ s.observe.generation.val := by
  by_cases zero : s.generation = 0 <;> simp [observe, zero]

theorem retired_step {s next : Slot} {generation : Generation}
    (retired : s.Retired generation) (step : Step s next) :
    next.Retired generation := by
  rcases retired with past | ⟨same, observed, released⟩
  · left
    cases step with
    | observe => exact Nat.lt_of_lt_of_le past (observe_generation_monotone _)
    | renew ok => exact Nat.lt_of_lt_of_le past (renew_generation_monotone ok)
    | unchanged | grow | release => exact past
  · cases step with
    | unchanged => exact Or.inr ⟨same, observed, released⟩
    | observe live | grow live _ => simp [released] at live
    | release => exact Or.inr ⟨same, observed, rfl⟩
    | renew ok =>
      left
      rw [observed_renew_advances observed ok, same]
      omega

theorem retired_rejects {s : Slot} {r : Reference} (retired : s.Retired r.generation) :
    s.resolve r = none := by
  rcases retired with past | ⟨_, _, released⟩
  · have different : s.generation ≠ r.generation := by
      intro same
      rw [same] at past
      exact (Nat.lt_irrefl _ past)
    simp [resolve, different]
  · simp [resolve, released]

theorem resolve_checks {s : Slot} {r : Reference} {loc : Location}
    (valid : s.resolve r = some loc) :
    ∃ storage, s.storage = some storage ∧ s.observed = true ∧
      s.generation = r.generation ∧ r.index < storage.length ∧
      loc = ⟨storage.base, r.index⟩ := by
  cases found : s.storage with
  | none => simp [resolve, found] at valid
  | some storage =>
    by_cases checked : s.observed = true ∧ s.generation = r.generation ∧
        r.index < storage.length
    · simp [resolve, found, checked] at valid
      exact ⟨storage, rfl, checked.1, checked.2.1, checked.2.2, valid.symm⟩
    · simp [resolve, found, checked] at valid

end Slot

structure Context where
  top : Nat
  slots : SlotId → Slot

namespace Context

def empty : Context := ⟨0, fun _ => Slot.empty⟩

def update (c : Context) (slot : SlotId) (new : Slot) : Context :=
  { c with slots := fun i => if i = slot then new else c.slots i }

/-- Models the loop in `dd_restore` over slots from the mark through the old top. -/
def restore (c : Context) (mark : Nat) : Context :=
  ⟨mark, fun i => if mark ≤ i.val ∧ i.val < c.top then (c.slots i).release else c.slots i⟩

def resolve (c : Context) (r : Reference) : Option Location :=
  (c.slots r.slot).resolve r

/-- The element-reference path of `dd_array_ref` for the current owner. -/
def issue (c : Context) (slot : SlotId) (index : Nat) : Option (Context × Reference) :=
  if slot.val < c.top then
    (c.slots slot).storage.bind fun storage =>
      if index < storage.length then
        let observed := (c.slots slot).observe
        some (c.update slot observed, ⟨slot, observed.generation, index⟩)
      else none
  else none

inductive Step : Context → Context → Prop where
  | unchanged (c : Context) : Step c c
  | allocate {c : Context} {slot : SlotId} {next : Slot} (base : Nat)
      (atTop : c.top = slot.val) (ok : (c.slots slot).renew ⟨base, 0⟩ = some next) :
      Step c { c.update slot next with top := c.top + 1 }
  | replace {c : Context} {slot : SlotId} {next : Slot} {storage : Storage}
      (active : slot.val < c.top) (ok : (c.slots slot).renew storage = some next) :
      Step c (c.update slot next)
  | observe {c : Context} {slot : SlotId} {storage : Storage}
      (active : slot.val < c.top) (live : (c.slots slot).storage = some storage) :
      Step c (c.update slot (c.slots slot).observe)
  | grow {c : Context} {slot : SlotId} {before after : Storage}
      (active : slot.val < c.top) (live : (c.slots slot).storage = some before)
      (keepsPrefix : before.length ≤ after.length) :
      Step c (c.update slot { c.slots slot with storage := some after })
  | restore (c : Context) (mark : Nat) (validMark : mark ≤ c.top) :
      Step c (c.restore mark)

inductive History : Context → Context → Prop where
  | nil (c : Context) : History c c
  | append {start mid finish : Context} (history : History start mid)
      (step : Step mid finish) :
      History start finish

private theorem update_projects {c : Context} {slot target : SlotId} {new : Slot}
    (step : Slot.Step (c.slots slot) new) :
    Slot.Step (c.slots target) ((c.update slot new).slots target) := by
  by_cases same : target = slot
  · subst target
    simpa [update] using step
  · simp [update, same, Slot.Step.unchanged]

theorem step_projects {c next : Context} (step : Step c next) (target : SlotId) :
    Slot.Step (c.slots target) (next.slots target) := by
  cases step with
  | unchanged => exact .unchanged _
  | allocate _ _ ok | replace _ ok => exact update_projects (.renew ok)
  | observe _ live => exact update_projects (.observe live)
  | grow _ live keepsPrefix => exact update_projects (.grow live keepsPrefix)
  | restore =>
    simp only [restore]
    split
    · exact .release _
    · exact .unchanged _

/-- Issuing an element reference observes its slot and resolves at the requested index. -/
theorem observed_element_resolves {c : Context} {slot : SlotId} {storage : Storage}
    {index : Nat} (live : (c.slots slot).storage = some storage)
    (inBounds : index < storage.length) :
    let observed := (c.slots slot).observe
    (c.update slot observed).resolve ⟨slot, observed.generation, index⟩ =
      some ⟨storage.base, index⟩ := by
  simp [resolve, update, Slot.resolve, Slot.observe, live, inBounds]

theorem successful_issue {c next : Context} {slot : SlotId} {index : Nat} {r : Reference}
    (ok : c.issue slot index = some (next, r)) :
    Step c next ∧ ∃ storage, (c.slots slot).storage = some storage ∧
      r.slot = slot ∧ r.index = index ∧ r.generation = (c.slots slot).observe.generation ∧
      next.resolve r = some ⟨storage.base, index⟩ := by
  by_cases active : slot.val < c.top
  · cases live : (c.slots slot).storage with
    | none => simp [issue, active, live] at ok
    | some storage =>
      by_cases inBounds : index < storage.length
      · simp [issue, active, live, inBounds] at ok
        obtain ⟨rfl, rfl⟩ := ok
        exact ⟨.observe active live, storage, rfl, rfl, rfl, rfl,
          observed_element_resolves live inBounds⟩
      · simp [issue, active, live, inBounds] at ok
  · simp [issue, active] at ok

/-- Growth may relocate backing storage. Resolution uses its new base and the same index. -/
theorem resolves_after_growth {c : Context} {r : Reference} {old : Location}
    {before after : Storage} (valid : c.resolve r = some old)
    (live : (c.slots r.slot).storage = some before)
    (keepsPrefix : before.length ≤ after.length) :
    (c.update r.slot { c.slots r.slot with storage := some after }).resolve r =
      some ⟨after.base, r.index⟩ := by
  obtain ⟨storage, found, observed, gen, inBounds, _⟩ := Slot.resolve_checks valid
  rw [live] at found
  cases found
  simp [resolve, update, Slot.resolve, observed, gen, Nat.lt_of_lt_of_le inBounds keepsPrefix]

theorem restore_preserves_below_mark {c : Context} {r : Reference} {mark : Nat}
    (kept : r.slot.val < mark) :
    (c.restore mark).resolve r = c.resolve r := by
  simp [resolve, restore, Nat.not_le_of_lt kept]

theorem retired_through_history {c next : Context} {r : Reference}
    (retired : (c.slots r.slot).Retired r.generation) (history : History c next) :
    (next.slots r.slot).Retired r.generation := by
  induction history with
  | nil => exact retired
  | append _ step ih => exact Slot.retired_step ih (step_projects step r.slot)

/-- A restored element reference remains stale after every later successful operation,
including reallocation of the same slot, growth, and issuance of new references. -/
theorem restored_reference_stays_stale {c next : Context} {r : Reference} {loc : Location}
    {mark : Nat} (valid : c.resolve r = some loc)
    (released : mark ≤ r.slot.val ∧ r.slot.val < c.top)
    (later : History (c.restore mark) next) :
    next.resolve r = none := by
  obtain ⟨_, _, observed, generation, _, _⟩ := Slot.resolve_checks valid
  have retired : ((c.restore mark).slots r.slot).Retired r.generation := by
    simp only [restore, ite_eq_left released]
    exact Or.inr ⟨generation.symm, observed, rfl⟩
  exact Slot.retired_rejects (retired_through_history retired later)

/-- Replacing the contents through the runtime's identity-changing operation
retires references to the previous contents even though the slot remains live. -/
theorem replaced_reference_stays_stale {c next : Context} {r : Reference} {loc : Location}
    {storage : Storage} {replacement : Slot} (valid : c.resolve r = some loc)
    (ok : (c.slots r.slot).renew storage = some replacement)
    (later : History (c.update r.slot replacement) next) :
    next.resolve r = none := by
  obtain ⟨_, _, observed, generation, _, _⟩ := Slot.resolve_checks valid
  have retired : ((c.update r.slot replacement).slots r.slot).Retired r.generation := by
    simp only [update, ↓reduceIte]
    left
    rw [Slot.observed_renew_advances observed ok, generation]
    omega
  exact Slot.retired_rejects (retired_through_history retired later)

end Context

end Dewdrop.References
