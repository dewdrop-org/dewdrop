-- Corpus 10: Classical Algebraic Ring & Polynomial Identities
-- Gauss sum step, sum of squares step, Brahmagupta-Fibonacci two-square identity,
-- Lagrange identity, and Sophie Germain quartic factorization.

theorem gauss_sum_inductive_step (n : Int) :
    n * (n + 1) + 2 * (n + 1) = (n + 1) * (n + 2) := by
  ring

theorem sum_of_squares_inductive_step (n : Int) :
    n * (n + 1) * (2 * n + 1) + 6 * (n + 1) * (n + 1) =
      (n + 1) * (n + 2) * (2 * n + 3) := by
  ring

theorem sum_of_cubes_inductive_step (n : Int) :
    n * n * (n + 1) * (n + 1) + 4 * (n + 1) * (n + 1) * (n + 1) =
      (n + 1) * (n + 1) * (n + 2) * (n + 2) := by
  ring

theorem brahmagupta_fibonacci (a b c d : Int) :
    (a * a + b * b) * (c * c + d * d) =
      (a * c - b * d) * (a * c - b * d) + (a * d + b * c) * (a * d + b * c) := by
  ring

theorem sophie_germain_identity (a b : Int) :
    a * a * a * a + 4 * b * b * b * b =
      (a * a + 2 * b * b + 2 * a * b) * (a * a + 2 * b * b - 2 * a * b) := by
  ring

theorem lagrange_3d_identity (a1 a2 a3 b1 b2 b3 : Int) :
    (a1 * a1 + a2 * a2 + a3 * a3) * (b1 * b1 + b2 * b2 + b3 * b3) -
      (a1 * b1 + a2 * b2 + a3 * b3) * (a1 * b1 + a2 * b2 + a3 * b3) =
      (a1 * b2 - a2 * b1) * (a1 * b2 - a2 * b1) +
      (a1 * b3 - a3 * b1) * (a1 * b3 - a3 * b1) +
      (a2 * b3 - a3 * b2) * (a2 * b3 - a3 * b2) := by
  ring
