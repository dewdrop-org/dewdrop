(* Formal Verification Benchmark 01: Scalar contract (clamp bounds) *)

Definition clamp_u32 (x lo hi : nat) : nat :=
  if Nat.ltb x lo then lo else if Nat.ltb hi x then hi else x.

Local Lemma le_trans_nat : forall n m p, n <= m -> m <= p -> n <= p.
Proof.
  intros n m p Hnm Hmp. induction Hmp; [exact Hnm | constructor; exact IHHmp].
Qed.

Local Lemma leb_le : forall n m, Nat.leb n m = true -> n <= m.
Proof.
  induction n as [|n IH]; intros [|m] H; simpl in H.
  - apply le_n.
  - apply le_0_n.
  - discriminate.
  - apply le_n_S, IH, H.
Qed.

Local Lemma leb_gt : forall n m, Nat.leb n m = false -> m < n.
Proof.
  induction n as [|n IH]; intros [|m] H; simpl in H.
  - discriminate.
  - discriminate.
  - apply le_n_S, le_0_n.
  - apply le_n_S, IH, H.
Qed.

Local Lemma lt_le_weak : forall n m, n < m -> n <= m.
Proof.
  intros n m H. unfold lt in H.
  apply le_trans_nat with (S n); [apply le_S, le_n | exact H].
Qed.

Theorem clamp_u32_bounds : forall x lo hi : nat,
  lo <= hi -> lo <= clamp_u32 x lo hi /\ clamp_u32 x lo hi <= hi.
Proof.
  intros x lo hi Hlo.
  unfold clamp_u32, Nat.ltb.
  destruct (Nat.leb (S x) lo) eqn:H1.
  - split; [apply le_n | exact Hlo].
  - destruct (Nat.leb (S hi) x) eqn:H2.
    + split; [exact Hlo | apply le_n].
    + apply leb_gt in H1. apply leb_gt in H2.
      apply le_S_n in H1. apply le_S_n in H2.
      split; assumption.
Qed.
