-- Wave E Positive Fixture: Layer 10 (`lean_tactic.dew`) Parity & Deepened Tactics

def we_inc (n : Nat) : Nat := n + 1

inductive WeColor where
  | red
  | green
  | blue

inductive WeOpt where
  | none
  | some (v : Nat)

structure WePair where
  fst : Nat
  snd : Nat

-- 1. `rwa`, `erw`, `rw [← h]`, `rw [h] at h2`, `simp [...] at *`
theorem we_rwa_fwd (a b : Nat) (h : a = b) (hb : b > 0) : a > 0 := by
  rwa [h]

theorem we_rwa_rev (a b : Nat) (h : a = b) (ha : a > 0) : b > 0 := by
  rwa [← h]

theorem we_erw_local (a b : Nat) (h : a = b) : a + 1 = b + 1 := by
  erw [h]
  rfl

theorem we_rw_at_hyp (a b : Nat) (h : a = b) (h2 : a + 1 = 10) : b + 1 = 10 := by
  rw [h] at h2
  omega

theorem we_simp_at_star (a b : Nat) (h : a = b) (h2 : a > 3) : b > 3 := by
  simp [h] at *
  omega

-- 2. `simpa [lems] [using h]`
theorem we_simpa_using (a b : Nat) (h : a = b) (hb : b + 2 = 7) : a + 2 = 7 := by
  simpa [h] using hb

-- 3. `ext` & `funext`
theorem we_funext_arith : (fun (x : Nat) => x + 0) = (fun (y : Nat) => y) := by
  funext z
  omega

theorem we_ext_struct (p q : WePair) (h1 : p.fst = q.fst) (h2 : p.snd = q.snd) : p = q := by
  ext
  · omega
  · omega

-- 4. `congr [depth]`
theorem we_congr_basic (a b : Nat) (h : a = b) : we_inc a = we_inc b := by
  congr
  exact h

theorem we_congr_depth (a b : Nat) (h : a = b) : (a + 1) + 2 = (b + 1) + 2 := by
  congr 2
  exact h

theorem we_congr_l10 (a b : Nat) (h : a + 1 = b + 1) : (a + 1) + 2 = (b + 1) + 2 := by
  congr 2
  omega

-- 5. `subst`
theorem we_subst_var (x y : Nat) (h : x = y + 2) : x + 1 = y + 3 := by
  subst x
  omega

-- 6. `injection`
theorem we_injection_succ (a b : Nat) (h : a + 1 = b + 1) : a = b := by
  injection h with hab
  exact hab

-- 7. `revert` & `specialize`
theorem we_revert_intro (a b : Nat) (h : a = b) : a + 2 = b + 2 := by
  revert a h
  intro x hx
  omega

theorem we_specialize_forall (h : ∀ (n : Nat), n + 1 > n) : 5 + 1 > 5 := by
  specialize h 5
  omega

-- 8. `push_neg`, `contrapose`, `contrapose!`
theorem we_push_neg_arith (a b : Nat) (h : a = b) : ¬¬(a = b) := by
  push_neg
  omega

theorem we_contrapose_arith (a b : Nat) (h : ¬(b > 0) → ¬(a > 0)) : a > 0 → b > 0 := by
  contrapose
  exact h

theorem we_contrapose_bang (a b : Nat) (h : b > 0 → a > 0) : ¬(a > 0) → ¬(b > 0) := by
  contrapose!
  exact h

-- 9. `aesop`, `grind`, `nofun`, `nomatch`, `exacts`, `conv => lhs`
theorem we_aesop_arith (a : Nat) : a + 0 = a := by
  aesop

theorem we_grind_arith (a b : Nat) (h : a = b) : a + 1 = b + 1 := by
  grind

theorem we_nofun_contra : (0 = 1) → 2 = 3 := by
  nofun

theorem we_nomatch_contra (h : 0 = 1) : 2 = 3 := by
  nomatch h

theorem we_exacts_pair (a : Nat) (h1 : a > 0) (h2 : a < 10) : a > 0 ∧ a < 10 := by
  constructor
  exacts [h1, h2]

