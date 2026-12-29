(* Formal Verification Benchmark 06: Euclidean GCD termination proof *)

From Corelib.Init Require Import Wf.

Local Lemma le_trans_nat : forall n m p, n <= m -> m <= p -> n <= p.
Proof.
  intros n m p Hnm Hmp. induction Hmp; [exact Hnm | constructor; exact IHHmp].
Qed.

Local Lemma lt_wf_aux : forall n m, m < n -> Acc lt m.
Proof.
  induction n as [|n IH]; intros m Hm.
  - inversion Hm.
  - constructor. intros y Hy. apply IH.
    inversion Hm; subst; [exact Hy | apply le_trans_nat with (S m); [apply le_S, Hy | exact H0]].
Qed.

Local Lemma lt_wf : well_founded lt.
Proof.
  intro n. apply (lt_wf_aux (S n)). apply le_n.
Qed.

Local Lemma sub_lt_succ : forall u y, u <= y -> y - u < S y.
Proof.
  induction u as [|u IH]; intros y H; simpl.
  - destruct y; apply le_n.
  - destruct y as [|y'].
    + inversion H.
    + apply le_S, IH, le_S_n, H.
Qed.

Local Lemma divmod_snd_le : forall x y q u, u <= y -> snd (Nat.divmod x y q u) <= y.
Proof.
  induction x as [|x IH]; intros y q u Hu; simpl.
  - exact Hu.
  - destruct u as [|u'].
    + apply IH, le_n.
    + apply IH, le_trans_nat with (S u'); [apply le_S, le_n | exact Hu].
Qed.

Local Lemma mod_lt : forall a b, 0 < b -> Nat.modulo a b < b.
Proof.
  intros a [|b'] Hb; [inversion Hb |].
  unfold Nat.modulo.
  apply sub_lt_succ, divmod_snd_le, le_n.
Qed.

Definition gcd_nat : nat -> nat -> nat :=
  fun a b =>
    Fix lt_wf (fun _ => nat -> nat)
      (fun b rec a =>
        match b as b' return (b' = b -> nat) with
        | 0 => fun _ => a
        | S b' => fun Heq =>
            let Hb : 0 < b := eq_rect (S b') (fun k => 0 < k) (le_n_S _ _ (le_0_n b')) b Heq in
            rec (Nat.modulo a b) (mod_lt a b Hb) b
        end eq_refl)
      b a.
