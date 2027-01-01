-- Wave 6 Real-World CIC Proofs Regression Fixture:
-- Covers higher-order recursive inductives (Acc/FiniteAbove), fixed-index inductives,
-- `refine ⟨e, ?_⟩` & `refine Ind.rec ?_ ?_`, right-associated `⟨_, e, ...⟩`, `Nat.noConfusion hp id`
-- + 15-deep nested app (scratch-slot safety), `congrArg` bidirectional postponement on bare ctors,
-- `rw at h` / `unfold at *` / `rw [def, eq]` / `▸`, 7-ctor `cases <;>` + `Nat`-lit `match`,
-- tactic-mode `by match`, OR-patterns + 2-arg & param-varying recursive `def`s,
-- `induction x generalizing k with` dependent hypothesis reverting, and `(c := q)` section vars.
namespace Wave6RealWorld
universe u v

-- 1. Higher-order recursive inductive (`FiniteAbove`) + `refine FiniteAbove.rec ?_ well`
inductive FiniteAbove {Node : Type u} (edge : Node → Node → Prop) : Node → Prop where
  | intro (x : Node) : (∀ y, edge y x → FiniteAbove edge y) → FiniteAbove edge x

theorem finite_ind {Node : Type u} {edge : Node → Node → Prop} {P : Node → Prop}
    (step : ∀ x, (∀ y, edge y x → P y) → P x) (x : Node) (well : FiniteAbove edge x) : P x := by
  refine FiniteAbove.rec (motive := fun w _ => P w) ?_ well
  intro y _ ih
  exact step y ih

-- 2. Right-associated `⟨_, e, ...⟩` + `refine ⟨e1, ?_⟩`
theorem refine_and_hole (P Q R : Prop) (hp : P) (hq : Q) (hr : R) : P ∧ (Q ∧ R) := by
  refine ⟨hp, ?_⟩
  exact ⟨hq, hr⟩

theorem anon_exists_hole {α : Type u} (R : α → α → Prop) (x y : α) (h : R x y) :
    ∃ z, R z y ∧ True :=
  ⟨_, h, True.intro⟩

-- 3. Section variable `(c := q)` non-capture + `unfold at *` + `rw` preserving folded `def` + `(e).mp`
section
class W6Comb (V : Type u) where
  op : V → V → V
  assoc : ∀ a b c, op (op a b) c = op a (op b c)
  comm : ∀ a b, op a b = op b a
  right : ∀ {a b c}, op a c = op b c → a = b

open W6Comb
local infixl:68 " ◆ " => W6Comb.op

variable {V : Type u} [W6Comb V] {a b c d p q r s : V}

def W6Bal (a b p q : V) : Prop := a ◆ q = p ◆ b

theorem w6_exchange (x y z : V) : (x ◆ y) ◆ z = (x ◆ z) ◆ y :=
  (assoc _ _ _).trans ((congrArg (op x) (comm y z)).trans (assoc _ _ _).symm)

theorem w6_trans (h : W6Bal a b p q) (k : W6Bal p q r s) : W6Bal a b r s := by
  unfold W6Bal at *
  apply right (c := q)
  rw [w6_exchange a s q, h, w6_exchange p b s, k, w6_exchange r q b]

theorem w6_stab (x y z : V) : W6Bal (x ◆ z) (y ◆ z) x y :=
  (w6_exchange x z y).trans (assoc x y z)

theorem w6_cancel (x y z : V) : W6Bal (x ◆ z) (y ◆ z) p q ↔ W6Bal x y p q :=
  ⟨fun h => w6_trans (Eq.symm (w6_stab _ _ _)) h, fun h => w6_trans (w6_stab _ _ _) h⟩

theorem w6_bal_rw {ev od ce co he ho ins outs : V}
    (e : ev = ce ◆ outs) (o : od = co ◆ ins)
    (u : ce = he ◆ ins) (v : co = ho ◆ outs) : W6Bal ev od he ho := by
  rw [e, o, u, v, assoc, assoc, comm outs ins]
  exact w6_stab _ _ _

theorem w6_normalize {v w z : V} (eq : (a ◆ z) ◆ w = (b ◆ z) ◆ v) : W6Bal a b v w :=
  (w6_cancel a b z).mp (eq.trans (comm (b ◆ z) v))
end

-- 4. `Nat.noConfusion hp id` + 15-deep nested app + tactic-mode `by match` + `⟨..., by ... ∀ z, ...⟩`
theorem w6_add15_cancel {a b : Nat} (h : a + 15 = b + 15) : a = b :=
  have h1 : ∀ {u v : Nat}, Nat.succ u = Nat.succ v → u = v := fun hp => Nat.noConfusion hp id
  h1 (h1 (h1 (h1 (h1 (h1 (h1 (h1 (h1 (h1 (h1 (h1 (h1 (h1 (h1 h))))))))))))))

