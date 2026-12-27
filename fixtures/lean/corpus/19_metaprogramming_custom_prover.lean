-- Corpus 19: Hygienic Macros, Multi-Arm `macro_rules`, and Custom `MetaM`/`TacticM` Provers
-- Every synthesized proof term is verified end-to-end by `cic_kernel.dew`.

macro "sq_nat" x:term : term => `(Nat.mul $x $x)
macro "auto_eq" : tactic => `(tactic| rfl)
macro "split_and_close" : tactic => `(tactic| constructor <;> assumption)

macro_rules
  | `(tactic| quick_solve) => `(tactic| rfl)
  | `(tactic| quick_solve) => `(tactic| assumption)
  | `(tactic| quick_solve) => `(tactic| trivial)

elab "meta_check_eq" a:term, b:term : tactic => do
  let _g ← getMainTarget
  if ← isDefEq $a $b then evalTactic (← `(tactic| rfl)) else throwError "terms not defeq"

elab "meta_refl_for" a:term : tactic => do
  let ty ← inferType $a
  let pf ← mkAppM ``Eq.refl #[ty, $a]
  closeMainGoal pf

theorem corpus_macro_sq : sq_nat 9 = 81 := by
  auto_eq

theorem corpus_macro_split (P Q : Prop) (hp : P) (hq : Q) : P ∧ Q := by
  split_and_close

theorem corpus_macro_rules_branch1 (n : Nat) : Nat.add n 0 = n := by
  quick_solve

theorem corpus_macro_rules_branch2 (P : Prop) (h : P) : P := by
  quick_solve

theorem corpus_macro_rules_branch3 : True := by
  quick_solve

theorem corpus_elab_defeq : Nat.mul 4 5 = 20 := by
  meta_check_eq (Nat.mul 4 5), 20

theorem corpus_elab_mkappm (n : Nat) : n = n := by
  meta_refl_for n

#check corpus_elab_mkappm
#print axioms corpus_elab_mkappm
#guard Nat.mul 9 9 == 81
