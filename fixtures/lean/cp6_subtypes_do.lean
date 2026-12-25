-- Wave 3 CP6 E2E fixture: Lean 4 Subtypes (`{ x : T // P x }`), `Fin n`,
-- `Subtype.mk` / `Fin.mk` / `⟨v, h⟩`, `.val` / `.property` / `.isLt`,
-- and zero-AST imperative `do`-notation (`let`, `let ←`, `let mut`, `:=`,
-- `if`, `while`, `for i in [:n]`, `for i in [a:b]`, `return`, braced `do`),
-- plus verified bounds-safe array & range indexing!

-- --- 1. Subtypes: `{ x : UInt32 // x > 0 }` and `{ x : Int // x ≥ 0 }` ---

def pos_add_one (x : { x : UInt32 // x > 0 ∧ x < 1000 }) : { r : UInt32 // r > 1 } :=
  ⟨x.val + 1, by omega⟩

def make_pos_u32 (x : UInt32) : { r : UInt32 // r > 0 } :=
  if x == 0 then Subtype.mk 1 (by omega) else ⟨x, by omega⟩

def abs_nonneg (x : Int) : { r : Int // r ≥ 0 } :=
  if x ≥ 0 then ⟨x, by omega⟩ else ⟨-x, by omega⟩

theorem subtype_pos_prop (x : { x : UInt32 // x > 0 }) : x.val ≥ 1 := by
  omega

theorem subtype_nonneg_prop (y : { y : Int // y ≥ 0 }) : y.val + 1 > 0 := by
  omega

theorem subtype_property_access (y : { y : Int // y ≥ 0 }) : y.property := by
  omega

-- --- 2. `Fin n` parameters, returns, `Fin.mk`, `⟨v, h⟩`, `.val`, `.isLt` ---

def fin_val_u32 (n : UInt32) (i : Fin n) : UInt32 :=
  i.val

def fin_zero (n : { n : UInt32 // n > 0 }) : Fin n.val :=
  Fin.mk 0 (by omega)

def fin_clamp (n : { n : UInt32 // n > 0 }) (k : UInt32) : Fin n.val :=
  if k < n.val then ⟨k, by omega⟩ else ⟨0, by omega⟩

def fin5_clamp (k : UInt32) : Fin 5 :=
  if k < 5 then ⟨k, by omega⟩ else ⟨0, by omega⟩

theorem fin_is_lt_thm (n : Nat) (i : Fin n) : i.isLt := by
  omega

theorem fin_lt_bound (n : Nat) (i : Fin n) : i.val < n := by
  omega

-- --- 3. Verified bounds-safe array & range functions ---

def safe_get_u32 (arr : Array UInt32) (i : Fin arr.size) : UInt32 :=
  arr[i]

def sum_array_u32 (arr : Array UInt32) : UInt32 := do
  let mut acc : UInt32 := 0
  for i in [:arr.size] do
    acc := acc + arr[i]
  return acc

-- --- 4. `do`-notation: `let`, `let ←`, `let mut`, `:=`, `if`, `for`, `while`, `return`, braced `do` ---

def sum_range_u32 (n : UInt32) : UInt32 := do
  let mut total : UInt32 := 0
  for i in [:n] do
    total := total + i
  return total

def sum_interval_u32 (lo hi : UInt32) (h : lo ≤ hi) : UInt32 := do
  let mut total : UInt32 := 0
  for i in [lo:hi] do
    -- invariant i <= hi
    -- decreases hi - i
    total := total + i
  return total

def countdown_steps (n : UInt32) : UInt32 := do
  let mut rem : UInt32 := n
  let mut steps : UInt32 := 0
  while rem > 0 do
    -- invariant rem <= n
    -- decreases rem
    rem := rem - 1
    steps := steps + 1
  return steps

def clamp_do (x : UInt32) : UInt32 := do
  if x == 0 then
    return 1
  let mut v : UInt32 := x
  if v > 50 then
    v := 50
  return v

def braced_do_test (x : UInt32) : UInt32 := do {
  let mut acc : UInt32 := x;
  acc := acc + 5;
  return acc
}

def helper_io (v : UInt32) : IO UInt32 := do
  IO.println "cp6"
  return v + 2

def main : IO UInt32 := do
  let p : { x : UInt32 // x > 0 ∧ x < 1000 } := ⟨9, by omega⟩
  let q := pos_add_one p
  let r := make_pos_u32 0
  let s1 := sum_range_u32 6
  let s1b := sum_interval_u32 2 6
  let s2 := countdown_steps 7
  let c1 := clamp_do 0
  let c2 := clamp_do 80
  let b1 := braced_do_test 10
  let h1 ← helper_io 3
  let arr : Array UInt32 := #[10, 20, 30, 40]
  let mut e2 : UInt32 := 0
  if h : 2 < arr.size then
    let idx : Fin arr.size := ⟨2, h⟩
    e2 := safe_get_u32 arr idx
  let arr_sum := sum_array_u32 arr
  let f0 := fin_zero ⟨5, by omega⟩
  let fc := fin_clamp ⟨5, by omega⟩ 3
  let f5 := fin5_clamp 3
  let fcheck := fin_val_u32 5 f5
  if q.val == 10 && r.val == 1 && s1 == 15 && s1b == 14 && s2 == 7 &&
     c1 == 1 && c2 == 50 && b1 == 15 && h1 == 5 &&
     e2 == 30 && arr_sum == 100 && f0.val == 0 && fc.val == 3 && fcheck == 3 then
    return 0
  else
    return 1
