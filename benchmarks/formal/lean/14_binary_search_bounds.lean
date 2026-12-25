-- Formal Verification Benchmark 14: Binary search loop invariant, overflow-free midpoint & bounds
def bsearchLoop (xs : Array UInt32) (target : UInt32) (lo hi : Nat)
    (hlo : lo ≤ hi) (hhi : hi ≤ xs.size) : { idx : Nat // idx ≤ xs.size } :=
  if h : lo < hi then
    let mid := lo + (hi - lo) / 2
    have hmid : mid < xs.size := by omega
    let v := xs[mid]
    if v == target then ⟨mid, by omega⟩
    else if v < target then
      bsearchLoop xs target (mid + 1) hi (by omega) hhi
    else
      bsearchLoop xs target lo mid (by omega) (by omega)
  else
    ⟨xs.size, Nat.le_refl _⟩
termination_by hi - lo

def bsearchU32 (xs : Array UInt32) (target : UInt32) : { idx : Nat // idx ≤ xs.size } :=
  bsearchLoop xs target 0 xs.size (Nat.zero_le _) (Nat.le_refl _)
