-- Corpus 50: Classical Algebraic Identities (Lagrange, Binomial, Cubics, Quartics via `ring`)

theorem alg50_binomial_cube (a b : Int) :
    (a + b) * (a + b) * (a + b) = a * a * a + 3 * a * a * b + 3 * a * b * b + b * b * b := by
  ring

theorem alg50_diff_cubes (a b : Int) :
    a * a * a - b * b * b = (a - b) * (a * a + a * b + b * b) := by
  ring

theorem alg50_trinomial_sq (a b c : Int) :
    (a + b + c) * (a + b + c) = a * a + b * b + c * c + 2 * a * b + 2 * b * c + 2 * c * a := by
  ring

theorem alg50_parallelogram (a b : Int) :
    (a + b) * (a + b) + (a - b) * (a - b) = 2 * (a * a + b * b) := by
  ring

theorem alg50_polarization (a b : Int) :
    (a + b) * (a + b) - (a - b) * (a - b) = 4 * a * b := by
  ring

theorem alg50_lagrange_3d (a1 a2 a3 b1 b2 b3 : Int) :
    (a1 * a1 + a2 * a2 + a3 * a3) * (b1 * b1 + b2 * b2 + b3 * b3) -
    (a1 * b1 + a2 * b2 + a3 * b3) * (a1 * b1 + a2 * b2 + a3 * b3) =
    (a1 * b2 - a2 * b1) * (a1 * b2 - a2 * b1) +
    (a1 * b3 - a3 * b1) * (a1 * b3 - a3 * b1) +
    (a2 * b3 - a3 * b2) * (a2 * b3 - a3 * b2) := by
  ring
