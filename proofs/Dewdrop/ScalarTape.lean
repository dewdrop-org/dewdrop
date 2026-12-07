import Dewdrop.ScalarSource

/-!
A checker for the visible rows in single-block Dewdrop scalar SSA dumps.
The dump resolves aliases and omits metadata. IDs are the displayed row
numbers, so gaps are allowed. The source signature supplies the parameter
types and arity, which the dump's `param` rows do not print.
-/
namespace Dewdrop.ScalarTape

open ScalarSource

inductive Op where
  | param (ordinal : Nat)
  | literal (value : UInt32)
  | truth (value : Bool)
  | binary (op : Arithmetic) (left right : Nat)
  | compare (op : Comparison) (left right : Nat)

def Op.operands : Op → List Nat
  | .binary _ left right | .compare _ left right => [left, right]
  | _ => []

structure Row where
  id : Nat
  operation : Op

structure Tape where
  rows : List Row
  returnId : Nat
  resultId : Nat

private def orderCheck (returnId resultId previous : Nat) (defined : List Nat) :
    List Row → Bool
  | [] => decide (previous < returnId) && defined.contains resultId
  | row :: rest =>
    decide (previous < row.id) && row.operation.operands.all defined.contains &&
      orderCheck returnId resultId row.id (row.id :: defined) rest

def Tape.ordered (tape : Tape) : Bool :=
  orderCheck tape.returnId tape.resultId 0 [] tape.rows

/-- Dependency order uses only the IDs defined strictly earlier in the
    visible block. Return is a distinct row and consumes a defined value. -/
inductive Ordered (returnId resultId : Nat) : Nat → List Nat → List Row → Prop where
  | done (after : previous < returnId) (hasResult : resultId ∈ defined) :
      Ordered returnId resultId previous defined []
  | step (after : previous < row.id)
      (available : ∀ id ∈ row.operation.operands, id ∈ defined)
      (tail : Ordered returnId resultId row.id (row.id :: defined) rest) :
      Ordered returnId resultId previous defined (row :: rest)

private theorem orderCheck_sound (returnId resultId : Nat) (rows : List Row)
    (previous : Nat) (defined : List Nat)
    (checked : orderCheck returnId resultId previous defined rows = true) :
    Ordered returnId resultId previous defined rows := by
  induction rows generalizing previous defined with
  | nil =>
    simp [orderCheck] at checked
    exact .done checked.1 checked.2
  | cons row rest ih =>
    simp [orderCheck, List.all_eq_true] at checked
    exact .step checked.1.1 checked.1.2 (ih _ _ checked.2)

theorem Tape.ordered_sound (tape : Tape) (checked : tape.ordered = true) :
    Ordered tape.returnId tape.resultId 0 [] tape.rows :=
  orderCheck_sound _ _ _ _ _ checked

/-- Reification and execution are built together from one tape row at a time.
    The certificate says the operations in the row agree with the source
    expression reconstructed from its typed dependencies. -/
structure Meaning (arity : Nat) (ty : Ty) where
  expression : Expr arity ty
  execute : Env arity → ty.Value
  correct : ∀ args, ScalarSource.eval args expression = .ok (execute args)

private def Meaning.binary (op : Arithmetic) (left right : Meaning arity .u32) :
    Meaning arity .u32 where
  expression := .binary op left.expression right.expression
  execute args := op.eval (left.execute args) (right.execute args)
  correct args := by
    simp only [ScalarSource.eval, left.correct, right.correct]
    rfl

private def Meaning.compare (op : Comparison) (left right : Meaning arity .u32) :
    Meaning arity .bool where
  expression := .compare op left.expression right.expression
  execute args := op.eval (left.execute args) (right.execute args)
  correct args := by
    simp only [ScalarSource.eval, left.correct, right.correct]
    rfl

private abbrev Context (arity : Nat) := List (Nat × Sigma (Meaning arity))

private def asType : (type : Ty) → Sigma (Meaning arity) → Option (Meaning arity type)
  | .u32, ⟨.u32, value⟩ => some value
  | .bool, ⟨.bool, value⟩ => some value
  | _, _ => none

private def lookup (context : Context arity) (id : Nat) (type : Ty) :
    Option (Meaning arity type) := do
  let (_, meaning) ← context.find? (fun row => row.1 == id)
  asType type meaning

