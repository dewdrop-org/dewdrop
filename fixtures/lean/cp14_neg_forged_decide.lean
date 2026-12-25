-- CP14 NEGATIVE 12 (Doppio / Kernel Arena): broken `let rec` concrete decide claim must be refuted
def fibBad (n : Nat) : UInt32 :=
  let rec go (i : Nat) (a b : UInt32) : UInt32 :=
    match i with
    | 0 => a
    | k + 1 => go k b (a + b)
  go n 0 1

theorem fib_wrong : fibBad 10 = 54 := by decide
