(* Formal Verification Benchmark 07: Exhaustive 256-state ASCII character-class disjointness *)

From Corelib Require Import PrimInt63.
Local Open Scope uint63_scope.

Definition is_digit (c : int) : bool :=
  andb (PrimInt63.leb 48 c) (PrimInt63.leb c 57).

Definition is_letter (c : int) : bool :=
  orb (andb (PrimInt63.leb 65 c) (PrimInt63.leb c 90))
      (andb (PrimInt63.leb 97 c) (PrimInt63.leb c 122)).

Definition check_one (c : int) : bool :=
  negb (andb (is_digit c) (is_letter c)).

(* Exhaustively check all 2^k states [x, x + 2^k); k = 8, half = 128 checks 0..255 *)
Fixpoint check_pow2 (k : nat) (half x : int) : bool :=
  match k with
  | O => check_one x
  | S k' =>
      let h' := PrimInt63.lsr half 1 in
      andb (check_pow2 k' h' x) (check_pow2 k' h' (PrimInt63.add x half))
  end.

Theorem ascii_digit_letter_disjoint : check_pow2 8%nat 128 0 = true.
Proof.
  vm_compute. reflexivity.
Qed.
