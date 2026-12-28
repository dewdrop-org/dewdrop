-- Phase 1 Real CIC Kernel & Dependent Elaboration Fixture
-- Every declaration below is elaborated into hash-consed de Bruijn CIC terms
-- and verified end-to-end by `self_host/20_midend/cic_kernel.dew`!

universe u

-- 1. Transparent type-level `abbrev` unfolded in WHNF
abbrev Endo (α : Type u) : Type u := α → α
abbrev MyNot (P : Prop) : Prop := P → False

theorem endo_id (α : Type u) : Endo α :=
  fun x => x

theorem my_not_intro (P Q : Prop) (f : P → Q) (hnq : MyNot Q) : MyNot P :=
  fun hp => hnq (f hp)

-- 2. Computable `Nat` WHNF ι-reduction (`Nat.add`, `Nat.mul`, `Nat.sub`) via `rfl`
theorem nat_add_rfl : (2 : Nat) + 2 = 4 := rfl
theorem nat_mul_rfl : (2 : Nat) * 3 = 6 := rfl
theorem nat_sub_rfl : (5 : Nat) - 2 = 3 := rfl
theorem nat_add_zero_rfl (n : Nat) : n + 0 = n := rfl

-- 3. Dependent equality elimination (`Eq.rec`, `Eq.symm`, `Eq.trans`, `congrArg`, `@Eq.refl`)
theorem my_eq_symm {α : Type u} {a b : α} (h : Eq a b) : Eq b a :=
  Eq.rec (motive := fun x _ => Eq x a) (Eq.refl a) h

theorem my_eq_trans {α : Type u} {a b c : α} (h1 : a = b) (h2 : b = c) : a = c :=
  Eq.trans h1 h2

theorem my_congr_succ (a b : Nat) (h : a = b) : Nat.succ a = Nat.succ b :=
  congrArg Nat.succ h

theorem explicit_refl_check : Eq 5 5 :=
  @Eq.refl Nat 5

-- 4. Higher-order constructive logic (`And`, `Or`, `False.elim`, `Iff`, `Exists`)
theorem and_swap_term (P Q : Prop) (h : P ∧ Q) : Q ∧ P :=
  And.intro (And.right h) (And.left h)

theorem or_swap_term (P Q : Prop) (h : P ∨ Q) : Q ∨ P :=
  Or.elim h (fun hp => Or.inr hp) (fun hq => Or.inl hq)

theorem ex_falso_term (P : Prop) (hf : False) : P :=
  False.elim hf

theorem iff_symm_term (P Q : Prop) (h : P ↔ Q) : Q ↔ P :=
  Iff.intro (Iff.mpr h) (Iff.mp h)

theorem exists_zero_eq : ∃ n : Nat, n = 0 :=
  Exists.intro 0 rfl

-- 5. Dependent indexed inductive families (`Even`, `Vec`) checked by `cic_kernel`
inductive Even : Nat → Prop where
  | zero : Even 0
  | step : {n : Nat} → Even n → Even (n + 2)

theorem even_six : Even 6 :=
  Even.step (Even.step (Even.step Even.zero))

inductive Vec (α : Type u) : Nat → Type u where
  | nil : Vec α 0
  | cons : {n : Nat} → α → Vec α n → Vec α (n + 1)

theorem vec_two_nat : Vec Nat 2 :=
  Vec.cons 10 (Vec.cons 20 Vec.nil)

-- 6. Custom `structure` + `CIC_PROJ` definitional reduction (`s.field`, `s.1`, `s.2`)
structure Pair2 where
  fst : Nat
  snd : Nat

theorem pair_fst_rfl : (Pair2.mk 7 9).fst = 7 := rfl
theorem pair_snd_rfl (a b : Nat) : (Pair2.mk a b).2 = b := rfl
theorem pair_proj_fn (p : Pair2) : Pair2.fst p = p.1 := rfl

-- 7. `let` expression ζ-reduction in CIC proof terms
theorem let_zeta_rfl : (2 : Nat) + 2 = 4 :=
  let four : Nat := 2 + 2
  Eq.refl four
