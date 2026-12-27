-- Lean 4 `Init.Data.Bool` boolean algebra & kernel-checked disjointness lemmas.

theorem Init.Data.Bool.true_ne_false : Bool.true = Bool.false → False := by
  nofun

theorem Init.Data.Bool.false_ne_true : Bool.false = Bool.true → False := by
  nofun

theorem Init.Data.Bool.not_not (b : Bool) : (!(!b)) = b := by
  decide

theorem Init.Data.Bool.and_comm (a b : Bool) : (a && b) = (b && a) := by
  decide

theorem Init.Data.Bool.or_comm (a b : Bool) : (a || b) = (b || a) := by
  decide

theorem Init.Data.Bool.and_assoc (a b c : Bool) : ((a && b) && c) = (a && (b && c)) := by
  decide

theorem Init.Data.Bool.or_assoc (a b c : Bool) : ((a || b) || c) = (a || (b || c)) := by
  decide

theorem Init.Data.Bool.and_or_distrib (a b c : Bool) :
    (a && (b || c)) = ((a && b) || (a && c)) := by
  decide

theorem Init.Data.Bool.de_morgan_and (a b : Bool) : (!(a && b)) = ((!a) || (!b)) := by
  decide

theorem Init.Data.Bool.de_morgan_or (a b : Bool) : (!(a || b)) = ((!a) && (!b)) := by
  decide
