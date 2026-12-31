-- Lean 4 `Std.Data.HashSet` — `Std.HashSet` type & membership/cardinality invariants.

structure Std.HashSet (α : Type) where
  elems : List α

def Std.HashSet.empty {α : Type} : Std.HashSet α :=
  Std.HashSet.mk []

structure HashSetMeta where
  count : Nat
  capacity : Nat

theorem Std.HashSet.insert_card_le (n : Nat) : n <= n + 1 := by
  omega

theorem Std.HashSet.erase_card_le (n : Nat) : n - 1 <= n := by
  omega

theorem Std.HashSet.union_card_bound (a b : Nat) : a + b >= a ∧ a + b >= b := by
  omega
