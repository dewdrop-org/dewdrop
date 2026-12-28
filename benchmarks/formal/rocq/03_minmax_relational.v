(* Formal Verification Benchmark 03: Relational min/max postconditions *)

Definition min_u64 (a b : nat) : nat := if Nat.ltb a b then a else b.
Definition max_u64 (a b : nat) : nat := if Nat.ltb b a then a else b.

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
  intros n m H. apply le_trans_nat with (S n); [apply le_S, le_n | exact H].
Qed.

Theorem min_u64_le : forall a b : nat, min_u64 a b <= a /\ min_u64 a b <= b.
Proof.
  intros a b. unfold min_u64, Nat.ltb.
  destruct (Nat.leb (S a) b) eqn:H.
  - apply leb_le in H. split; [apply le_n | apply lt_le_weak, H].
  - apply leb_gt in H. apply le_S_n in H. split; [exact H | apply le_n].
Qed.

Theorem max_u64_ge : forall a b : nat, a <= max_u64 a b /\ b <= max_u64 a b.
Proof.
  intros a b. unfold max_u64, Nat.ltb.
  destruct (Nat.leb (S b) a) eqn:H.
  - apply leb_le in H. split; [apply le_n | apply lt_le_weak, H].
  - apply leb_gt in H. apply le_S_n in H. split; [exact H | apply le_n].
Qed.
