-- Compatibility baseline (COMPAT_GAP): higher-order function parameter application.

def applyBin (f : Nat → Nat → Nat) (x y : Nat) : Nat := f x y

theorem apply_nat_add (a b : Nat) : applyBin Nat.add a b = a + b := rfl
