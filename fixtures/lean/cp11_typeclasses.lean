-- Wave 5 CP11 E2E fixture: Compile-Time Monomorphized Typeclasses,
-- Superclass `extends`, `deriving`, and `Coe` Coercions (ZERO runtime vtables).
-- Exercises:
--   1. Custom `class Semigroup`, `class Monoid extends Semigroup`,
--      `class Addable`, and `class Scorable`
--   2. Concrete monomorphized `instance`s for `UInt64`, `Int64`, `Nat`, `Int`,
--      and user `structure Vec2` (including priority & named/anonymous instances)
--   3. `deriving BEq, Inhabited` on `structure Vec2`
--   4. `instance : Coe Vec2 UInt64` compile-time coercion
--   5. Verified theorems using class methods (`by omega` / `by ring`)
--   6. Executable `def main : UInt32` calling monomorphized methods & coercions, returning `42`

-- ============================================================================
-- 1. Typeclass Definitions (`class` + superclass `extends`)
-- ============================================================================

class Semigroup (α : Type) where
  mul : α → α → α

class Monoid (α : Type) extends Semigroup α where
  empty : α

class Addable (α : Type) where
  combine : α → α → α
  zeroVal : α

class Scorable (α : Type) where
  score : α → UInt64

-- ============================================================================
-- 2. User Structure with `deriving BEq, Inhabited`
-- ============================================================================

structure Vec2 where
  x : UInt64
  y : UInt64
  deriving BEq, Inhabited

-- ============================================================================
-- 3. Concrete Monomorphized Instances & `Coe`
-- ============================================================================

instance : Semigroup UInt64 where
  mul a b := a * b

instance : Monoid UInt64 where
  empty := 1

instance instSemigroupI64 : Semigroup Int64 where
  mul a b := a + b

instance instMonoidI64 : Monoid Int64 where
  empty := 0

instance : Addable UInt64 where
  combine a b := a + b
  zeroVal := 0

instance : Addable Int64 where
  combine a b := a + b
  zeroVal := 0

instance : Addable Nat where
  combine a b := a + b
  zeroVal := 0

instance : Addable Int where
  combine a b := a + b
  zeroVal := 0

instance : Semigroup Int where
  mul a b := a * b

instance : Addable Vec2 where
  combine a b := Vec2.mk (a.x + b.x) (a.y + b.y)
  zeroVal := Vec2.mk 0 0

instance (priority := low) : Scorable UInt64 where
  score x := x

instance (priority := high) : Scorable Vec2 where
  score v := v.x + v.y

instance : Coe Vec2 UInt64 where
  coe v := v.x + v.y

-- ============================================================================
-- 4. Verified Theorems Using Class Methods (`by omega` / `by ring`)
-- ============================================================================

theorem cp11_addable_nat_comm (a b : Nat) :
    combine a b = combine b a := by
  omega

theorem cp11_addable_nat_assoc (a b c : Nat) :
    combine (combine a b) c = combine a (combine b c) := by
  omega

theorem cp11_addable_nat_le_left (a b : Nat) :
    a ≤ combine a b := by
  omega

theorem cp11_semigroup_int_comm (a b : Int) :
    Semigroup.mul a b = Semigroup.mul b a := by
  ring

theorem cp11_addable_int_distrib (a b c : Int) :
    Semigroup.mul a (combine b c) = combine (Semigroup.mul a b) (Semigroup.mul a c) := by
  ring

-- ============================================================================
-- 5. Executable Entry Point Returning `42`
-- ============================================================================

def run_cp11 : UInt32 :=
  let v1 : Vec2 := Vec2.mk 10 5
  let v2 : Vec2 := Vec2.mk 3 4
  let v3 : Vec2 := combine v1 v2
  let s_vec : UInt64 := score v3
  let c_val : UInt64 := (v1 : UInt64)
  let two : UInt64 := 2
  let m_u64 : UInt64 := Monoid.mul two two
  let one_m : UInt64 := Monoid.empty
  let a_i64 : Int64 := 5
  let b_i64 : Int64 := -5
  let z_i64 : Int64 := combine a_i64 b_i64
  let v0 : Vec2 := Inhabited.default
  let eq_ok : Bool := BEq.beq v0 (Vec2.mk 0 0)
  let eq_penalty : UInt64 := if eq_ok then 0 else 100
  let i64_penalty : UInt64 := if z_i64 == 0 then 0 else 100
  let total : UInt64 := s_vec + c_val + m_u64 + one_m + eq_penalty + i64_penalty
  if total == 42 then 42 else 1

def main : UInt32 :=
  run_cp11
