-- Negative Wave 15 fixture: `exacts` with wrong proof type MUST fail closed!
theorem bad_exacts (P Q : Prop) (hp : P) : Q := by
  exacts [hp]
