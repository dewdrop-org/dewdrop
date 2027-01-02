-- Compatibility baseline (COMPAT_GAP): multi-index inductive relation with induction.

inductive Reach : Nat → Nat → Prop where
  | refl (n : Nat) : Reach n n
  | step {a b c : Nat} : Reach a b → b + 1 = c → Reach a c

theorem reach_mono {a b : Nat} (h : Reach a b) : a ≤ b := by
  induction h with
  | refl => exact Nat.le_refl _
  | step _ hstep ih => omega
