-- Formal Verification Benchmark 12: Polynomial / ring algebraic identity
theorem sq_add_identity (a b : Nat) :
    (a + b) * (a + b) = a * a + 2 * a * b + b * b := by
  have hcomm : b * a = a * b := Nat.mul_comm b a
  simp only [Nat.mul_add, Nat.add_mul, Nat.two_mul, hcomm]
  omega
