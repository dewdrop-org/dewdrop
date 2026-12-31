-- Issue #257 regression test: multi-module import + Lean.Environment + Std.Data.HashSet +
-- implicit Init.Control prelude (ReaderT, StateT, Except, ReaderM, StateM).
import Lib.Math
import Lean.Environment
import Std.Data.HashSet

def appConstName (info : Lean.ConstantInfo) : Lean.Name :=
  Lean.ConstantInfo.name info

def appConstType (info : Lean.ConstantInfo) : Lean.Expr :=
  Lean.ConstantInfo.type info

def appEnvId (env : Lean.Environment) : Lean.Environment :=
  env

def appPairSum (p : Lib.Pair) : Nat :=
  p.fst + p.snd

theorem app_imported_comm (x y : Nat) : x + y = y + x :=
  Lib.addTwo_comm_nat x y

theorem app_monad_transformers (m : ReaderT Nat (StateT Nat (Except String)) Nat) :
    m = m := rfl

theorem app_reader_run (r : ReaderM Nat Nat) :
    ReaderM.run r 7 = r 7 := rfl

theorem app_state_run (s : StateM Nat Nat) :
    StateM.run s 0 = s 0 := rfl

theorem app_except_bind (x : Nat) (f : Nat → Except String Nat) :
    Except.bind (@Except.ok String Nat x) f = f x := rfl

theorem app_hashset_id (s : Std.HashSet Lean.Name) :
    s = s := rfl

def main : UInt32 :=
  let s := Lib.addTwo 20 22
  if s == 42 then 0 else 1
