-- Corpus 37: Number Theory & Polynomial Identities (Brahmagupta-Fibonacci, Lagrange, Cubes, Divisibility)

-- Brahmagupta-Fibonacci two-square identity
theorem brahmagupta_fibonacci (a b c d : Int) :
    (a * a + b * b) * (c * c + d * d) =
    (a * c - b * d) * (a * c - b * d) + (a * d + b * c) * (a * d + b * c) := by
  ring

-- Difference of fourth powers
theorem diff_fourth_powers (x y : Int) :
    x * x * x * x - y * y * y * y = (x - y) * (x + y) * (x * x + y * y) := by
  ring

-- Sum of cubes identity
theorem sum_of_cubes (x y : Int) :
    x * x * x + y * y * y = (x + y) * (x * x - x * y + y * y) := by
  ring

-- Sophie Germain identity: a^4 + 4*b^4 = (a^2 + 2*b^2 + 2*a*b)*(a^2 + 2*b^2 - 2*a*b)
theorem sophie_germain (a b : Int) :
    a * a * a * a + 4 * b * b * b * b =
    (a * a + 2 * b * b + 2 * a * b) * (a * a + 2 * b * b - 2 * a * b) := by
  ring

-- Linear divisibility & modular remainder bounds
theorem div_linear_combo (d x y k1 k2 : Int) :
    (d * k1) * x + (d * k2) * y = d * (k1 * x + k2 * y) := by
  ring

theorem euclid_rem_bounds (qd r d n : Nat) (hd : d >= 1) (hdiv : n = qd + r) (hr : r < d) :
    qd <= n ∧ n < qd + d := by
  omega
