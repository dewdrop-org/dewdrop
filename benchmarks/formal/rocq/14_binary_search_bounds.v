(* Formal Verification Benchmark 14: Binary search loop invariant, overflow-free midpoint & bounds *)

From Corelib Require Import PrimInt63.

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

Local Lemma lt_dec_nat : forall n m, {n < m} + {m <= n}.
Proof.
  induction n as [|n IH]; intros [|m].
  - right. apply le_n.
  - left. apply le_n_S, le_0_n.
  - right. apply le_0_n.
  - destruct (IH m) as [H|H]; [left | right]; apply le_n_S, H.
Qed.

Local Lemma add_le_mono_l : forall n m p, n <= m -> p + n <= p + m.
Proof.
  intros n m p H. induction p as [|p IH]; simpl; [exact H | apply le_n_S, IH].
Qed.

Local Lemma add_le_mono_r : forall n m p, n <= m -> n + p <= m + p.
Proof.
  intros n m p H. induction H; simpl; [apply le_n | apply le_S, IHle].
Qed.

Local Lemma add_sub_eq : forall a b, a <= b -> a + (b - a) = b.
Proof.
  induction a as [|a IH]; intros [|b] H; simpl.
  - reflexivity.
  - reflexivity.
  - inversion H.
  - f_equal. apply IH, le_S_n, H.
Qed.

Local Lemma sub_add_distr_l : forall a b c, b <= a -> a - (b + c) = (a - b) - c.
Proof.
  induction a as [|a IH]; intros [|b] c H; simpl.
  - reflexivity.
  - inversion H.
  - reflexivity.
  - apply IH, le_S_n, H.
Qed.

Local Lemma div2_le : forall n, Nat.div2 n <= n.
Proof.
  intro n. induction n as [n IH] using (well_founded_induction lt_wf).
  destruct n as [|[|n']]; simpl.
  - apply le_n.
  - apply le_0_n.
  - apply le_n_S, le_S, IH. apply le_n_S, le_S, le_n.
Qed.

Local Lemma div2_lt : forall n, 0 < n -> Nat.div2 n < n.
Proof.
  intros [|[|n']] H; simpl.
  - inversion H.
  - apply le_n.
  - apply le_n_S, le_n_S, div2_le.
Qed.

Local Lemma le_le_add_r : forall a b, a <= a + b.
Proof.
  induction a as [|a IH]; intro b; simpl; [apply le_0_n | apply le_n_S, IH].
Qed.

Local Lemma lt_le_weak : forall n m, n < m -> n <= m.
Proof.
  intros n m H. apply le_trans_nat with (S n); [apply le_S, le_n | exact H].
Qed.

Local Lemma sub_pos : forall a b, a < b -> 0 < b - a.
Proof.
  induction a as [|a IH]; intros [|b] H; simpl.
  - inversion H.
  - apply le_n_S, le_0_n.
  - inversion H.
  - apply IH, le_S_n, H.
Qed.

Local Lemma sub_lt_l : forall a b c, a < b -> b <= c -> c - b < c - a.
Proof.
  induction a as [|a IH]; intros [|b] [|c] Hab Hbc; simpl.
  - inversion Hab.
  - inversion Hab.
  - inversion Hbc.
  - destruct c as [|c']; [inversion Hbc; subst; apply le_n |].
    assert (Hsub : forall x y, x - y <= x).
    { induction x as [|x IHx]; intros [|y]; simpl; [apply le_n | apply le_n | apply le_n | apply le_S, IHx]. }
    apply le_n_S, Hsub.
  - inversion Hab.
  - inversion Hab.
  - inversion Hbc.
  - apply IH; apply le_S_n; assumption.
Qed.

Local Lemma sub_lt_r : forall a b c, a <= b -> b < c -> b - a < c - a.
Proof.
  induction a as [|a IH]; intros [|b] [|c] Hab Hbc; simpl.
  - inversion Hbc.
  - apply Hbc.
  - inversion Hbc.
  - apply Hbc.
  - inversion Hab.
  - inversion Hab.
  - inversion Hbc.
  - apply IH; apply le_S_n; assumption.
Qed.

Fixpoint nth_safe (xs : list int) (i : nat) : i < length xs -> int :=
  match xs, i with
  | nil, _ => fun H => False_rect _ (match H in _ <= m return match m with 0 => False | S _ => True end with le_n _ => I | le_S _ _ _ => I end)
  | cons x _, 0 => fun _ => x
  | cons _ tl, S i' => fun H => nth_safe tl i' (le_S_n _ _ H)
  end.

Local Lemma mid_lt_hi : forall lo hi, lo < hi -> lo + Nat.div2 (hi - lo) < hi.
Proof.
  intros lo hi Hlt.
  assert (Hpos : 0 < hi - lo) by (apply sub_pos, Hlt).
  assert (Hd : Nat.div2 (hi - lo) < hi - lo) by (apply div2_lt, Hpos).
  unfold lt in *.
  apply le_trans_nat with (lo + (hi - lo)).
  - rewrite plus_n_Sm. apply add_le_mono_l, Hd.
  - rewrite (add_sub_eq lo hi (lt_le_weak _ _ Hlt)). apply le_n.
Qed.

Definition bsearch_loop (xs : list int) (target : int) :
    forall (d : nat) (lo hi : nat),
      lo <= hi -> hi <= length xs -> d = hi - lo ->
      { idx : nat | idx <= length xs } :=
  Fix lt_wf
    (fun d => forall lo hi, lo <= hi -> hi <= length xs -> d = hi - lo -> { idx : nat | idx <= length xs })
    (fun d rec lo hi Hlo Hhi Hd =>
      match lt_dec_nat lo hi with
      | left Hlt =>
          let mid := lo + Nat.div2 (hi - lo) in
          let Hmid_hi : mid < hi := mid_lt_hi lo hi Hlt in
          let Hmid_len : mid < length xs := le_trans_nat (S mid) hi (length xs) Hmid_hi Hhi in
          let v := nth_safe xs mid Hmid_len in
          if PrimInt63.eqb v target then
            exist _ mid (lt_le_weak mid (length xs) Hmid_len)
          else if PrimInt63.ltb v target then
            let Hlo_mid : lo < S mid := le_n_S lo mid (le_le_add_r lo (Nat.div2 (hi - lo))) in
            rec (hi - S mid)
                (eq_rect_r (fun k => hi - S mid < k) (sub_lt_l lo (S mid) hi Hlo_mid Hmid_hi) Hd)
                (S mid) hi Hmid_hi Hhi eq_refl
          else
            let Hlo_le_mid : lo <= mid := le_le_add_r lo (Nat.div2 (hi - lo)) in
            rec (mid - lo)
                (eq_rect_r (fun k => mid - lo < k) (sub_lt_r lo mid hi Hlo_le_mid Hmid_hi) Hd)
                lo mid Hlo_le_mid (lt_le_weak mid (length xs) Hmid_len) eq_refl
      | right _ => exist _ (length xs) (le_n _)
      end).

Definition bsearch_u32 (xs : list int) (target : int) : { idx : nat | idx <= length xs } :=
  bsearch_loop xs target (length xs) 0 (length xs) (le_0_n _) (le_n _)
    (match length xs with 0 => eq_refl | S _ => eq_refl end).
