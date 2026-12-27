-- Corpus 13: Binary Search Overflow-Safe Midpoint & Termination Invariants
-- Verifies safe midpoint bounds, strict interval narrowing, and loop termination.

theorem midpoint_in_bounds (lo hi : Nat) (h : lo < hi) :
    lo ≤ lo + (hi - lo) / 2 ∧ lo + (hi - lo) / 2 < hi := by
  omega

theorem midpoint_left_shrinks (lo hi : Nat) (h : lo < hi) :
    (lo + (hi - lo) / 2) - lo < hi - lo := by
  omega

theorem midpoint_right_shrinks (lo hi : Nat) (h : lo < hi) :
    hi - (lo + (hi - lo) / 2 + 1) < hi - lo := by
  omega

theorem midpoint_no_u64_overflow (lo hi : Nat) (h1 : lo ≤ hi) (h2 : hi ≤ 4294967295) :
    lo + (hi - lo) / 2 ≤ 4294967295 := by
  omega

theorem binary_search_loop_step (lo hi len : Nat) (hlo : lo < hi) (hhi : hi ≤ len) :
    let mid := lo + (hi - lo) / 2
    mid < len ∧ (mid - lo < hi - lo) ∧ (hi - (mid + 1) < hi - lo) := by
  omega
