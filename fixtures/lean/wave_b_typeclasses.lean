-- Wave B Positive Fixture 3:
-- Multi-parent `extends A, B`, class method default implementations (`m (x : α) : Ret := ...`),
-- strict-implicit `⦃...⦄` / `{{...}}` binders in classes/instances, named instance binders
-- `[inst : C α]`, term-mode instances (`:= { ... }` and `:= ⟨...⟩`), and new built-in stdlib
-- class tags (`ToString`, `Inhabited`, `EmptyCollection`, `Membership`, `Insert`, `Singleton`,
-- `GetElem?`, `LawfulBEq`, `Decidable`).

-- 1. Multi-parent class `extends A, B`
class HasBase (α : Type) where
  baseVal : α → UInt64

class HasScale (α : Type) where
  scaleVal : α → UInt64 → UInt64

class ScaledMetric (α : Type) extends HasBase α, HasScale α where
  bonus : α → UInt64 := fun x => HasBase.baseVal x + 1

structure Counter where
  n : UInt64

instance : HasBase Counter where
  baseVal c := c.n

instance : HasScale Counter where
  scaleVal c k := c.n * k

instance : ScaledMetric Counter where
  bonus c := c.n + 5

-- 2. Class method defaults (both binder-style `m (x : α) : Ret := body` and `fun` style)
class Measure (α : Type) where
  raw : α → UInt64
  doubled (x : α) : UInt64 := raw x + raw x
  shifted : α → UInt64 := fun x => raw x + 10

instance : Measure Counter where
  raw c := c.n

-- 3. Strict-implicit class binders `⦃α : Type⦄` and `{{α : Type}}`
class StrictLabel ⦃α : Type⦄ where
  slabel : α → UInt64

class DoubleLabel {{α : Type}} where
  dlabel : α → UInt64

instance : StrictLabel Counter where
  slabel c := c.n + 100

instance : DoubleLabel Counter where
  dlabel c := c.n + 200

-- 4. Named instance binder `[inst : HasBase α]` and term-mode instances `:= { ... }` / `:= ⟨...⟩`
class DerivedTag (α : Type) where
  dtag : α → UInt64

instance [inst : HasBase Counter] : DerivedTag Counter := {
  dtag := fun c => HasBase.baseVal c + 7
}

structure Boxed where
  v : UInt64

instance : HasBase Boxed := ⟨fun b => b.v⟩

-- 5. Built-in stdlib class tags: `ToString`, `Inhabited`, `EmptyCollection`, `Membership`,
--    `Insert`, `Singleton`, `GetElem?`, `LawfulBEq`, `Decidable`
instance : ToString Counter where
  toString _ := "counter"

instance : Inhabited Counter := ⟨Counter.mk 9⟩

instance : EmptyCollection Counter where
  emptyCollection := Counter.mk 0

instance : Membership UInt64 Counter where
  mem x c := x == c.n

instance : Insert UInt64 Counter where
  insert x c := Counter.mk (c.n + x)

instance : Singleton UInt64 Counter where
  singleton x := Counter.mk x

instance : GetElem? Counter UInt64 UInt64 where
  getElem? c i := c.n + i

instance : LawfulBEq Counter where
  eq_of_beq := true

instance : Decidable Counter where
  decide := true

def main : IO UInt32 := do
  let c := Counter.mk 7
  -- Multi-parent `extends HasBase, HasScale` + subclass method
  if HasBase.baseVal c != 7 then return 1
  if HasScale.scaleVal c 6 != 42 then return 2
  if ScaledMetric.bonus c != 12 then return 3
  -- Default methods synthesized from class definition
  if Measure.raw c != 7 then return 4
  if Measure.doubled c != 14 then return 5
  if Measure.shifted c != 17 then return 6
  -- Strict-implicit `⦃...⦄` and `{{...}}` classes
  if StrictLabel.slabel c != 107 then return 7
  if DoubleLabel.dlabel c != 207 then return 8
  -- Named instance binder `[inst : HasBase Counter]` & brace/angle term-mode instances
  if DerivedTag.dtag c != 14 then return 9
  let b := Boxed.mk 33
  if HasBase.baseVal b != 33 then return 10
  -- New built-in stdlib class tags
  let c_ins := Insert.insert (5 : UInt64) c
  if c_ins.n != 12 then return 11
  if !(Membership.mem (12 : UInt64) c_ins) then return 12
  if GetElem?.getElem? c (3 : UInt64) != 10 then return 13
  return 0
