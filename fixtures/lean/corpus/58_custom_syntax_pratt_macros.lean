-- Corpus 58: Custom Notations, `declare_syntax_cat`, `syntax`, `macro` & `#guard`

def c58Mix (a b : UInt64) : UInt64 := (a ^^^ b) + 1
infixl:65 " ⊠ " => c58Mix

theorem c58_mix_comm (a b : UInt64) : (a ⊠ b) = (b ⊠ a) := by
  bv_decide

declare_syntax_cat c58_expr
syntax "c58_solve" : tactic
macro "c58_solve" : tactic => `(tactic| first | rfl | assumption | aesop)

theorem c58_macro_prop (P Q : Prop) : (P → Q) → (¬Q → ¬P) := by
  c58_solve

#guard Nat.add 19 23 == 42
#guard_msgs in #guard Nat.mul 7 6 == 42
#check_failure (Nat.succ Bool.true)
