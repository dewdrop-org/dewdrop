-- Lean 4 `Init.Logic` prelude module for Dewdrop.
-- Propositional and predicate logic laws checked directly by `cic_kernel.dew`.

theorem Init.Logic.and_comm (P Q : Prop) : (P ∧ Q) → (Q ∧ P) := by
  intro h
  cases h
  constructor
  · assumption
  · assumption

theorem Init.Logic.and_assoc (P Q R : Prop) : ((P ∧ Q) ∧ R) → (P ∧ (Q ∧ R)) := by
  intro h
  have hpq : P ∧ Q := And.left h
  have hr : R := And.right h
  exact And.intro (And.left hpq) (And.intro (And.right hpq) hr)

theorem Init.Logic.or_comm (P Q : Prop) : (P ∨ Q) → (Q ∨ P) := by
  intro h
  cases h
  · right; assumption
  · left; assumption

theorem Init.Logic.or_assoc (P Q R : Prop) (h : (P ∨ Q) ∨ R) : P ∨ (Q ∨ R) :=
  Or.elim h
    (fun hpq => Or.elim hpq (fun hp => Or.inl hp) (fun hq => Or.inr (Or.inl hq)))
    (fun hr => Or.inr (Or.inr hr))

theorem Init.Logic.imp_trans (P Q R : Prop) (f : P → Q) (g : Q → R) : P → R := by
  intro hp
  exact g (f hp)

theorem Init.Logic.contrapose (P Q : Prop) (f : P → Q) : (¬ Q) → (¬ P) := by
  intro hnq hp
  exact hnq (f hp)

theorem Init.Logic.iff_symm (P Q : Prop) (h : P ↔ Q) : Q ↔ P := by
  constructor
  · exact Iff.mpr h
  · exact Iff.mp h

theorem Init.Logic.iff_trans (P Q R : Prop) (h1 : P ↔ Q) (h2 : Q ↔ R) : P ↔ R := by
  constructor
  · intro hp; exact Iff.mp h2 (Iff.mp h1 hp)
  · intro hr; exact Iff.mpr h1 (Iff.mpr h2 hr)

theorem Init.Logic.not_or_intro (P Q : Prop) (hnp : ¬ P) (hnq : ¬ Q) : ¬ (P ∨ Q) :=
  fun h => Or.elim h (fun hp => hnp hp) (fun hq => hnq hq)

theorem Init.Logic.exists_imp {α : Type} {P Q : α → Prop}
    (h : ∀ x : α, P x → Q x) (hex : Exists P) : Exists Q :=
  @Exists.rec α P (fun _ => Exists Q) (fun (a : α) (ha : P a) => Exists.intro a (h a ha)) hex
