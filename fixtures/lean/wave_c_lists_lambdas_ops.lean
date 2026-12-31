-- Wave C Positive Fixture 1: List literals, `·` cdot lambdas, `|>.method`, `<|`, `$`, `∘`,
-- pattern lambdas `fun | ...`, and higher-order List/Array combinators.

structure Point where
  x : UInt64
  y : UInt64

def inc (n : UInt64) : UInt64 := n + 1
def dbl (n : UInt64) : UInt64 := n * 2
def addPair (a b : UInt64) : UInt64 := a + b

def sumList (xs : List UInt64) : UInt64 :=
  xs.foldl (· + ·) 0

def testPatLam (n : UInt64) : UInt64 :=
  n |> (fun | 0 => 100 | k => k + 1)

def testOptPatLam (o : Option UInt64) : UInt64 :=
  o |> (fun | some x => x + 10 | none => 7)

def testComp (x : UInt64) : UInt64 :=
  let h := inc ∘ dbl
  h x

theorem list_lit_proof : [1, 2, 3].length = 3 := by omega
theorem list_empty_proof : ([] : List Nat).length = 0 := by omega
theorem list_append_proof : ([1, 2] ++ [3, 4]).length = 4 := by omega

def main : IO UInt32 := do
  -- 1. List literals `[e1, ...]` & `[]`, passed as arguments
  let xs : List Nat := [1, 2, 3, 4]
  let empty : List Nat := []
  if sumList [10, 20, 12] != 42 then return 1
  if sumList [] != 0 then return 2
  if !empty.isEmpty then return 3
  if xs.isEmpty then return 4

  -- 2. Cdot anonymous functions `(· + 1)`, `(·.field)`, `(· ≤ ·)`, `(· + ·)`
  let mapped := xs.map (· + 10)
  if sumList mapped != 50 then return 5
  let pts : List Point := [Point.mk 3 10, Point.mk 7 20]
  let pxs := pts.map (·.x)
  if sumList pxs != 10 then return 6
  let filtered := xs.filter (· > 2)
  if sumList filtered != 7 then return 7
  if !xs.all (· > 0) then return 8
  if xs.all (· < 4) then return 9
  if !xs.any (· == 3) then return 10
  if xs.any (· > 9) then return 11

  -- 3. `|>.method`, `<|`, `$`, `∘`
  let rlen := xs |>.reverse |>.length
  if rlen != 4 then return 12
  let rev := xs.reverse
  if rev[0]! != 4 then return 13
  let pipeRes := 5 |> (· * 3) |> (· + 2)
  if pipeRes != 17 then return 14
  let rpipe := dbl <| 10 + 11
  if rpipe != 42 then return 15
  let dollarRes := addPair 3 $ 4 * 5
  if dollarRes != 23 then return 16
  let comp1 := (dbl ∘ inc) 5
  if comp1 != 12 then return 17
  if testComp 10 != 21 then return 18

  -- 4. Pattern lambdas `fun | pat => body` & `head?`/`get?`/`toArray`
  if testPatLam 0 != 100 then return 19
  if testPatLam 9 != 10 then return 20
  if testOptPatLam (some 5) != 15 then return 21
  if testOptPatLam none != 7 then return 22
  let cat := [1, 2] ++ [3, 4]
  if sumList cat != 10 then return 23
  let arr := xs.toArray
  if arr.size != 4 then return 24
  let h1 := xs.head?
  if testOptPatLam h1 != 11 then return 25
  let g2 := xs.get? 2
  if testOptPatLam g2 != 13 then return 26
  let g9 := xs.get? 9
  if testOptPatLam g9 != 7 then return 27
  return 0
