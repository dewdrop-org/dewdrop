-- Wave 2 CP4 E2E fixture: Lean 4 declarations (`def`, `abbrev`, `structure`,
-- `inductive`), `match` (literals, `n + 1` successor patterns, constructors),
-- equation-compiler `def`, and tactic proofs (`by omega`, `by ring`,
-- `by bv_decide`, `by simp`, `by rw`, `have`, `calc`).

-- --- `abbrev` and `structure` ---

abbrev Coord := UInt64

abbrev double (n : Nat) : Nat := n + n

structure Point where
  x : UInt64
  y : UInt64

def make_point (a b : Coord) : Point :=
  Point.mk a b

def point_sum (p : Point) : UInt64 :=
  p.x + p.y

-- --- `inductive` and constructor `match` ---

inductive Color where
  | red
  | green
  | blue

def color_code (c : Color) : UInt32 :=
  match c with
  | Color.red => 1
  | Color.green => 2
  | Color.blue => 3

-- --- `match` with literals and `n + 1` successor patterns ---

def classify_lit (n : UInt32) : UInt32 :=
  match n with
  | 0 => 10
  | 1 => 20
  | _ => 30

def nat_pred (n : Nat) : Nat :=
  match n with
  | 0 => 0
  | k + 1 => k

-- --- Equation-compiler `def` ---

def tri_sum : Nat → Nat
  | 0 => 0
  | n + 1 => (n + 1) + tri_sum n

def color_next : Color → Color
  | Color.red => Color.green
  | Color.green => Color.blue
  | Color.blue => Color.red

-- --- Tactic proofs: `omega`, `ring`, `bv_decide`, `simp`, `rw`, `have`, `calc` ---

theorem cp4_omega (a b : Nat) (h : a ≤ b) : a + 1 ≤ b + 1 := by
  omega

theorem cp4_ring (a b : Int) : (a + b) * (a + b) = a * a + 2 * a * b + b * b := by
  ring

theorem cp4_bv_decide (x y : UInt32) : ((x ^^^ y) ^^^ y) = x := by
  bv_decide

theorem cp4_simp (n : Nat) : n + 0 = n := by
  simp

theorem cp4_rw (a b : Int) (h : a = b) : a + 1 = b + 1 := by
  rw [h]

theorem cp4_have (a b c : Nat) (h1 : a ≤ b) (h2 : b ≤ c) : a ≤ c + 1 := by
  have h3 : a ≤ c := by omega
  omega

theorem cp4_calc (a b c : Int) (h1 : a = b + 1) (h2 : b = c + 2) : a = c + 3 := by
  calc
    a = b + 1 := by omega
    _ = (c + 2) + 1 := by rw [h2]
    _ = c + 3 := by ring
