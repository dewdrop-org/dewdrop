-- Wave 11: Extensible Syntax, MetaM/TacticM, Mathlib CIC Tactics & Full Commands

-- 1. `open scoped` and `open Ns (hiding ...)`
namespace Wave11Ns
def secretVal : Nat := 7
def pubVal : Nat := 42
end Wave11Ns

open scoped Wave11Ns
open Wave11Ns (hiding secretVal)

-- 2. Kernel-verified `tauto` (intuitionistic + classical: LEM, DNE, Peirce's law)
theorem tauto_and_comm (P Q : Prop) : And P Q -> And Q P := by
  tauto

theorem tauto_or_comm (P Q : Prop) : Or P Q -> Or Q P := by
  tauto

theorem tauto_iff_symm (P Q : Prop) : Iff P Q -> Iff Q P := by
  tauto

theorem tauto_lem (P : Prop) : Or P (Not P) := by
  tauto

theorem tauto_dne (P : Prop) : Not (Not P) -> P := by
  tauto

theorem tauto_peirce (P Q : Prop) : ((P -> Q) -> P) -> P := by
  tauto

-- 3. `by_contra` and `by_cases` (backed by tracked `Classical.byContradiction` / `Classical.em`)
theorem by_contra_dne (P : Prop) (h : Not (Not P)) : P := by
  by_contra hnp
  exact h hnp

theorem by_cases_em (P : Prop) : Or P (Not P) := by
  by_cases hp : P
  · left; exact hp
  · right; exact hp

-- 4. `rcases` and `obtain` on `And`, `Exists`, `Or`
theorem rcases_and (P Q : Prop) (h : And P Q) : And Q P := by
  rcases h with ⟨hp, hq⟩
  constructor
  · exact hq
  · exact hp

theorem obtain_exists (p q : Nat -> Prop) (h : Exists p) (hf : forall x : Nat, p x -> q x) : Exists q := by
  obtain ⟨w, hw⟩ := h
  exists w
  exact hf w hw

theorem rcases_or (P Q R : Prop) (h : Or P Q) (f1 : P -> R) (f2 : Q -> R) : R := by
  rcases h with hp | hq
  · exact f1 hp
  · exact f2 hq

-- 5. Pure zero-axiom `nofun` and `nomatch` on empty types & disjoint constructors
theorem nofun_false (P : Prop) : False -> P := by
  nofun

theorem nofun_zero_eq_succ (n : Nat) : 0 = Nat.succ n -> False := by
  nofun

theorem nomatch_bool (P : Prop) (h : Bool.true = Bool.false) : P := by
  nomatch h

theorem nomatch_option (a : Nat) (h : @Eq (Option Nat) Option.none (Option.some a)) : False := by
  nomatch h

theorem nomatch_list (a : Nat) (xs : List Nat) (h : @Eq (List Nat) List.nil (List.cons a xs)) : False := by
  nomatch h

-- 6. Pure zero-axiom `injection` via `congrArg`
theorem inj_nat_succ (a b : Nat) (h : Nat.succ a = Nat.succ b) : a = b := by
  injection h with hab
  exact hab

theorem inj_opt_some (a b : Nat) (h : Option.some a = Option.some b) : a = b := by
  injection h with hab
  exact hab

theorem inj_list_cons (h1 h2 : Nat) (t1 t2 : List Nat)
    (h : List.cons h1 t1 = List.cons h2 t2) : And (h1 = h2) (t1 = t2) := by
  injection h with hh ht
  constructor
  · exact hh
  · exact ht

-- 7. `rwa` (rewrite + immediate assumption/rfl)
theorem rwa_demo (a b : Nat) (P : Nat -> Prop) (hab : a = b) (hb : P b) : P a := by
  rwa [hab]

-- 8. Multi-step `calc` equality chain (kernel-verified `Eq.trans`)
theorem calc_eq_chain (a b c d : Nat) (h1 : a = b) (h2 : b = c) (h3 : c = d) : a = d := by
  calc a = b := h1
    _ = c := h2
    _ = d := by exact h3

-- 9. `induction ... generalizing` + `List` & `Option` induction
theorem ind_nat_gen (n m : Nat) : Nat.add n 0 = n := by
  induction n generalizing m
  · intro m0; rfl
  · intro m1; rfl

theorem ind_list_refl (xs : List Nat) : xs = xs := by
  induction xs
  · rfl
  · rfl

theorem ind_opt_refl (o : Option Nat) : o = o := by
  induction o
  · rfl
  · rfl

-- 10. MetaM / TacticM: `synthInstance`, `instantiateMVars`, `isProp`, `try ... catch`
class MyUnit (α : Type) where
  uval : α

instance : MyUnit Nat where
  uval := 11

elab "solve_myunit" : tactic => do
  let inst ← synthInstance (MyUnit Nat)
  let inst2 ← instantiateMVars inst
  try throwError "fail first" catch _ => closeMainGoal inst2

elab "check_is_prop_close" : tactic => do
  let g ← getMainTarget
  if ← isProp g then evalTactic (← `(tactic| rfl)) else throwError "not prop"

theorem meta_synth_and_try : MyUnit Nat := by
  solve_myunit

theorem meta_is_prop : 5 = 5 := by
  check_is_prop_close

-- 11. Commands: `#check_failure` and `#guard_msgs`
#check_failure (Nat.succ Bool.true)
#guard_msgs in #check Nat.zero
#guard_msgs in #guard 2 + 3 == 5

def main : IO Unit := do
  IO.println (pubVal + 0)
