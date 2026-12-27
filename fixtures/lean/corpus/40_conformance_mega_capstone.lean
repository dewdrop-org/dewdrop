-- Corpus 40: Full Lean 4 Conformance Mega-Capstone (Waves 1–12 End-to-End)

namespace CapNs
def capBase : UInt64 := 40
def capHidden : UInt64 := 999
end CapNs

open scoped CapNs
open CapNs (hiding capHidden)

universe u

-- 1. Universe-polymorphic wrapper + typeclass synthesis
class CapWeight (α : Type) where
  weight : α → Nat

instance : CapWeight Nat where
  weight n := n

elab "cap_solve_weight" : tactic => do
  let inst ← synthInstance (CapWeight Nat)
  try throwError "retry" catch _ => closeMainGoal inst

theorem cap_weight_inst : CapWeight Nat := by
  cap_solve_weight

-- 2. Classical + intuitionistic + Peano + List + calc + induction generalizing
theorem cap_peirce (P Q : Prop) : ((P → Q) → P) → P := by
  tauto

theorem cap_pa3 (n : Nat) : 0 = Nat.succ n → False := by
  nofun

theorem cap_pa4 (a b : Nat) (h : Nat.succ a = Nat.succ b) : a = b := by
  injection h with hab
  exact hab

theorem cap_list_disjoint (a : Nat) (xs : List Nat)
    (h : @Eq (List Nat) List.nil (List.cons a xs)) : False := by
  nomatch h

theorem cap_obtain_exists (P : Nat → Prop) (h : Exists P) : Exists P := by
  obtain ⟨w, hw⟩ := h
  exists w
  exact hw

theorem cap_calc_chain (a b c : Nat) (h1 : a = b) (h2 : b = c) : a = c := by
  calc a = b := h1
    _ = c := h2

theorem cap_rwa_step (a b c : Nat) (P : Nat → Prop)
    (h1 : a = b) (h2 : b = c) (hc : P c) : P a := by
  have hac : a = c := cap_calc_chain a b c h1 h2
  rwa [hac]

theorem cap_ind_gen (n m : Nat) : Nat.add n 0 = n := by
  induction n generalizing m
  · intro m0; rfl
  · intro m1; rfl

-- 3. Commands: `#check_failure`, `#guard_msgs`, `#guard`
#check_failure (Nat.succ Bool.true)
#guard_msgs in #check CapWeight
#guard_msgs in #guard Nat.add 21 21 == 42

-- 4. Native executable `do` + `let rec` + `try`/`catch`
def capCompute : IO UInt64 := do
  let rec tri (n : UInt64) : UInt64 :=
    if n == 0 then 0 else n + tri (n - 1)
  let mut v : UInt64 := capBase
  let mut caught : UInt64 := 0
  try
    if v == 40 then
      throw 2
    caught := 999
  catch e =>
    caught := e
  -- 40 + 2 + tri(5)=15 -> 57
  return v + caught + tri 5

def main : IO UInt32 := do
  let r ← capCompute
  if r == 57 then
    return 0
  else
    return 1
