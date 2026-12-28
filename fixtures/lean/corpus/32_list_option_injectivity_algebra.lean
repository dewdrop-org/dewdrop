-- Corpus 32: Pure CIC `List` & `Option` Disjointness, Injectivity & Induction

theorem corp_list_nil_ne_cons (x : Nat) (xs : List Nat)
    (h : @Eq (List Nat) List.nil (List.cons x xs)) : False := by
  nomatch h

theorem corp_list_cons_ne_nil (x : Nat) (xs : List Nat)
    (h : @Eq (List Nat) (List.cons x xs) List.nil) : False := by
  nomatch h

theorem corp_list_cons_inj (a b : Nat) (xs ys : List Nat)
    (h : List.cons a xs = List.cons b ys) : (a = b) ∧ (xs = ys) := by
  injection h with hh ht
  constructor
  · exact hh
  · exact ht

theorem corp_opt_none_ne_some (a : Nat)
    (h : @Eq (Option Nat) Option.none (Option.some a)) : False := by
  nomatch h

theorem corp_opt_some_inj (a b : Nat) (h : Option.some a = Option.some b) : a = b := by
  injection h with hab
  exact hab

theorem corp_list_ind_refl (xs : List Nat) : xs = xs := by
  induction xs
  · rfl
  · rfl

theorem corp_opt_ind_refl (o : Option Nat) : o = o := by
  induction o
  · rfl
  · rfl

theorem corp_bool_disjoint : Bool.true = Bool.false → False := by
  nofun
