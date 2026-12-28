(* Formal Verification Benchmark 02: Division-by-zero safety & quotient upper bound *)

Definition safe_div (a b : nat) (_ : 1 <= b) : nat := Nat.div a b.

Local Lemma le_trans_nat : forall n m p, n <= m -> m <= p -> n <= p.
Proof.
  intros n m p Hnm Hmp. induction Hmp; [exact Hnm | constructor; exact IHHmp].
Qed.

Local Lemma divmod_fst_le : forall x y q u, fst (Nat.divmod x y q u) <= q + x.
Proof.
  induction x as [|x IH]; intros y q u; simpl.
  - rewrite <- plus_n_O. apply le_n.
  - destruct u as [|u'].
    + rewrite <- plus_n_Sm. apply (IH y (S q) y).
    + apply le_trans_nat with (q + x); [apply IH | rewrite <- plus_n_Sm; apply le_S, le_n].
Qed.

Local Lemma div_le_self : forall a b, Nat.div a b <= a.
Proof.
  intros a [|b]; simpl.
  - apply le_0_n.
  - exact (divmod_fst_le a b 0 b).
Qed.

Theorem safe_div_bound : forall (a b : nat) (ha : a <= 1000) (hb1 : 1 <= b) (hb2 : b <= 100),
  safe_div a b hb1 <= 1000.
Proof.
  intros a b ha hb1 _.
  unfold safe_div.
  apply le_trans_nat with a; [apply div_le_self | exact ha].
Qed.
