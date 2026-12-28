-- Corpus 15: Sorting & Quicksort Partition Invariants over `Seq`/`Array`
-- Verifies partition cursor safety, subarray length decomposition, and element push/set preservation.

theorem partition_split_sizes (lo p hi : Nat) (h1 : lo ≤ p) (h2 : p < hi) :
    (p - lo) + 1 + (hi - (p + 1)) = hi - lo := by
  omega

theorem partition_both_sides_smaller (lo p hi : Nat) (h1 : lo ≤ p) (h2 : p < hi) :
    (p - lo) < hi - lo ∧ (hi - (p + 1)) < hi - lo := by
  omega

theorem insertion_sort_shift_bounds (i j n : Nat) (hi : i < n) (hj : j ≤ i) (hjpos : j > 0) :
    j - 1 < n ∧ j < n ∧ j - 1 < j := by
  omega

theorem seq_push_preserves_prefix (a : Array Nat) (v : Nat) (i : Nat) (h : i < Seq.len a) :
    Seq.get (Seq.push a v) i = Seq.get a i := by
  simp

theorem seq_push_sets_tail (a : Array Nat) (v : Nat) :
    Seq.get (Seq.push a v) (Seq.len a) = v := by
  simp

theorem seq_push_three_len (a : Array Nat) (x y z : Nat) :
    Seq.len (Seq.push (Seq.push (Seq.push a x) y) z) = Seq.len a + 3 := by
  have h1 : Seq.len (Seq.push (Seq.push (Seq.push a x) y) z) = Seq.len (Seq.push (Seq.push a x) y) + 1 := by simp
  have h2 : Seq.len (Seq.push (Seq.push a x) y) = Seq.len (Seq.push a x) + 1 := by simp
  have h3 : Seq.len (Seq.push a x) = Seq.len a + 1 := by simp
  omega
