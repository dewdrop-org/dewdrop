-- Wave 2 E2E interop fixture (Lean provider -> Dew consumer).
-- Compiled together with `fixtures/lean/interop_dew_consumer.dew`.

def lean_add_one (x : UInt64) : UInt64 :=
  x + 1

theorem lean_double_ge (n : Nat) : n + n >= n := by
  omega

theorem lean_u32_xor_cancel (a : UInt32) (b : UInt32) : (a ^^^ b) ^^^ b = a := by
  bv_decide
