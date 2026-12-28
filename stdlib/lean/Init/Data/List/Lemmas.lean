-- Lean 4 `Init.Data.List.Lemmas` — kernel-verified List disjointness, injectivity & induction.

theorem Init.List.nil_ne_cons (a : Nat) (xs : List Nat)
    (h : @Eq (List Nat) List.nil (List.cons a xs)) : False := by
  nomatch h

theorem Init.List.cons_ne_nil (a : Nat) (xs : List Nat)
    (h : @Eq (List Nat) (List.cons a xs) List.nil) : False := by
  nomatch h

theorem Init.List.cons_inj_head (a b : Nat) (xs ys : List Nat)
    (h : List.cons a xs = List.cons b ys) : a = b := by
  injection h with hh ht
  exact hh

theorem Init.List.cons_inj_tail (a b : Nat) (xs ys : List Nat)
    (h : List.cons a xs = List.cons b ys) : xs = ys := by
  injection h with hh ht
  exact ht

theorem Init.List.cons_inj_both (a b : Nat) (xs ys : List Nat)
    (h : List.cons a xs = List.cons b ys) : (a = b) ∧ (xs = ys) := by
  injection h with hh ht
  constructor
  · exact hh
  · exact ht

theorem Init.List.refl_by_ind (xs : List Nat) : xs = xs := by
  induction xs
  · rfl
  · rfl

theorem Init.List.opt_some_inj (a b : Nat) (h : Option.some a = Option.some b) : a = b := by
  injection h with hab
  exact hab

theorem Init.List.opt_none_ne_some (a : Nat)
    (h : @Eq (Option Nat) Option.none (Option.some a)) : False := by
  nomatch h
