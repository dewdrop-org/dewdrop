-- Wave 7 Negative Soundness Check: non-structurally-recursive / ill-typed equation arms must fail closed!
theorem bad_nonterm : ∀ n : Nat, False
  | 0 => bad_nonterm 0
  | n + 1 => bad_nonterm (n + 1)
