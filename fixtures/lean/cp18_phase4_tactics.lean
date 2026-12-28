-- Phase 4 End-to-End Fixture:
-- Proof-term-generating CIC tactic engine (`cic_kernel.dew`-verified!) + `conv` + combinators
-- seamlessly coexisting with K_CORE `omega` / `ac_rfl`.

universe u

-- 1. `intro` / `intros` / `assumption` / `exact`
theorem imp_comp_tac {P Q R : Prop} : (P → Q) → (Q → R) → P → R := by
  intro f g hp
  exact g (f hp)

-- 2. `constructor` + focus bullets `·` + `<;>` combinator
theorem and_comm_tac {P Q : Prop} (h : P ∧ Q) : Q ∧ P := by
  constructor
  · exact And.right h
  · exact And.left h

theorem and_diag_tac {P : Prop} (h : P) : P ∧ P := by
  constructor <;> assumption

-- 3. `cases` on `Or` + `left` / `right`
theorem or_comm_tac {P Q : Prop} (h : P ∨ Q) : Q ∨ P := by
  cases h
  · right; assumption
  · left; assumption

-- 4. `contradiction` & `exfalso`
theorem contra_tac {P Q : Prop} (hp : P) (hnp : ¬ P) : Q := by
  contradiction

theorem exfalso_tac {Q : Prop} (hf : False) : Q := by
  exfalso
  exact hf

-- 5. `exists` / `use`
theorem exists_nat_tac : ∃ n : Nat, n = 0 := by
  exists 0
  rfl

-- 6. `apply`
theorem apply_mp_tac {P Q : Prop} (f : P → Q) (hp : P) : Q := by
  apply f
  exact hp

-- 7. `funext` (kernel-verified via `Quot.sound` + `Quot.lift`!)
theorem funext_id_tac : (fun x : Nat => x + 0) = (fun x : Nat => x) := by
  funext x
  rfl

-- 8. `congr` (via `congrArg`)
theorem congr_succ_tac {a b : Nat} (h : a = b) : Nat.succ a = Nat.succ b := by
  congr
  exact h

-- 9. `rw [h]`, `rw [← h]`, `subst h` (via kernel-verified `Eq.subst`!)
theorem rw_symm_tac {α : Type u} {a b : α} (h : a = b) : b = a := by
  rw [h]
  rfl

theorem rw_rev_tac {α : Type u} {a b : α} (h : a = b) : a = b := by
  rw [← h]
  rfl

theorem subst_trans_tac {α : Type u} {a b c : α} (h1 : a = b) (h2 : b = c) : a = c := by
  subst h1
  exact h2

-- 10. `conv => lhs; rw [h]` and `conv => rhs; rw [← h]`
theorem conv_lhs_tac {α : Type u} {a b : α} (f : α → α) (h : a = b) : f a = f b := by
  conv => lhs; rw [h]
  rfl

-- 11. `cases` on `Bool` (`Bool.rec`) & `induction` on `Nat` (`Nat.rec`)
def flipBool (b : Bool) : Bool :=
  match b with
  | .false => .true
  | .true => .false

theorem flipBool_inv_tac (b : Bool) : flipBool (flipBool b) = b := by
  cases b
  · rfl
  · rfl

theorem nat_add_zero_ind (n : Nat) : n + 0 = n := by
  induction n
  · rfl
  · rfl

-- 12. `have` (with nested `by`), `show`, `change`, `dsimp`, `revert`, `specialize`, `try`, `first`
theorem nested_have_tac {P Q : Prop} (f : P → Q) (hp : P) : Q := by
  have hq : Q := by
    exact f hp
  try rfl
  first | rfl | exact hq

theorem revert_intro_tac {P : Prop} (hp : P) : P := by
  revert hp
  intro h
  show P
  change P
  dsimp
  exact h

theorem specialize_tac {α : Type u} {P : α → Prop} (h : ∀ x : α, P x) (a : α) : P a := by
  specialize h a
  exact h

-- 13. Seamless coexistence with K_CORE `ac_rfl` & `omega`!
theorem kcore_ac_rfl_tac (a b c : Nat) : (a + b) + c = a + (b + c) := by
  ac_rfl

theorem kcore_omega_tac (x : Nat) (h : x < 10) : x + 1 ≤ 10 := by
  omega
