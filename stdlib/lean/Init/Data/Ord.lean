-- Lean 4 `Init.Data.Ord` — Total ordering (`lt`/`eq`/`gt`) reflexivity & antisymmetry laws.

inductive InitOrd where
  | lt
  | eq
  | gt

def InitOrd.swap (o : InitOrd) : InitOrd :=
  match o with
  | InitOrd.lt => InitOrd.gt
  | InitOrd.eq => InitOrd.eq
  | InitOrd.gt => InitOrd.lt

theorem Init.Ord.swap_lt : InitOrd.swap InitOrd.lt = InitOrd.gt := rfl

theorem Init.Ord.swap_eq : InitOrd.swap InitOrd.eq = InitOrd.eq := rfl

theorem Init.Ord.swap_gt : InitOrd.swap InitOrd.gt = InitOrd.lt := rfl

theorem Init.Ord.trichotomy (a b : Int) : a < b ∨ a = b ∨ a > b := by
  omega
