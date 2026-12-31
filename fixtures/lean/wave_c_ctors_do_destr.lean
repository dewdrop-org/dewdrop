-- Wave C Positive Fixture 2: Leading-dot `.ctor`, explicit `@fn`, Option indexing `a[i]?`,
-- destructuring `let`, `if let` (expression & `do`), and `do`-block `pure` + `for` destructuring.

inductive Codec where
  | raw
  | dagCbor
  | dagJson

structure Pair2 where
  fst : UInt64
  snd : UInt64

def codecId (c : Codec) : UInt64 :=
  match c with
  | .raw => 1
  | .dagCbor => 2
  | .dagJson => 3

def unwrapCodec (o : Option Codec) : UInt64 :=
  if let some .dagCbor := o then
    99
  else if let some c := o then
    codecId c
  else
    0

def myId {α : Type} (x : α) : α := x

def addTwo {α : Type} (a b : UInt64) : UInt64 := a + b

def testExprDestr (p : Pair2) (xs : List UInt64) : UInt64 :=
  let ⟨a, b⟩ := p
  let headVal := if let h :: _ := xs then h else 0
  let emptyBonus := if let [] := xs then 100 else 0
  a + b + headVal + emptyBonus

def computePure (n : UInt64) : IO UInt64 := do
  let doubled := n * 2
  pure (doubled + 1)

def main : IO UInt32 := do
  -- 1. Leading-dot `.ctor` as argument & inside `some .ctor`
  if codecId .raw != 1 then return 1
  if codecId .dagCbor != 2 then return 2
  if unwrapCodec (some .dagCbor) != 99 then return 3
  if unwrapCodec (some .dagJson) != 3 then return 4
  if unwrapCodec none != 0 then return 5

  -- 2. Explicit `@fn`
  if @myId Nat 42 != 42 then return 6
  if @addTwo Nat 15 27 != 42 then return 7
  let o1 : Option Nat := @Option.some Nat 77
  let o2 : Option Nat := @Option.none Nat
  let v1 := if let some x := o1 then x else 0
  let v2 := if let some x := o2 then x else 88
  if v1 != 77 then return 8
  if v2 != 88 then return 9

  -- 3. Option indexing `a[i]?`
  let xs : List Nat := [10, 20, 30]
  let hit := if let some v := xs[1]? then v else 0
  let miss := if let some v := xs[5]? then v else 999
  if hit != 20 then return 10
  if miss != 999 then return 11

  -- 4. Destructuring `let` (`⟨a, b⟩` and `(a, b)`) in expr and `do`
  let p := Pair2.mk 13 29
  if testExprDestr p [5, 6] != 47 then return 12
  if testExprDestr p [] != 142 then return 13
  let ⟨x, y⟩ := p
  if x + y != 42 then return 14
  let tup := (7, 8)
  let (ta, tb) := tup
  if ta * tb != 56 then return 15

  -- 5. `if let` inside `do`
  let mut acc : Nat := 0
  if let some v := xs[2]? then
    acc := acc + v
  else
    acc := 1
  if acc != 30 then return 16

  if let some v := xs[9]? then
    acc := 999
  else
    acc := acc + 5
  if acc != 35 then return 17

  -- 6. `do` `pure` and `for` loops (including `for (k, v) in ...`)
  let pr ← computePure 20
  if pr != 41 then return 18

  let mut sum1 : Nat := 0
  for elem in [1, 2, 3, 4, 5] do
    sum1 := sum1 + elem
  if sum1 != 15 then return 19

  let pairs := [(1, 10), (2, 20), (3, 30)]
  let mut sumK : Nat := 0
  let mut sumV : Nat := 0
  for (k, v) in pairs do
    sumK := sumK + k
    sumV := sumV + v
  if sumK != 6 then return 20
  if sumV != 60 then return 21

  return 0
