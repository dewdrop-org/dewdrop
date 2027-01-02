-- Compatibility baseline (COMPAT_GAP): core Lean 4 subst_vars tactic.

theorem use_subst_vars (a b c : Nat) (h1 : a = b) (h2 : b = c) : a = c := by
  subst_vars
  rfl
