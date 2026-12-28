(* Formal Verification Benchmark 04: Loop invariant, array bounds safety & termination *)

From Corelib Require Import PrimInt63.

Local Lemma lt_wf_aux : forall n m, m < n -> Acc lt m.
Proof.
  induction n as [|n IH]; intros m Hm.
  - inversion Hm.
  - constructor. intros y Hy. apply IH.
    inversion Hm; subst; [exact Hy |].
    assert (Htr : forall a b c, a <= b -> b <= c -> a <= c).
    { intros a b c Hab Hbc. induction Hbc; [exact Hab | constructor; exact IHHbc]. }
    apply Htr with (S m); [apply le_S, Hy | exact H0].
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
  - simpl. rewrite <- (match n with 0 => eq_refl | S _ => eq_refl end : n - 0 = n).
    induction n; [apply le_n | apply le_n].
  - simpl. apply IH, le_S_n, H.
Qed.

Fixpoint nth_safe (xs : list int) (i : nat) : i < length xs -> int :=
  match xs, i with
  | nil, _ => fun H => False_rect _ (match H in _ <= m return match m with 0 => False | S _ => True end with le_n _ => I | le_S _ _ _ => I end)
  | cons x _, 0 => fun _ => x
  | cons _ tl, S i' => fun H => nth_safe tl i' (le_S_n _ _ H)
  end.

Definition sum_loop (xs : list int) : forall (d : nat) (i : nat) (acc : int),
    i <= length xs -> d = length xs - i -> int :=
  Fix lt_wf (fun d => forall (i : nat) (acc : int), i <= length xs -> d = length xs - i -> int)
    (fun d rec i acc Hi Hd =>
      match lt_dec_nat i (length xs) with
      | left Hlt =>
          let v := nth_safe xs i Hlt in
          rec (length xs - S i)
              (eq_rect_r (fun k => length xs - S i < k) (sub_succ_lt (length xs) i Hlt) Hd)
              (S i) (PrimInt63.add acc v) Hlt eq_refl
      | right _ => acc
      end).

Definition sum_array (xs : list int) : int :=
  sum_loop xs (length xs) 0 0%uint63 (le_0_n _)
    (match length xs with 0 => eq_refl | S _ => eq_refl end).
