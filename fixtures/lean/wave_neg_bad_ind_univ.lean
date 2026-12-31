-- Negative test: explicit `: Type 0` annotation MUST still reject `N : Type u` constructor field (`CIC_ERR_CTOR_UNIVERSE`)
universe u

inductive BadSmall (N : Type u) : Type 0 where
  | mk (x : N)
