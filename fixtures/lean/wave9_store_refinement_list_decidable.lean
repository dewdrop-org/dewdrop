-- Wave 9 Regression Fixture:
-- Live-DAG proof compaction (`cic_compact_term`), `Option.bind`, `List.*` dot-methods,
-- `Decidable`/`DecidableEq`/`DecidablePred` & 8 builtin instances, 2-scrutinee dependent `match`,
-- equation-compiler `instance`, N-tuples `(a, b, c)`, tactic tuple `match` + multi-case `by decide`,
-- `unfold ... at h ⊢`, `cases q : expr with`, index-dependent `cases` hyp generalization,
-- untyped constructor binders `(k t)` / `{t u}` with section `variable` shadowing, and `s k = some x`.

namespace Wave9

-- 1. Section variable shadowing in inductive ctor binders + index-dependent `cases` + `unfold at` + `cases q :`
section StoreRefinement
variable {K V : Type}

inductive Refines (s t : K → Option V) : Prop where
  | mk (h : ∀ k x, s k = some x → t k = some x) : Refines s t

inductive Step (s : K → Option V) : (K → Option V) → Prop where
  | keep : Step s s
  | drop (k : K) (t : K → Option V) (h : ∀ j x, t j = some x → s j = some x) : Step s t

theorem step_refines {s t : K → Option V} (h : Step s t) : Refines t s := by
  cases h with
  | keep => exact Refines.mk (fun _ _ hx => hx)
  | drop k t ht => exact Refines.mk ht

theorem noSomeNone {a : V} : some a ≠ none := fun h =>
  Eq.subst (motive := fun o => match o with | none => False | some _ => True) h True.intro

def lookupBind (f : K → Option K) (g : K → Option V) (k : K) : Option V :=
  Option.bind (f k) g

theorem lookupBind_mono {f : K → Option K} {s t : K → Option V} {k : K} {x : V}
    (h : ∀ j y, s j = some y → t j = some y) (e : lookupBind f s k = some x) :
    lookupBind f t k = some x := by
  unfold lookupBind at e ⊢
  cases q : f k with
  | none =>
    rw [q] at e
    exact False.elim (noSomeNone e.symm)
  | some j =>
    rw [q] at e
    exact h j x e

end StoreRefinement

-- 2. Finite type `Z4`, bare ctors in `namespace Z4`, 2-scrutinee `match`, `DecidableEq Z4`
inductive Z4 | z0 | z1 | z2 | z3

namespace Z4
def succ : Z4 → Z4
  | z0 => z1 | z1 => z2 | z2 => z3 | z3 => z0
def add : Z4 → Z4 → Z4
  | z0, b => b | z1, b => succ b | z2, b => succ (succ b) | z3, b => succ (succ (succ b))
def neg : Z4 → Z4
  | z0 => z0 | z1 => z3 | z2 => z2 | z3 => z1
def eqP : Z4 → Z4 → Prop
  | z0, z0 => True | z0, z1 => False | z0, z2 => False | z0, z3 => False
  | z1, z0 => False | z1, z1 => True | z1, z2 => False | z1, z3 => False
  | z2, z0 => False | z2, z1 => False | z2, z2 => True | z2, z3 => False
  | z3, z0 => False | z3, z1 => False | z3, z2 => False | z3, z3 => True

theorem eqP_refl : ∀ a : Z4, eqP a a := by intro a; cases a <;> exact True.intro
theorem eqP_of_eq {a b : Z4} (h : a = b) : eqP a b :=
  Eq.subst (motive := fun x => eqP a x) h (eqP_refl a)

instance decEq : DecidableEq Z4 := fun a b =>
  match a, b with
  | z0, z0 => isTrue rfl | z1, z1 => isTrue rfl | z2, z2 => isTrue rfl | z3, z3 => isTrue rfl
  | z0, z1 => isFalse (fun h => eqP_of_eq h) | z0, z2 => isFalse (fun h => eqP_of_eq h)
  | z0, z3 => isFalse (fun h => eqP_of_eq h) | z1, z0 => isFalse (fun h => eqP_of_eq h)
  | z1, z2 => isFalse (fun h => eqP_of_eq h) | z1, z3 => isFalse (fun h => eqP_of_eq h)
  | z2, z0 => isFalse (fun h => eqP_of_eq h) | z2, z1 => isFalse (fun h => eqP_of_eq h)
  | z2, z3 => isFalse (fun h => eqP_of_eq h) | z3, z0 => isFalse (fun h => eqP_of_eq h)
  | z3, z1 => isFalse (fun h => eqP_of_eq h) | z3, z2 => isFalse (fun h => eqP_of_eq h)

