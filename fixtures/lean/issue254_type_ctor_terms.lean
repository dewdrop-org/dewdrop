-- Regression test for issue #254:
-- Lean frontend: type constructors used as terms in `def` and `abbrev` bodies
-- (both unparameterized and parameterized, explicit `: Type` and inferred)
-- and downstream uses of those aliases in type and expression positions.

universe u

-- 1. Core issue #254 repros
def g : Type := List Nat
def g2 := List Nat
abbrev B := List (Nat × Int)
abbrev BParam (a : Type) := List a
abbrev Batch (α : Type) := List (α × Int)

-- Downstream uses in type, alias, theorem, and expression (`let`/ascription) positions
def idG (x : g) : g := x
def idG2 (x : g2) : g2 := x
def idB (x : B) : B := x
def idBParam (x : BParam Nat) : BParam Nat := x
def idBatch (b : Batch Nat) : Batch Nat := b
abbrev BatchNat := Batch Nat
def idBatchNat (b : BatchNat) : BatchNat := b
abbrev Batch2 (β : Type) := Batch β
def idBatch2 (b : Batch2 Nat) : Batch2 Nat := b
theorem batch_rfl (b : Batch Nat) : b = b := rfl

def B2 := B
def B3 : Type := B
def keepType (α : Type) : Type := Option α
def k1 := keepType B
def k2 := keepType (Batch Nat)
def letUseBatch (b : Batch Nat) : Batch Nat :=
  let y : Batch Nat := b
  (y : Batch Nat)

-- 2. Built-in type constructors: `Option`, `Array`, `Prod`, `×`, `Sum`, `IO`, `Except`
abbrev OptN := Option Nat
abbrev OptU := Option UInt64
abbrev MyOpt (a : Type) := Option a
def idOptN (x : OptN) : OptN := x
def idOptU (x : OptU) : OptU := x
def idMyOpt (x : MyOpt Nat) : MyOpt Nat := x

abbrev ArrN := Array Nat
abbrev MyArr (a : Type) := Array a
def idArrN (x : ArrN) : ArrN := x
def idMyArr (x : MyArr Nat) : MyArr Nat := x

def p1 : Type := Prod Nat Int
def p2 := Nat × Int
abbrev Pair (a b : Type) := a × b
abbrev Triple := Nat × Int × Bool
def idPair (p : Pair Nat Int) : Pair Nat Int := p
def idTriple (t : Triple) : Triple := t

def s1 : Type := Sum Nat Int
abbrev Either (a b : Type) := Sum a b
def idEither (x : Either Nat Int) : Either Nat Int := x

def io1 : Type := IO Nat
abbrev Action (a : Type) := IO a

def e1 : Type := Except String Nat
abbrev Res (e a : Type) := Except e a
def idRes (x : Res String Nat) : Res String Nat := x

-- 3. Function types `A → B` and `A -> B`
abbrev Fn := Nat → Int
def Fn2 := Nat -> Int
abbrev Endo (a : Type) := a → a
def idFn (f : Fn) : Fn := f
def idEndo (f : Endo Nat) : Endo Nat := f
theorem endo_id (a : Type) : Endo a := fun x => x

-- 4. User-defined `structure` and `inductive` type constructors
structure Box (a : Type) where
  val : a

abbrev BoxN := Box Nat
abbrev MyBox (a : Type) := Box a
def idBoxN (b : BoxN) : BoxN := b
def idMyBox (b : MyBox Nat) : MyBox Nat := b

inductive MyList (a : Type) where
  | nil : MyList a
  | cons : a → MyList a → MyList a

abbrev ML := MyList Nat
abbrev ML2 (a : Type) := MyList a
def idML (xs : ML) : ML := xs
def idML2 (xs : ML2 Nat) : ML2 Nat := xs

-- 5. Universe-polymorphic and namespaced type aliases
abbrev PolyList (α : Type u) : Type u := List α
abbrev PolyPair (α : Type u) (β : Type u) := α × β
abbrev PolySum (α : Type u) (β : Type u) := Sum α β
abbrev PolyExcept (ε : Type u) (α : Type u) := Except ε α
abbrev PolyIO (α : Type u) := IO α
def usePolyList (xs : PolyList Nat) : PolyList Nat := xs
theorem poly_pair_rfl (p : PolyPair Nat Int) : p = p := rfl

namespace Issue254Ns
abbrev Wrapped (α : Type) := List α
def idLocal (x : Wrapped Nat) : Wrapped Nat := x
end Issue254Ns

def idQualified (x : Issue254Ns.Wrapped Nat) : Issue254Ns.Wrapped Nat := x
