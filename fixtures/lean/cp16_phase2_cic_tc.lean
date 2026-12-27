-- Phase 2 End-to-End Fixture:
-- 3-uparam universe polymorphism, native quotients + definitional reduction,
-- kernel-verified `funext`, `propext`, `Classical.choice`, string literals,
-- leading-dot `.ctor`, structural CIC `match` -> `I.rec`, `mutual ... end`,
-- and multi-parameter `outParam` + parametric typeclasses.

universe u v w

-- 1. 3-universe-parameter polymorphism (packed via CLVL_CONS)
def comp3.{u, v, w} {α : Sort u} {β : Sort v} {γ : Sort w}
    (g : β → γ) (f : α → β) (x : α) : γ :=
  g (f x)

theorem comp3_id_nat (n : Nat) :
    @comp3.{1, 1, 1} Nat Nat Nat (fun y => y) (fun x => x) n = n :=
  rfl

-- 2. Native Quotients & definitional `Quot.lift ... (Quot.mk ... a) ≡ f a` reduction
def mod2_rel (a b : Nat) : Prop := True

def const_zero (_ : Nat) : Nat := 0

theorem const_zero_resp (a b : Nat) (_ : mod2_rel a b) : const_zero a = const_zero b :=
  rfl

theorem quot_lift_beta (n : Nat) :
    @Quot.lift.{1, 1} Nat mod2_rel Nat const_zero const_zero_resp
      (@Quot.mk.{1} Nat mod2_rel n) = 0 :=
  rfl

theorem quot_sound_test (a b : Nat) (h : mod2_rel a b) :
    Eq (@Quot.mk.{1} Nat mod2_rel a) (@Quot.mk.{1} Nat mod2_rel b) :=
  @Quot.sound.{1} Nat mod2_rel a b h

-- 3. Kernel-verified `funext` (proved in prelude purely from `Quot.sound` + `Quot.lift` + η!)
theorem funext_const_test (f g : Nat → Nat) (h : ∀ x : Nat, f x = g x) : f = g :=
  @funext.{1, 1} Nat (fun _ => Nat) f g h

-- 4. Tracked classical axioms (`propext`, `Classical.choice`)
theorem propext_symm_test {a b : Prop} (h : a ↔ b) : a = b :=
  propext h

def classical_pick {α : Type u} (h : Nonempty α) : α :=
  Classical.choice h

-- 5. String literal in CIC
def greeting_cic : String := "hello lean 4"

-- 6. Leading-dot `.ctor` + structural CIC `match` lowered to `I.rec` (computes by ι-reduction!)
def myBoolNot (b : Bool) : Bool :=
  match b with
  | .false => .true
  | .true => .false

theorem myBoolNot_true : myBoolNot .true = .false := rfl
theorem myBoolNot_false : myBoolNot .false = .true := rfl

def natIsZero (n : Nat) : Bool :=
  match n with
  | 0 => .true
  | _ + 1 => .false

theorem natIsZero_0 : natIsZero 0 = .true := rfl
theorem natIsZero_3 : natIsZero 3 = .false := rfl

def optOrZero (o : Option Nat) : Nat :=
  match o with
  | .none => 0
  | .some x => x

theorem optOrZero_none : optOrZero .none = 0 := rfl
theorem optOrZero_some : optOrZero (.some 7) = 7 := rfl

-- 7. `mutual ... end` block (scoped without popping enclosing namespaces)
mutual
  def mutualStepA (x : UInt64) : UInt64 := x + 1
  def mutualStepB (x : UInt64) : UInt64 := mutualStepA x + 2
end

-- 8. Multi-parameter typeclass with `outParam` + `deriving` + parametric blanket instance
structure Vec2 where
  x : UInt64
  y : UInt64
  deriving BEq, Inhabited, Ord, Hashable

class HScale (α : Type) (β : Type) (γ : outParam Type) where
  hscale : α → β → γ

instance : HScale Vec2 UInt64 Vec2 where
  hscale v k := Vec2.mk (v.x * k) (v.y * k)

class HasNorm (α : Type) where
  normSq : α → UInt64

instance : HasNorm Vec2 where
  normSq v := v.x * v.x + v.y * v.y

class HasDoubleNorm (α : Type) where
  doubleNorm : α → UInt64

instance [HasNorm α] : HasDoubleNorm α where
  doubleNorm x := normSq x + normSq x

def main : IO UInt32 := do
  let v := Vec2.mk 3 4
  let s := hscale v 2
  let dn := doubleNorm v
  let m := mutualStepB 10
  if s.x == 6 && s.y == 8 && dn == 50 && m == 13 then
    return 0
  else
    return 1
