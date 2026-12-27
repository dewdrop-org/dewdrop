-- Corpus 38: Reflexive-Transitive Closure (`CorpRTC`), Path Composition & Order Theory

inductive CorpReach (R : Nat → Nat → Prop) (src : Nat) : Nat → Prop where
  | refl : CorpReach R src src
  | step : ∀ mid dst : Nat, CorpReach R src mid → R mid dst → CorpReach R src dst

theorem reach_single (R : Nat → Nat → Prop) (a b : Nat) (h : R a b) : CorpReach R a b :=
  CorpReach.step a b CorpReach.refl h

theorem reach_two_step (R : Nat → Nat → Prop) (a b c : Nat)
    (h1 : R a b) (h2 : R b c) : CorpReach R a c :=
  CorpReach.step b c (reach_single R a b h1) h2

theorem reach_three_step (R : Nat → Nat → Prop) (a b c d : Nat)
    (h1 : R a b) (h2 : R b c) (h3 : R c d) : CorpReach R a d :=
  CorpReach.step c d (reach_two_step R a b c h1 h2) h3

-- Lattice min/max order laws
def latMin (a b : Int) : Int := if a <= b then a else b
def latMax (a b : Int) : Int := if a >= b then a else b

theorem lat_min_le_left (a b : Int) : latMin a b <= a := by
  unfold latMin; omega

theorem lat_min_le_right (a b : Int) : latMin a b <= b := by
  unfold latMin; omega

theorem lat_max_ge_left (a b : Int) : latMax a b >= a := by
  unfold latMax; omega

theorem lat_max_ge_right (a b : Int) : latMax a b >= b := by
  unfold latMax; omega

theorem lat_absorb_min_max (a b : Int) : latMin a (latMax a b) = a := by
  unfold latMin; unfold latMax; omega

theorem lat_absorb_max_min (a b : Int) : latMax a (latMin a b) = a := by
  unfold latMax; unfold latMin; omega
