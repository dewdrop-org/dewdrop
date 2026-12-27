-- Corpus 20: Multi-Step `conv`, Forward/Reverse `rw`, `subst`, `congr`, and Combinator Chains
-- Exercises targeted subterm rewriting, `<;>`, `try`, `first`, and `all_goals` in `cic_kernel.dew`.

theorem conv_lhs_only (a b : Nat) (h : a = b) : Nat.add a a = Nat.add b b := by
  conv => lhs; rw [h]
  rfl

theorem conv_rhs_only (a b : Nat) (h : a = b) : Nat.add a b = Nat.add a a := by
  conv => rhs; rw [h]
  conv => lhs; rw [h]
  rfl

theorem rw_chain_forward_rev (a b c d : Nat) (h1 : a = b) (h2 : c = b) (h3 : c = d) : a = d := by
  rw [h1]
  rw [← h2]
  rw [h3]
  rfl

theorem subst_and_congr (f : Nat → Nat) (a b : Nat) (h : a = b) : f (f a) = f (f b) := by
  congr
  congr
  exact h

theorem combinator_seq_pair (P Q R : Prop) (hp : P) (hq : Q) (hr : R) : (P ∧ Q) ∧ R := by
  constructor
  · constructor <;> assumption
  · exact hr

theorem combinator_try_first (P Q : Prop) (hq : Q) : P ∨ Q := by
  right
  first | rfl | assumption

#print axioms rw_chain_forward_rev
#print axioms conv_lhs_only
