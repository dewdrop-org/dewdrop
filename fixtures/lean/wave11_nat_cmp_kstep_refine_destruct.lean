-- Wave 11 Comprehensive Kernel-Verified Fixture:
-- 1. 0-axiom transparent `Nat.rec` definitions for `Nat.beq` & `Nat.ble` (symbolic `rfl`)
-- 2. Grouped parenthesized `structure` fields `(zero one : R) (add mul : R → R → R)`
-- 3. Multi-step `Nat` course-of-values recursion (`| 0 | 1 | k + 2` & `| 0 | 1 | 2 | w + 3`)
-- 4. `def ... where` with `fun a b => by rw [...]` (beta-normalized tactic goals)
-- 5. `rw [...]` auto-`rfl` across `·` branch boundaries + same-branch `rw [...]; rfl`
-- 6. Single-occurrence reducible delta-unfold `rw [evalWord, evalWord, ...]`
-- 7. Section-variable-omitted recursive calls (`conj_evalWord hu w`)
-- 8. Dependent-hypothesis transport in `cases a <;> cases b <;> first | rfl | exact absurd h (by decide)`
-- 9. Inline `(by decide)` / `(by rfl)`, `have ⟨u, hu⟩ := ...`, `have := ...`,
--    multi-pattern `intro ⟨h, hh, hy⟩ ⟨h', hh', hy'⟩`, `fun ⟨h, hh, hφ⟩ i => ...`,
--    and `refine Or.inr ⟨..., ?_, fun i => ?_⟩`.

namespace Wave11

-- 1. Symbolic `Nat.beq` and `Nat.ble` by `rfl` (0 axioms!)
theorem nat_beq_succ_zero (m : Nat) : Nat.beq (m + 1) 0 = false := rfl
theorem nat_beq_zero_succ (m : Nat) : Nat.beq 0 (m + 1) = false := rfl
theorem nat_ble_zero (n : Nat) : Nat.ble 0 n = true := rfl
theorem nat_ble_succ_zero (n : Nat) : Nat.ble (n + 1) 0 = false := rfl

-- 2. Grouped parenthesized `structure` fields
structure MiniRing (R : Type) where
  (zero one : R)
  (add mul : R → R → R)
  add_zero : ∀ a, add a zero = a
  zero_add : ∀ a, add zero a = a
  mul_one : ∀ a, mul a one = a

theorem mini_ring_id {R : Type} (C : MiniRing R) (x : R) :
    C.add (C.mul x C.one) C.zero = x := by
  rw [C.mul_one, C.add_zero]

-- 3. Multi-step `Nat` course-of-values recursion (`k + 2` and `w + 3`)
def floorHalf : Nat → Nat
  | 0 => 0
  | 1 => 0
  | n + 2 => floorHalf n + 1

theorem floorHalf_0 : floorHalf 0 = 0 := rfl
theorem floorHalf_1 : floorHalf 1 = 0 := rfl
theorem floorHalf_step (n : Nat) : floorHalf (n + 2) = floorHalf n + 1 := rfl
theorem floorHalf_6 : floorHalf 6 = 3 := rfl

def padovan : Nat → Nat
  | 0 => 1
  | 1 => 0
  | 2 => 1
  | w + 3 => padovan (w + 1) + padovan w

theorem padovan_rec (w : Nat) : padovan (w + 3) = padovan (w + 1) + padovan w := rfl
theorem padovan_5 : padovan 5 = 2 := rfl

-- 4. `rw [...]` auto-`rfl` across `·` branch boundaries + same-branch `rw [...]; rfl`
theorem ite_iff_both {α : Type} {p q : Prop} [Decidable p] [Decidable q]
    (h : p ↔ q) (x y : α) :
    (if p then x else y) = (if q then x else y) := by
  by_cases hp : p
  · rw [ite_eq_left hp, ite_eq_left (h.mp hp)]
  · have hnq : ¬ q := fun hq => hp (h.mpr hq)
    rw [ite_eq_right hp, ite_eq_right hnq]

-- 5. Dependent-hypothesis `cases` + `first | rfl | exact absurd h (by decide)`
def xorB : Bool → Bool → Bool
  | true, true => false
  | true, false => true
  | false, true => true
  | false, false => false

theorem xorB_eq_false {a b : Bool} (h : xorB a b = false) : a = b := by
  cases a <;> cases b <;> first | rfl | exact absurd h (by decide)

