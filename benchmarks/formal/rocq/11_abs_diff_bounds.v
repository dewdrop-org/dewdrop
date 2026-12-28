(* Formal Verification Benchmark 11: Symmetric absolute difference & upper bound *)

Definition abs_diff (a b : nat) : nat :=
  if Nat.leb b a then a - b else b - a.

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

Local Lemma le_antisym_nat : forall n m, n <= m -> m <= n -> n = m.
Proof.
  induction n as [|n IH]; intros [|m] H1 H2.
  - reflexivity.
  - inversion H2.
  - inversion H1.
  - f_equal. apply IH; apply le_S_n; assumption.
Qed.

Local Lemma sub_le_self : forall a b, a - b <= a.
Proof.
  induction a as [|a IH]; intros [|b]; simpl.
  - apply le_n.
  - apply le_n.
  - apply le_n.
  - apply le_S, IH.
Qed.

Local Lemma lt_not_le : forall n m, n < m -> m <= n -> False.
Proof.
  induction n as [|n IH]; intros [|m] Hlt Hle.
  - inversion Hlt.
  - inversion Hle.
  - inversion Hlt.
  - apply (IH m); apply le_S_n; assumption.
Qed.

Theorem abs_diff_symm_bound : forall a b : nat,
  abs_diff a b = abs_diff b a /\ (abs_diff a b <= a \/ abs_diff a b <= b).
Proof.
  intros a b. unfold abs_diff.
  destruct (Nat.leb b a) eqn:Hba; destruct (Nat.leb a b) eqn:Hab.
  - apply leb_le in Hba. apply leb_le in Hab.
    assert (Heq : a = b) by (apply le_antisym_nat; assumption).
    subst. split; [reflexivity | left; apply sub_le_self].
  - split; [reflexivity | left; apply sub_le_self].
  - split; [reflexivity | right; apply sub_le_self].
  - exfalso. apply leb_gt in Hba. apply leb_gt in Hab.
    apply (lt_not_le a b Hba).
    apply le_trans_nat with (S b); [apply le_S, le_n | exact Hab].
Qed.
