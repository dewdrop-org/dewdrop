-- Corpus 17: Dependent `Subtype` & `Fin` Modular Arithmetic Refinements
-- Verifies safe `Fin` bounds, modular wrapping, and subtype witness extraction.

theorem subtype_pos_add (x : { n : Nat // n > 0 }) (y : { m : Nat // m > 0 }) :
    x.val + y.val >= 2 := by
  omega

theorem subtype_bounded_mid (lo : { a : Nat // a ≤ 100 }) (hi : { b : Nat // b ≤ 200 }) (h : lo.val ≤ hi.val) :
    lo.val + (hi.val - lo.val) / 2 ≤ 200 := by
  omega

theorem fin_add_mod_lt (n : Nat) (hn : n > 0) (i : Fin n) (j : Fin n) :
    (i.val + j.val) % n < n := by
  omega

theorem fin_next_wrap (n : Nat) (hn : n > 0) (i : Fin n) :
    (if i.val + 1 < n then i.val + 1 else 0) < n := by
  omega

theorem fin_distance_lt (n : Nat) (i : Fin n) (j : Fin n) :
    (if i.val ≤ j.val then j.val - i.val else i.val - j.val) < n := by
  omega
