-- Negative soundness fixture: ill-typed proof term for a true proposition.

theorem badProofTerm (P Q : Prop) (hpq : P → Q) (hnq : ¬Q) : ¬P :=
  fun hp => hp
