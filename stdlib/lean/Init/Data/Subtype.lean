-- Lean 4 `Init.Data.Subtype` — Refinement subtype `{x : α // p x}` projection & extensionality laws.

theorem Init.Subtype.val_mk {α : Type} {p : α → Prop} (x : α) (h : p x) :
    Subtype.val (Subtype.mk x h) = x := rfl

theorem Init.Subtype.pos_add_pos (a b : Nat) (ha : a >= 1) (hb : b >= 1) : a + b >= 2 := by
  omega

theorem Init.Subtype.clamp_in_range (x lo hi : Int) (h : lo <= hi) :
    let v := if x < lo then lo else if x > hi then hi else x
    lo <= v ∧ v <= hi := by
  omega
