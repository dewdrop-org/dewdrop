-- Wave 9: Tabled SLG Typeclasses (CIC + Executable), Operator/Syntax Desugaring,
-- Transitive Coercions, `CoeFun`, `GetElem`, `OfNat`, and Full Lexicographic / Standalone `deriving`.

-- ============================================================================
-- 1. CIC-Level Tabled SLG Nested Parametric Typeclass Synthesis
-- ============================================================================

class MyBEq (α : Type) where
  myBeq : α → α → Bool

instance : MyBEq Nat where
  myBeq a b := Nat.beq a b

instance : MyBEq Bool where
  myBeq a b := match a with
    | true => b
    | false => match b with
      | true => false
      | false => true

instance [MyBEq α] : MyBEq (Option α) where
  myBeq x y := match x with
    | Option.none => match y with
      | Option.none => true
      | Option.some _ => false
    | Option.some a => match y with
      | Option.none => false
      | Option.some b => MyBEq.myBeq a b

instance [MyBEq α] [MyBEq β] : MyBEq (Prod α β) where
  myBeq p q := match MyBEq.myBeq p.fst q.fst with
    | true => MyBEq.myBeq p.snd q.snd
    | false => false

instance [MyBEq α] : MyBEq (List α) where
  myBeq xs ys := match xs with
    | List.nil => match ys with
      | List.nil => true
      | List.cons _ _ => false
    | List.cons a _ => match ys with
      | List.nil => false
      | List.cons b _ => MyBEq.myBeq a b

def checkEq {α : Type} [MyBEq α] (x y : α) : Bool := MyBEq.myBeq x y

-- Synthesizes `MyBEq (List (Option (Prod Nat Bool)))` via 4-level tabled SLG recursion!
theorem nested_slg_tc_true :
    checkEq (List.cons (Option.some (Prod.mk 7 true)) List.nil)
            (List.cons (Option.some (Prod.mk 7 true)) List.nil) = true := rfl

theorem nested_slg_tc_false :
    checkEq (List.cons (Option.some (Prod.mk 7 true)) List.nil)
            (List.cons (Option.some (Prod.mk 7 false)) List.nil) = false := rfl

-- Superclass `extends` projection in CIC
class MySemi (α : Type) where
  op : α → α → α

class MyMonoid (α : Type) extends MySemi α where
  unit : α

instance : MySemi Nat where
  op a b := Nat.add a b

instance : MyMonoid Nat where
  unit := 0

def useSemi {α : Type} [MyMonoid α] (x : α) : α := MySemi.op x MyMonoid.unit
theorem monoid_extends_semi : useSemi 42 = 42 := rfl

-- Priority override in CIC
class Tagged (α : Type) where
  tagVal : Nat

instance (priority := low) : Tagged Nat where
  tagVal := 1

instance (priority := high) : Tagged Nat where
  tagVal := 99

theorem high_prio_wins : @Tagged.tagVal Nat _ = 99 := rfl

-- ============================================================================
-- 2. Executable Operator Desugaring (`HAdd`, `HMul`, `Neg`, `OfNat`, `GetElem`)
-- ============================================================================

structure Vec2 where
  x : Int64
  y : Int64

instance : HAdd Vec2 Vec2 Vec2 where
  hAdd a b := Vec2.mk (a.x + b.x) (a.y + b.y)

instance : HMul Vec2 Int64 Vec2 where
  hMul v s := Vec2.mk (v.x * s) (v.y * s)

instance : Neg Vec2 where
  neg v := Vec2.mk (0 - v.x) (0 - v.y)

instance : OfNat Vec2 0 where
  ofNat := Vec2.mk 0 0

instance : GetElem Vec2 UInt64 Int64 where
  getElem v i := if i == 0 then v.x else v.y

-- ============================================================================
-- 3. Transitive Coercions (`Meter -> Centimeter -> Millimeter`) & `CoeFun`
-- ============================================================================

structure Meter where
  m : UInt64

structure Centimeter where
  cm : UInt64

structure Millimeter where
  mm : UInt64

instance : Coe Meter Centimeter where
  coe x := Centimeter.mk (x.m * 100)

instance : Coe Centimeter Millimeter where
  coe x := Millimeter.mk (x.cm * 10)

def takeMm (v : Millimeter) : UInt64 := v.mm

def meterToMm (x : Meter) : Millimeter := x

structure LinearFn where
  slope : UInt64
  bias : UInt64

instance : CoeFun LinearFn (fun _ => UInt64 → UInt64) where
  coeFn f x := f.slope * x + f.bias

def applyLinear (f : LinearFn) (x : UInt64) : UInt64 := f x

-- ============================================================================
-- 4. Full Lexicographic `Ord`, Nested-Struct `BEq`/`Hashable`/`Inhabited`,
--    and Standalone `deriving instance ... for ...`
-- ============================================================================

structure KeyPair where
  hi : UInt64
  lo : UInt64

deriving instance BEq, Ord, Hashable, Inhabited, Nonempty for KeyPair

structure NestedBox where
  k : KeyPair
  tag : UInt64
  deriving BEq, Ord, Hashable, Inhabited

def main : IO UInt32 := do
  -- Operator & syntax classes
  let z : Vec2 := 0
  let v1 := Vec2.mk 3 4
  let v2 := Vec2.mk 10 20
  let vsum := v1 + v2 + z
  if vsum[0] != 13 || vsum[1] != 24 then return 1
  let vscaled := v1 * (5 : Int64)
  if vscaled.x != 15 || vscaled.y != 20 then return 2
  let vneg := -v1
  if vneg.x != (0 - 3) || vneg.y != (0 - 4) then return 3

  -- Transitive coercion chaining (call arg, return value, ascription)
  let m := Meter.mk 3
  if takeMm m != 3000 then return 4
  let mm := meterToMm m
  if mm.mm != 3000 then return 5
  let mm2 := (m : Millimeter)
  if mm2.mm != 3000 then return 6

  -- `CoeFun` callable struct
  let lf := LinearFn.mk 3 7
  if applyLinear lf 10 != 37 then return 7

  -- Full lexicographic `Ord` (same `hi`, differing `lo`!) & standalone `deriving`
  let k1 := KeyPair.mk 5 10
  let k2 := KeyPair.mk 5 20
  let k3 := KeyPair.mk 5 10
  if !(k1 < k2) then return 8
  if k2 < k1 then return 9
  if !(k1 == k3) || k1 == k2 then return 10

  -- Nested-struct `BEq` & `Ord`
  let b1 := NestedBox.mk k1 1
  let b2 := NestedBox.mk k2 1
  let b3 := NestedBox.mk k3 1
  if !(b1 == b3) || b1 == b2 then return 11
  if !(b1 < b2) then return 12
  return 0
