-- Wave 7 Real-World Mathlib / Paper XLVII-XLVIII Proof Regression Fixture
-- Covers: Sum / ⊕, Iff.rfl/symm/trans, Or.elim dot-method, multi-binder ∃,
-- parenthesized pairs (a, b) with/without return annotation, explicit section variables,
-- theorem ... where with {x y} implicits & by-blocks, obtain ⟨..., rfl, rfl⟩,
-- nested rcases ⟨⟨a, b⟩, ⟨c, d⟩, ⟨e, f⟩⟩, refine ⟨⟨?_, ?_⟩, ...⟩,
-- cases eq_h (FVar/disjoint/same-ctor), injection (expr) on user inductives/structs,
-- cross-universe congrArg & congr bidirectional _-hole synthesis,
-- relabel f id x & @id L universe inference + transitive meta substitution,
-- tactic let zeta-unfolding in show & rw, unfold at h with CIC_PROJ reduction,
-- real clear, soft keyword binder names (universes), recursive by_holes IH preservation,
-- OR-pattern induction arms, (pat1, var2) 2-arg recursion, universe-polymorphic rw,
-- rw closing Iff via Iff.refl, and Eq.subst (motive := ...).

namespace Wave7Regression

universe u v w t

-- 1. Sum / ⊕ + dot constructors + foreign-meta aliasing
section SumTests
variable {A : Type u} {B : Type v}

def swapSum (x : A ⊕ B) : B ⊕ A :=
  Sum.rec (fun a => .inr a) (fun b => .inl b) x

theorem swapSum_inl (a : A) : swapSum (Sum.inl a : A ⊕ B) = Sum.inr a := rfl
theorem swapSum_inr (b : B) : swapSum (Sum.inr b : A ⊕ B) = Sum.inl b := rfl

theorem sum_eq_cases {x y : A} (h : (Sum.inl x : A ⊕ B) = Sum.inl y) : x = y := by
  cases h
  rfl

theorem sum_disjoint {a : A} {b : B} (h : (Sum.inl a : A ⊕ B) = Sum.inr b) : False := by
  cases h

theorem sum_same_type_dot (f : A ⊕ A → Nat) (a : A) : f (.inr a) = f (Sum.inr a) := rfl
end SumTests

-- 2. Iff.rfl, Iff.symm, Iff.trans, Or.elim dot-method, rw closing Iff
section LogicTests
variable {V : Type u}

theorem iff_refl_chain (P Q R : Prop) (h1 : P ↔ Q) (h2 : Q ↔ R) : R ↔ P :=
  (h1.trans h2).symm

theorem iff_rfl_term (P : Prop) : P ↔ P := Iff.rfl

theorem or_dot_elim (P Q R : Prop) (h : P ∨ Q) (f : P → R) (g : Q → R) : R :=
  h.elim f g

theorem self_dual_iff (q : V → V → Prop) (star : V → V)
    (inv : ∀ x, star (star x) = x)
    (adj : ∀ x y, q (star x) y ↔ q x (star y)) (x y : V) :
    q (star x) (star y) ↔ q x y := by
  apply (adj x (star y)).trans
  rw [inv]
end LogicTests

-- 3. Multi-binder ∃, theorem ... where with {x y} & by-blocks, obtain ⟨..., rfl, rfl⟩, clear
section ConeTests
variable {X : Type u} {Y : Type v} {Z : Type w}
variable {E : X → X → Prop} {F : Y → Y → Prop}

structure ExactRel (EA : X → X → Prop) (EB : Y → Y → Prop) (f : X → Y) : Prop where
  inject : ∀ {x y}, f x = f y → x = y
  forth : ∀ {x y}, EA x y → EB (f x) (f y)
  back : ∀ {x y}, EB (f x) y → ∃ x', EA x x' ∧ f x' = y

def MergeRel (EA : X → X → Prop) (EB : Y → Y → Prop) (a : X → Z) (b : Y → Z) (i j : Z) : Prop :=
  (∃ x y, EA x y ∧ a x = i ∧ a y = j) ∨ (∃ x y, EB x y ∧ b x = i ∧ b y = j)

def CompatRel (EA : X → X → Prop) (EB : Y → Y → Prop) (a : X → Z) (b : Y → Z) : Prop :=
  ∀ x y y', a x = b y → EB y y' → ∃ x', EA x x' ∧ a x' = b y'

