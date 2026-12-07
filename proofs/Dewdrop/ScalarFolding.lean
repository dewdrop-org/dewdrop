import Dewdrop.ScalarSource

namespace Dewdrop.ScalarFolding

open ScalarSource

/-!
Sound rewrites for the scalar source fragment, used as a second reference
lowering for Wasm validation. The neutral-operand rewrites remove only a
literal that cannot trap. A constant condition permits removing the untaken
arm, and division of literals is folded only with a nonzero divisor.
-/

private def literalValue : Expr arity .u32 → Option UInt32
  | .literal value => some value
  | _ => none

private theorem eval_literalValue (args : Env arity) (expr : Expr arity .u32)
    (literal : literalValue expr = some value) : eval args expr = .ok value := by
  cases expr <;> simp [literalValue] at literal
  cases literal
  rfl

private def leftNeutral : Arithmetic → UInt32 → Bool
  | .add, value => value == 0
  | .sub, _ => false
  | .mul, value => value == 1

private def rightNeutral : Arithmetic → UInt32 → Bool
  | .add, value | .sub, value => value == 0
  | .mul, value => value == 1

private theorem leftNeutral_sound (op : Arithmetic) (left right : UInt32)
    (neutral : leftNeutral op left = true) : op.eval left right = right := by
  cases op <;> simp [leftNeutral] at neutral
  all_goals simp [Arithmetic.eval, neutral]

private theorem rightNeutral_sound (op : Arithmetic) (left right : UInt32)
    (neutral : rightNeutral op right = true) : op.eval left right = left := by
  cases op <;> simp [rightNeutral] at neutral
  all_goals simp [Arithmetic.eval, neutral]

private def foldBinary (op : Arithmetic) (left right : Expr arity .u32) : Expr arity .u32 :=
  match literalValue left, literalValue right with
  | some a, some b => .literal (op.eval a b)
  | some a, none => if leftNeutral op a then right else .binary op left right
  | none, some b => if rightNeutral op b then left else .binary op left right
  | none, none => .binary op left right

private theorem eval_foldBinary (args : Env arity) (op : Arithmetic) (left right : Expr arity .u32) :
    eval args (foldBinary op left right) = eval args (.binary op left right) := by
  cases lh : literalValue left with
  | none =>
    cases rh : literalValue right with
    | none => simp [foldBinary, lh, rh]
    | some b =>
      by_cases neutral : rightNeutral op b = true
      · simp only [foldBinary, lh, rh, neutral, ite_true, eval, eval_literalValue args right rh]
        cases eval args left with
        | error => rfl
        | ok a => change _ = Except.ok (op.eval a b); rw [rightNeutral_sound op a b neutral]
      · simp [foldBinary, lh, rh, neutral]
  | some a =>
    cases rh : literalValue right with
    | none =>
      by_cases neutral : leftNeutral op a = true
      · simp only [foldBinary, lh, rh, neutral, ite_true, eval, eval_literalValue args left lh]
        cases eval args right with
        | error => rfl
        | ok b => change _ = Except.ok (op.eval a b); rw [leftNeutral_sound op a b neutral]
      · simp [foldBinary, lh, rh, neutral]
    | some b =>
      simp only [foldBinary, lh, rh, eval, eval_literalValue args left lh, eval_literalValue args right rh]
      rfl

private def foldDivide (left right : Expr arity .u32) : Expr arity .u32 :=
  match literalValue right with
  | some divisor =>
    if divisor = 0 then .divide left right
    else if divisor = 1 then left
    else
      match literalValue left with
      | some numerator => .literal (numerator / divisor)
      | none => .divide left right
  | none => .divide left right

private theorem eval_foldDivide (args : Env arity) (left right : Expr arity .u32) :
    eval args (foldDivide left right) = eval args (.divide left right) := by
  cases rh : literalValue right with
  | none => simp [foldDivide, rh]
  | some divisor =>
    by_cases zero : divisor = 0
    · simp [foldDivide, rh, zero]
    by_cases one : divisor = 1
    · subst divisor
      have folded : foldDivide left right = left := by simp [foldDivide, rh, zero]
      rw [folded, eval, eval_literalValue args right rh]
      cases eval args left with
      | error => rfl
      | ok value => change _ = Except.ok (value / 1); simp
    · cases lh : literalValue left with
      | none => simp [foldDivide, rh, zero, one, lh]
      | some numerator =>
        simp [foldDivide, rh, zero, one, lh, eval, eval_literalValue args left lh,
          eval_literalValue args right rh, bind, Except.bind]
        rfl

private def foldCompare (op : Comparison) (left right : Expr arity .u32) : Expr arity .bool :=
  match literalValue left, literalValue right with
  | some a, some b => .truth (op.eval a b)
  | _, _ => .compare op left right

private theorem eval_foldCompare (args : Env arity) (op : Comparison) (left right : Expr arity .u32) :
    eval args (foldCompare op left right) = eval args (.compare op left right) := by
  cases lh : literalValue left <;> cases rh : literalValue right <;> simp [foldCompare, lh, rh]
  simp only [eval, eval_literalValue args left lh, eval_literalValue args right rh]
  rfl

private def foldIf (condition : Expr arity .bool) (yes no : Expr arity ty) : Expr arity ty :=
  match condition with
  | .truth true => yes
  | .truth false => no
  | _ => .ite condition yes no

private theorem eval_foldIf (args : Env arity) (condition : Expr arity .bool)
    (yes no : Expr arity ty) : eval args (foldIf condition yes no) = eval args (.ite condition yes no) := by
  cases condition <;> try rfl
  case truth value => cases value <;> rfl

def fold : Expr arity ty → Expr arity ty
  | .arg index => .arg index
  | .literal value => .literal value
  | .truth value => .truth value
  | .binary op left right => foldBinary op (fold left) (fold right)
  | .divide left right => foldDivide (fold left) (fold right)
  | .compare op left right => foldCompare op (fold left) (fold right)
  | .ite condition yes no => foldIf (fold condition) (fold yes) (fold no)

/-- Folding preserves source evaluation for every argument vector, including
    divide-by-zero errors that occur during evaluation. -/
theorem eval_fold (args : Env arity) (expr : Expr arity ty) : eval args (fold expr) = eval args expr := by
  induction expr with
  | arg _ | literal _ | truth _ => rfl
  | binary op left right leftIH rightIH => simp only [fold, eval_foldBinary, eval, leftIH, rightIH]
  | divide left right leftIH rightIH => simp only [fold, eval_foldDivide, eval, leftIH, rightIH]
  | compare op left right leftIH rightIH => simp only [fold, eval_foldCompare, eval, leftIH, rightIH]
  | ite condition yes no conditionIH yesIH noIH =>
    simp only [fold, eval_foldIf, eval, conditionIH, yesIH, noIH]

end Dewdrop.ScalarFolding
