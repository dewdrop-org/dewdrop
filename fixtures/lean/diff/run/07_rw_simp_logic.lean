-- Positive diff fixture: rw, simp, and intuitionistic logic tactics.

theorem and_swap (P Q : Prop) (h : P ∧ Q) : Q ∧ P := by
  cases h with
  | intro hp hq => exact And.intro hq hp

theorem rw_chain (a b c : Nat) (h1 : a = b) (h2 : b = c) : a = c := by
  rw [h1, h2]

theorem simp_nat_zero (n : Nat) : n + 0 = n := by
  simp
