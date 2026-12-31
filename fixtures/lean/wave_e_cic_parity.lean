-- Wave E Positive Fixture: Layer 20 (`lean_cic_elab.dew`) CIC Tactic & Expression Parity

structure WePt where
  x : Nat
  y : Nat

-- 1. `def ... where` struct-instance body & `{ ... }` struct literal
def we_origin : WePt where
  x := 0
  y := 0

def we_pt_lit : WePt := { x := 3, y := 4 }

theorem we_origin_x : we_origin.x = 0 := rfl
theorem we_pt_lit_y : we_pt_lit.y = 4 := rfl

-- 2. `if c then t else e` elaborated to `Bool.rec`
def we_choose (b : Bool) (x y : Nat) : Nat :=
  if b then x else y

theorem we_choose_true (x y : Nat) : we_choose true x y = x := rfl
theorem we_choose_false (x y : Nat) : we_choose false x y = y := rfl

-- 3. List literals `[a, b]` / `[]` and `::` elaborated to `List.cons` / `List.nil`
def we_list_empty : List Nat := []
def we_list_three : List Nat := [1, 2, 3]
def we_list_cons : List Nat := 1 :: [2, 3]

theorem we_list_lit_eq : we_list_three = we_list_cons := rfl
theorem we_list_nil_eq : we_list_empty = List.nil := rfl

-- 4. `·` cdot lambdas `(· + 1)` and `(· + ·)`
def we_add1 : Nat → Nat := (· + 1)
def we_add2 : Nat → Nat → Nat := (· + ·)

theorem we_cdot_eval1 : we_add1 4 = 5 := rfl
theorem we_cdot_eval2 : we_add2 2 3 = 5 := rfl

-- 5. CIC tactics: `done`, `let`, `delta`, `rename_i`, `generalize`, `rintro`, `native_decide`, `decide +kernel`, `erw`, `contrapose!`, `fin_cases`
theorem we_cic_done (a : Nat) : a = a := by
  rfl
  done

theorem we_cic_let (a : Nat) : a + 1 = a + 1 := by
  let b : Nat := a + 1
  rfl

theorem we_cic_delta : we_add1 2 = 3 := by
  delta we_add1
  rfl

theorem we_cic_rename_i (P : Prop) : P → P := by
  intro
  rename_i hp
  exact hp

theorem we_cic_generalize (a b : Nat) : a + b = a + b := by
  generalize a + b = s
  rfl

theorem we_cic_generalize_h (a : Nat) : a = a := by
  generalize h : a = s
  rfl

theorem we_cic_rintro_and (P Q : Prop) : P ∧ Q → P := by
  rintro ⟨hp, _⟩
  exact hp

theorem we_cic_rintro_or (P Q : Prop) : P ∨ Q → Q ∨ P := by
  rintro (hp | hq)
  · right
    exact hp
  · left
    exact hq

theorem we_cic_rintro_rfl (a b : Nat) (P : Nat → Prop) : a = b → P b → P a := by
  rintro rfl hb
  exact hb

theorem we_cic_native_decide : 2 + 2 = 4 := by
  native_decide

theorem we_cic_decide_kernel : 3 * 3 = 9 := by
  decide +kernel

theorem we_cic_erw (a b : Nat) (P : Nat → Prop) (h : a = b) (hb : P b) : P a := by
  erw [h]
  exact hb

theorem we_cic_contrapose_bang (P Q : Prop) (h : Q → P) : ¬P → ¬Q := by
  contrapose!
  exact h

theorem we_cic_fin_cases_bool (b : Bool) : we_choose b 1 1 = 1 := by
  fin_cases b
  · rfl
  · rfl
