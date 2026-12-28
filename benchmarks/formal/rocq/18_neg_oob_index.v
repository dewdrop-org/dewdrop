(* Formal Verification Benchmark 18 (NEGATIVE): Off-by-one index bound violation must fail *)

Theorem bad_next_index (i len : nat) (hi : i <= len) (hlen : len <= 1000) :
  i + 1 <= len.
Proof.
  easy.
Qed.
