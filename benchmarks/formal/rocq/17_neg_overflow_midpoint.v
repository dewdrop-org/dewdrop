(* Formal Verification Benchmark 17 (NEGATIVE): Broken midpoint `(lo + hi) / 2` overflow bug *)

From Corelib Require Import PrimInt63.
Local Open Scope uint63_scope.

Definition mask32 : int := 4294967295.
Definition add_u32 (a b : int) : int := PrimInt63.land (PrimInt63.add a b) mask32.

Theorem bad_midpoint (lo hi : int)
  (hlo : PrimInt63.leb lo mask32 = true)
  (hhi : PrimInt63.leb hi mask32 = true)
  (hle : PrimInt63.leb lo hi = true) :
  PrimInt63.leb lo (PrimInt63.div (add_u32 lo hi) 2) = true /\
  PrimInt63.leb (PrimInt63.div (add_u32 lo hi) 2) hi = true.
Proof.
  easy.
Qed.