def dbl (a : Z4) : Z4 := add a a
end Z4

-- 3. Equation-compiler `instance` with `[DecidablePred P]` + `List` dot-methods
def AnyP {α : Type} (P : α → Prop) : List α → Prop
  | [] => False
  | x :: xs => P x ∨ AnyP P xs

instance decAnyP {α : Type} (P : α → Prop) [DecidablePred P] : (l : List α) → Decidable (AnyP P l)
  | [] => isFalse (fun h => h)
  | x :: xs =>
    match inferInstanceAs (Decidable (P x)), decAnyP P xs with
    | isTrue h, _ => isTrue (Or.inl h)
    | isFalse _, isTrue h => isTrue (Or.inr h)
    | isFalse h1, isFalse h2 =>
      isFalse (fun h => match h with | Or.inl a => h1 a | Or.inr b => h2 b)

-- 4. N-tuple `Z4 × Z4 × Z4`, top-level `ESYM_CONST` `List.{map,flatMap,length}`, tactic tuple `match` + 64-case `by decide`
abbrev Vec3 := Z4 × Z4 × Z4

def baseOps : List (Vec3 → Vec3) :=
  [ fun v => v, fun v => (v.2.1, v.1, v.2.2) ]

def flipOps : List (Vec3 → Vec3) :=
  [ fun v => v, fun v => (Z4.neg v.1, Z4.neg v.2.1, v.2.2) ]

def compOps : List (Vec3 → Vec3) :=
  baseOps.flatMap (fun f => flipOps.map (fun g => fun v => g (f v)))

theorem list_methods_check : baseOps.length = 2 ∧ flipOps.length = 2 ∧ compOps.length = 4 := by
  exact ⟨rfl, rfl, rfl⟩

def swap12 (v : Vec3) : Vec3 := (v.2.1, v.1, v.2.2)

theorem swap12_involutive : ∀ v : Vec3, swap12 (swap12 v) = v := by
  intro v
  match v with
  | (a, b, c) => cases a <;> cases b <;> cases c <;> decide

-- 5. Builtin `Decidable` instances (`True`, `False`, `Not`, `And`, `Or`, `Iff`, `Bool`, `Prod`) + `AnyP`
theorem decide_connectives :
    (True ∧ ¬ False) ∧ ((true = true ∨ false = true) ↔ ((Z4.z1, true) = (Z4.z1, true))) := by
  decide

theorem decide_anyp_pos :
    AnyP (fun f => f (Z4.z1, Z4.z2, Z4.z0) = (Z4.z3, Z4.z2, Z4.z0)) compOps := by
  decide

theorem decide_anyp_neg :
    ¬ AnyP (fun f => f (Z4.z1, Z4.z1, Z4.z0) = (Z4.z0, Z4.z0, Z4.z0)) compOps := by
  decide

-- Non-`rfl` 16-case `by decide` stressing `Decidable` synthesis + `cic_whnf_fuel` + `cic_compact_term`
theorem decide_anyp_16_cases :
    ∀ a b : Z4, AnyP (fun f => f (a, b, Z4.z0) = (Z4.neg a, Z4.neg b, Z4.z0)) compOps := by
  intro a b
  cases a <;> cases b <;> decide

-- 2-scrutinee `match` left-to-right shadowing: inner `h` must shadow outer `h`
theorem match2_shadow_right (P Q : Prop) (d1 : Decidable P) (d2 : Decidable Q) :
    Decidable Q :=
  match d1, d2 with
  | isTrue h, isTrue h => isTrue h
  | isTrue _, isFalse h => isFalse h
  | isFalse _, isTrue h => isTrue h
  | isFalse _, isFalse h => isFalse h

end Wave9
