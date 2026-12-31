-- Issue #257 regression library module imported via LEAN_PATH and project root.

structure Lib.Pair where
  fst : Nat
  snd : Nat

def Lib.addTwo (a b : UInt32) : UInt32 :=
  a + b

theorem Lib.addTwo_comm_nat (a b : Nat) : a + b = b + a := by
  omega
