import Std

/-!
The nominal record/enum path in `self_host/10_frontend/generic_types.dew`,
`type_syntax.dew`, and `records.dew`. Each instance keeps its template row
and the base of its ordered argument words at shape offsets 20 and 19.
Resolving a bare parameter uses the one-based result of
`generic_parameter_index` to read `base + ordinal - 1`.

The arity invariant comes from the explicit application count check or from
the constructor's collection of exactly the template's inferred arguments.
Tables below contain live rows and coherent copies of their stored arguments.
The probe model follows the U32 mask and increment, with finite fuel in place
of the production loop. Source scanning, inference, aliases, table growth,
and aggregate layout are outside this model.
-/

namespace Dewdrop.GenericTypes

abbrev Word := UInt32
abbrev Name := List UInt8

/-- Zero represents an absent parameter. The first declared parameter is 1. -/
def parameterOrdinal (parameters : List Name) (name : Name) : Nat :=
  let index := parameters.idxOf name
  if index < parameters.length then index + 1 else 0

theorem parameterOrdinal_absent (parameters : List Name) (name : Name)
    (absent : name ∉ parameters) : parameterOrdinal parameters name = 0 := by
  simp [parameterOrdinal, List.idxOf_eq_length absent]

theorem parameterOrdinal_at (parameters : List Name) (unique : parameters.Nodup)
    (position : Fin parameters.length) :
    parameterOrdinal parameters parameters[position] = position.val + 1 := by
  have index := unique.idxOf_getElem position.val position.isLt
  simp [parameterOrdinal, index, position.isLt]

/-- The argument read by `resolve_type_range`, after obtaining an ordinal.
The caller supplies an allocated word range, so its offsets are exact. -/
def argumentAt (words : Nat → Word) (base ordinal : Nat) : Option Word :=
  if ordinal = 0 then none else some (words (base + ordinal - 1))

theorem parameter_word (words : Nat → Word) (base : Nat) (parameters : List Name)
    (unique : parameters.Nodup) (position : Fin parameters.length) :
    argumentAt words base (parameterOrdinal parameters parameters[position]) =
      some (words (base + position.val)) := by
  rw [parameterOrdinal_at parameters unique position]
  simp [argumentAt]

/-- One component of a nominal application after spelling resolution.
An already resolved nested application is a concrete type word here. -/
inductive Component (arity : Nat) where
  | concrete (word : Word)
  | parameter (position : Fin arity)

def Component.resolve (bindings : Fin arity → Word) : Component arity → Word
  | .concrete word => word
  | .parameter position => bindings position

def Component.subst (arguments : Fin outer → Component inner) : Component outer → Component inner
  | .concrete word => .concrete word
  | .parameter position => arguments position

theorem Component.resolve_subst (bindings : Fin inner → Word) (arguments : Fin outer → Component inner)
    (component : Component outer) :
    (component.subst arguments).resolve bindings =
      component.resolve (fun position => (arguments position).resolve bindings) := by
  cases component <;> rfl

@[ext] structure Key where
  template : Word
  arguments : List Word
  deriving DecidableEq

def applicationKey (template : Word) (bindings : Fin arity → Word)
    (components : List (Component arity)) : Key :=
  ⟨template, components.map (Component.resolve bindings)⟩

/-- Substituting an outer instance's components before resolving a member
produces the same ordered application key as resolving the bindings first. -/
theorem applicationKey_subst (template : Word) (bindings : Fin inner → Word)
    (arguments : Fin outer → Component inner) (components : List (Component outer)) :
    applicationKey template bindings (components.map (Component.subst arguments)) =
      applicationKey template (fun position => (arguments position).resolve bindings) components := by
  simp only [applicationKey, List.map_map, Function.comp_def, Component.resolve_subst]

def Key.hasArity (key : Key) (arity : Word → Nat) : Prop :=
  key.arguments.length = arity key.template

theorem applicationKey_hasArity (template : Word) (bindings : Fin count → Word)
    (components : List (Component count)) (arity : Word → Nat)
    (countMatches : components.length = arity template) :
    (applicationKey template bindings components).hasArity arity := by
  simpa [applicationKey, Key.hasArity] using countMatches

/-- The U32 fold and final mixing step of `type_instance_hash`. -/
def instanceHash (key : Key) : Word :=
  let hash := key.arguments.foldl (fun acc argument => (acc ^^^ argument) * 16777619) (key.template * 2654435761)
  hash ^^^ (hash >>> 16)

/-- `same_type_arguments` compares the stored words for the query's length.
In a valid same-template comparison, both word runs have that same length. -/
def sameArguments : List Word → List Word → Bool
  | _, [] => true
  | [], _ :: _ => false
  | stored :: rest, query :: arguments => stored == query && sameArguments rest arguments

theorem sameArguments_iff (stored query : List Word) (lengths : stored.length = query.length) :
    sameArguments stored query = true ↔ stored = query := by
  induction stored generalizing query with
  | nil => cases query <;> simp_all [sameArguments]
  | cons word rest ih =>
    cases query with
    | nil => simp at lengths
    | cons arg args =>
      have tailLengths : rest.length = args.length := by simpa using lengths
      simp [sameArguments, ih args tailLengths]

