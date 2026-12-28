(* Formal Verification Benchmark 16: Concrete executable GCD & LCM specification checks *)

From Corelib Require Import PrimInt63.
Local Open Scope uint63_scope.

Fixpoint gcd_fuel (fuel : nat) (a b : int) : int :=
  match fuel with
  | O => a
  | S k =>
      if PrimInt63.eqb b 0 then a
      else gcd_fuel k b (PrimInt63.mod a b)
  end.

Definition gcd_iter (a b : int) : int := gcd_fuel 64%nat a b.

Definition lcm_u32 (a b : int) : int :=
  let g := gcd_iter a b in
  if PrimInt63.eqb g 0 then 0 else PrimInt63.mul (PrimInt63.div a g) b.

Theorem gcd_lcm_checks :
  gcd_iter 48 18 = 6 /\
  gcd_iter 1071 462 = 21 /\
  gcd_iter 17 13 = 1 /\
  gcd_iter 0 42 = 42 /\
  lcm_u32 12 18 = 36 /\
  lcm_u32 21 6 = 42.
Proof.
  vm_compute. repeat split; reflexivity.
Qed.
