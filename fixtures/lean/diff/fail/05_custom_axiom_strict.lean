-- diff-expect: reject-strict
-- Negative soundness fixture: custom axiom must fail closed under --prove-strict.

axiom forgedFalse : False

theorem badAxiom : 1 = 2 :=
  False.elim forgedFalse
