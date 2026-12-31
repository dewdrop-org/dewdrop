-- Regression test for GitHub issue #259:
-- Namespace-scoped declarations, dotted names, reopened namespaces, `open` resolution,
-- `structure`/`inductive` constructors & projections, `instance` methods, `private` decls,
-- and `where` / `let rec` local helpers must not trigger spurious duplicate declarations.

class Measurable (α : Type) where
  measure : α → UInt64

namespace A
private def secret (x : UInt64) : UInt64 := x + 1
def add (x y : UInt64) : UInt64 := secret x + y
def addNat (x y : Nat) : Nat := x + y
theorem addNat_ok : addNat 2 3 = 5 := rfl
structure Hom where
  val : UInt64
instance : Measurable Hom where
  measure h := h.val + 1
def of (v : UInt64) : Hom := Hom.mk (v + 1)
theorem hom_proj : (Hom.mk 5).val = 5 := rfl
inductive Tag
  | of : Nat → Tag
  | none : Tag
end A

namespace B
private def secret (x : UInt64) : UInt64 := x + 10
def add (x y : UInt64) : UInt64 := secret x + y
def addNat (x y : Nat) : Nat := x + y + 10
theorem addNat_ok : addNat 2 3 = 15 := rfl
structure Hom where
  val : UInt64
instance : Measurable Hom where
  measure h := h.val + 2
def of (v : UInt64) : Hom := Hom.mk (v + 20)
theorem hom_proj : (Hom.mk 7).val = 7 := rfl
inductive Tag
  | of : Nat → Tag
  | none : Tag
end B

-- Reopening a namespace sees earlier declarations in that namespace
namespace A
def addPlus (x y : UInt64) : UInt64 := add x y + 2
theorem addNat_reopen : addNat 4 5 = 9 := rfl
end A

-- Nested namespaces with both `end Outer.Inner` and split `end Other; end Outer`
namespace Outer.Inner
def calc (x : UInt64) : UInt64 := x + 3
end Outer.Inner

namespace Outer.Other
def calc (x : UInt64) : UInt64 := x + 7
end Other
def outerCalc (x : UInt64) : UInt64 := Other.calc x + Inner.calc x
end Outer

-- Dotted declarations outside namespace blocks
def DotA.fn (x : UInt64) : UInt64 := x + 100
def DotB.fn (x : UInt64) : UInt64 := x + 200

-- Scoped `open` inside sections and inside another namespace
section UseA
open A
def viaOpenA (x y : UInt64) : UInt64 := add x y
theorem viaOpenA_nat : addNat 1 2 = 3 := rfl
end UseA

section UseB
open B
def viaOpenB (x y : UInt64) : UInt64 := add x y
theorem viaOpenB_nat : addNat 1 2 = 13 := rfl
end UseB

namespace Consumer
open A
def fromA (x : UInt64) : UInt64 := (of x).val
end Consumer

-- `where` and `let rec` local helpers must not collide with siblings or top-level decls
def useWhere1 (n : UInt64) : UInt64 := rows n
where rows (k : UInt64) : UInt64 := k + 10

def useWhere2 (n : UInt64) : UInt64 := rows n
where rows (k : UInt64) : UInt64 := k + 20

def rows (k : UInt64) : UInt64 := k + 100

def useLetRec1 (n : UInt64) : UInt64 :=
  let rec go (k : UInt64) (acc : UInt64) : UInt64 :=
    if k == 0 then acc else go (k - 1) (acc + 1)
  go n 0

def useLetRec2 (n : UInt64) : UInt64 :=
  let rec go (k : UInt64) (acc : UInt64) : UInt64 :=
    if k == 0 then acc else go (k - 1) (acc + 2)
  go n 0

def go (x : UInt64) : UInt64 := x + 50

theorem cross_ns_calls : A.addNat 2 3 + B.addNat 2 3 = 20 := rfl
theorem qual_struct_proj : (A.Hom.mk 3).val + (B.Hom.mk 4).val = 7 := rfl

def main : IO UInt32 := do
  let v1 := A.add 1 2                           -- 4
  let v2 := B.add 1 2                           -- 13
  let v3 := A.addPlus 1 2                       -- 6
  let v4 := viaOpenA 1 2                        -- 4
  let v5 := viaOpenB 1 2                        -- 13
  let v6 := Outer.outerCalc 1                   -- 12
  let v7 := DotA.fn 1 + DotB.fn 1               -- 302
  let v8 := useWhere1 1 + useWhere2 1 + rows 1  -- 133
  let v9 := useLetRec1 3 + useLetRec2 3 + go 1  -- 60
  let h1 := A.of 5                              -- Hom.mk 6
  let h2 := B.of 5                              -- Hom.mk 25
  let m1 := Measurable.measure h1               -- 7
  let m2 := Measurable.measure h2               -- 27
  let c1 := Consumer.fromA 9                    -- 10
  if v1 == 4 && v2 == 13 && v3 == 6 && v4 == 4 && v5 == 13 &&
     v6 == 12 && v7 == 302 && v8 == 133 && v9 == 60 &&
     h1.val == 6 && h2.val == 25 && m1 == 7 && m2 == 27 && c1 == 10 then
    return 0
  else
    return 1
