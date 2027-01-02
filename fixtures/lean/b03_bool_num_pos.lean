-- Issue #295 B03 Positive: valid Bool, Decidable Prop, Bool.toNat, comparisons, and logical ops.

def Bool.toNat (b : Bool) : Nat :=
  if b then 1 else 0

def b03_if_bool (b : Bool) : Nat :=
  if b then 1 else 0

def b03_if_prop (x y : Nat) : Nat :=
  if x < y then x else y

def b03_if_dite (x y : Nat) : Nat :=
  if h : x ≤ y then y - x else 0

def b03_to_nat (b : Bool) : Nat :=
  Bool.toNat b + Bool.toNat true + Bool.toNat false

def b03_cmp_ops (a b : Nat) (c : UInt32) : Bool :=
  (a == b) || (a != b) || (a < b) || (a <= b) || (c >= 48 && c <= 57)

def b03_bool_ops (a b : Bool) : Bool :=
  (a && !b) || ((!a) && b) || (a == b)

def b03_decide_prop (x y : Nat) : Bool :=
  decide (x < y)

def b03_let_bool (x : Nat) : Nat :=
  let zero : Bool := x == 0
  if zero then 10 else 20

def b03_shadow_true (true : Nat) : Nat := true

def b03_match_inline (c : Bool) : Nat := match c with | true => 1 | false => 2

def b03_curried_fn (x : Nat) (y : Bool) : Nat := if y then x else 0

def b03_use_curried : Nat := (b03_curried_fn 2) true

def b03_pick {α : Type} (x : α) (b : Bool) : α := x

def b03_use_pick : Nat := b03_pick 2 true

def b03_inf_flag := true

def b03_use_inf : Bool := b03_inf_flag

def b03_io_bool : IO Bool := do
  return true

def b03_unless_ok (b : Bool) : IO Unit := do
  unless b do
    let ok : Bool := true
    if ok then pure () else pure ()

theorem b03_pos_to_nat : Bool.toNat true = 1 := by rfl
theorem b03_pos_not : !false = true := by rfl
theorem b03_pos_and : (true && false) = false := by rfl
theorem b03_pos_or : (false || true) = true := by rfl

def main : IO Unit := do
  let n1 : Nat := b03_if_bool true
  let n2 : Nat := b03_if_prop 3 7
  let n3 : Nat := b03_let_bool 0
  let n4 : Nat := b03_to_nat true
  let ok : Bool := b03_bool_ops true false && b03_cmp_ops n1 n2 50
  if ok && n3 == 10 && n4 == 2 then pure () else pure ()
