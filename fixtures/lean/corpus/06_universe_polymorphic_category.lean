-- Corpus 06: 3-Universe Polymorphic Category / Functor Composition Laws
-- Verifies universe-polymorphic composition, associativity, and Yoneda-style naturality.

universe u v w

def CatId {α : Type u} (x : α) : α := x

def CatComp {α : Type u} {β : Type v} {γ : Type w} (g : β → γ) (f : α → β) (x : α) : γ :=
  g (f x)

theorem cat_id_left {α : Type u} {β : Type v} (f : α → β) :
    CatComp.{u, v, v} (@CatId.{v} β) f = f := by
  funext x
  rfl

theorem cat_id_right {α : Type u} {β : Type v} (f : α → β) :
    CatComp.{u, u, v} f (@CatId.{u} α) = f := by
  funext x
  rfl

theorem cat_assoc {α : Type u} {β : Type v} {γ : Type w}
    (h : γ → γ) (g : β → γ) (f : α → β) :
    CatComp.{u, v, w} (CatComp.{v, w, w} h g) f =
      CatComp.{u, w, w} h (CatComp.{u, v, w} g f) := by
  funext x
  rfl

theorem yoneda_nat {α : Type u} {β : Type v} {γ : Type w}
    (f : α → β) (g : β → γ) (a b : α) (h : a = b) :
    CatComp.{u, v, w} g f a = CatComp.{u, v, w} g f b :=
  congrArg.{u + 1, w + 1} (CatComp.{u, v, w} g f) h

#check cat_assoc.{0, 0, 0}
#print axioms cat_assoc
