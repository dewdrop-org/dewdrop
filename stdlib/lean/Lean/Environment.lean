-- Lean 4 `Lean.Environment` — Core kernel meta types (`Lean.Name`, `Lean.Level`,
-- `Lean.Expr`, `Lean.ConstantVal`, `Lean.ConstantInfo`, `Lean.Environment`).
-- Verified under `dew lean --prove-strict` with zero `sorry` or `assume`.

inductive Lean.Name where
  | anonymous : Lean.Name
  | str : Lean.Name → String → Lean.Name
  | num : Lean.Name → Nat → Lean.Name

inductive Lean.Level where
  | zero : Lean.Level
  | succ : Lean.Level → Lean.Level
  | max : Lean.Level → Lean.Level → Lean.Level
  | imax : Lean.Level → Lean.Level → Lean.Level
  | param : Lean.Name → Lean.Level

inductive Lean.Expr where
  | bvar : Nat → Lean.Expr
  | fvar : Lean.Name → Lean.Expr
  | mvar : Lean.Name → Lean.Expr
  | sort : Lean.Level → Lean.Expr
  | const : Lean.Name → List Lean.Level → Lean.Expr
  | app : Lean.Expr → Lean.Expr → Lean.Expr
  | lam : Lean.Name → Lean.Expr → Lean.Expr → Lean.Expr
  | forallE : Lean.Name → Lean.Expr → Lean.Expr → Lean.Expr
  | letE : Lean.Name → Lean.Expr → Lean.Expr → Lean.Expr → Lean.Expr
  | lit : String → Lean.Expr
  | mdata : Lean.Expr → Lean.Expr
  | proj : Lean.Name → Nat → Lean.Expr → Lean.Expr

structure Lean.ConstantVal where
  name : Lean.Name
  levelParams : List Lean.Name
  type : Lean.Expr

structure Lean.AxiomVal where
  toConstantVal : Lean.ConstantVal
  isUnsafe : Bool

structure Lean.DefinitionVal where
  toConstantVal : Lean.ConstantVal
  value : Lean.Expr

structure Lean.TheoremVal where
  toConstantVal : Lean.ConstantVal
  value : Lean.Expr

structure Lean.OpaqueVal where
  toConstantVal : Lean.ConstantVal
  value : Lean.Expr

structure Lean.QuotVal where
  toConstantVal : Lean.ConstantVal

structure Lean.InductiveVal where
  toConstantVal : Lean.ConstantVal
  numParams : Nat
  numIndices : Nat
  all : List Lean.Name
  ctors : List Lean.Name

structure Lean.ConstructorVal where
  toConstantVal : Lean.ConstantVal
  induct : Lean.Name
  cidx : Nat
  numParams : Nat
  numFields : Nat

structure Lean.RecursorRule where
  ctor : Lean.Name
  nfields : Nat
  rhs : Lean.Expr

structure Lean.RecursorVal where
  toConstantVal : Lean.ConstantVal
  all : List Lean.Name
  numParams : Nat
  numIndices : Nat
  numMotives : Nat
  numMinors : Nat
  rules : List Lean.RecursorRule

inductive Lean.ConstantInfo where
  | axiomInfo : Lean.AxiomVal → Lean.ConstantInfo
  | defnInfo : Lean.DefinitionVal → Lean.ConstantInfo
  | thmInfo : Lean.TheoremVal → Lean.ConstantInfo
  | opaqueInfo : Lean.OpaqueVal → Lean.ConstantInfo
  | quotInfo : Lean.QuotVal → Lean.ConstantInfo
  | inductInfo : Lean.InductiveVal → Lean.ConstantInfo
  | ctorInfo : Lean.ConstructorVal → Lean.ConstantInfo
  | recInfo : Lean.RecursorVal → Lean.ConstantInfo

structure Lean.Environment where
  moduleNames : List Lean.Name
  constants : List Lean.ConstantInfo

def Lean.ConstantInfo.name (info : Lean.ConstantInfo) : Lean.Name :=
  match info with
  | Lean.ConstantInfo.axiomInfo v => v.toConstantVal.name
  | Lean.ConstantInfo.defnInfo v => v.toConstantVal.name
  | Lean.ConstantInfo.thmInfo v => v.toConstantVal.name
  | Lean.ConstantInfo.opaqueInfo v => v.toConstantVal.name
  | Lean.ConstantInfo.quotInfo v => v.toConstantVal.name
  | Lean.ConstantInfo.inductInfo v => v.toConstantVal.name
  | Lean.ConstantInfo.ctorInfo v => v.toConstantVal.name
  | Lean.ConstantInfo.recInfo v => v.toConstantVal.name

def Lean.ConstantInfo.type (info : Lean.ConstantInfo) : Lean.Expr :=
  match info with
  | Lean.ConstantInfo.axiomInfo v => v.toConstantVal.type
  | Lean.ConstantInfo.defnInfo v => v.toConstantVal.type
  | Lean.ConstantInfo.thmInfo v => v.toConstantVal.type
  | Lean.ConstantInfo.opaqueInfo v => v.toConstantVal.type
  | Lean.ConstantInfo.quotInfo v => v.toConstantVal.type
  | Lean.ConstantInfo.inductInfo v => v.toConstantVal.type
  | Lean.ConstantInfo.ctorInfo v => v.toConstantVal.type
  | Lean.ConstantInfo.recInfo v => v.toConstantVal.type

theorem Lean.ConstantInfo.name_axiom (v : Lean.AxiomVal) :
    Lean.ConstantInfo.name (Lean.ConstantInfo.axiomInfo v) = v.toConstantVal.name := rfl

theorem Lean.ConstantInfo.type_defn (v : Lean.DefinitionVal) :
    Lean.ConstantInfo.type (Lean.ConstantInfo.defnInfo v) = v.toConstantVal.type := rfl
