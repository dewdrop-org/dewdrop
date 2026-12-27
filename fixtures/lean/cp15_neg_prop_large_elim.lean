-- Phase 1 Adversarial Negative 7: Prop impredicative large-elimination violation (`Nonempty Nat -> Nat`).
theorem bad_extract (h : Nonempty Nat) : Nat :=
  Nonempty.rec (fun _ => Nat) (fun x => x) h
