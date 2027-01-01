-- Wave 9 Negative Soundness Fixture:
-- Kernel-verified `by decide` MUST fail closed (exit 4) when the `Decidable` instance
-- reduces to `Decidable.isFalse` (including across `Prod`, `Not`, `And`, and user `DecidableEq`).

inductive Z2 | a | b

namespace Z2
def eqP : Z2 → Z2 → Prop
  | a, a => True
  | a, b => False
  | b, a => False
  | b, b => True

theorem eqP_refl : ∀ x : Z2, eqP x x := by intro x; cases x <;> exact True.intro
theorem eqP_of_eq {x y : Z2} (h : x = y) : eqP x y :=
  Eq.subst (motive := fun z => eqP x z) h (eqP_refl x)

instance decEq : DecidableEq Z2 := fun x y =>
  match x, y with
  | a, a => isTrue rfl
  | b, b => isTrue rfl
  | a, b => isFalse (fun h => eqP_of_eq h)
  | b, a => isFalse (fun h => eqP_of_eq h)
end Z2

-- FALSE theorem: `(Z2.a, true) = (Z2.b, true)` reduces to `Decidable.isFalse` and MUST be rejected!
theorem false_prod_decide : (Z2.a, true) = (Z2.b, true) := by decide
