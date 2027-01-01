-- Wave 10 Regression Fixture:
-- Dotted section-variable references (`S.mul`, `H.mem`), user inductive dot-methods (`S.mul_inv`,
-- `a.add b`, `a.neg`), constructive `ite`/`dite`/`Decidable.em`/`ite_eq_left`/`ite_eq_right`,
-- kernel-verified `subst h` across dependent hypotheses, right-nested `Or` pattern matching,
-- `deriving DecidableEq`, mixed 2-arg pattern-tree defs, dependent 1- & 2-scrutinee `match`,
-- `List.Mem` (`∈`) with `List.decidableBAll`/`List.decidableBEx`, `==`, `!`, 12-element list
-- literals, and bounded-RSS finite-enum `∀ ... := by decide`.

namespace Wave10

-- 1. Dotted section variable references + user inductive dot-methods
structure Group (G : Type) where
  mul : G → G → G
  one : G
  inv : G → G
  assoc : ∀ a b c, mul (mul a b) c = mul a (mul b c)
  one_mul : ∀ a, mul one a = a
  inv_mul : ∀ a, mul (inv a) a = one

namespace Group
variable {G : Type} (S : Group G)

theorem mul_inv (a : G) : S.mul a (S.inv a) = S.one := by
  have h : S.mul (S.inv (S.mul a (S.inv a))) (S.mul (S.mul a (S.inv a)) (S.mul a (S.inv a)))
      = S.mul a (S.inv a) := by
    rw [← S.assoc, S.inv_mul, S.one_mul]
  have h2 : S.mul (S.mul a (S.inv a)) (S.mul a (S.inv a)) = S.mul a (S.inv a) := by
    rw [S.assoc, ← S.assoc (S.inv a), S.inv_mul, S.one_mul]
  rw [h2, S.inv_mul] at h
  exact h.symm

theorem mul_one (a : G) : S.mul a S.one = a := by
  rw [← S.inv_mul a, ← S.assoc, S.mul_inv, S.one_mul]
end Group

-- 2. Constructive `ite`, `Decidable.em`, `ite_eq_left`/`ite_eq_right`, and `subst h` across hyps
section Flip
variable {I Z : Type} [DecidableEq I] (neg : Z → Z)

def flip (j : I) (x : I → Z) : I → Z := fun i => if i = j then neg (x i) else x i

theorem flip_flip_of_selfneg (i₀ j : I) (x : I → Z) (hj : neg (x j) = x j) (i : I) :
    flip neg j (flip neg i₀ x) i = flip neg i₀ x i := by
  unfold flip
  cases Decidable.em (i = j) with
  | inl h =>
    rw [ite_eq_left h]
    subst h
    cases Decidable.em (i = i₀) with
    | inl h0 => rw [ite_eq_left h0, hj, hj]
    | inr h0 => rw [ite_eq_right h0, hj]
  | inr h => rw [ite_eq_right h]
end Flip

-- 3. `deriving DecidableEq`, mixed 2-arg pattern tree, `dite`, dependent `match`, nested `Or` match
inductive Z4 | z0 | z1 | z2 | z3
  deriving DecidableEq

def Z4.add : Z4 → Z4 → Z4
  | .z0, b => b
  | .z1, .z0 => .z1 | .z1, .z1 => .z2 | .z1, .z2 => .z3 | .z1, .z3 => .z0
  | .z2, .z0 => .z2 | .z2, .z1 => .z3 | .z2, .z2 => .z0 | .z2, .z3 => .z1
  | .z3, .z0 => .z3 | .z3, .z1 => .z0 | .z3, .z2 => .z1 | .z3, .z3 => .z2

def Z4.neg : Z4 → Z4
  | .z0 => .z0 | .z1 => .z3 | .z2 => .z2 | .z3 => .z1

def Z4.all : List Z4 := [.z0, .z1, .z2, .z3]

instance Z4.decidableForall (p : Z4 → Prop) [DecidablePred p] : Decidable (∀ a, p a) :=
  if h : p .z0 ∧ p .z1 ∧ p .z2 ∧ p .z3 then
    isTrue fun a => match a with
      | .z0 => h.1 | .z1 => h.2.1 | .z2 => h.2.2.1 | .z3 => h.2.2.2
  else isFalse fun h' => h ⟨h' .z0, h' .z1, h' .z2, h' .z3⟩

instance Z4.decidableExists (p : Z4 → Prop) [DecidablePred p] : Decidable (∃ a, p a) :=
  if h : p .z0 ∨ p .z1 ∨ p .z2 ∨ p .z3 then
    isTrue (match h with
      | .inl h => ⟨.z0, h⟩ | .inr (.inl h) => ⟨.z1, h⟩
      | .inr (.inr (.inl h)) => ⟨.z2, h⟩ | .inr (.inr (.inr h)) => ⟨.z3, h⟩)
  else isFalse fun ⟨a, ha⟩ => h (match a, ha with
      | .z0, ha => .inl ha | .z1, ha => .inr (.inl ha)
      | .z2, ha => .inr (.inr (.inl ha)) | .z3, ha => .inr (.inr (.inr ha)))

theorem z4_add_comm : ∀ a b : Z4, a.add b = b.add a := by decide
theorem z4_add_neg : ∀ a : Z4, a.add a.neg = .z0 := by decide

-- 4. 12-element list literal, `List.Mem` (`∈`), `List.decidableBAll`/`BEx`, `==`, `!`, tactic nested `Or`
def twelveElems : List Z4 :=
  [.z0, .z1, .z2, .z3, .z0, .z1, .z2, .z3, .z0, .z1, .z2, .z3]

theorem twelve_len : twelveElems.length = 12 := by decide

theorem ball_all_add_neg : ∀ a ∈ twelveElems, a.add a.neg = .z0 := by decide
theorem bex_finds_z3 : ∃ a ∈ twelveElems, a = .z3 := by decide
theorem bex_no_fixed_succ : ¬ ∃ a ∈ twelveElems, a.add .z1 = a := by decide

theorem bool_all_any_beq :
    (Z4.all.all fun a => Z4.all.any fun b => a.add b == .z0) = true ∧
    (Z4.all.all fun a => !(a.add .z1 == a)) = true := by
  decide

theorem nested_or_tac (P Q R S : Prop) (h : P ∨ Q ∨ R) (hp : P → S) (hq : Q → S) (hr : R → S) : S := by
  match h with
  | Or.inl a => exact hp a
  | Or.inr (Or.inl b) => exact hq b
  | Or.inr (Or.inr c) => exact hr c

theorem nested_or_4_tac (A B C D S : Prop) (h : A ∨ B ∨ C ∨ D)
    (ha : A → S) (hb : B → S) (hc : C → S) (hd : D → S) : S := by
  match h with
  | .inl a => exact ha a
  | .inr (.inl b) => exact hb b
  | .inr (.inr (.inl c)) => exact hc c
  | .inr (.inr (.inr d)) => exact hd d

end Wave10

-- EOF regression test for P0 fix: 0-ary inductive at EOF with NO `deriving` clause!
inductive EofEnum | e0 | e1 | e2
