-- Corpus 53: Combined Nested Inductives + Mutual Parity + `Id.run do` Native Execution

inductive C53Rose (α : Type) where
  | tip : α → C53Rose α
  | fork : α → List (C53Rose α) → C53Rose α

mutual
inductive C53Even : Nat → Prop where
  | z : C53Even 0
  | s : ∀ n : Nat, C53Odd n → C53Even (Nat.succ n)

inductive C53Odd : Nat → Prop where
  | s : ∀ n : Nat, C53Even n → C53Odd (Nat.succ n)
end

theorem c53_even_4 : C53Even 4 :=
  C53Even.s 3 (C53Odd.s 2 (C53Even.s 1 (C53Odd.s 0 C53Even.z)))

def c53_rose_sample : C53Rose Nat :=
  C53Rose.fork 10 (List.cons (C53Rose.tip 20) (List.cons (C53Rose.tip 12) List.nil))

theorem c53_rose_refl : c53_rose_sample = c53_rose_sample := rfl

def c53_sum : UInt64 := Id.run do
  let mut total : UInt64 := 0
  for i in [1:10:2] do
    total := total + i
  -- 1 + 3 + 5 + 7 + 9 = 25
  return total

def main : IO UInt32 := do
  if c53_sum == 25 then return 0 else return 1
