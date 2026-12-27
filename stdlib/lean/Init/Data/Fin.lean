-- Lean 4 `Init.Data.Fin` — Bounded index `Fin n` arithmetic & projection lemmas.

theorem Init.Fin.val_lt_bound (v n : Nat) (h : v < n) : v + 1 <= n := by
  omega

theorem Init.Fin.succ_bound (v n : Nat) (h : v < n) : v + 1 < n + 1 := by
  omega

theorem Init.Fin.cast_le_bound (v n m : Nat) (h1 : v < n) (h2 : n <= m) : v < m := by
  omega

theorem Init.Fin.zero_lt_succ (n : Nat) : 0 < n + 1 := by
  omega

theorem Init.Fin.fin_val_mk (n : Nat) (i : Nat) (h : i < n) :
    Fin.val (Fin.mk i h) = i := rfl
