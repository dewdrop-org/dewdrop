-- Wave 2 E2E interop fixture (Lean consumer of Dew functions and lemmas).
-- Compiled together with `fixtures/lean/interop_dew_defs.dew`.
-- Expected exit code: 42.

theorem lean_uses_dew_inc_gt (n : Nat) : n + 1 > n := by
  exact dew_inc_gt n

theorem lean_uses_dew_inc_gt_have (n : Nat) : n + 2 > n := by
  have h : n + 1 > n := dew_inc_gt n
  omega

def main : UInt32 :=
  let v := dew_triple 14
  if v == 42 then 42 else 1
