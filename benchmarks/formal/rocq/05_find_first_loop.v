(* Formal Verification Benchmark 05: Search loop invariant, early return, termination & result bound *)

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

Local Lemma sub_succ_lt : forall n i, i < n -> n - S i < n - i.
Proof.
  induction n as [|n IH]; intros [|i] H.
  - inversion H.
  - inversion H.
  - simpl. destruct n; apply le_n.
  - simpl. apply IH, le_S_n, H.
Qed.

Local Lemma lt_le_weak : forall n m, n < m -> n <= m.
Proof.
  intros n m H. apply le_trans_nat with (S n); [apply le_S, le_n | exact H].
Qed.

Fixpoint nth_safe (xs : list int) (i : nat) : i < length xs -> int :=
  match xs, i with
  | nil, _ => fun H => False_rect _ (match H in _ <= m return match m with 0 => False | S _ => True end with le_n _ => I | le_S _ _ _ => I end)
  | cons x _, 0 => fun _ => x
  | cons _ tl, S i' => fun H => nth_safe tl i' (le_S_n _ _ H)
  end.

Definition find_loop (xs : list int) (target : int) :
    forall (d : nat) (i : nat), i <= length xs -> d = length xs - i -> { idx : nat | idx <= length xs } :=
  Fix lt_wf (fun d => forall i, i <= length xs -> d = length xs - i -> { idx : nat | idx <= length xs })
    (fun d rec i Hi Hd =>
      match lt_dec_nat i (length xs) with
      | left Hlt =>
          if PrimInt63.eqb (nth_safe xs i Hlt) target then
            exist _ i (lt_le_weak i (length xs) Hlt)
          else
            rec (length xs - S i)
                (eq_rect_r (fun k => length xs - S i < k) (sub_succ_lt (length xs) i Hlt) Hd)
                (S i) Hlt eq_refl
      | right _ => exist _ (length xs) (le_n _)
      end).

Definition find_first (xs : list int) (target : int) : { idx : nat | idx <= length xs } :=
  find_loop xs target (length xs) 0 (le_0_n _)
    (match length xs with 0 => eq_refl | S _ => eq_refl end).
