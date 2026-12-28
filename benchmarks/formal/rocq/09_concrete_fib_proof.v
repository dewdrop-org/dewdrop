(* Formal Verification Benchmark 09: Concrete specification / executable proof *)

From Corelib Require Import PrimInt63.
Local Open Scope uint63_scope.

Definition mask32 : int := 4294967295.

Fixpoint fib_go (i : nat) (a b : int) : int :=
  match i with
  | O => a
  | S k => fib_go k b (PrimInt63.land (PrimInt63.add a b) mask32)
  end.

Definition fib_iter (n : nat) : int := fib_go n 0 1.

Theorem fib_checks :
  fib_iter 0%nat = 0 /\
  fib_iter 1%nat = 1 /\
  fib_iter 10%nat = 55 /\
  fib_iter 20%nat = 6765 /\
  fib_iter 30%nat = 832040.
Proof.
  vm_compute. repeat split; reflexivity.
Qed.
