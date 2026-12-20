-- Formal Verification Benchmark 05: Search loop invariant, early return, termination & result bound
def findLoop (xs : Array UInt32) (target : UInt32) (i : Nat) (hi : i ≤ xs.size) :
    { idx : Nat // idx ≤ xs.size } :=
  if h : i < xs.size then
    if xs[i] == target then ⟨i, by omega⟩
    else findLoop xs target (i + 1) (by omega)
  else
    ⟨xs.size, Nat.le_refl _⟩
termination_by xs.size - i

def findFirst (xs : Array UInt32) (target : UInt32) : { idx : Nat // idx ≤ xs.size } :=
  findLoop xs target 0 (Nat.zero_le _)
