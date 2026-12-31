-- Wave B Positive Fixture 1:
-- Function & dependent arrow types (`A → B`, `(x : A) → B`, `{x : A} → B`,
-- `⦃x : A⦄ → B`, `{{x : A}} → B`, `[C α] → B`), top-level arrow peeling preservation,
-- and universe syntax (`Type u`, `Type*`, `Sort u`, `Type (max u v)`, `Foo.{u, v}`).

universe u v

-- 1. Function & predicate arrow types in binders, containers, struct fields, and aliases
def idFnArg (f : Nat → Int) : (Nat → Int) := f
def keepPred (C : Set Nat → Nat → Prop) (x : UInt64) : UInt64 := x
abbrev FnList := List (Nat → Int)
def idFnList (xs : FnList) : FnList := xs

structure Callback where
  cb : UInt64 → UInt64
  tag : UInt64

-- 2. Dependent arrow types, strict-implicit binders, and instance arrows
abbrev DepFn := (x : Nat) → Fin x → Bool
abbrev PolyArrow := {α : Type} → α → α
abbrev StrictArrow := ⦃α : Type⦄ → α → α
abbrev DoubleBraceArrow := {{α : Type}} → α → α
abbrev InstArrow := [BEq Nat] → Nat → Bool

def useDepArrow (f : (x : Nat) → Nat) : ((x : Nat) → Nat) := f
def usePolyArrow (f : {α : Type} → α → α) : UInt64 := 11
def useStrictArrow (f : ⦃α : Type⦄ → α → α) : UInt64 := 13
def useDoubleBraceArrow (f : {{α : Type}} → α → α) : UInt64 := 17
def useInstArrow (f : [BEq Nat] → Nat → Bool) : UInt64 := 19

-- 3. Top-level arrow peeling MUST remain intact for equation-arm multi-param functions
def myDouble : Nat → Nat
  | 0 => 0
  | n + 1 => Nat.succ (Nat.succ (myDouble n))

def depDouble : (x : Nat) → Nat
  | 0 => 0
  | n + 1 => Nat.succ (Nat.succ (depDouble n))

theorem myDouble_21 : myDouble 21 = 42 := rfl
theorem depDouble_21 : depDouble 21 = 42 := rfl

-- 4. Universe syntax (`Type*`, `Type u`, `Sort u`, `Type (max u v)`, `Foo.{u, v}`)
def useTypeStar {α : Type*} (x : UInt64) : UInt64 := x + 1
def useTypeMax {α : Type (max u v)} (x : UInt64) : UInt64 := x + 2
abbrev SortEndo (α : Sort u) := α → α
abbrev UnivList := List.{0} Nat
abbrev UnivProd := Prod.{0, 0} Nat Int
abbrev UnivPUnit := PUnit.{1}

structure BoxU (α : Type) where
  val : α

abbrev BoxUNat := BoxU.{0} Nat

def idSortEndo (f : SortEndo Nat) : SortEndo Nat := f
def idUnivList (x : UnivList) : UnivList := x
def idUnivProd (x : UnivProd) : UnivProd := x
def idBoxU (x : BoxUNat) : BoxUNat := x

theorem wave_b_arrows_univ_rfl : 20 + 22 = 42 := rfl

def main : IO UInt32 := do
  if useTypeStar 41 != 42 then return 1
  if useTypeMax 40 != 42 then return 2
  return 0
