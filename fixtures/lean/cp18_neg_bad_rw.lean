-- Adversarial Negative Test (Phase 4):
-- `by rfl` on a false equality `1 = 2` MUST fail closed in `cic_kernel.dew` (exit 4).

theorem bad_tac_rfl : (1 : Nat) = 2 := by
  rfl
