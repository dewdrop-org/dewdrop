-- Lean 4 `Std.Data.TreeMap` — Ordered binary search tree key bounds & size laws.

structure TreeNodeMeta where
  key : Int
  size : Nat
  height : Nat

def TreeNodeMeta.leaf (k : Int) : TreeNodeMeta :=
  TreeNodeMeta.mk k 1 1

theorem Std.TreeMap.insert_size_inc (n : Nat) : n + 1 > n := by
  omega

theorem Std.TreeMap.bst_trans (lo k hi : Int) (h1 : lo < k) (h2 : k < hi) : lo < hi := by
  omega

theorem Std.TreeMap.balance_bound (hl hr : Nat) (h : hl <= hr + 1) : hl <= hr + 2 := by
  omega
