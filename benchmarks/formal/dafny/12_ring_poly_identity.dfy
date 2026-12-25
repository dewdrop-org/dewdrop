// Formal Verification Benchmark 12: Polynomial / ring algebraic identity
lemma SqAddIdentity(a: nat, b: nat)
  ensures (a + b) * (a + b) == a * a + 2 * a * b + b * b
{}
