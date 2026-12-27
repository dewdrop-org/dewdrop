-- Corpus 36: Multi-Step `calc`, `rwa`, `conv`, `rw [← h]`, `congrArg`, `Eq.symm` Chains

theorem calc_four_step (a b c d e : Nat)
    (h1 : a = b) (h2 : b = c) (h3 : d = c) (h4 : d = e) : a = e := by
  calc a = b := h1
    _ = c := h2
    _ = d := Eq.symm h3
    _ = e := by exact h4

theorem calc_under_fn (f : Nat → Nat) (a b c : Nat)
    (h1 : a = b) (h2 : b = c) : f a = f c := by
  calc f a = f b := congrArg f h1
    _ = f c := congrArg f h2

theorem rwa_forward (a b : Nat) (P : Nat → Prop) (h : a = b) (hb : P b) : P a := by
  rwa [h]

theorem rwa_backward (a b : Nat) (P : Nat → Prop) (h : a = b) (ha : P a) : P b := by
  rwa [← h]

theorem conv_lhs_rw (f : Nat → Nat) (a b : Nat) (h : a = b) : f a = f b := by
  conv => lhs; rw [h]
  rfl

theorem conv_rhs_rw (f : Nat → Nat) (a b : Nat) (h : a = b) : f b = f a := by
  conv => rhs; rw [h]
  rfl

theorem rw_chain_symm (a b c : Nat) (h1 : a = b) (h2 : c = b) : a = c := by
  rw [h1]
  rw [h2]
  rfl
