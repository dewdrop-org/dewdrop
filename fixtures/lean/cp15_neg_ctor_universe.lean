-- Phase 1 Adversarial Negative 3: Constructor universe level violation (`Type 0 : Type 1 > Type 0`).
inductive BadUniv : Type 0 where
  | mk : Type 0 → BadUniv
