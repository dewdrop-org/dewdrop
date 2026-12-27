-- Corpus 03: Indexed inductive predicate family (`MyEven : Nat → Prop`)
-- Proves concrete evenness, closure under doubling, and closure under addition.

inductive MyEven : Nat → Prop where
  | zero : MyEven 0
  | step (n : Nat) (h : MyEven n) : MyEven (Nat.succ (Nat.succ n))

theorem even_four : MyEven 4 :=
  MyEven.step 2 (MyEven.step 0 MyEven.zero)

theorem even_six : MyEven 6 :=
  MyEven.step 4 even_four

theorem even_add (a b : Nat) (ha : MyEven a) (hb : MyEven b) : MyEven (Nat.add a b) :=
  @MyEven.rec (fun k _ => MyEven (Nat.add a k))
    ha
    (fun k _ ih => MyEven.step (Nat.add a k) ih)
    b
    hb

theorem even_succ_add (a b : Nat) : Nat.add (Nat.succ a) b = Nat.succ (Nat.add a b) := by
  induction b
  · rfl
  · congr
    assumption

theorem even_double (n : Nat) : MyEven (Nat.add n n) := by
  induction n
  · exact MyEven.zero
  · have ih : MyEven (Nat.add n n) := by assumption
    have hshift : Nat.add (Nat.succ n) n = Nat.succ (Nat.add n n) := even_succ_add n n
    have hstep : MyEven (Nat.succ (Nat.succ (Nat.add n n))) := MyEven.step (Nat.add n n) ih
    exact @Eq.subst Nat (fun k => MyEven (Nat.succ k)) (Nat.succ (Nat.add n n)) (Nat.add (Nat.succ n) n) (Eq.symm hshift) hstep

#check even_add
#print axioms even_double
