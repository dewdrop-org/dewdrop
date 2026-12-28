-- Wave 8: Kernel Completeness — O(1) Nat Fast-Path Reductions, General Structure η-Reduction,
-- Strictly-Positive Nested Inductives, Mutual Inductives, and `opaque`/`@[irreducible]` Transparency.

-- 1. O(1) Kernel Fast-Path `Nat` Reductions (`reduce_nat`)
theorem big_mul_rfl : 100000 * 100000 = 10000000000 := rfl
theorem pow_2_20_rfl : 2 ^ 20 = 1048576 := rfl
theorem div_mod_rfl : (100 / 7) + (100 % 7) = 16 := rfl
theorem div_zero_rfl : 42 / 0 = 0 := rfl
theorem mod_zero_rfl : 42 % 0 = 42 := rfl
theorem gcd_48_18_rfl : Nat.gcd 48 18 = 6 := rfl
theorem beq_nat_rfl : Nat.beq 999999 999999 = true := rfl
theorem ble_nat_rfl : Nat.ble 12345 67890 = true := rfl
theorem bitops_nat_rfl :
    Nat.add (Nat.land 255 15) (Nat.xor 12 10) = 21 := rfl
theorem shift_nat_rfl :
    Nat.shiftRight (Nat.shiftLeft 1 16) 8 = 256 := rfl

-- 2. General Structure η-Reduction (`S.mk s.1 s.2 ≡ s` definitionally by `rfl`!)
theorem prod_eta {α β : Type} (p : Prod α β) : Prod.mk p.fst p.snd = p := rfl

structure Pt where
  x : Nat
  y : Nat

theorem pt_eta (p : Pt) : Pt.mk p.x p.y = p := rfl
theorem pt_named_ctor : (Pt.mk (y := 9) (x := 4)).x = 4 := rfl

-- 3. Strictly-Positive Nested Inductives (`List (RoseTree α)`, `Option OptChain`)
inductive RoseTree (α : Type) where
  | node : α → List (RoseTree α) → RoseTree α

def leafRose (v : Nat) : RoseTree Nat :=
  RoseTree.node v List.nil

def branchRose : RoseTree Nat :=
  RoseTree.node 1 (List.cons (leafRose 2) (List.cons (leafRose 3) List.nil))

inductive OptChain where
  | stop : OptChain
  | more : Option OptChain → OptChain

def chain2 : OptChain := OptChain.more (Option.some OptChain.stop)

-- 4. Mutual Inductives (`MEven` / `MOdd` verified jointly by `cic_kernel.dew`)
mutual
  inductive MEven : Nat → Prop where
    | zero : MEven 0
    | succ : ∀ n : Nat, MOdd n → MEven (n + 1)

  inductive MOdd : Nat → Prop where
    | succ : ∀ n : Nat, MEven n → MOdd (n + 1)
end

theorem meven_four : MEven 4 :=
  MEven.succ 3 (MOdd.succ 2 (MEven.succ 1 (MOdd.succ 0 MEven.zero)))

-- 5. `opaque` and `@[irreducible]` transparency control
opaque hiddenKey : Nat := 12345
theorem hiddenKey_refl : hiddenKey = hiddenKey := rfl

@[irreducible] def sealedVal : Nat := 99
theorem sealedVal_refl : sealedVal = sealedVal := rfl

def main : IO UInt32 := do
  return 0
