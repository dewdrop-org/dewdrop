-- Wave B Positive Fixture 2:
-- Sigma types (`Σ x : A, B`, `Σ (x : A), B`, `Σ' x : A, B`), dependent products `(x : A) × B`,
-- `optParam`/`autoParam`/`outParam`, type-level `<|`, type-level `∀`/`∃`,
-- and record type projections (`S.Ev`, `D.pt`, `A.Ω`) + std-namespace built-ins.

-- 1. Sigma types and dependent products lowering to 2-tuples
abbrev SigBare := Σ x : UInt64, UInt64
abbrev SigParen := Σ (x : UInt64), UInt64
abbrev SigPrime := Σ' x : UInt64, UInt64
abbrev DepProd := (x : UInt64) × UInt64

def sumSigBare (p : Σ x : UInt64, UInt64) : UInt64 := p.1 + p.2
def mulSigParen (p : Σ (x : UInt64), UInt64) : UInt64 := p.1 * p.2
def sumSigPrime (p : Σ' x : UInt64, UInt64) : UInt64 := p.1 + p.2
def sumDepProd (p : (x : UInt64) × UInt64) : UInt64 := p.1 + p.2

-- 2. Transparent type wrappers: `optParam`, `autoParam`, `outParam`
def withOpt (x : optParam UInt64 42) : UInt64 := x + 1
def withAuto (x : autoParam UInt64 (by rfl)) : UInt64 := x + 2
def withOut (x : outParam UInt64) : UInt64 := x + 3

-- 3. Type-level `<|` right-associative application
structure ReaderT (ρ : Type) (m : Type) where
  tag : UInt64

structure StateT (σ : Type) (m : Type) where
  st : UInt64

abbrev StackM := ReaderT UInt64 <| StateT UInt64 (IO Unit)
abbrev PipeList := List <| Option <| UInt64
abbrev PipeProd := Prod UInt64 <| Bool × UInt64

def idStackM (x : StackM) : StackM := x
def idPipeList (x : PipeList) : PipeList := x
def idPipeProd (x : PipeProd) : PipeProd := x

-- 4. Type-level `∀` / `∃` in theorem hypotheses and struct fields
structure ProofRecord where
  ok : ∀ x : Nat, x = x
  witness : ∃ n : Nat, n = 0
  val : UInt64

theorem wave_b_forall_hyp (h : ∀ {x y : Nat}, x = y → y = x) : 1 + 1 = 2 := rfl
theorem wave_b_exists_hyp (h : ∃ n : Nat, n = 0) : 2 + 2 = 4 := rfl

-- 5. Record type projections (`S.Ev`, `D.pt`, `A.Ω`) and std-namespace prefixes
structure Sys : Type 1 where
  Ev : Type
  code : UInt64

structure Data : Type 1 where
  pt : Type
  id : UInt64

structure Alg : Type 1 where
  Ω : Type
  rank : UInt64

def idEv (S : Sys) (e : S.Ev) : S.Ev := e
def idPt (D : Data) (p : D.pt) : D.pt := p
def idOmega (A : Alg) (w : A.Ω) : A.Ω := w

abbrev StdMap := Std.HashMap String Nat
abbrev RootNat := _root_.Nat
def idStdMap (m : StdMap) : StdMap := m
def idRootNat (n : RootNat) : RootNat := n

def main : IO UInt32 := do
  let p1 : SigBare := (10, 32)
  if sumSigBare p1 != 42 then return 1
  let p2 : SigParen := (6, 7)
  if mulSigParen p2 != 42 then return 2
  let p3 : SigPrime := (19, 23)
  if sumSigPrime p3 != 42 then return 3
  let p4 : DepProd := (20, 22)
  if sumDepProd p4 != 42 then return 4
  if withOpt 41 != 42 then return 5
  if withAuto 40 != 42 then return 6
  if withOut 39 != 42 then return 7
  let r := ReaderT.mk 77
  if (idStackM r).tag != 77 then return 8
  return 0
