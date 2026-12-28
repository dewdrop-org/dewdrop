(* Formal Verification Benchmark 08: Exhaustive 4096-state bitmask-cover soundness *)

From Corelib Require Import PrimInt63.
Local Open Scope uint63_scope.

Definition bitmask_cover (v : int) : int :=
  let x := PrimInt63.lor v (PrimInt63.lsr v 1) in
  let x := PrimInt63.lor x (PrimInt63.lsr x 2) in
  let x := PrimInt63.lor x (PrimInt63.lsr x 4) in
  let x := PrimInt63.lor x (PrimInt63.lsr x 8) in
  PrimInt63.lor x (PrimInt63.lsr x 16).

Definition check_one (x : int) : bool :=
  let y := bitmask_cover x in
  andb (PrimInt63.leb x y)
       (PrimInt63.eqb (PrimInt63.land (PrimInt63.add y 1) y) 0).

(* Exhaustively check all 2^k states [x, x + 2^k); k = 12, half = 2048 checks 0..4095 *)
Fixpoint check_pow2 (k : nat) (half x : int) : bool :=
  match k with
  | O => check_one x
  | S k' =>
      let h' := PrimInt63.lsr half 1 in
      andb (check_pow2 k' h' x) (check_pow2 k' h' (PrimInt63.add x half))
  end.

Theorem bitmask_cover_sound : check_pow2 12%nat 2048 0 = true.
Proof.
  vm_compute. reflexivity.
Qed.