theorem w6_by_match_exists (n : Nat) (h : ∃ y : Nat, n = y + 1) : n + 1 = n + 1 := by
  match h with
  | ⟨y, hy⟩ =>
    rw [hy]

theorem w6_tuple_by_forall (k : Nat) : ∃ y : Nat, k + 1 = y + 1 :=
  ⟨k, by
    have hstep : ∀ z : Nat, z + 1 = z + 1
      | 0 => rfl
      | z + 1 => rfl
    exact hstep k⟩

-- 5. 2-arg pattern `def`, OR-patterns, param-varying recursion, `rw [def, eq]`,
--    `induction x generalizing k with` dependent hyp reverting, and `congrArg Term.app`!
inductive W6Slot where
  | root
  | next (i : W6Slot)

inductive W6In : W6Slot → W6Slot → Prop where
  | first {k} : W6In .root (.next k)
  | under {i k} : W6In i k → W6In (.next i) (.next k)

def w6Same : W6Slot → W6Slot → Bool
  | .root, .root => true
  | .next i, .next k => w6Same i k
  | .root, .next _ => false
  | .next _, .root => false

theorem w6_same_self (k : W6Slot) : w6Same k k = true := by
  induction k with
  | root => rfl
  | next _ ih => exact ih

theorem w6_inner {i k} (h : W6In i k) : w6Same i k = false := by
  induction h with
  | first => rfl
  | under _ ih => exact ih

inductive W6Term (N : Type u) where
  | var (i : W6Slot)
  | fixed (x : N)
  | proof
  | app (f x : W6Term N)
  | bind (kind : N) (domain body : W6Term N)

variable {N : Type u}

def W6Scoped (k : W6Slot) : W6Term N → Prop
  | .var i => W6In i k
  | .fixed _ | .proof => True
  | .app f x => W6Scoped k f ∧ W6Scoped k x
  | .bind _ a b => W6Scoped k a ∧ W6Scoped (.next k) b

def w6Lift (k : W6Slot) : W6Term N → W6Term N
  | .var i => .var i
  | .fixed n => .fixed n
  | .proof => .var k
  | .app f x => .app (w6Lift k f) (w6Lift k x)
  | .bind n a b => .bind n (w6Lift k a) (w6Lift (.next k) b)

def w6Replace (k : W6Slot) : W6Term N → W6Term N
  | .var i => match w6Same i k with
    | true => .proof
    | false => .var i
  | .fixed n => .fixed n
  | .proof => .proof
  | .app f x => .app (w6Replace k f) (w6Replace k x)
  | .bind n a b => .bind n (w6Replace k a) (w6Replace (.next k) b)

def w6Reapply : W6Term N → W6Term N
  | .var i => .var i
  | .fixed n => .fixed n
  | .proof => .proof
  | .app f x => .app (w6Reapply f) (w6Reapply x)
  | .bind n a b => .bind n (w6Reapply a) (w6Reapply b)

theorem w6_sub_here (k : W6Slot) : w6Replace (N := N) k (.var k) = .proof := by
  rw [w6Replace, w6_same_self]

theorem w6_sub_inner {i k} (h : W6In i k) : w6Replace (N := N) k (.var i) = .var i := by
  rw [w6Replace, w6_inner h]

theorem w6_specialize {k} (x : W6Term N) (h : W6Scoped k x) :
    w6Replace k (w6Lift k x) = w6Reapply x := by
  induction x generalizing k with
  | var _ => exact w6_sub_inner h
  | fixed _ => rfl
  | proof => exact w6_sub_here k
  | app _ _ l r =>
    have e := congr (congrArg W6Term.app (l h.1)) (r h.2)
    exact e
  | bind n _ _ l r =>
    have e := congr (congrArg (W6Term.bind n) (l h.1)) (r h.2)
    exact e

theorem w6_bind_scoped_exact (p x : W6Term N) (lam : N)
    (hp : W6Scoped .root p) (hx : W6Scoped (.next .root) x) :
    W6Scoped .root (.bind lam p x) :=
  ⟨hp, hx⟩

-- 6. Multi-universe `unfold` (tests `lce_delta_unfold_const` level unpacking) & multi-arm tactic `match`
def w6PairId {α : Type u} {β : Type v} (a : α) (_ : β) : α := a

theorem w6_unfold_2uparam {α : Type u} {β : Type v} (a : α) (b : β) : w6PairId a b = a := by
  unfold w6PairId
  rfl

theorem w6_by_match_multi_arm (b : Bool) : b = b := by
  match b with
  | true => rfl
  | false => rfl

end Wave6RealWorld

#print axioms Wave6RealWorld.finite_ind
#print axioms Wave6RealWorld.w6_bal_rw
#print axioms Wave6RealWorld.w6_add15_cancel
#print axioms Wave6RealWorld.w6_specialize
#print axioms Wave6RealWorld.w6_bind_scoped_exact
#print axioms Wave6RealWorld.w6_unfold_2uparam
#print axioms Wave6RealWorld.w6_by_match_multi_arm
