/- Wave 1 + Wave 2 regression fixture:
   - Per-theorem proof-memory reclaim + `#print axioms` accuracy
   - Custom `local infix` / `infixl` / `local notation` (nullary & binary) with `[C T]` synthesis
   - Section `variable {R : Type} [CRing R]` and `variable {Node : Type u}`
   - Omitted return-sort universe-polymorphic `inductive Term (N : Type u) where`
   - Generic `induction x with | ctor ... => ...` on non-indexed and 2-indexed user inductives
-/
namespace WaveReclaimNotations

universe u v

-- 1. Universe-polymorphic inductive with omitted return sort (infers `Type u`, not `Type 0`)
inductive Slot where
  | root
  | next (i : Slot)

inductive Inside : Slot → Slot → Prop where
  | first {k} : Inside .root (.next k)
  | under {i k} : Inside i k → Inside (.next i) (.next k)

theorem fresh (k : Slot) : Inside k (.next k) := by
  induction k with
  | root => exact .first
  | next _ h => exact .under h

theorem weaken {i k} (h : Inside i k) : Inside i (.next k) := by
  induction h with
  | first => exact .first
  | under _ ih => exact .under ih

inductive Term (N : Type u) where
  | var (i : Slot)
  | fixed (x : N)
  | proof
  | app (f x : Term N)

theorem term_eq_refl {N : Type u} (t : Term N) : t = t := rfl

-- 2. Custom `local infix:50` with Unicode operator `≺` + `Earlier.rec (motive := ...)` + `.later`
inductive Earlier : Nat → Nat → Prop
  | next {n} : Earlier n (Nat.succ n)
  | later {i n} : Earlier i n → Earlier i (Nat.succ n)

local infix:50 " ≺ " => Earlier

theorem chain {a b c : Nat} (ab : a ≺ b) (bc : b ≺ c) : a ≺ c := by
  induction bc with
  | next => exact .later ab
  | later _ ih => exact .later ih

-- 3. Nullary `local notation` (`Ω`)
local notation "Ω" => Nat

theorem omega_refl (x : Ω) : x = x := rfl

-- 4. Typeclass + section `variable {R : Type} [CRing R]` + custom Unicode `infixl` (`⊞`, `⊠`)
class CRing (R : Type) where
  zero : R
  one  : R
  add  : R → R → R
  neg  : R → R
  mul  : R → R → R
  add_assoc    : ∀ a b c : R, add (add a b) c = add a (add b c)
  add_comm     : ∀ a b : R, add a b = add b a
  zero_add     : ∀ a : R, add zero a = a
  add_neg      : ∀ a : R, add a (neg a) = zero
  mul_assoc    : ∀ a b c : R, mul (mul a b) c = mul a (mul b c)
  mul_comm     : ∀ a b : R, mul a b = mul b a
  one_mul      : ∀ a : R, mul one a = a
  left_distrib : ∀ a b c : R, mul a (add b c) = add (mul a b) (mul a c)

section RingOps
open CRing
variable {R : Type} [CRing R]

local infixl:65 " ⊞ " => CRing.add
local infixl:70 " ⊠ " => CRing.mul

def rsub (a b : R) : R := a ⊞ neg b
def rsq (a : R) : R := a ⊠ a

theorem r_add_zero (a : R) : a ⊞ zero = a := by rw [add_comm, zero_add]
theorem r_mul_one (a : R) : a ⊠ one = a := by rw [mul_comm, one_mul]
theorem r_neg_add (a : R) : neg a ⊞ a = zero := by rw [add_comm, add_neg]
theorem r_sub_def (a b : R) : rsub a b = a ⊞ neg b := rfl
theorem r_sq_def (a : R) : rsq a = a ⊠ a := rfl

end RingOps

-- 5. Transitive theorem reference after proof-memory reclaim + `#print axioms`
theorem chain_twice {a b c d : Nat} (ab : a ≺ b) (bc : b ≺ c) (cd : c ≺ d) : a ≺ d :=
  chain (chain ab bc) cd

#print axioms chain_twice
#print axioms fresh
#print axioms weaken

end WaveReclaimNotations
