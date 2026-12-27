-- Phase 1 Adversarial Negative 1: Indirect non-positive inductive via `abbrev` alias.
-- Only a real WHNF-unfolding CIC kernel (`cic_kernel.dew`) catches this!
abbrev NegAlias (A : Type) := A → False

inductive IndirectBad : Type where
  | mk : NegAlias IndirectBad → IndirectBad
