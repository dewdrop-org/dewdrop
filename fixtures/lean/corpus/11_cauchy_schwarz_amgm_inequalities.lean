-- Corpus 11: Inequalities, Quadratic Non-Negativity & Monotonic Clamping
-- Proves AM-GM / Cauchy-Schwarz algebraic forms, piecewise clamp bounds, and triangle bounds.

theorem am_gm_square_diff (a b : Int) :
    a * a + b * b - 2 * a * b = (a - b) * (a - b) := by
  ring

theorem cauchy_schwarz_2d_gap (a b c d : Int) :
    (a * a + b * b) * (c * c + d * d) - (a * c + b * d) * (a * c + b * d) =
      (a * d - b * c) * (a * d - b * c) := by
  ring

theorem clamp_in_range (x lo hi : Int) (h : lo ≤ hi) :
    lo ≤ (if x < lo then lo else if x > hi then hi else x) ∧
    (if x < lo then lo else if x > hi then hi else x) ≤ hi := by
  omega

theorem clamp_monotone (x y lo hi : Int) (hxy : x ≤ y) (h : lo ≤ hi) :
    (if x < lo then lo else if x > hi then hi else x) ≤
    (if y < lo then lo else if y > hi then hi else y) := by
  omega

theorem triangle_abs_bound (a b : Int) :
    (if a + b >= 0 then a + b else -(a + b)) ≤
    (if a >= 0 then a else -a) + (if b >= 0 then b else -b) := by
  omega

theorem median_of_three_bounds (a b c : Int) :
    let lo := if a ≤ b then (if a ≤ c then a else c) else (if b ≤ c then b else c)
    let hi := if a ≥ b then (if a ≥ c then a else c) else (if b ≥ c then b else c)
    lo ≤ a ∧ a ≤ hi ∧ lo ≤ b ∧ b ≤ hi ∧ lo ≤ c ∧ c ≤ hi := by
  omega
