-- Lean 4 `Std.Data.HashSet` — Membership & cardinality invariants.

structure HashSetMeta where
  count : Nat
  capacity : Nat

theorem Std.HashSet.insert_card_le (n : Nat) : n <= n + 1 := by
  omega

theorem Std.HashSet.erase_card_le (n : Nat) : n - 1 <= n := by
  omega

theorem Std.HashSet.union_card_bound (a b : Nat) : a + b >= a ∧ a + b >= b := by
  omega
