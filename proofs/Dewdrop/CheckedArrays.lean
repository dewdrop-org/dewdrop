import Dewdrop.AxiomAudit

/-!
# Checked arrays and sub-range slices

Models Dew's checked array and slice bounds discipline from
`runtime/checked/aggregates.dew` (`dd_get`, `dd_set`, `dd_push`, `push_slot`,
`expand_slot`), `runtime/checked/references.dew` (`dd_view_get`, `dd_view_set`,
`dd_view_push`), `runtime/checked/streams.dew` (`ds_writer_write_slice`),
`runtime/checked/numeric.dew` (`dd_assert`), and `stdlib/slice.dew`
(`slice_at`, `slice_subrange`).

Complements `Dewdrop.References` and `Dewdrop.ReferenceStorage` (which verify
generational slot handles and lifetime invalidation) by proving element-level
bounds safety, read/write semantics, capacity doubling with overflow trapping,
slice and nested sub-slice composition, and byte-span disjointness.
-/

namespace Dewdrop.CheckedArrays

abbrev TrapCode := Nat

/-- `checked_trap(3)`: `"array storage exhausted"` (`push_slot` / `expand_slot`). -/
def trapStorageExhausted : TrapCode := 3
/-- `checked_trap(11)`: `"array index out of bounds"` (`dd_get` / `dd_set` / `ds_writer_write_slice`). -/
def trapIndexOutOfBounds : TrapCode := 11
/-- `checked_trap(38)`: `"assertion failed"` (`dd_assert` in `stdlib/slice.dew`). -/
def trapAssertionFailed : TrapCode := 38

/-- Maximum `U32` slot count (`4294967295u32` in `aggregates.dew`). -/
def maxU32 : Nat := 4294967295
/-- Maximum byte span of a `U32`-word-counted slot (`word_bytes(4294967295) < 2^64`). -/
def maxBytes : Nat := maxU32 * 4

theorem maxBytes_lt_u64 : maxBytes < 2 ^ 64 := by decide

structure CheckedArray (α : Type) where
  length : Nat
  capacity : Nat
  stride : Nat
  data : Nat → α

/-- Checked-array slot invariant: positive stride, `length ≤ capacity ≤ maxU32`,
and total backing size bounded by `maxBytes`. -/
def Valid (a : CheckedArray α) : Prop :=
  0 < a.stride ∧ a.length ≤ a.capacity ∧ a.capacity ≤ maxU32 ∧ a.capacity * a.stride ≤ maxBytes

/-- Checked element read (`dd_get` / `dd_get64` / `dd_view_get`). -/
def get (a : CheckedArray α) (index : Nat) : Except TrapCode α :=
  if index < a.length then .ok (a.data index) else .error trapIndexOutOfBounds

/-- Checked in-bounds element write (`dd_set` / `dd_ref_set` when updating an existing index). -/
def set (a : CheckedArray α) (index : Nat) (value : α) : Except TrapCode (CheckedArray α) :=
  if index < a.length then
    .ok { a with data := fun i => if i = index then value else a.data i }
  else
    .error trapIndexOutOfBounds

/-- Doubling growth policy clamped to `(maxU32, maxBytes)`. -/
def nextCapacity (cap stride : Nat) : Nat :=
  if (if cap = 0 then 1 else cap * 2) ≤ maxU32 ∧
      (if cap = 0 then 1 else cap * 2) * stride ≤ maxBytes then
    if cap = 0 then 1 else cap * 2
  else cap + 1

/-- Checked append (`dd_push` / `push_slot` + `expand_slot`): doubles capacity when full and
traps with `trapStorageExhausted` (`3`) before mutating `length` on overflow. -/
def push (a : CheckedArray α) (value : α) : Except TrapCode (CheckedArray α) :=
  if a.length < a.capacity then
    .ok { a with
      length := a.length + 1
      data := fun i => if i = a.length then value else a.data i }
  else if a.length + 1 ≤ nextCapacity a.capacity a.stride ∧
      nextCapacity a.capacity a.stride ≤ maxU32 ∧
      nextCapacity a.capacity a.stride * a.stride ≤ maxBytes then
    .ok { a with
      length := a.length + 1
      capacity := nextCapacity a.capacity a.stride
      data := fun i => if i = a.length then value else a.data i }
  else
    .error trapStorageExhausted

