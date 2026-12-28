-- Lean 4 `Init.ByCases` — Classical case splitting & conditional branch laws.

theorem Init.ByCases.split_em (P Q : Prop) (h1 : P → Q) (h2 : ¬P → Q) : Q := by
  by_cases hp : P
  · exact h1 hp
  · exact h2 hp

theorem Init.ByCases.ite_same (c : Bool) (a : Int) : (if c then a else a) = a := by
  omega

theorem Init.ByCases.ite_true (a b : Int) : (if true then a else b) = a := by
  omega

theorem Init.ByCases.ite_false (a b : Int) : (if false then a else b) = b := by
  omega
