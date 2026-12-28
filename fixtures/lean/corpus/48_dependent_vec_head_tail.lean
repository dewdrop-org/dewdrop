-- Corpus 48: Dependent Length-Indexed Vectors (`Vec48 α n`) Construction & Well-Typedness

inductive Vec48 (α : Type) : Nat → Type where
  | nil : Vec48 α 0
  | cons : ∀ (n : Nat), α → Vec48 α n → Vec48 α (Nat.succ n)

def vec48_zero : Vec48 Nat 0 := Vec48.nil

def vec48_one : Vec48 Nat 1 := Vec48.cons 0 42 Vec48.nil

def vec48_two : Vec48 Nat 2 := Vec48.cons 1 10 vec48_one

def vec48_three : Vec48 Nat 3 := Vec48.cons 2 5 vec48_two

theorem vec48_two_refl : vec48_two = Vec48.cons 1 10 (Vec48.cons 0 42 Vec48.nil) := rfl

theorem vec48_three_refl : vec48_three = Vec48.cons 2 5 vec48_two := rfl

#check vec48_three
#check_failure (vec48_one : Vec48 Nat 2)