theorem exact_merge_where {a : X → Z} {b : Y → Z}
    (inj : ∀ {x y}, a x = a y → x = y) (ok : CompatRel E F a b) :
    ExactRel E (MergeRel E F a b) a where
  inject := inj
  forth {x y} p := .inl ⟨x, y, p, rfl, rfl⟩
  back {x z} p := by
    cases p with
    | inl own =>
      obtain ⟨m, n, q, r, t⟩ := own
      cases inj r
      exact ⟨n, q, t⟩
    | inr other =>
      obtain ⟨m, n, q, r, t⟩ := other
      obtain ⟨s, h, k⟩ := ok x m n r.symm q
      exact ⟨s, h, k.trans t⟩

theorem merged_rank_rfl2 {a : X → Z} {b : Y → Z} (r : Z → Nat)
    (left : ∀ x y, E x y → r (a y) < r (a x))
    (right : ∀ x y, F x y → r (b y) < r (b x))
    {u0 v0 : Z} (h : MergeRel E F a b u0 v0) : r v0 < r u0 := by
  cases h with
  | inl p =>
    obtain ⟨x, y, q, rfl, rfl⟩ := p
    exact left x y q
  | inr p =>
    obtain ⟨x, y, q, rfl, rfl⟩ := p
    exact right x y q

theorem clear_unused_hyp (P Q : Prop) (hp : P) (hq : Q) : P := by
  clear hq
  exact hp
end ConeTests

-- 4. Parenthesized pairs (a, b) without return annotation, explicit section variables,
--    and universe-polymorphic `rw [source_cut] at e`
section TransportTests
variable {G : Type u} {V : Type v} {W : Type w} {A : Type t}

structure SummandW7 (G : Type u) (V : Type v) where
  p : V → V
  idem : ∀ x, p (p x) = p x

variable {M : SummandW7 G V} {N : SummandW7 G W}

structure ArrowW7 (M : SummandW7 G V) (N : SummandW7 G W) where
  run : V → W
  cut : ∀ x, N.p (run (M.p x)) = run x

theorem source_cut_w7 (f : ArrowW7 M N) (x : V) : f.run (M.p x) = f.run x :=
  (f.cut (M.p x)).symm.trans ((congrArg (fun z => N.p (f.run z)) (M.idem x)).trans (f.cut x))

theorem recover_w7 (f : ArrowW7 M N) (t : ArrowW7 N M)
    (b : A → V) (gen : ∀ x, ∃ i, b i = M.p x)
    (inv : ∀ i, t.run (f.run (b i)) = b i) (x : V) : t.run (f.run x) = M.p x := by
  obtain ⟨i, h⟩ := gen x
  have e := inv i
  rw [h, source_cut_w7] at e
  exact e

variable (actA : G → V → V) (actB : G → W → W) (fwd : V → W) (bwd : W → V)

theorem inv_nat_w7
    (left : ∀ x, bwd (fwd x) = x) (right : ∀ y, fwd (bwd y) = y)
    (nat : ∀ g x, fwd (actA g x) = actB g (fwd x)) (g : G) (y : W) :
    bwd (actB g y) = actA g (bwd y) :=
  (congrArg (fun z => bwd (actB g z)) (right y).symm).trans
    ((congrArg bwd (nat g (bwd y)).symm).trans (left _))

theorem use_explicit_sec_vars
    (left : ∀ x, bwd (fwd x) = x) (right : ∀ y, fwd (bwd y) = y)
    (nat : ∀ g x, fwd (actA g x) = actB g (fwd x)) :
    ∀ g y, bwd (actB g y) = actA g (bwd y) :=
  inv_nat_w7 actA actB fwd bwd left right nat

def flipPair {I K : Type} (r : I → I) (s : I → K → K) (x : I × K) := (r x.1, s x.1 x.2)

theorem flipPair_twice {I K : Type} (r : I → I) (s : I → K → K)
    (rev : ∀ i, r (r i) = i) (recip : ∀ i a, s (r i) (s i a) = a)
    (x : I × K) : flipPair r s (flipPair r s x) = x := by
  cases x with
  | mk i v => exact congr (congrArg Prod.mk (rev i)) (recip i v)
end TransportTests

-- 5. Soft keyword binder name (`universes`), OR-pattern induction arms,
--    nested `congr (congrArg (Ctor _ _) ha) hb`, and `relabel f id x` + `@id L`
section TreeTests
variable {N M J : Type u} {L K I : Type v} {P : Type w}

inductive W7Tree (N : Type u) (L : Type v) (P : Type w) where
  | datum (payload : P)
  | ref (n : N) (universes : P)
  | proj (n : N) (field : P) (x : W7Tree N L P)
  | binder (kind : P) (label : L) (type body : W7Tree N L P)

