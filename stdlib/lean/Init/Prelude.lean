-- Lean 4 `Init.Prelude` core definitions & kernel-checked theorems for Dewdrop.

universe u v w

def Prelude.id {α : Sort u} (a : α) : α := a

def Prelude.comp {α : Sort u} {β : Sort v} {γ : Sort w} (f : β → γ) (g : α → β) (x : α) : γ :=
  f (g x)

theorem Prelude.id_eq {α : Sort u} (a : α) : Prelude.id a = a := rfl

theorem Prelude.comp_assoc {α : Sort u} {β : Sort v} {γ : Sort w}
    (f : β → γ) (g : α → β) (x : α) :
    Prelude.comp f g x = f (g x) := rfl

theorem Prelude.eq_symm {α : Sort u} {a b : α} (h : a = b) : b = a :=
  Eq.symm h

theorem Prelude.eq_trans {α : Sort u} {a b c : α} (h1 : a = b) (h2 : b = c) : a = c :=
  Eq.trans h1 h2

theorem Prelude.congr_arg {α : Sort u} {β : Sort v} (f : α → β) {a b : α} (h : a = b) :
    f a = f b :=
  congrArg f h

theorem Prelude.false_elim {P : Prop} (h : False) : P := by
  nomatch h

theorem Prelude.classical_em (P : Prop) : P ∨ ¬P := by
  tauto

theorem Prelude.classical_dne (P : Prop) : ¬¬P → P := by
  tauto
