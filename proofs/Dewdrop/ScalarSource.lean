import Std

namespace Dewdrop.ScalarSource

/-!
A source model of scalar Dew expressions with U32 parameters and U32 or Bool
results. It has no statements or callers. `Fin arity` makes a reference to a
missing parameter unrepresentable, and `Ty` enforces Dew's operand types.
-/

inductive Ty where
  | u32
  | bool

abbrev Ty.Value : Ty → Type
  | .u32 => UInt32
  | .bool => Bool

abbrev Env (arity : Nat) := Vector UInt32 arity

inductive Arithmetic where
  | add | sub | mul

def Arithmetic.eval : Arithmetic → UInt32 → UInt32 → UInt32
  | .add, left, right => left + right
  | .sub, left, right => left - right
  | .mul, left, right => left * right

inductive Comparison where
  | eq | ne | lt | le | gt | ge

def Comparison.eval : Comparison → UInt32 → UInt32 → Bool
  | .eq, left, right => decide (left = right)
  | .ne, left, right => decide (left ≠ right)
  | .lt, left, right => decide (left < right)
  | .le, left, right => decide (left ≤ right)
  | .gt, left, right => decide (right < left)
  | .ge, left, right => decide (right ≤ left)

inductive Expr (arity : Nat) : Ty → Type where
  | arg (index : Fin arity) : Expr arity .u32
  | literal (value : UInt32) : Expr arity .u32
  | truth (value : Bool) : Expr arity .bool
  | binary (op : Arithmetic) (left right : Expr arity .u32) : Expr arity .u32
  | divide (left right : Expr arity .u32) : Expr arity .u32
  | compare (op : Comparison) (left right : Expr arity .u32) : Expr arity .bool
  | ite (condition : Expr arity .bool) (yes no : Expr arity ty) : Expr arity ty

inductive Trap where
  | divideByZero
  deriving DecidableEq, Repr

/-- Evaluate operands in source order and take only the selected `if` arm. -/
def eval (args : Env arity) : Expr arity ty → Except Trap ty.Value
  | .arg index => .ok args[index.val]
  | .literal value => .ok value
  | .truth value => .ok value
  | .binary op left right => do
    let leftValue ← eval args left
    let rightValue ← eval args right
    return op.eval leftValue rightValue
  | .divide left right => do
    let numerator ← eval args left
    let denominator ← eval args right
    if denominator = 0 then throw .divideByZero else return numerator / denominator
  | .compare op left right => do
    let leftValue ← eval args left
    let rightValue ← eval args right
    return op.eval leftValue rightValue
  | .ite condition yes no => do
    if ← eval args condition then eval args yes else eval args no

/-- Dew's i32 ABI representation for the two source types. -/
def encodeValue : {ty : Ty} → ty.Value → UInt32
  | .u32, value => value
  | .bool, value => if value then 1 else 0

end Dewdrop.ScalarSource
