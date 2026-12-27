-- Corpus 41: 2-Index Reflexive-Transitive Closure (`Star41`) & Multi-Step Paths

inductive Star41 (R : Nat → Nat → Prop) : Nat → Nat → Prop where
  | refl : ∀ x : Nat, Star41 R x x
  | tail : ∀ x y z : Nat, R x y → Star41 R y z → Star41 R x z

theorem star41_single (R : Nat → Nat → Prop) (x y : Nat) (h : R x y) : Star41 R x y :=
  Star41.tail x y y h (Star41.refl y)

theorem star41_step2 (R : Nat → Nat → Prop) (a b c : Nat)
    (h1 : R a b) (h2 : R b c) : Star41 R a c :=
  Star41.tail a b c h1 (star41_single R b c h2)

theorem star41_step3 (R : Nat → Nat → Prop) (a b c d : Nat)
    (h1 : R a b) (h2 : R b c) (h3 : R c d) : Star41 R a d :=
  Star41.tail a b d h1 (star41_step2 R b c d h2 h3)

theorem star41_diamond_join (R : Nat → Nat → Prop) (a b c d : Nat)
    (h1 : R a b) (h2 : R b d) (h3 : R a c) (h4 : R c d) :
    Star41 R a d ∧ Star41 R a d :=
  And.intro (star41_step2 R a b d h1 h2) (star41_step2 R a c d h3 h4)
