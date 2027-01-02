-- Positive diff fixture: Nat/Int arithmetic with omega, decide, and rfl.

theorem add_comm_const : 17 + 25 = 42 := rfl

theorem nat_linear_bound (a b : Nat) (h1 : a ≤ 10) (h2 : b ≤ 20) : a + b ≤ 30 := by
  omega

theorem int_cancel (x y : Int) : x + y - y = x := by
  omega

theorem concrete_cmp : (7 * 6 = 42) ∧ (3 < 9) := by
  decide