/-- The data read at instance offsets 19–21, with the row address and its
stored contiguous argument vector already decoded from module memory. -/
structure Entry where
  row : Word
  key : Key
  hash : Word

def Entry.valid (entry : Entry) (arity : Word → Nat) : Prop :=
  entry.key.hasArity arity ∧ entry.hash = instanceHash entry.key

def entryMatches (query : Key) (entry : Entry) : Bool :=
  entry.hash == instanceHash query && entry.key.template == query.template &&
    sameArguments entry.key.arguments query.arguments

/-- A cached hash can shorten a comparison, while a hit implies both an
identical template row and identical argument words in their original order. -/
theorem entryMatches_iff (arity : Word → Nat) (query : Key) (entry : Entry)
    (queryValid : query.hasArity arity) (storedValid : entry.valid arity) :
    entryMatches query entry = true ↔ entry.key = query := by
  constructor
  · intro accepted
    obtain ⟨⟨_, template⟩, words⟩ := by
      simpa only [entryMatches, Bool.and_eq_true, beq_iff_eq] using accepted
    have storedArity := storedValid.1
    unfold Key.hasArity at storedArity queryValid
    have lengths := storedArity.trans ((congrArg arity template).trans queryValid.symm)
    have arguments := (sameArguments_iff _ _ lengths).mp words
    exact Key.ext template arguments
  · intro same
    have identical := (sameArguments_iff entry.key.arguments entry.key.arguments rfl).mpr rfl
    simp [entryMatches, storedValid.2, ← same, identical]

abbrev Table := Word → Option Entry

/-- The parameter `accept` selects the production or the exact comparison.
An empty cell and an accepted occupied cell both end the probe. -/
def walk (accept : Entry → Bool) (table : Table) (mask : Word) : Nat → Word → Option Word
  | 0, _ => none
  | fuel + 1, slot =>
    match table slot with
    | none => some slot
    | some entry =>
      if accept entry then some slot else walk accept table mask fuel ((slot + 1) &&& mask)

private theorem walk_congr (left right : Entry → Bool) (table : Table) (mask : Word)
    (agree : ∀ slot entry, table slot = some entry → left entry = right entry) (fuel : Nat) (slot : Word) :
    walk left table mask fuel slot = walk right table mask fuel slot := by
  induction fuel generalizing slot with
  | zero => rfl
  | succ fuel ih =>
    cases cell : table slot with
    | none => simp [walk, cell]
    | some entry => simp [walk, cell, agree slot entry cell, ih]

/-- First bucket and wraparound follow `type_instance_slot`. -/
def probe (table : Table) (mask : Word) (fuel : Nat) (query : Key) : Option Word :=
  walk (entryMatches query) table mask fuel (instanceHash query &&& mask)

/-- Regardless of collisions, the production walk is identical to a walk
using exact key equality from the same initial bucket. This preserves both
existing-instance hits and the vacant slot used for a fresh instance. -/
theorem probe_refines_exact (arity : Word → Nat) (table : Table) (mask : Word) (fuel : Nat) (query : Key)
    (queryValid : query.hasArity arity)
    (valid : ∀ slot entry, table slot = some entry → entry.valid arity) :
    probe table mask fuel query =
      walk (fun entry => decide (entry.key = query)) table mask fuel (instanceHash query &&& mask) := by
  apply walk_congr
  intro slot entry present
  apply Bool.eq_iff_iff.mpr
  simpa using entryMatches_iff arity query entry queryValid (valid slot entry present)

private theorem walk_hit (accept : Entry → Bool) (table : Table) (mask : Word)
    (fuel : Nat) (start slot : Word) (entry : Entry)
    (found : walk accept table mask fuel start = some slot) (occupied : table slot = some entry) :
    accept entry = true := by
  induction fuel generalizing start with
  | zero => simp [walk] at found
  | succ fuel ih =>
    cases cell : table start with
    | none =>
      simp [walk, cell] at found
      subst start
      simp [cell] at occupied
    | some candidate =>
      cases checked : accept candidate with
      | false => exact ih _ (by simpa [walk, cell, checked] using found)
      | true =>
        simp [walk, cell, checked] at found
        subst start
        rw [occupied] at cell
        cases cell
        exact checked

/-- Reusing an occupied instance slot preserves the exact template and every
type argument, including the order in which fields read them. -/
theorem probe_hit_key (arity : Word → Nat) (table : Table) (mask : Word) (fuel : Nat) (query : Key)
    (slot : Word) (entry : Entry) (queryValid : query.hasArity arity) (storedValid : entry.valid arity)
    (found : probe table mask fuel query = some slot) (occupied : table slot = some entry) :
    entry.key = query :=
  (entryMatches_iff arity query entry queryValid storedValid).mp
    (walk_hit _ table mask fuel _ slot entry found occupied)

end Dewdrop.GenericTypes
