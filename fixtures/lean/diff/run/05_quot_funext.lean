-- Positive diff fixture: funext and Quot.lift / Quot.mk.

theorem fn_add_comm : (fun x : Nat => x + 1) = (fun x : Nat => 1 + x) := by
  funext x
  omega

def trivialRel (_ _ : Nat) : Prop := True

def ConstQuot := Quot trivialRel

def constVal : ConstQuot → Nat :=
  Quot.lift (fun _ => 7) (fun _ _ _ => rfl)

theorem constVal_mk (n : Nat) : constVal (Quot.mk trivialRel n) = 7 := rfl
