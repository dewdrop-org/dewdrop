-- Wave 3 CP8 Negative Fixture: Adversarial FALSE theorems
-- EVERY theorem in this file is mathematically FALSE and MUST be rejected
-- by Dewdrop `--prove` with exit code 4 (fail-closed, zero false positives!).

theorem neg_false_ring_add_mul (a b : Int) : a + b = a * b := by
  ring

theorem neg_false_tauto_converse (P Q : Bool) : (P → Q) → (Q → P) := by
  tauto

theorem neg_false_nat_sub_underflow : (3 : Nat) - 5 = 2 := by
  norm_num

theorem neg_false_nat_sub_nonzero : (3 : Nat) - 5 ≠ 0 := by
  omega

theorem neg_false_omega_disj (a b : Nat) (h : a = 1 ∨ b = 2) : a = 1 := by
  omega

theorem neg_false_norm_num_pow : (2 : Nat) ^ 10 = 1023 := by
  norm_num

theorem neg_false_decide_mul : (7 : Nat) * 8 = 55 := by
  decide

theorem neg_false_simp_all (a b c : Int) (h : a = b) : a = c := by
  simp_all
