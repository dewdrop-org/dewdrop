-- Corpus 44: `Qq` Typed Quotations, `declare_syntax_cat`, `syntax`, `macro_rules` & `isForall`/`isApp`

declare_syntax_cat c44_cat
syntax "c44_magic" : tactic
macro_rules
  | `(tactic| c44_magic) => `(tactic| first | rfl | assumption | aesop)

elab "c44_qq_auto" : tactic => do
  let g ← getMainTarget
  if ← isForall g then evalTactic (← `(tactic| aesop)) else closeMainGoal (q(rfl))

theorem c44_magic_rfl (n : Nat) : n = n := by
  c44_magic

theorem c44_magic_tauto (P Q R : Prop) : (P → Q) → (Q → R) → (P → R) := by
  c44_magic

theorem c44_qq_rfl : Nat.add 10 32 = 42 := by
  c44_qq_auto

theorem c44_qq_imp (P Q : Prop) : (P ∧ Q) → (Q ∧ P) := by
  c44_qq_auto
