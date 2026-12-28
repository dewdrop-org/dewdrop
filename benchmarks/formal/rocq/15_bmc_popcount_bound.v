(* Formal Verification Benchmark 15: Exhaustive 256-state 8-bit popcount soundness *)

From Corelib Require Import PrimInt63.
Local Open Scope uint63_scope.

Definition popcount8 (x : int) : int :=
  PrimInt63.add
    (PrimInt63.add
      (PrimInt63.add (PrimInt63.land x 1) (PrimInt63.land (PrimInt63.lsr x 1) 1))
      (PrimInt63.add (PrimInt63.land (PrimInt63.lsr x 2) 1) (PrimInt63.land (PrimInt63.lsr x 3) 1)))
    (PrimInt63.add
      (PrimInt63.add (PrimInt63.land (PrimInt63.lsr x 4) 1) (PrimInt63.land (PrimInt63.lsr x 5) 1))
      (PrimInt63.add (PrimInt63.land (PrimInt63.lsr x 6) 1) (PrimInt63.land (PrimInt63.lsr x 7) 1))).

Definition eqb_bool (a b : bool) : bool :=
  match a, b with
  | true, true => true
  | false, false => true
  | _, _ => false
  end.

Definition check_one (x : int) : bool :=
  let c := popcount8 x in
  let comp := popcount8 (PrimInt63.sub 255 x) in
  andb (PrimInt63.leb c 8)
       (andb (eqb_bool (PrimInt63.eqb c 0) (PrimInt63.eqb x 0))
             (PrimInt63.eqb (PrimInt63.add c comp) 8)).

(* Exhaustively check all 2^k states [x, x + 2^k); k = 8, half = 128 checks 0..255 *)
Fixpoint check_pow2 (k : nat) (half x : int) : bool :=
  match k with
  | O => check_one x
  | S k' =>
      let h' := PrimInt63.lsr half 1 in
      andb (check_pow2 k' h' x) (check_pow2 k' h' (PrimInt63.add x half))
  end.

Theorem popcount8_sound : check_pow2 8%nat 128 0 = true.
Proof.
  vm_compute. reflexivity.
Qed.
