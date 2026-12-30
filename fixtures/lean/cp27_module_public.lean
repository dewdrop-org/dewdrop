module

-- Regression test for Lean 4.35/4.36 `module` + `public` top-level modifiers.

public def sq4 (n : Nat) : Nat := n * n * n * n

public theorem sq4_zero : sq4 0 = 0 := by rfl

public theorem sq4_two : sq4 2 = 16 := by rfl

public theorem sub_add_public (n : Nat) (h : 1 ≤ n) : n - 1 + 1 = n := by omega

public theorem add_comm_public (a b : Nat) : a + b = b + a := by omega
