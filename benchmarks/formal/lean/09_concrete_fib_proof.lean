-- Formal Verification Benchmark 09: Concrete specification / executable proof
def fibIter (n : Nat) : UInt32 :=
  let rec go (i : Nat) (a b : UInt32) : UInt32 :=
    match i with
    | 0 => a
    | k + 1 => go k b (a + b)
  go n 0 1

theorem fib_checks :
    fibIter 0 = 0 ∧ fibIter 1 = 1 ∧ fibIter 10 = 55 ∧
    fibIter 20 = 6765 ∧ fibIter 30 = 832040 := by decide
