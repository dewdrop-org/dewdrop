-- Adversarial Negative Test (Phase 2):
-- Wrong universe arity on 3-uparam declaration (`comp3.{1, 1}` instead of 3) MUST fail closed (exit 4).

universe u v w

def comp3_bad.{u, v, w} {α : Sort u} {β : Sort v} {γ : Sort w}
    (g : β → γ) (f : α → β) (x : α) : γ :=
  g (f x)

theorem bad_arity (n : Nat) :
    @comp3_bad.{1, 1} Nat Nat Nat (fun y => y) (fun x => x) n = n :=
  rfl
