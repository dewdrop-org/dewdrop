(* Formal Verification Benchmark 10 (NEGATIVE): Broken postcondition must fail verification *)

Theorem bad_add (a b : nat) (ha : a <= 100) (hb : b <= 100) : a + b <= 50.
Proof.
  easy.
Qed.