-- 6. `def ... where` with `fun a b => by rw [...]`, single-occurrence `rw [evalWord, evalWord]`,
--    section-variable-omitted recursive calls, `have ⟨...⟩ :=`, `have :=`,
--    multi-pattern `intro ⟨...⟩ ⟨...⟩`, `fun ⟨a, b, c⟩ =>`, and `refine Or.inr ⟨..., fun i => ?_⟩`
structure Mon (G : Type) where
  mul : G → G → G
  one : G
  one_mul : ∀ a, mul one a = a
  mul_one : ∀ a, mul a one = a
  assoc : ∀ a b c, mul (mul a b) c = mul a (mul b c)

structure MHom {Γ G : Type} (R : Mon Γ) (S : Mon G) where
  f : Γ → G
  map_one : f R.one = S.one
  map_mul : ∀ a b, f (R.mul a b) = S.mul (f a) (f b)

def idHom {G : Type} (S : Mon G) : MHom S S where
  f := fun a => S.mul a S.one
  map_one := S.mul_one S.one
  map_mul := fun a b => by rw [S.mul_one, S.mul_one, S.mul_one]

theorem idHom_beta {G : Type} (S : Mon G) (x : G) : (idHom S).f x = S.mul x S.one := rfl

def evalW {G I : Type} (S : Mon G) (t : I → G) : List I → G
  | [] => S.one
  | i :: w => S.mul (t i) (evalW S t w)

section Words
variable {G I : Type} (S : Mon G)

theorem evalW_congr {t t' : I → G} (hu : ∀ i, t i = t' i) :
    ∀ w : List I, evalW S t w = evalW S t' w
  | [] => rfl
  | i :: w => by
    rw [evalW, evalW, hu i, evalW_congr hu w]

theorem destruct_and_refine (P Q : G → G → Prop)
    (hstep : ∀ h x, P h x → Q h x) :
    (∃ h, P h h ∧ ∀ x, P h x) → (∃ h, Q h h ∧ ∀ x, Q h x) := by
  intro ⟨h, hh, hall⟩
  have := hstep h h hh
  refine ⟨h, ?_, fun x => ?_⟩
  · exact this
  · exact hstep h x (hall x)

theorem multi_intro_and_or_refine {A B C : Prop} (hbc : B → C) :
    (A ∧ B) → (B ∧ C) → A ∨ (B ∧ (∀ x : Nat, C)) := by
  intro ⟨ha, hb⟩ ⟨_, hc⟩
  refine Or.inr ⟨hb, fun _ => ?_⟩
  exact hc

theorem fun_triple_pat (P : Nat → Nat → Prop) :
    (∃ n, P n n ∧ ∀ x, P n x) → (∀ x, ∃ n, P n n ∧ P n x) :=
  fun ⟨n, hn, hall⟩ x => ⟨n, hn, hall x⟩

theorem have_pat_destruct {X : Type} (P : Nat → Prop) (h : ∀ x : X, ∃ n, P n) (x : X) :
    ∃ n, P n := by
  have ⟨n, hn⟩ := h x
  exact ⟨n, hn⟩

-- Audit regression: nested `refine ⟨?_, ⟨fun x => ?_, ?_⟩⟩` preserves global hole binder alignment
theorem nested_refine_fun_holes {A B C : Prop} (ha : A) (hbc : B → C) (hc : C) :
    A ∧ ((B → C) ∧ C) := by
  refine ⟨?_, ⟨fun hb => ?_, ?_⟩⟩
  · exact ha
  · exact hbc hb
  · exact hc
end Words

-- Audit regression: `by`-hole inside k-step `Nat.rec` preserves `LCE_ST_REC_ARG1_FID`
noncomputable def fibBy : Nat → Nat
  | 0 => 0
  | 1 => 1
  | k + 2 => by exact fibBy k + fibBy (k + 1)

theorem fibBy_5 : fibBy 5 = 5 := rfl

#print axioms Wave11.nat_beq_succ_zero
#print axioms Wave11.floorHalf_step
#print axioms Wave11.padovan_rec
#print axioms Wave11.xorB_eq_false
#print axioms Wave11.evalW_congr
#print axioms Wave11.destruct_and_refine
#print axioms Wave11.multi_intro_and_or_refine
#print axioms Wave11.fun_triple_pat
#print axioms Wave11.have_pat_destruct
#print axioms Wave11.nested_refine_fun_holes
#print axioms Wave11.fibBy_5

end Wave11
