-- diff-exec: true
-- diff-exec-rc: 42
-- Positive diff fixture (executable): structure + inductive match + IO UInt32 entry.

inductive Op where
  | add
  | mul

structure Pair where
  lhs : UInt32
  rhs : UInt32

def evalPair (op : Op) (p : Pair) : UInt32 :=
  match op with
  | Op.add => p.lhs + p.rhs
  | Op.mul => p.lhs * p.rhs

theorem pair_proj (a b : UInt32) : (Pair.mk a b).lhs = a := rfl

def main : IO UInt32 :=
  pure (evalPair Op.mul (Pair.mk 6 7))
