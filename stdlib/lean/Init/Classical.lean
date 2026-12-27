-- Lean 4 `Init.Classical` — Classical logic & choice theorems checked by `cic_kernel.dew`.

theorem Init.Classical.em (p : Prop) : p ∨ ¬p :=
  Classical.em p

theorem Init.Classical.byContradiction {p : Prop} (h : ¬p → False) : p :=
  Classical.byContradiction h

theorem Init.Classical.not_not (p : Prop) : ¬¬p → p := by
  tauto

theorem Init.Classical.peirce (p q : Prop) : ((p → q) → p) → p := by
  tauto

theorem Init.Classical.contrapose (p q : Prop) (h : ¬q → ¬p) : p → q := by
  contrapose
  exact h

theorem Init.Classical.not_and_iff (p q : Prop) (h : ¬(p ∧ q)) : ¬p ∨ ¬q := by
  by_cases hp : p
  · right; intro hq; exact h (And.intro hp hq)
  · left; exact hp

theorem Init.Classical.choice_id {α : Type} (h : Nonempty α) : Nonempty α :=
  h
