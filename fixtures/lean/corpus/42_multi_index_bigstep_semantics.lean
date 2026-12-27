-- Corpus 42: 2-Index Operational Semantics (`Eval42 : Nat → Nat → Prop`)

inductive Eval42 : Nat → Nat → Prop where
  | skip : ∀ s : Nat, Eval42 s s
  | inc : ∀ s : Nat, Eval42 s (Nat.succ s)
  | seq : ∀ s1 s2 s3 : Nat, Eval42 s1 s2 → Eval42 s2 s3 → Eval42 s1 s3

theorem eval42_zero_to_zero : Eval42 0 0 := Eval42.skip 0

theorem eval42_zero_to_one : Eval42 0 1 := Eval42.inc 0

theorem eval42_zero_to_two : Eval42 0 2 :=
  Eval42.seq 0 1 2 (Eval42.inc 0) (Eval42.inc 1)

theorem eval42_zero_to_three : Eval42 0 3 :=
  Eval42.seq 0 2 3 eval42_zero_to_two (Eval42.inc 2)

theorem eval42_add_two (s : Nat) : Eval42 s (Nat.succ (Nat.succ s)) :=
  Eval42.seq s (Nat.succ s) (Nat.succ (Nat.succ s)) (Eval42.inc s) (Eval42.inc (Nat.succ s))
