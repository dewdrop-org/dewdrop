(* Formal Verification Benchmark 12: Polynomial / ring algebraic identity *)

Local Lemma add_0_r : forall n, n + 0 = n.
Proof.
  intro n. symmetry. apply plus_n_O.
Qed.

Local Lemma add_succ_r : forall n m, n + S m = S (n + m).
Proof.
  intros n m. symmetry. apply plus_n_Sm.
Qed.

Local Lemma add_comm : forall n m, n + m = m + n.
Proof.
  induction n as [|n IH]; intro m; simpl.
  - symmetry. apply add_0_r.
  - rewrite IH, add_succ_r. reflexivity.
Qed.

Local Lemma add_assoc : forall n m p, n + (m + p) = (n + m) + p.
Proof.
  induction n as [|n IH]; intros m p; simpl.
  - reflexivity.
  - f_equal. apply IH.
Qed.

Local Lemma mul_0_r : forall n, n * 0 = 0.
Proof.
  intro n. symmetry. apply mult_n_O.
Qed.

Local Lemma mul_succ_r : forall n m, n * S m = n * m + n.
Proof.
  intros n m. symmetry. apply mult_n_Sm.
Qed.

Local Lemma mul_comm : forall n m, n * m = m * n.
Proof.
  induction n as [|n IH]; intro m; simpl.
  - symmetry. apply mul_0_r.
  - rewrite IH, mul_succ_r, add_comm. reflexivity.
Qed.

Local Lemma mul_add_distr_r : forall n m p, (n + m) * p = n * p + m * p.
Proof.
  induction n as [|n IH]; intros m p; simpl.
  - reflexivity.
  - rewrite IH, add_assoc. reflexivity.
Qed.

Local Lemma mul_add_distr_l : forall n m p, n * (m + p) = n * m + n * p.
Proof.
  intros n m p. rewrite mul_comm, mul_add_distr_r.
  rewrite (mul_comm m n), (mul_comm p n). reflexivity.
Qed.

Theorem sq_add_identity : forall a b : nat,
  (a + b) * (a + b) = a * a + 2 * a * b + b * b.
Proof.
  intros a b.
  rewrite mul_add_distr_r, !mul_add_distr_l.
  rewrite (mul_comm b a).
  simpl (2 * a). rewrite add_0_r, mul_add_distr_r.
  rewrite !add_assoc. reflexivity.
Qed.