/-- Half-open slice view `[start, start + sliceLen)` matching `stdlib/slice.dew`. -/
structure CheckedSlice where
  start : Nat
  sliceLen : Nat
  deriving DecidableEq, Repr

/-- Slice validity invariant against its backing array. -/
def SliceValid (a : CheckedArray α) (s : CheckedSlice) : Prop :=
  s.start + s.sliceLen ≤ a.length

/-- Create a checked slice `[start, stop)` matching `slice_subrange(s, start, end)`. -/
def slice (a : CheckedArray α) (start stop : Nat) : Except TrapCode CheckedSlice :=
  if start ≤ stop ∧ stop ≤ a.length then .ok ⟨start, stop - start⟩ else .error trapAssertionFailed

/-- Nested sub-slice `[start, stop)` of an existing slice (`slice_subrange`). -/
def subslice (s : CheckedSlice) (start stop : Nat) : Except TrapCode CheckedSlice :=
  if start ≤ stop ∧ stop ≤ s.sliceLen then
    .ok ⟨s.start + start, stop - start⟩
  else
    .error trapAssertionFailed

/-- Checked slice indexing (`slice_at`). -/
def sliceGet (a : CheckedArray α) (s : CheckedSlice) (index : Nat) : Except TrapCode α :=
  if index < s.sliceLen then get a (s.start + index) else .error trapAssertionFailed

/-- Byte offset membership in element `index`'s span `[index * stride, (index + 1) * stride)`. -/
def inByteSpan (stride index b : Nat) : Prop :=
  index * stride ≤ b ∧ b < (index + 1) * stride

/-! ## Bounds-checked `get` and `set` -/

theorem get_traps_iff (a : CheckedArray α) (i : Nat) :
    get a i = .error trapIndexOutOfBounds ↔ a.length ≤ i := by
  unfold get; split <;> simp <;> omega

theorem set_traps_iff (a : CheckedArray α) (i : Nat) (v : α) :
    set a i v = .error trapIndexOutOfBounds ↔ a.length ≤ i := by
  unfold set; split <;> simp <;> omega

theorem index_byte_bounds {a : CheckedArray α} {i : Nat}
    (hv : Valid a) (hi : i < a.length) :
    i * a.stride + a.stride ≤ a.length * a.stride ∧
      a.length * a.stride ≤ a.capacity * a.stride ∧
      a.capacity * a.stride ≤ maxBytes ∧
      i * a.stride + a.stride < 2 ^ 64 := by
  rcases hv with ⟨_, hlc, _, hcb⟩
  have h1 : (i + 1) * a.stride ≤ a.length * a.stride := Nat.mul_le_mul_right a.stride hi
  have h2 : a.length * a.stride ≤ a.capacity * a.stride := Nat.mul_le_mul_right a.stride hlc
  have h64 : maxBytes < 2 ^ 64 := maxBytes_lt_u64
  rw [Nat.add_mul, Nat.one_mul] at h1
  exact ⟨h1, h2, hcb, by omega⟩

theorem get_ok_byte_bounds {a : CheckedArray α} {i : Nat} {v : α}
    (hv : Valid a) (hok : get a i = .ok v) :
    i * a.stride + a.stride ≤ a.length * a.stride ∧
      a.length * a.stride ≤ a.capacity * a.stride ∧
      a.capacity * a.stride ≤ maxBytes ∧
      i * a.stride + a.stride < 2 ^ 64 := by
  unfold get at hok; split at hok
  · exact index_byte_bounds hv ‹_›
  · cases hok

