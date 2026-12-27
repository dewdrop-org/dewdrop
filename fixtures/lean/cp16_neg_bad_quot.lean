-- Adversarial Negative Test (Phase 2):
-- Forged `Quot.lift` proof obligation where `f` does NOT respect relation `r` MUST fail closed (exit 4).

def any_rel (a b : Nat) : Prop := True
def id_nat (n : Nat) : Nat := n

theorem bad_quot_lift :
    @Quot.lift.{1, 1} Nat any_rel Nat id_nat (fun a b _ => rfl) (@Quot.mk.{1} Nat any_rel 0) = 0 :=
  rfl
