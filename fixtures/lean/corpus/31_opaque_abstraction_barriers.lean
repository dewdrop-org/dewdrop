-- Corpus 31: `opaque` & `@[irreducible]` Abstraction Barriers

opaque CorpSecretKey : Nat := 1337

@[irreducible] def corpIrredShift (n : Nat) : Nat := Nat.add n 10

theorem corp_secret_refl : CorpSecretKey = CorpSecretKey := rfl

theorem corp_irred_refl (n : Nat) : corpIrredShift n = corpIrredShift n := rfl

theorem corp_secret_congr (f : Nat → Nat) : f CorpSecretKey = f CorpSecretKey := rfl

theorem corp_irred_symm (a b : Nat) (h : corpIrredShift a = corpIrredShift b) :
    corpIrredShift b = corpIrredShift a :=
  Eq.symm h

theorem corp_irred_trans (a b c : Nat)
    (h1 : corpIrredShift a = corpIrredShift b)
    (h2 : corpIrredShift b = corpIrredShift c) :
    corpIrredShift a = corpIrredShift c :=
  Eq.trans h1 h2

-- `#check_failure` confirms opaque barriers cannot be bypassed by `rfl`!
#check_failure (Eq.refl 1337 : CorpSecretKey = 1337)
