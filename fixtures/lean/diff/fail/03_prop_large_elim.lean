-- Negative soundness fixture: Prop large elimination into Type (MyOr -> Nat).

inductive MyOr (P Q : Prop) : Prop where
  | inl : P → MyOr P Q
  | inr : Q → MyOr P Q

def badLargeElim (P Q : Prop) (h : MyOr P Q) : Nat :=
  MyOr.rec (fun _ => 0) (fun _ => 1) h
