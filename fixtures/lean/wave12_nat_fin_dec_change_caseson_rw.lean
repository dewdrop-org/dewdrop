-- Wave 12: Nat/Fin Decidable prelude, decide/Bool.and/or, prefix `¬` precedence,
-- strict `rw` + `_` wildcards + `ite_eq_right` fallback, `change`/`show` wildcards,
-- untyped `match`, parameterized `let`, `(expr (by ...)).symm`, `Ind.casesOn`,
-- `congrArg (S.op _)`, untyped `fun` inference, and explicit calls to generalized `ih`.

theorem w12_nat_order_helpers (a b : Nat) (h : a < b) : a < Nat.succ b :=
  Nat.lt_succ_of_lt h

theorem w12_nat_not_lt_prefix (a b : Nat) (h : ¬ a < b) : b ≤ a :=
  (Nat.not_lt).mp h

theorem w12_nat_succ_inj (a b : Nat) (h : Nat.succ a = Nat.succ b) : a = b :=
  Nat.succ.inj h

theorem w12_nat_dec_eq (a b : Nat) : Decidable (a = b) := Nat.decEq a b
theorem w12_nat_dec_le (a b : Nat) : Decidable (a ≤ b) := Nat.decLe a b
theorem w12_nat_dec_lt (a b : Nat) : Decidable (a < b) := Nat.decLt a b

theorem w12_fin_helpers {n : Nat} (a b : Fin n) (h : a.val = b.val) :
    Fin.succ a = Fin.succ b := by
  have hab : a = b := Fin.eq_of_val_eq h
  rw [hab]

theorem w12_fin_elim0 (x : Fin 0) : False := Fin.elim0 x

theorem w12_fin_dec_eq {n : Nat} (a b : Fin n) : Decidable (a = b) := Fin.decEq a b

theorem w12_decide_roundtrip (a b : Nat) (h : a < b) :
    decide (a < b) = true := decide_eq_true h

theorem w12_of_decide_true (a b : Nat) (h : decide (a < b) = true) : a < b :=
  of_decide_eq_true h

theorem w12_decide_false_roundtrip (a b : Nat) (h : ¬ a < b) :
    decide (a < b) = false := decide_eq_false h

theorem w12_of_decide_false (a b : Nat) (h : decide (a < b) = false) : ¬ a < b :=
  of_decide_eq_false h

theorem w12_bool_and_or : (true && false) = false ∧ (false || true) = true :=
  ⟨rfl, rfl⟩

theorem w12_ite_eq_right_fallback (P Q : Prop) [Decidable P] [Decidable Q]
    (h : P ↔ Q) (hp : ¬ P) (x y : Nat) :
    (if Q then x else y) = y := by
  rw [ite_eq_right (fun hq => hp (h.mpr hq))]

theorem w12_pow_strict_rw (a : Nat) : a ^ 2 = a * a := by
  rw [Nat.pow_succ, Nat.pow_succ, Nat.pow_zero, Nat.one_mul]

structure AddMag (R : Type) where
  zero : R
  add : R → R → R
  neg : R → R
  add_comm : ∀ x y : R, add x y = add y x
  add_assoc : ∀ x y z : R, add (add x y) z = add x (add y z)
  add_neg : ∀ x : R, add x (neg x) = zero
  add_zero : ∀ x : R, add x zero = x

theorem w12_neg_eq {R : Type} (C : AddMag R) {a b : R} (h : C.add a b = C.zero) :
    b = C.neg a := by
  have h1 : C.add (C.neg a) (C.add a b) = C.add (C.neg a) C.zero :=
    congrArg (C.add (C.neg a)) h
  rw [← C.add_assoc, C.add_comm (C.neg a) a, C.add_neg, C.add_comm C.zero b, C.add_zero, C.add_zero] at h1
  exact h1

theorem w12_paren_by_symm {R : Type} (C : AddMag R) (a : R) :
    C.neg (C.neg a) = a :=
  (w12_neg_eq C (by rw [C.add_comm, C.add_neg])).symm

theorem w12_rw_wildcard_and_change {R : Type} (C : AddMag R) (a b c : R) :
    C.add (C.add a b) c = C.add a (C.add b c) := by
  change C.add (C.add a _) _ = _
  rw [C.add_assoc a b _]

theorem w12_congr_arg_field_proj {R : Type} (C : AddMag R) {a b : R} (x : R) (h : a = b) :
    C.add x a = C.add x b :=
  congrArg (C.add _) h

theorem w12_untyped_match_arith (b : Bool) :
    1 + (match b with | true => 2 | false => 3) = (match b with | true => 3 | false => 4) := by
  cases b <;> rfl

theorem w12_param_let (a : Nat) : a + 1 = a + 1 :=
  let inc (x : Nat) : Nat := x + 1
  Eq.refl (inc a)

inductive W12Letter where
  | two : W12Letter
  | three : W12Letter

def w12_letter_val (c : W12Letter) : Nat :=
  W12Letter.casesOn c 2 3

theorem w12_cases_on_custom : w12_letter_val .two = 2 ∧ w12_letter_val .three = 3 :=
  ⟨rfl, rfl⟩

def w12_nat_is_zero (n : Nat) : Nat :=
  Nat.casesOn n 1 (fun _ => 0)

theorem w12_cases_on_nat : w12_nat_is_zero 0 = 1 ∧ w12_nat_is_zero 5 = 0 :=
  ⟨rfl, rfl⟩

section GenIH
variable {R : Type} (C : AddMag R)

def w12_sum_below (f : Nat → R) : Nat → R
  | 0 => C.zero
  | n + 1 => C.add (f 0) (w12_sum_below (fun i => f (i + 1)) n)

theorem w12_sum_below_congr (f g : Nat → R) (n : Nat) (h : ∀ i, i < n → f i = g i) :
    w12_sum_below C f n = w12_sum_below C g n := by
  induction n generalizing f g with
  | zero => rfl
  | succ k ih =>
    show C.add (f 0) (w12_sum_below C (fun i => f (i + 1)) k) =
      C.add (g 0) (w12_sum_below C (fun i => g (i + 1)) k)
    rw [h 0 (Nat.zero_lt_succ k), ih (fun i => f (i + 1)) (fun i => g (i + 1)) (fun i hi => h (i + 1) (Nat.succ_lt_succ hi))]

theorem w12_untyped_fun_infer (f : Nat → R) :
    w12_sum_below C (fun i => C.add (f i) C.zero) 1 = C.add (C.add (f 0) C.zero) C.zero :=
  rfl

end GenIH