private def infer (context : Context arity) : Op → Option (Sigma (Meaning arity))
  | .param index =>
    if fits : index < arity then
      some ⟨.u32, ⟨.arg ⟨index, fits⟩, (·[index]), fun _ => rfl⟩⟩
    else none
  | .literal value => some ⟨.u32, ⟨.literal value, fun _ => value, fun _ => rfl⟩⟩
  | .truth value => some ⟨.bool, ⟨.truth value, fun _ => value, fun _ => rfl⟩⟩
  | .binary op left right => do
    let lhs ← lookup context left .u32
    let rhs ← lookup context right .u32
    return ⟨.u32, lhs.binary op rhs⟩
  | .compare op left right => do
    let lhs ← lookup context left .u32
    let rhs ← lookup context right .u32
    return ⟨.bool, lhs.compare op rhs⟩

private def attach (context : Context arity) : List Row → Option (Context arity)
  | [] => some context
  | row :: rest => do
    let value ← infer context row.operation
    attach ((row.id, value) :: context) rest

/-- Check the tape in declaration order, then resolve the declared return
    type. Each row reads only the existing context of typed definitions. -/
def Tape.check (arity : Nat) (type : Ty) (tape : Tape) : Option (Meaning arity type) := do
  if !tape.ordered then none else
    let context ← attach [] tape.rows
    lookup context tape.resultId type

def Tape.run (tape : Tape) (args : Env arity) (type : Ty) : Option type.Value :=
  (tape.check arity type).map (fun meaning => meaning.execute args)

theorem Tape.check_progress (tape : Tape) (args : Env arity) (type : Ty)
    {meaning : Meaning arity type} (checked : tape.check arity type = some meaning) :
    tape.run args type = some (meaning.execute args) := by
  simp [Tape.run, checked]

theorem Tape.check_ordered (tape : Tape) (arity : Nat) (type : Ty)
    {meaning : Meaning arity type} (checked : tape.check arity type = some meaning) :
    Ordered tape.returnId tape.resultId 0 [] tape.rows := by
  apply tape.ordered_sound
  cases ordered : tape.ordered <;> simp [Tape.check, ordered] at checked ⊢

deriving instance DecidableEq for Arithmetic, Comparison

/-- Match source expressions generated by the single-block scalar fragment.
    Division and conditional source forms require extra SSA rows beyond this
    fragment's straight-line operations. -/
private def sameExpr : {type : Ty} → Expr arity type → Expr arity type → Bool
  | _, .arg left, .arg right => decide (left = right)
  | _, .literal left, .literal right => left == right
  | _, .truth left, .truth right => left == right
  | _, .binary op left right, .binary op' left' right' =>
    decide (op = op') && sameExpr left left' && sameExpr right right'
  | _, .compare op left right, .compare op' left' right' =>
    decide (op = op') && sameExpr left left' && sameExpr right right'
  | _, _, _ => false

private theorem sameExpr_sound {type : Ty} (left right : Expr arity type)
    (checked : sameExpr left right = true) : left = right := by
  induction left with
  | arg | literal | truth =>
    cases right <;> simp [sameExpr] at checked ⊢ <;> assumption
  | divide | ite => cases right <;> simp [sameExpr] at checked
  | binary _ _ _ leftSound rightSound | compare _ _ _ leftSound rightSound =>
    cases right <;> simp [sameExpr] at checked
    rw [checked.1.1, leftSound _ checked.1.2, rightSound _ checked.2]

def Tape.matches (tape : Tape) (expression : Expr arity type) : Bool :=
  match tape.check arity type with
  | some meaning => sameExpr meaning.expression expression
  | none => false

theorem Tape.matches_ordered (tape : Tape) (expression : Expr arity type)
    (accepted : tape.matches expression = true) :
    Ordered tape.returnId tape.resultId 0 [] tape.rows := by
  cases checked : tape.check arity type with
  | none => simp [Tape.matches, checked] at accepted
  | some _ => exact tape.check_ordered arity type checked

theorem Tape.matches_sound (tape : Tape) (expression : Expr arity type)
    (accepted : tape.matches expression = true) (args : Env arity) :
    ∃ result, tape.run args type = some result ∧ ScalarSource.eval args expression = .ok result := by
  cases checked : tape.check arity type with
  | none => simp [Tape.matches, checked] at accepted
  | some meaning =>
    have same := sameExpr_sound meaning.expression expression (by simpa [Tape.matches, checked] using accepted)
    exact ⟨meaning.execute args, tape.check_progress args type checked, same ▸ meaning.correct args⟩

end Dewdrop.ScalarTape
