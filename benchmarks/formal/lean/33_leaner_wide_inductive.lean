-- Formal Verification Benchmark 33 (Leaner Kernel Wide Parameters): 16-parameter recursive inductives
-- Mirrors Uncharted-Intelligence/leaner compiler/tests/elab/kernel_wide_parameters.lean
inductive Wide (α0 α1 α2 α3 α4 α5 α6 α7 α8 α9 α10 α11 α12 α13 α14 α15 : Type) : Type where
  | leaf (x : α0) (y : α15)
  | node (children : List (Wide α0 α1 α2 α3 α4 α5 α6 α7 α8 α9 α10 α11 α12 α13 α14 α15))

def wideLeaf (x : Nat) : Wide Nat Nat Nat Nat Nat Nat Nat Nat Nat Nat Nat Nat Nat Nat Nat Nat :=
  .leaf x x

inductive DependentWide (α : Type) (β : α → Type) (α2 α3 α4 α5 α6 α7 α8 α9 α10 α11 α12 α13 α14 α15 : Type) : Type where
  | leaf (x : α) (y : β x)
  | node (children : List (DependentWide α β α2 α3 α4 α5 α6 α7 α8 α9 α10 α11 α12 α13 α14 α15))

theorem wide_eq (x : Nat) : wideLeaf x = Wide.leaf x x := rfl
