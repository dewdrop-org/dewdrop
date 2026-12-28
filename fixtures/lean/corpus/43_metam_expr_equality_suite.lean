-- Corpus 43: Full `MetaM` / `Expr` Proof-Term Construction Suite

elab "c43_refl" x:term : tactic => do
  let g ← getMainGoal
  let pf := mkEqRefl $x
  check pf
  assignExprMVar g pf

elab "c43_symm" h:term : tactic => do
  let pf := mkEqSymm $h
  check pf
  closeMainGoal pf

elab "c43_trans" h1:term h2:term : tactic => do
  let pf := mkEqTrans $h1 $h2
  check pf
  closeMainGoal pf

elab "c43_congr" f:term h:term : tactic => do
  let pf := mkCongrArg $f $h
  check pf
  closeMainGoal pf

theorem c43_t_refl (x : Nat) : x = x := by
  c43_refl x

theorem c43_t_symm (a b : Nat) (h : a = b) : b = a := by
  c43_symm h

theorem c43_t_trans (a b c : Nat) (h1 : a = b) (h2 : b = c) : a = c := by
  c43_trans h1 h2

theorem c43_t_congr (f : Nat → Nat) (a b : Nat) (h : a = b) : f a = f b := by
  c43_congr f h

theorem c43_t_chain (f : Nat → Nat) (a b c : Nat) (h1 : a = b) (h2 : b = c) : f c = f a := by
  have hca : c = a := by c43_symm (Eq.trans h1 h2)
  c43_congr f hca
