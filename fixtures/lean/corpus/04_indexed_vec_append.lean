-- Corpus 04: Dependent length-indexed vectors (`MyVec : Type u → Nat → Type u`)
-- Verified directly by `cic_kernel.dew` including dependent constructor indices and recursors.

universe u

inductive MyVec (α : Type u) : Nat → Type u where
  | nil : MyVec α 0
  | cons : {n : Nat} → α → MyVec α n → MyVec α (Nat.succ n)

theorem vec_singleton_nat : MyVec Nat 1 :=
  MyVec.cons 42 MyVec.nil

def vec_triple_nat : MyVec Nat 3 :=
  MyVec.cons 1 (MyVec.cons 2 (MyVec.cons 3 MyVec.nil))

def vec_len {α : Type u} (n : Nat) (v : MyVec α n) : Nat :=
  @MyVec.rec.{1, u} α (fun _ _ => Nat) 0 (fun _ _ _ acc => Nat.succ acc) n v

theorem vec_len_nil {α : Type u} : vec_len.{u} 0 (@MyVec.nil.{u} α) = 0 := by
  rfl

theorem vec_len_triple : vec_len.{0} 3 vec_triple_nat = 3 := by
  rfl

theorem vec_len_eq_index {α : Type u} (n : Nat) (v : MyVec α n) : vec_len.{u} n v = n :=
  @MyVec.rec.{0, u} α (fun k w => vec_len.{u} k w = k)
    (Eq.refl 0)
    (fun k _ _ ih => congrArg.{1, 1} Nat.succ ih)
    n v

#print vec_len_eq_index
#print axioms vec_len_eq_index
