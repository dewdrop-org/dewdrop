-- Wave A Positive 2: `def`/`abbrev` structure-instance `where` syntax & multi-parent `extends`

structure HasX where
  x : UInt64

structure HasY where
  y : UInt64

structure Point extends HasX, HasY where
  tag : UInt64 := 99

def origin : Point where
  x := 0
  y := 0

def mkPoint (a b : UInt64) : Point where
  x := a
  y := b
  tag := a + b

def inlinePt : Point where x := 3; y := 4; tag := 5

def fromBases : Point where
  toHasX := { x := 7 }
  toHasY := { y := 8 }

structure PosNat where
  val : UInt64
  h : val > 0

def fivePos : PosNat where
  val := 5
  h := by omega

structure Ops where
  inc : UInt64 → UInt64
  bias : UInt64

def myOps : Ops where
  inc x := x + 1
  bias := 10

inductive LogCommand where
  | appended (n : UInt64)
  | cleared

structure Layer : Type 1 where
  Cmd : Type
  toRequest : Cmd → UInt64
  version : UInt64

abbrev log : Layer where
  Cmd := LogCommand
  toRequest
    | .appended n => n + 1
    | .cleared => 0
  version := 3

structure Box (α : Type) where
  item : α

inductive Wrap (α : Type) where
  | mk (v : α)

def main : IO UInt32 := do
  let o := origin
  let p := mkPoint 3 4
  let ip := inlinePt
  let fb := fromBases
  let fp := fivePos
  let ops := myOps
  let lg := log
  if o.x == 0 && o.y == 0 && o.tag == 99 &&
     p.x == 3 && p.y == 4 && p.tag == 7 &&
     ip.x == 3 && ip.y == 4 && ip.tag == 5 &&
     fb.x == 7 && fb.y == 8 && fb.tag == 99 &&
     fp.val == 5 && ops.bias == 10 && lg.version == 3 then
    return 0
  else
    return 1
