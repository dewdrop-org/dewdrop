-- Wave A Positive 1: Scoped & multi-line `variable`, `open`, `set_option`, `include`, `omit`

section MultiLineVars
variable
  (a : UInt64)
  (b : UInt64)

def sumVars : UInt64 := a + b
end MultiLineVars

section MultiLineProofVars
variable
  (a : Nat)
  (b : Nat)

theorem addVarsComm : a + b = b + a := by
  omega
end MultiLineProofVars

variable (k : UInt64) in
def addOneK : UInt64 := k + 1

variable
  (m : Nat)
  (n : Nat) in
theorem scopedVarComm : m + n = n + m := by
  omega

namespace ScopedA
def val : UInt64 := 10
end ScopedA

namespace ScopedB
def val : UInt64 := 20
end ScopedB

open ScopedA in
def pickA : UInt64 := val

open ScopedB in
def pickB : UInt64 := val

set_option linter.unusedVariables false in def optSameLine (x : UInt64) : UInt64 := 7

set_option pp.all true in
theorem optNextLine : 3 + 4 = 7 := rfl

section IncOmit
variable (p : UInt64) (q : UInt64)
include p

def takesP (x : UInt64) : UInt64 := x + 1

omit p in
def omitsP (x : UInt64) : UInt64 := x + 2

omit p

def afterOmitP (x : UInt64) : UInt64 := x + 3

include q in
def includesQOnce (x : UInt64) : UInt64 := x + 4

def afterScopedQ (x : UInt64) : UInt64 := x + 5
end IncOmit

def main : IO UInt32 := do
  let r1 := sumVars 3 4
  let r2 := addOneK 41
  let r3 := pickA
  let r4 := pickB
  let r5 := optSameLine 99
  let r6 := takesP 99 10
  let r7 := omitsP 10
  let r8 := afterOmitP 10
  let r9 := includesQOnce 88 10
  let r10 := afterScopedQ 10
  if r1 == 7 && r2 == 42 && r3 == 10 && r4 == 20 && r5 == 7 &&
     r6 == 11 && r7 == 12 && r8 == 13 && r9 == 14 && r10 == 15 then
    return 0
  else
    return 1
