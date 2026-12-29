(* Formal Verification Benchmark 13: Bitvector XOR swap & involution identity *)

Inductive bv : nat -> Type :=
| bnil : bv 0
| bcons : forall {n : nat}, bool -> bv n -> bv (S n).

Fixpoint bv_zero (n : nat) : bv n :=
  match n with
  | 0 => bnil
  | S k => bcons false (bv_zero k)
  end.

Fixpoint bv_xor {n : nat} (a : bv n) : bv n -> bv n :=
  match a in bv m return bv m -> bv m with
  | bnil => fun _ => bnil
  | bcons x xs =>
      fun b =>
        match b in bv (S k) return (bv k -> bv k) -> bv (S k) with
        | bcons y ys => fun rec => bcons (xorb x y) (rec ys)
        end (bv_xor xs)
  end.

Local Lemma bv_eta : forall {n} (a : bv (S n)),
  exists h t, a = bcons h t.
Proof.
  intros n a.
  refine (match a in bv m return
            match m return bv m -> Prop with
            | 0 => fun _ => True
            | S k => fun v => exists h t, v = bcons h t
            end a
          with
          | bnil => I
          | bcons h t => ex_intro _ h (ex_intro _ t eq_refl)
          end).
Qed.

Local Lemma xorb_assoc : forall a b c : bool, xorb (xorb a b) c = xorb a (xorb b c).
Proof.
  intros [] [] []; reflexivity.
Qed.

Local Lemma xorb_comm : forall a b : bool, xorb a b = xorb b a.
Proof.
  intros [] []; reflexivity.
Qed.

Local Lemma xorb_self : forall a : bool, xorb a a = false.
Proof.
  intros []; reflexivity.
Qed.

Local Lemma xorb_false_r : forall a : bool, xorb a false = a.
Proof.
  intros []; reflexivity.
Qed.

Local Lemma bv_xor_invol : forall {n} (a b : bv n), bv_xor (bv_xor a b) b = a.
Proof.
  induction a as [|n h t IH]; intro b.
  - reflexivity.
  - destruct (bv_eta b) as [hb [tb ->]].
    simpl. rewrite xorb_assoc, xorb_self, xorb_false_r, IH. reflexivity.
Qed.

Local Lemma bv_xor_comm : forall {n} (a b : bv n), bv_xor a b = bv_xor b a.
Proof.
  induction a as [|n h t IH]; intro b.
  - refine (match b in bv m return
              match m return bv m -> Prop with
              | 0 => fun v => bnil = bv_xor v bnil
              | S _ => fun _ => True
              end b
            with
            | bnil => eq_refl
            | bcons _ _ => I
            end).
  - destruct (bv_eta b) as [hb [tb ->]].
    simpl. rewrite xorb_comm, IH. reflexivity.
Qed.

Definition u32 := bv 32.

Theorem xor_swap_y : forall a b : u32, bv_xor (bv_xor a b) b = a.
Proof.
  intros a b. apply bv_xor_invol.
Qed.

Theorem xor_swap_x : forall a b : u32, bv_xor (bv_xor a b) (bv_xor (bv_xor a b) b) = b.
Proof.
  intros a b.
  rewrite bv_xor_invol, (bv_xor_comm a b), bv_xor_invol.
  reflexivity.
Qed.
