-- Phase 5 Fixture: Hygienic Syntax/Macros, MetaM/TacticM/Elab Evaluator, and Lean 4 Commands
-- Every macro and `elab` tactic produces real CIC terms checked by `cic_kernel.dew`.

-- 1. Syntax categories & syntax declarations
declare_syntax_cat my_expr
syntax "my_id" term : term

-- 2. Local notation & hygienic term macros (executable DewIR + CIC!)
local notation "dbl" x => (x + x)
macro "triple" x:term : term => `($x + $x + $x)
macro x:term " ⊞ " y:term : term => `($x + $y + 1)

-- 3. Tactic macros with `$arg` antiquotation
macro "my_rfl" : tactic => `(tactic| rfl)
macro "my_exact" t:term : tactic => `(tactic| exact $t)
macro "intro_and_exact" : tactic => `(tactic| intro h; exact h)

-- 4. Multi-arm `macro_rules` with backtracking
macro_rules
  | `(tactic| smart_close) => `(tactic| rfl)
  | `(tactic| smart_close) => `(tactic| assumption)
  | `(tactic| smart_close) => `(tactic| trivial)

-- 5. `elab` tactic using `MetaM`/`TacticM` primitives (`getMainTarget`, `isDefEq`, `evalTactic`, `closeMainGoal`, `mkAppM`)
elab "elab_rfl" : tactic => do
  let g ← getMainTarget
  logInfo "running elab_rfl"
  evalTactic (← `(tactic| rfl))

elab "elab_assign_eq" a:term : tactic => do
  let ty ← inferType $a
  let pf ← mkAppM ``Eq.refl #[ty, $a]
  closeMainGoal pf

elab "elab_check_defeq" a:term, b:term : tactic => do
  if ← isDefEq $a $b then evalTactic (← `(tactic| rfl)) else throwError "not defeq"

-- 6. Term elaborator
elab "elab_forty_two" : term => do
  return 42

-- 7. Exported namespace symbol
namespace Phase5Helper
def bump (x : UInt64) : UInt64 := x + 1
end Phase5Helper
export Phase5Helper (bump)

-- Theorems proved using custom macros, `macro_rules`, and `elab` tactics (all kernel-verified!)
theorem t_macro_rfl (n : Nat) : n = n := by
  my_rfl

theorem t_macro_exact (P : Prop) (h : P) : P := by
  my_exact h

theorem t_macro_seq (P : Prop) : P → P := by
  intro_and_exact

theorem t_macro_rules_1 (n : Nat) : n = n := by
  smart_close

theorem t_macro_rules_2 (P : Prop) (h : P) : P := by
  smart_close

theorem t_macro_rules_3 : True := by
  smart_close

theorem t_elab_rfl (n : Nat) : Nat.add n 0 = n := by
  elab_rfl

theorem t_elab_assign (n : Nat) : n = n := by
  elab_assign_eq n

theorem t_elab_defeq : Nat.add 2 3 = 5 := by
  elab_check_defeq (Nat.add 2 3), 5

theorem t_term_macro_cic : triple 4 = 12 := by
  rfl

theorem t_term_elab_cic : elab_forty_two = 42 := by
  rfl

-- 8. Kernel-checked commands (`#check`, `#print`, `#print axioms`, `#reduce`, `#guard`)
#check t_elab_assign
#check Nat.add 2 3
#print t_macro_rfl
#print axioms t_elab_rfl
#reduce Nat.add 3 4
#guard Nat.add 2 3 == 5
#guard Nat.add 2 2 != 5
#guard true

-- 9. Executable verification using hygienic term macros & exported helper
def run_macros (x : UInt64) : UInt64 :=
  let a : UInt64 := dbl x
  let b : UInt64 := triple x
  let c : UInt64 := a ⊞ b
  bump c

def main : IO UInt32 := do
  -- x = 5: a = 10, b = 15, c = 10 + 15 + 1 = 26, bump c = 27
  let r := run_macros 5
  if r == 27 then
    return 0
  else
    return 1
