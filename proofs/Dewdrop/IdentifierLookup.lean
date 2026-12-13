import Std

/-!
An abstract model of bucket lookup with cached fingerprints, exact name bytes,
and lexical scope rollback. It applies to arbitrary bucket partitioning and
arbitrary fingerprint collisions. The production functions in
`self_host/10_frontend/scalar_tape.dew` compare source spans after a full fingerprint
match. This model describes that lookup using immutable name bytes and
represents each bucket as its ordered list of live entries.
-/

namespace Dewdrop.IdentifierLookup

abbrev Name := List UInt8

structure Binding (α : Type) where
  name : Name
  value : α

structure Entry (α : Type) where
  binding : Binding α
  fingerprint : UInt64

abbrev Buckets (α : Type) := Nat → List (Entry α)

/-- A binding goes at the head of its bucket, so it shadows older bindings
    with the same spelling. The caller supplies the bucket partition. -/
def insert (hash : Name → UInt64) (bucketOf : UInt64 → Nat) (binding : Binding α)
    (table : Buckets α) : Buckets α :=
  fun index =>
    if bucketOf (hash binding.name) = index then ⟨binding, hash binding.name⟩ :: table index
    else table index

def insertAll (hash : Name → UInt64) (bucketOf : UInt64 → Nat) (bindings : List (Binding α))
    (table : Buckets α) : Buckets α :=
  bindings.foldr (insert hash bucketOf) table

def lookup (hash : Name → UInt64) (bucketOf : UInt64 → Nat) (table : Buckets α) (name : Name) :
    Option α :=
  let fingerprint := hash name
  ((table (bucketOf fingerprint)).find? fun entry =>
    entry.fingerprint == fingerprint && entry.binding.name == name).map (·.binding.value)

def lexicalLookup (bindings : List (Binding α)) (name : Name) : Option α :=
  (bindings.find? fun binding => binding.name == name).map (·.value)

private theorem lookup_insert (hash : Name → UInt64) (bucketOf : UInt64 → Nat)
    (binding : Binding α) (table : Buckets α) (name : Name) :
    lookup hash bucketOf (insert hash bucketOf binding table) name =
      if binding.name = name then some binding.value else lookup hash bucketOf table name := by
  by_cases same : binding.name = name
  · simp [lookup, insert, same]
  · by_cases sameBucket : bucketOf (hash binding.name) = bucketOf (hash name)
    · simp [lookup, insert, sameBucket, same]
    · simp [lookup, insert, sameBucket, same]

/-- Looking through the new scope is equivalent to scanning its bindings in
    lexical order and then searching the original table. -/
theorem lookup_insertAll (hash : Name → UInt64) (bucketOf : UInt64 → Nat)
    (bindings : List (Binding α)) (table : Buckets α) (name : Name) :
    lookup hash bucketOf (insertAll hash bucketOf bindings table) name =
      (lexicalLookup bindings name).orElse (fun _ => lookup hash bucketOf table name) := by
  induction bindings with
  | nil => rfl
  | cons binding rest ih =>
    change lookup hash bucketOf (insert hash bucketOf binding (insertAll hash bucketOf rest table)) name = _
    rw [lookup_insert, ih]
    by_cases same : binding.name = name <;> simp [lexicalLookup, same]

theorem lookup_refines_lexical (hash : Name → UInt64) (bucketOf : UInt64 → Nat)
    (bindings : List (Binding α)) (name : Name) :
    lookup hash bucketOf (insertAll hash bucketOf bindings (fun _ => [])) name = lexicalLookup bindings name := by
  rw [lookup_insertAll]
  simp [lookup]

/-- A rehash with a different capacity or salt, retaining the lexical order
    of live bindings, does not change any lookup. -/
theorem lookup_rebuild (hash : Name → UInt64) (oldBucket newBucket : UInt64 → Nat)
    (bindings : List (Binding α)) (name : Name) :
    lookup hash newBucket (insertAll hash newBucket bindings (fun _ => [])) name =
      lookup hash oldBucket (insertAll hash oldBucket bindings (fun _ => [])) name := by
  rw [lookup_refines_lexical, lookup_refines_lexical]

private def pop (hash : Name → UInt64) (bucketOf : UInt64 → Nat) (binding : Binding α)
    (table : Buckets α) : Buckets α :=
  fun index =>
    if bucketOf (hash binding.name) = index then (table index).drop 1 else table index

/-- Restore a scope by popping its bindings in newest-first order. -/
def leaveScope (hash : Name → UInt64) (bucketOf : UInt64 → Nat) : List (Binding α) → Buckets α → Buckets α
  | [], table => table
  | binding :: rest, table => leaveScope hash bucketOf rest (pop hash bucketOf binding table)

private theorem pop_insert (hash : Name → UInt64) (bucketOf : UInt64 → Nat)
    (binding : Binding α) (table : Buckets α) :
    pop hash bucketOf binding (insert hash bucketOf binding table) = table := by
  funext index
  by_cases same : bucketOf (hash binding.name) = index <;> simp [pop, insert, same]

/-- Leaving a scope restores the entire preceding bucket table, including
    chains that contain same-fingerprint names from both scopes. -/
theorem leaveScope_insertAll (hash : Name → UInt64) (bucketOf : UInt64 → Nat)
    (bindings : List (Binding α)) (table : Buckets α) :
    leaveScope hash bucketOf bindings (insertAll hash bucketOf bindings table) = table := by
  induction bindings with
  | nil => rfl
  | cons binding rest ih =>
    change leaveScope hash bucketOf rest
      (pop hash bucketOf binding (insert hash bucketOf binding (insertAll hash bucketOf rest table))) = table
    rw [pop_insert, ih]

end Dewdrop.IdentifierLookup