theorem we_conv_lhs (a b : Nat) (h : a = b) : a + 1 = b + 1 := by
  conv => lhs; rw [h]
  rfl

-- 10. `done`, `let`, `delta`, `rename_i`, `generalize`
theorem we_done_after_omega (a : Nat) : a + 1 > a := by
  omega
  done

theorem we_let_binding (a : Nat) : a + a = 2 * a := by
  let d : Nat := a + a
  omega

theorem we_delta_unfold (a : Nat) : we_inc a = a + 1 := by
  delta we_inc
  omega

theorem we_rename_i_hyp (a b : Nat) : a = b → a + 1 = b + 1 := by
  intro _
  rename_i hab
  omega

theorem we_generalize_with_eq (a : Nat) : (a + 1) + (a + 1) = 2 * a + 2 := by
  generalize h : a + 1 = y
  omega

theorem we_generalize_plain (a : Nat) : (a + 1) + 0 = a + 1 := by
  generalize a + 1 = y
  omega

-- 11. `rintro`, deepened `rcases` / `obtain` (n-ary, `_`, `rfl`, `: P := ...`)
theorem we_rintro_tuple (a b c : Nat) : (a > 0 ∧ b > 0 ∧ c > 0) → a + b + c > 0 := by
  rintro ⟨ha, hb, hc⟩
  omega

theorem we_rintro_or (a : Nat) : (a = 1 ∨ a = 2) → a > 0 := by
  rintro (h1 | h2)
  · omega
  · omega

theorem we_rcases_nary_wild_rfl (a b c : Nat) (h : a = b ∧ b > 0 ∧ c > 0) : a + c > 0 := by
  rcases h with ⟨rfl, _, hc⟩
  omega

theorem we_obtain_typed (a : Nat) (ha : a > 5) : a > 0 := by
  obtain ⟨h1, _⟩ : a > 2 ∧ a > 1 := by
    constructor
    · omega
    · omega
  omega

-- 12. `native_decide`, `decide +kernel`, `positivity`, `nlinarith`, `field_simp`
theorem we_native_decide : 3 + 4 = 7 := by
  native_decide

theorem we_decide_kernel : 2 * 5 = 10 := by
  decide +kernel

theorem we_positivity (a b : Nat) : a + b + 1 > 0 := by
  positivity

theorem we_nlinarith (a : Nat) (h : a ≥ 2) : a + a ≥ 4 := by
  nlinarith

theorem we_field_simp (a b : Nat) : (a + b) * 2 = 2 * a + 2 * b := by
  field_simp
  ring

-- 13. `fin_cases` and `interval_cases`
theorem we_fin_cases_fin (x : Fin 4) : x < 4 := by
  fin_cases x <;> omega

theorem we_fin_cases_bool (b : Bool) : b = true ∨ b = false := by
  fin_cases b
  · right; rfl
  · left; rfl

theorem we_interval_cases (x : Nat) (h : 1 ≤ x ∧ x < 4) : x * x < 16 := by
  interval_cases x <;> omega

-- 14. Deepened `cases` / `induction` on `MOD_KIND_ENUM`, `List`/`MathSeq`, `generalizing`
theorem we_cases_enum (c : WeColor) : c = WeColor.red ∨ c = WeColor.green ∨ c = WeColor.blue := by
  cases c with
  | red => left; rfl
  | green => right; left; rfl
  | blue => right; right; rfl

theorem we_cases_list (xs : Seq Nat) : xs.len ≥ 0 := by
  cases xs with
  | nil => omega
  | cons a as => omega

theorem we_induction_generalizing (n m : Nat) : n + m = m + n := by
  induction n generalizing m with
  | zero => omega
  | succ k ih => omega

theorem we_cases_option (o : Option Nat) : 1 + 1 = 2 := by
  cases o with
  | none => omega
  | some v =>
    have hv : v + 1 > v := by omega
    omega

theorem we_cases_payload_enum (o : WeOpt) : 1 + 1 = 2 := by
  cases o with
  | none => omega
  | some v =>
    have hv : v + 1 > v := by omega
    omega

theorem we_induction_list (xs : Seq Nat) : xs.len ≥ 0 := by
  induction xs with
  | nil => omega
  | cons a as ih => omega
