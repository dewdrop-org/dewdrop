-- Corpus 09: Leibniz Equality Equivalence & Dependent Transport
-- Proves Martin-Löf `Eq` <-> impredicative Leibniz equality `(P : α → Prop) → P a → P b`
-- plus symmetry, transitivity, and `Eq.subst` transport.

universe u

abbrev LeibEq {α : Type u} (a b : α) : Prop :=
  ∀ P : α → Prop, P a → P b

theorem eq_to_leib {α : Type u} {a b : α} (h : a = b) : LeibEq a b :=
  fun P hpa => @Eq.subst.{u + 1} α P a b h hpa

theorem leib_to_eq {α : Type u} {a b : α} (h : LeibEq a b) : a = b :=
  h (fun x => a = x) (Eq.refl a)

theorem leib_refl {α : Type u} (a : α) : LeibEq a a :=
  fun _ h => h

theorem leib_symm {α : Type u} {a b : α} (h : LeibEq a b) : LeibEq b a :=
  h (fun x => LeibEq x a) (leib_refl a)

theorem leib_trans {α : Type u} {a b c : α} (h1 : LeibEq a b) (h2 : LeibEq b c) : LeibEq a c :=
  fun P hpa => h2 P (h1 P hpa)

theorem eq_iff_leib {α : Type u} (a b : α) : (a = b) ↔ LeibEq.{u} a b := by
  constructor
  · intro h
    exact @eq_to_leib.{u} α a b h
  · intro h
    exact @leib_to_eq.{u} α a b h

#print eq_iff_leib
#print axioms eq_iff_leib
