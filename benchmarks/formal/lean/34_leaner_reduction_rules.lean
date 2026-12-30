-- Formal Verification Benchmark 34 (Leaner Kernel Reduction Rules): 8-ary poly/dependent/proj/opaque rules
-- Mirrors Uncharted-Intelligence/leaner compiler/tests/elab/kernelReductionRules.lean
universe u

def rulePoly (α : Type u) (a _b _c _d _e _f _g _h : α) : α := a
theorem rulePoly_nat : rulePoly Nat 1 2 3 4 5 6 7 8 = 1 := rfl
theorem rulePoly_bool : rulePoly Bool true false false false false false false false = true := rfl

def ruleDependent (n : Nat) (a _b _c _d _e _f _g _h : Fin (n + 1)) := a
theorem ruleDependent_eq (a b : Fin 4) : ruleDependent 3 a b b b b b b b = a := rfl

def ruleProjection (a _b _c _d _e _f _g _h : Nat × Nat) := a.2
theorem ruleProjection_eq :
    ruleProjection (1, 9) (2, 2) (3, 3) (4, 4) (5, 5) (6, 6) (7, 7) (8, 8) = 9 := rfl

opaque ruleOpaque (a _b _c _d _e _f _g _h : Nat) : Nat := a
theorem ruleOpaque_eq :
    ruleOpaque 1 2 3 4 5 6 7 8 = ruleOpaque 1 2 3 4 5 6 7 8 := rfl
