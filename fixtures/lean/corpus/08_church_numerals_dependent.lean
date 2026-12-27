-- Corpus 08: Higher-Order Church Numerals & Algebraic Laws in CIC
-- Proves Church arithmetic (`cZero`, `cOne`, `cSucc`, `cAdd`, `cMul`) satisfies monoid laws via `funext`.

abbrev Church (α : Type) := (α → α) → α → α

def cZero (α : Type) : Church α := fun _ x => x
def cOne (α : Type) : Church α := fun f x => f x
def cSucc (α : Type) (n : Church α) : Church α := fun f x => f (n f x)
def cAdd (α : Type) (m n : Church α) : Church α := fun f x => m f (n f x)
def cMul (α : Type) (m n : Church α) : Church α := fun f x => m (n f) x

theorem cAdd_zero_left (α : Type) (n : Church α) : cAdd α (cZero α) n = n := by
  funext f
  funext x
  rfl

theorem cAdd_zero_right (α : Type) (n : Church α) : cAdd α n (cZero α) = n := by
  funext f
  funext x
  rfl

theorem cAdd_assoc (α : Type) (a b c : Church α) :
    cAdd α (cAdd α a b) c = cAdd α a (cAdd α b c) := by
  funext f
  funext x
  rfl

theorem cMul_one_left (α : Type) (n : Church α) : cMul α (cOne α) n = n := by
  funext f
  funext x
  rfl

theorem cMul_one_right (α : Type) (n : Church α) : cMul α n (cOne α) = n := by
  funext f
  funext x
  rfl

theorem cMul_assoc (α : Type) (a b c : Church α) :
    cMul α (cMul α a b) c = cMul α a (cMul α b c) := by
  funext f
  funext x
  rfl

theorem cTwo_plus_two_eq_four :
    cAdd Nat (cSucc Nat (cOne Nat)) (cSucc Nat (cOne Nat)) Nat.succ 0 = 4 := by
  rfl

#print axioms cMul_assoc
#guard cAdd Nat (cSucc Nat (cOne Nat)) (cSucc Nat (cOne Nat)) Nat.succ 0 == 4