theorem set_ok_byte_bounds {a a' : CheckedArray α} {i : Nat} {v : α}
    (hv : Valid a) (hok : set a i v = .ok a') :
    i * a.stride + a.stride ≤ a.length * a.stride ∧
      a.length * a.stride ≤ a.capacity * a.stride ∧
      a.capacity * a.stride ≤ maxBytes ∧
      i * a.stride + a.stride < 2 ^ 64 := by
  unfold set at hok; split at hok
  · exact index_byte_bounds hv ‹_›
  · cases hok

theorem set_preserves_valid {a a' : CheckedArray α} {i : Nat} {v : α}
    (hv : Valid a) (hok : set a i v = .ok a') : Valid a' := by
  unfold set at hok; split at hok
  · cases hok; exact hv
  · cases hok

theorem get_set {a a' : CheckedArray α} {i j : Nat} {v : α}
    (hok : set a i v = .ok a') :
    get a' j = if i = j then .ok v else get a j := by
  unfold set at hok; split at hok
  · cases hok; rename_i hi
    by_cases hij : i = j
    · subst hij; simp [get, hi]
    · simp [get, hij, Ne.symm hij]
  · cases hok

/-! ## Checked `push` and capacity doubling -/

theorem push_preserves_valid {a a' : CheckedArray α} {v : α}
    (hv : Valid a) (hok : push a v = .ok a') : Valid a' := by
  rcases hv with ⟨hs, _, hcu, hcb⟩
  unfold push at hok; split at hok
  · cases hok; exact ⟨hs, by dsimp; omega, hcu, hcb⟩
  · split at hok
    · cases hok; rename_i hgrow; exact ⟨hs, hgrow.1, hgrow.2.1, hgrow.2.2⟩
    · cases hok

theorem push_length {a a' : CheckedArray α} {v : α}
    (hok : push a v = .ok a') : a'.length = a.length + 1 := by
  unfold push at hok; split at hok
  · cases hok; rfl
  · split at hok
    · cases hok; rfl
    · cases hok

theorem push_get_old {a a' : CheckedArray α} {v : α} {j : Nat}
    (hok : push a v = .ok a') (hj : j < a.length) :
    get a' j = get a j := by
  have hne : j ≠ a.length := by omega
  have hj' : j < a.length + 1 := by omega
  unfold push at hok; split at hok
  · cases hok; simp [get, hj, hj', hne]
  · split at hok
    · cases hok; simp [get, hj, hj', hne]
    · cases hok

theorem push_get_new {a a' : CheckedArray α} {v : α}
    (hok : push a v = .ok a') :
    get a' a.length = .ok v := by
  unfold push at hok; split at hok
  · cases hok; simp [get]
  · split at hok
    · cases hok; simp [get]
    · cases hok

theorem push_traps_iff {a : CheckedArray α} (hv : Valid a) (v : α) :
    push a v = .error trapStorageExhausted ↔
      maxU32 < a.length + 1 ∨ maxBytes < (a.length + 1) * a.stride := by
  rcases hv with ⟨_, hlc, _, hcb⟩
  unfold push
  by_cases hlt : a.length < a.capacity
  · have h1 : a.length + 1 ≤ maxU32 := by omega
    have h2 : (a.length + 1) * a.stride ≤ maxBytes :=
      Nat.le_trans (Nat.mul_le_mul_right a.stride hlt) hcb
    simp only [hlt, ↓reduceIte, reduceCtorEq, false_iff, not_or, Nat.not_lt]
    exact ⟨h1, h2⟩
  · have heq : a.length = a.capacity := by omega
    simp only [hlt, ↓reduceIte]
    by_cases hfit : a.length + 1 ≤ maxU32 ∧ (a.length + 1) * a.stride ≤ maxBytes
    · have hgrow : a.length + 1 ≤ nextCapacity a.capacity a.stride ∧
          nextCapacity a.capacity a.stride ≤ maxU32 ∧
          nextCapacity a.capacity a.stride * a.stride ≤ maxBytes := by
        by_cases hc : a.capacity = 0 <;> simp only [nextCapacity, hc, ↓reduceIte] <;> split
        · rename_i hdbl; exact ⟨by omega, hdbl.1, hdbl.2⟩
        · exact ⟨by omega, by omega, by simpa [heq, hc] using hfit.2⟩
        · rename_i hdbl; exact ⟨by omega, hdbl.1, hdbl.2⟩
        · exact ⟨by omega, by omega, by simpa [heq] using hfit.2⟩
      simp only [hgrow, and_self, ↓reduceIte, reduceCtorEq, false_iff, not_or, Nat.not_lt]
      exact hfit
    · have hfail : ¬(a.length + 1 ≤ nextCapacity a.capacity a.stride ∧
          nextCapacity a.capacity a.stride ≤ maxU32 ∧
          nextCapacity a.capacity a.stride * a.stride ≤ maxBytes) := by
        intro ⟨h1, h2, h3⟩
        exact hfit ⟨by omega, Nat.le_trans (Nat.mul_le_mul_right a.stride h1) h3⟩
      simp only [hfail, ↓reduceIte, true_iff]
      omega

theorem push_doubles_capacity {a : CheckedArray α}
    (hfull : a.length = a.capacity) (hpos : 0 < a.capacity)
    (hu : a.capacity * 2 ≤ maxU32) (hb : (a.capacity * 2) * a.stride ≤ maxBytes) (v : α) :
    ∃ a', push a v = .ok a' ∧ a'.capacity = a.capacity * 2 ∧ a'.length = a.length + 1 := by
  have hcap0 : a.capacity ≠ 0 := by omega
  have hnotlt : ¬(a.length < a.capacity) := by omega
  have hnc : nextCapacity a.capacity a.stride = a.capacity * 2 := by
    simp [nextCapacity, hcap0, hu, hb]
  have hcond : a.length + 1 ≤ a.capacity * 2 ∧ a.capacity * 2 ≤ maxU32 ∧
      (a.capacity * 2) * a.stride ≤ maxBytes := ⟨by omega, hu, hb⟩
  refine ⟨{ a with
      length := a.length + 1
      capacity := a.capacity * 2
      data := fun i => if i = a.length then v else a.data i }, ?_, rfl, rfl⟩
  simp [push, hnotlt, hnc, hcond]

/-! ## Checked slices and nested sub-slicing -/

theorem slice_traps_iff (a : CheckedArray α) (start stop : Nat) :
    slice a start stop = .error trapAssertionFailed ↔ start > stop ∨ stop > a.length := by
  unfold slice; split <;> simp <;> omega

theorem slice_valid {a : CheckedArray α} {start stop : Nat} {s : CheckedSlice}
    (hok : slice a start stop = .ok s) : SliceValid a s := by
  unfold slice at hok; split at hok
  · cases hok; simp only [SliceValid]; omega
  · cases hok

/-- Equivalence between `SliceValid` (`start + sliceLen ≤ length`) and the overflow-free
`ds_writer_write_slice` runtime guard (`start ≤ length ∧ sliceLen ≤ length - start`). -/
theorem sliceValid_iff_start_len (a : CheckedArray α) (s : CheckedSlice) :
    SliceValid a s ↔ s.start ≤ a.length ∧ s.sliceLen ≤ a.length - s.start := by
  unfold SliceValid; omega

theorem sliceGet_traps_iff {a : CheckedArray α} {s : CheckedSlice}
    (hs : SliceValid a s) (i : Nat) :
    sliceGet a s i = .error trapAssertionFailed ↔ s.sliceLen ≤ i := by
  unfold SliceValid at hs; unfold sliceGet; split
  · rename_i hi
    have hlt : s.start + i < a.length := by omega
    simp [get, hlt]; omega
  · simp; omega

theorem sliceGet_in_bounds {a : CheckedArray α} {s : CheckedSlice} {i : Nat}
    (hs : SliceValid a s) (hi : i < s.sliceLen) :
    s.start ≤ s.start + i ∧ s.start + i < s.start + s.sliceLen ∧
      s.start + s.sliceLen ≤ a.length := by
  unfold SliceValid at hs; omega

theorem sliceGet_eq_get {a : CheckedArray α} {s : CheckedSlice} {i : Nat}
    (hi : i < s.sliceLen) :
    sliceGet a s i = get a (s.start + i) := by
  simp [sliceGet, hi]

theorem sliceGet_byte_bounds {a : CheckedArray α} {s : CheckedSlice} {i : Nat}
    (hv : Valid a) (hs : SliceValid a s) (hi : i < s.sliceLen) :
    (s.start + i) * a.stride + a.stride ≤ a.length * a.stride ∧
      a.length * a.stride ≤ a.capacity * a.stride ∧
      a.capacity * a.stride ≤ maxBytes ∧
      (s.start + i) * a.stride + a.stride < 2 ^ 64 := by
  unfold SliceValid at hs
  exact index_byte_bounds hv (by omega)

theorem subslice_traps_iff (s : CheckedSlice) (a b : Nat) :
    subslice s a b = .error trapAssertionFailed ↔ a > b ∨ b > s.sliceLen := by
  unfold subslice; split <;> simp <;> omega

theorem subslice_preserves_valid {arr : CheckedArray α} {s s' : CheckedSlice} {a b : Nat}
    (hs : SliceValid arr s) (hok : subslice s a b = .ok s') : SliceValid arr s' := by
  unfold subslice at hok; split at hok
  · cases hok; simp only [SliceValid] at hs ⊢; omega
  · cases hok

theorem subslice_compose {s s1 s2 : CheckedSlice} {a b c d : Nat}
    (h1 : subslice s a b = .ok s1) (h2 : subslice s1 c d = .ok s2) :
    s2 = ⟨s.start + a + c, d - c⟩ := by
  unfold subslice at h1 h2; split at h1
  · cases h1; split at h2
    · cases h2; rfl
    · cases h2
  · cases h1

theorem subslice_compose_sliceGet {arr : CheckedArray α} {s s1 s2 : CheckedSlice}
    {a b c d i : Nat}
    (h1 : subslice s a b = .ok s1) (h2 : subslice s1 c d = .ok s2) (hi : i < s2.sliceLen) :
    sliceGet arr s2 i = get arr (s.start + a + c + i) := by
  rw [subslice_compose h1 h2] at hi ⊢
  simp [sliceGet, hi]

/-! ## Element byte-span disjointness -/

theorem distinct_indices_disjoint_spans {stride i j : Nat} (hne : i ≠ j) :
    (i + 1) * stride ≤ j * stride ∨ (j + 1) * stride ≤ i * stride := by
  rcases Nat.lt_or_gt_of_ne hne with hij | hji
  · exact Or.inl (Nat.mul_le_mul_right stride hij)
  · exact Or.inr (Nat.mul_le_mul_right stride hji)

theorem distinct_indices_disjoint_bytes {stride i j : Nat} (hne : i ≠ j) (b : Nat) :
    ¬(inByteSpan stride i b ∧ inByteSpan stride j b) := by
  intro ⟨hi, hj⟩
  rcases distinct_indices_disjoint_spans (stride := stride) hne with h | h <;>
    unfold inByteSpan at hi hj <;> omega

theorem slice_distinct_indices_disjoint_bytes {a : CheckedArray α} {s : CheckedSlice} {i j : Nat}
    (hne : i ≠ j) (b : Nat) :
    ¬(inByteSpan a.stride (s.start + i) b ∧ inByteSpan a.stride (s.start + j) b) :=
  distinct_indices_disjoint_bytes (by omega) b

end Dewdrop.CheckedArrays

#audit_dewdrop_proofs Dewdrop.CheckedArrays
