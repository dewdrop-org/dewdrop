-- Corpus 14: Euclidean GCD Well-Founded Termination & Arithmetic Properties
-- Proves termination via `termination_by b` and verifies concrete & relational properties.

def euclidGcd (a b : Nat) : Nat :=
  if b == 0 then a else euclidGcd b (a % b)
termination_by b

theorem gcd_mod_decreases (a b : Nat) (hb : b > 0) :
    a % b < b := by
  omega

theorem gcd_div_rem_by_2 (a : Nat) :
    2 * (a / 2) + a % 2 = a := by
  omega

theorem gcd_div_rem_by_7 (a : Nat) :
    7 * (a / 7) + a % 7 = a := by
  omega

theorem gcd_concrete_48_18 : euclidGcd 48 18 = 6 := by
  decide

theorem gcd_concrete_1071_462 : euclidGcd 1071 462 = 21 := by
  decide

theorem gcd_concrete_coprime : euclidGcd 35 64 = 1 := by
  decide

theorem gcd_concrete_zero : euclidGcd 42 0 = 42 := by
  decide
