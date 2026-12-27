-- Corpus 57: `induction ... generalizing` Across `Nat`, `List`, `Option` & `Bool`

theorem c57_nat_zero_add (n : Nat) : Nat.add 0 n = n := by
  induction n
  · rfl
  · congr; assumption

theorem c57_nat_add_zero_gen (n k : Nat) : Nat.add n 0 = n := by
  induction n generalizing k
  · intro k0; rfl
  · intro k1; rfl

theorem c57_list_gen (xs : List Nat) (k : Nat) : xs = xs := by
  induction xs generalizing k
  · intro k0; rfl
  · intro k1; rfl

theorem c57_opt_gen (o : Option Nat) (k : Nat) : o = o := by
  induction o generalizing k
  · intro k0; rfl
  · intro k1; rfl

theorem c57_bool_cases (b : Bool) : b = b := by
  cases b
  · rfl
  · rfl