def relabelW7 (f : N → M) (g : L → K) : W7Tree N L P → W7Tree M K P
  | .datum a => .datum a
  | .ref n p => .ref (f n) p
  | .proj n p a => .proj (f n) p (relabelW7 f g a)
  | .binder p n a b => .binder p (g n) (relabelW7 f g a) (relabelW7 f g b)

theorem relabelW7_comp (f : N → M) (g : L → K) (a : M → J) (b : K → I)
    (x : W7Tree N L P) :
    relabelW7 a b (relabelW7 f g x) = relabelW7 (fun n => a (f n)) (fun n => b (g n)) x := by
  induction x with
  | datum | ref => rfl
  | proj _ _ _ h => exact congrArg (W7Tree.proj _ _) h
  | binder _ _ _ _ ha hb => exact congr (congrArg (W7Tree.binder _ _) ha) hb

theorem relabelW7_id_back (f : N → M) (a : M → N) (ret : ∀ n, a (f n) = n)
    (x : W7Tree N L P) : relabelW7 a id (relabelW7 f id x) = x := by
  induction x with
  | datum => rfl
  | ref n p => exact congrArg (fun m => W7Tree.ref m p) (ret n)
  | proj n p _ h => exact congr (congrArg (fun m => W7Tree.proj m p) (ret n)) h
  | binder _ _ _ _ ha hb => exact congr (congrArg (W7Tree.binder _ _) ha) hb

theorem relabelW7_explicit_id (f : N → M) (x : W7Tree N L P) :
    relabelW7 f (@id L) x = relabelW7 f id x := rfl
end TreeTests

-- 6. Nested `rcases ⟨⟨a, b⟩, ⟨c, d⟩, ⟨e, f⟩⟩`, nested `refine ⟨⟨?_, ?_⟩, ...⟩`,
--    `unfold ... at h` with `CIC_PROJ` reduction, `injection (expr)`, tactic `let` zeta,
--    2-arg `(pat1, var2)` recursion with `by_holes` IH preservation, and `Eq.subst (motive := ...)`
section AlgebraTests
structure Triple3 (A : Type u) where
  p4 : A
  p2 : A
  p0 : A

def sumTrip {A : Type u} (add : A → A → A) (x : Triple3 A) : A :=
  add (add x.p4 x.p2) x.p0

theorem nested_rcases_refine (P1 P2 P3 P4 P5 P6 : Prop)
    (h : (P1 ∧ P2) ∧ (P3 ∧ P4) ∧ (P5 ∧ P6)) :
    (P6 ∧ P5) ∧ (P4 ∧ P3) ∧ (P2 ∧ P1) := by
  rcases h with ⟨⟨h1, h2⟩, ⟨h3, h4⟩, ⟨h5, h6⟩⟩
  refine ⟨⟨?_, ?_⟩, ⟨?_, ?_⟩, ⟨?_, ?_⟩⟩
  · exact h6
  · exact h5
  · exact h4
  · exact h3
  · exact h2
  · exact h1

theorem unfold_proj_and_injection {A : Type u} (add : A → A → A) (z : A)
    (hzero : ∀ x : Triple3 A, sumTrip add x = z → x = ⟨z, z, z⟩)
    (add_z : ∀ a, add a z = a) (z_add : ∀ a, add z a = a)
    (u : A) (hu : u = z) : u = z := by
  have h := hzero ⟨u, z, z⟩
  unfold sumTrip at h
  rw [add_z, add_z] at h
  injection (h hu)

theorem let_zeta_in_rw {A : Type u} (f : A → A) (h : ∀ a, f (f a) = a) (x : A) :
    f (f x) = x := by
  let y := f x
  show f y = x
  rw [h]

def iterStep {A : Type u} (step : A → A) : Nat → A → A
  | 0, x => x
  | n + 1, x => step (iterStep step n x)

theorem iterStep_comm {A : Type u} (step : A → A) (g : A → A)
    (comm : ∀ x, g (step x) = step (g x)) :
    ∀ (n : Nat) (x : A), g (iterStep step n x) = iterStep step n (g x)
  | 0 => fun _ => rfl
  | n + 1 => by
    intro x
    rw [comm (iterStep step n x), (iterStep_comm step g comm n) x]

theorem eq_subst_motive {A : Type u} (P : A → Prop) {x y : A} (h : x = y) (px : P x) : P y :=
  Eq.subst (motive := P) h px
end AlgebraTests

end Wave7Regression
