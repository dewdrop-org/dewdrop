-- Issue #258 regression: empty `[]` and non-empty `[e1, e2, ...]` list literals
-- across polymorphic & concrete `def`/`abbrev`, `let`, `if`, `match`, function args,
-- `#guard`, theorems, and native execution.

def f (a : Type) : List a := []
def f_imp {a : Type} : List a := []
def f_single (a : Type) (x : a) : List a := [x]
def f2 : List Nat := []
def f3 : List Nat := [1, 2, 3]
def f4 : List String := ["a", "b"]
def f5 : List (List Nat) := [[1, 2], [], [3]]
def f6 : List (List String) := [["a"], [], ["b", "c"]]

abbrev emptyNat : List Nat := []
abbrev pairNat : List Nat := [10, 20]

def myLen {a : Type} : List a → Nat
  | [] => 0
  | _ :: xs => Nat.succ (myLen xs)

def myHead? {a : Type} : List a → Option a
  | [] => Option.none
  | x :: _ => Option.some x

#guard f Nat == []
#guard [] == f Nat
#guard f2 == List.nil
#guard f3 == 1 :: 2 :: 3 :: []
#guard [1, 2, 3] == List.cons 1 (List.cons 2 (List.cons 3 List.nil))
#guard myLen ([] : List Nat) == 0
#guard myLen [1, 2, 3] == 3
#guard myHead? ([] : List Nat) == Option.none
#guard myHead? [10, 20] == Option.some 10

theorem issue258_empty_eq : f Nat = [] := rfl
theorem issue258_cons_eq : [1, 2] = 1 :: [2] := rfl
theorem issue258_len_empty : List.length ([] : List Nat) = 0 := by simp
theorem issue258_len_lit : List.length [1, 2, 3] = 3 := by simp
theorem issue258_nested : f5 = [[1, 2], [], [3]] := rfl

-- Executable runtime `List` interop (`[]`, `[...]`, `::`, `List.cons`, `List.nil`, `match`, `.length`, `.isEmpty`)
def mkEmptyU32 : List UInt32 := []
def mkNums : List UInt32 := [10, 20, 30]
def mkEmptyStrings : List String := List.nil

def headOrZero (xs : List UInt32) : UInt32 :=
  match xs with
  | [] => 0
  | h :: _ => h

def tailLen (xs : List UInt32) : UInt32 :=
  match xs with
  | [] => 99
  | _ :: t => t.length

def main : IO UInt32 := do
  let e1 : List UInt32 := []
  let e2 := mkEmptyU32
  let xs := mkNums
  let ys : List UInt32 := 5 :: xs
  let zs : List UInt32 := List.cons 1 [2, 3]
  let ss := f4
  let se := mkEmptyStrings
  let chosen : List UInt32 := if e1.isEmpty then [7, 8] else [1]
  if e1.length != 0 || !e1.isEmpty then return 1
  if e2.length != 0 then return 2
  if xs.length != 3 || xs.isEmpty then return 3
  if xs[0] != 10 || xs[1] != 20 || xs[2] != 30 then return 4
  if ys.length != 4 || ys[0] != 5 || ys[1] != 10 then return 5
  if zs.length != 3 || zs[0] != 1 || zs[2] != 3 then return 6
  if ss.length != 2 || se.length != 0 then return 7
  if headOrZero [] != 0 || headOrZero [7, 8, 9] != 7 || headOrZero xs != 10 then return 8
  if tailLen [] != 99 || tailLen xs != 2 then return 9
  if chosen.length != 2 || chosen[0] != 7 || chosen[1] != 8 then return 10
  return 0
