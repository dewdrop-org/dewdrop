-- Corpus 29: Mutual Inductives (`CorpMEven` / `CorpMOdd`) & Parity Witnesses

mutual
inductive CorpMEven : Nat → Prop where
  | zero : CorpMEven 0
  | succ : ∀ n : Nat, CorpMOdd n → CorpMEven (Nat.succ n)

inductive CorpMOdd : Nat → Prop where
  | succ : ∀ n : Nat, CorpMEven n → CorpMOdd (Nat.succ n)
end

theorem corp_even_0 : CorpMEven 0 := CorpMEven.zero

theorem corp_odd_1 : CorpMOdd 1 := CorpMOdd.succ 0 corp_even_0

theorem corp_even_2 : CorpMEven 2 := CorpMEven.succ 1 corp_odd_1

theorem corp_odd_3 : CorpMOdd 3 := CorpMOdd.succ 2 corp_even_2

theorem corp_even_4 : CorpMEven 4 := CorpMEven.succ 3 corp_odd_3

theorem corp_odd_5 : CorpMOdd 5 := CorpMOdd.succ 4 corp_even_4

theorem corp_even_plus_two (n : Nat) (h : CorpMEven n) : CorpMEven (Nat.succ (Nat.succ n)) :=
  CorpMEven.succ (Nat.succ n) (CorpMOdd.succ n h)

theorem corp_odd_plus_two (n : Nat) (h : CorpMOdd n) : CorpMOdd (Nat.succ (Nat.succ n)) :=
  CorpMOdd.succ (Nat.succ n) (CorpMEven.succ n h)
