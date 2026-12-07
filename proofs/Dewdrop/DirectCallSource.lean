import Dewdrop.ScalarSourceText

namespace Dewdrop.DirectCallSource

/-!
Canonical freestanding Dew functions with U32 parameters and return values.
The checker resolves each direct call to an earlier declared function and
checks its argument count. Finite parameter indices keep each body scoped to
its own parameters. Evaluation of a call binds the argument values in their
written order and evaluates the callee in its own environment. Arithmetic is
the total wrapping U32 fragment shared with ScalarSource.
-/

open ScalarSource (Arithmetic)
open ScalarSourceText (arithmeticSymbol isExportIdentifier parameterName parameterList)

inductive Expr (arity : Nat) where
  | arg (index : Fin arity)
  | literal (value : UInt32)
  | binary (op : Arithmetic) (left right : Expr arity)
  | call (target : Nat) (arguments : List (Expr arity))

structure Function where
  name : String
  exported : Bool
  arity : Fin 33
  body : Expr arity.val

abbrev Module := List Function

mutual
  def Expr.render (names : List String) (nested : Bool) : Expr arity → String
    | .arg index => parameterName index.val
    | .literal value => toString value.toNat ++ "u32"
    | .binary op left right =>
      let text := render names true left ++ " " ++ arithmeticSymbol op ++ " " ++ render names true right
      if nested then "(" ++ text ++ ")" else text
    | .call target arguments =>
      names[target]?.getD "" ++ "(" ++ String.intercalate ", " (renderArguments names arguments) ++ ")"

  def Expr.renderArguments (names : List String) : List (Expr arity) → List String
    | [] => []
    | expression :: rest => render names false expression :: renderArguments names rest
end

def renderFunction (names : List String) (function : Function) : String :=
  (if function.exported then "export fn " else "fn ") ++ function.name ++ "(" ++
    parameterList function.arity.val ++ ") -> U32 { " ++ function.body.render names false ++ " }\n"

def renderModule (program : Module) : String :=
  let names := program.map Function.name
  "freestanding;\n" ++ String.join (program.map (renderFunction names))

mutual
  def Expr.valid (precedingArities : List Nat) : Expr arity → Bool
    | .arg _ | .literal _ => true
    | .binary _ left right => valid precedingArities left && valid precedingArities right
    | .call target args => precedingArities[target]? == some args.length && validArguments precedingArities args

  def Expr.validArguments (precedingArities : List Nat) : List (Expr arity) → Bool
    | [] => true
    | expression :: rest => valid precedingArities expression && validArguments precedingArities rest
end

def validFunctions (precedingArities : List Nat) : Module → Bool
  | [] => true
  | function :: rest =>
    function.body.valid precedingArities && validFunctions (precedingArities ++ [function.arity.val]) rest

mutual
  private def Expr.allCallees (allowed : Nat → Bool) : Expr arity → Bool
    | .arg _ | .literal _ => true
    | .binary _ left right => allCallees allowed left && allCallees allowed right
    | .call target arguments => allowed target && allArgumentCallees allowed arguments

  private def Expr.allArgumentCallees (allowed : Nat → Bool) : List (Expr arity) → Bool
    | [] => true
    | expression :: rest => allCallees allowed expression && allArgumentCallees allowed rest
end

private def unshadowed (names : List String) (function : Function) : Bool :=
  let parameters := (List.range function.arity.val).map parameterName
  function.body.allCallees fun target => (names[target]?.map fun name => !parameters.contains name).getD false

def wellFormed (program : Module) : Bool :=
  let names := program.map Function.name
  names.all isExportIdentifier && decide names.Nodup && program.all (unshadowed names) &&
    validFunctions [] program

structure ModuleSpells (program : Module) (text : String) : Prop where
  spelling : text = renderModule program
  wellFormed : DirectCallSource.wellFormed program = true

def checkModule (source : List UInt8) (program : Module) : Bool :=
  wellFormed program && decide (source = (renderModule program).toUTF8.data.toList)

theorem checkModule_sound {source : List UInt8} {program : Module}
    (accepted : checkModule source program = true) :
    ∃ text, ModuleSpells program text ∧ source = text.toUTF8.data.toList := by
  simp only [checkModule, Bool.and_eq_true, decide_eq_true_eq] at accepted
  exact ⟨renderModule program, ⟨rfl, accepted.1⟩, accepted.2⟩

structure Algebra (α : Type) where
  literal : UInt32 → α
  binary : Arithmetic → α → α → α

structure Algebra.Hom (source : Algebra α) (target : Algebra β) (transform : α → β) : Prop where
  literal : ∀ value, transform (source.literal value) = target.literal value
  binary : ∀ op left right, transform (source.binary op left right) =
    target.binary op (transform left) (transform right)

abbrev InterpretCall (α : Type) := Nat → List α → Option α

mutual
  def evalExprWith (algebra : Algebra α) (call : InterpretCall α) (args : Vector α arity) :
      Expr arity → Option α
    | .arg index => some args[index.val]
    | .literal value => some (algebra.literal value)
    | .binary op left right => do
      let left ← evalExprWith algebra call args left
      let right ← evalExprWith algebra call args right
      return algebra.binary op left right
    | .call target arguments => do
      let values ← evalArgsWith algebra call args arguments
      call target values

  def evalArgsWith (algebra : Algebra α) (call : InterpretCall α) (args : Vector α arity) :
      List (Expr arity) → Option (List α)
    | [] => some []
    | expression :: rest => do
      let value ← evalExprWith algebra call args expression
      let values ← evalArgsWith algebra call args rest
      return value :: values
end

def evalFunctionWith (algebra : Algebra α) (call : InterpretCall α) (function : Function)
    (args : List α) : Option α :=
  if fits : args.length = function.arity.val then
    evalExprWith algebra call ⟨args.toArray, by simpa using fits⟩ function.body
  else
    none

abbrev Meaning (α : Type) := List α → Option α

def lookup (previous : List (Meaning α)) : InterpretCall α :=
  fun target args => previous[target]?.bind (fun function => function args)

def extend (algebra : Algebra α) (previous : List (Meaning α)) (function : Function) : List (Meaning α) :=
  previous ++ [evalFunctionWith algebra (lookup previous) function]

/-- Each closure refers to the prefix that was in scope at its declaration. -/
def meaningsWith (algebra : Algebra α) (program : Module) : List (Meaning α) :=
  program.foldl (extend algebra) []

def evalWith (algebra : Algebra α) (program : Module) : InterpretCall α :=
  lookup (meaningsWith algebra program)

def wordAlgebra : Algebra UInt32 :=
  ⟨id, Arithmetic.eval⟩

def evalExpr (call : InterpretCall UInt32) (args : ScalarSource.Env arity) (expression : Expr arity) : Option UInt32 :=
  evalExprWith wordAlgebra call args expression

def evalFunction (call : InterpretCall UInt32) (function : Function) (args : List UInt32) : Option UInt32 :=
  evalFunctionWith wordAlgebra call function args

def meanings (program : Module) : List (Meaning UInt32) :=
  meaningsWith wordAlgebra program

def eval (program : Module) : InterpretCall UInt32 :=
  evalWith wordAlgebra program

def exportIndex (program : Module) (name : String) : Option Nat :=
  ((program.zipIdx.find? (fun (function, _) => function.exported && function.name == name)).map Prod.snd)

def invoke (program : Module) (name : String) (args : List UInt32) : Option UInt32 :=
  (exportIndex program name).bind (fun index => eval program index args)

theorem meaningsWith_append (algebra : Algebra α) (program : Module) (function : Function) :
    meaningsWith algebra (program ++ [function]) = extend algebra (meaningsWith algebra program) function := by
  simp [meaningsWith, List.foldl_append]

theorem meaningsWith_length (algebra : Algebra α) (program : Module) :
    (meaningsWith algebra program).length = program.length := by
  have length (rest : Module) (previous : List (Meaning α)) :
      (rest.foldl (extend algebra) previous).length = previous.length + rest.length := by
    induction rest generalizing previous with
    | nil => simp
    | cons function rest ih =>
      simp [ih, extend] <;> omega
  simpa [meaningsWith] using length program []

mutual
  theorem evalExprWith_map {source : Algebra α} {target : Algebra β} {transform : α → β}
      (hom : source.Hom target transform) {call : InterpretCall α} {call' : InterpretCall β}
      (callees : ∀ index values, (call index values).map transform = call' index (values.map transform))
      (args : Vector α arity) (expression : Expr arity) :
      (evalExprWith source call args expression).map transform =
        evalExprWith target call' (args.map transform) expression := by
    cases expression with
    | arg index => simp [evalExprWith]
    | literal value => simp [evalExprWith, hom.literal]
    | binary op left right =>
      simp only [evalExprWith, ← evalExprWith_map hom callees args left,
        ← evalExprWith_map hom callees args right]
      cases evalExprWith source call args left <;> cases evalExprWith source call args right <;>
        first | rfl | exact congrArg some (hom.binary op _ _)
    | call index arguments =>
      simp only [evalExprWith, ← evalArgsWith_map hom callees args arguments]
      cases evalArgsWith source call args arguments with
      | none => rfl
      | some values => exact callees index values
  termination_by structural expression

  theorem evalArgsWith_map {source : Algebra α} {target : Algebra β} {transform : α → β}
      (hom : source.Hom target transform) {call : InterpretCall α} {call' : InterpretCall β}
      (callees : ∀ index values, (call index values).map transform = call' index (values.map transform))
      (args : Vector α arity) (expressions : List (Expr arity)) :
      (evalArgsWith source call args expressions).map (List.map transform) =
        evalArgsWith target call' (args.map transform) expressions := by
    cases expressions with
    | nil => rfl
    | cons expression rest =>
      simp only [evalArgsWith, ← evalExprWith_map hom callees args expression,
        ← evalArgsWith_map hom callees args rest]
      cases evalExprWith source call args expression <;> cases evalArgsWith source call args rest <;> rfl
  termination_by structural expressions
end

theorem evalFunctionWith_map {source : Algebra α} {target : Algebra β} {transform : α → β}
    (hom : source.Hom target transform) {call : InterpretCall α} {call' : InterpretCall β}
    (callees : ∀ index values, (call index values).map transform = call' index (values.map transform))
    (function : Function) (args : List α) :
    (evalFunctionWith source call function args).map transform =
      evalFunctionWith target call' function (args.map transform) := by
  unfold evalFunctionWith
  by_cases fits : args.length = function.arity.val
  · have fits' : (args.map transform).length = function.arity.val := by simpa using fits
    rw [dite_eq_left fits, dite_eq_left fits']
    have mapped : (Vector.mk args.toArray (by simpa using fits)).map transform =
        (Vector.mk (args.map transform).toArray (by simpa using fits')) := by
      apply Vector.toArray_inj.mp
      simp
    rw [← mapped]
    exact evalExprWith_map hom callees _ function.body
  · have wrong : (args.map transform).length ≠ function.arity.val := by simpa using fits
    rw [dite_eq_right fits, dite_eq_right wrong]
    rfl

theorem lookup_extend_previous (algebra : Algebra α) (previous : List (Meaning α))
    (function : Function) (index : Nat) (args : List α) (inScope : index < previous.length) :
    lookup (extend algebra previous function) index args = lookup previous index args := by
  simp [lookup, extend, List.getElem?_append_left inScope]

theorem lookup_extend_last (algebra : Algebra α) (previous : List (Meaning α))
    (function : Function) (args : List α) :
    lookup (extend algebra previous function) previous.length args =
      evalFunctionWith algebra (lookup previous) function args := by
  simp [lookup, extend]

private theorem lookup_extend_map {source : Algebra α} {target : Algebra β} {transform : α → β}
    (hom : source.Hom target transform) {previous : List (Meaning α)} {previous' : List (Meaning β)}
    (sameLength : previous.length = previous'.length)
    (callees : ∀ index values,
      (lookup previous index values).map transform = lookup previous' index (values.map transform))
    (function : Function) (index : Nat) (args : List α) :
    (lookup (extend source previous function) index args).map transform =
      lookup (extend target previous' function) index (args.map transform) := by
  by_cases inScope : index < previous.length
  · have inScope' : index < previous'.length := sameLength ▸ inScope
    rw [lookup_extend_previous _ _ _ _ _ inScope, lookup_extend_previous _ _ _ _ _ inScope']
    exact callees index args
  · by_cases last : index = previous.length
    · have last' : index = previous'.length := last.trans sameLength
      have left := lookup_extend_last source previous function args
      have right := lookup_extend_last target previous' function (args.map transform)
      rw [← last] at left
      rw [← last'] at right
      rw [left, right]
      exact evalFunctionWith_map hom callees function args
    · have outside : (extend source previous function).length ≤ index := by simp [extend]; omega
      have outside' : (extend target previous' function).length ≤ index := by simp [extend]; omega
      simp [lookup, List.getElem?_eq_none outside, List.getElem?_eq_none outside']

/-- Instantiate a symbolic module in a concrete algebra with the same
arithmetic and literal meanings. Every callee uses its own mapped arguments. -/
theorem evalWith_map {source : Algebra α} {target : Algebra β} {transform : α → β}
    (hom : source.Hom target transform) (program : Module) (index : Nat) (args : List α) :
    (evalWith source program index args).map transform = evalWith target program index (args.map transform) := by
  have fold (remaining : Module) (previous : List (Meaning α)) (previous' : List (Meaning β))
      (sameLength : previous.length = previous'.length)
      (callees : ∀ index values,
        (lookup previous index values).map transform = lookup previous' index (values.map transform)) :
      ∀ index values, (lookup (remaining.foldl (extend source) previous) index values).map transform =
        lookup (remaining.foldl (extend target) previous') index (values.map transform) := by
    induction remaining generalizing previous previous' with
    | nil => exact callees
    | cons function rest ih =>
      exact ih _ _ (by simpa [extend] using sameLength) (lookup_extend_map hom sameLength callees function)
  exact fold program [] [] rfl (fun _ _ => rfl) index args

def TotalCalls (arities : List Nat) (call : InterpretCall α) : Prop :=
  ∀ index arity, arities[index]? = some arity →
    ∀ args, args.length = arity → ∃ value, call index args = some value

mutual
  theorem evalExprWith_total (algebra : Algebra α) {call : InterpretCall α} {arities : List Nat}
      (callees : TotalCalls arities call) (args : Vector α arity)
      (expression : Expr arity) (valid : expression.valid arities = true) :
      ∃ value, evalExprWith algebra call args expression = some value := by
    cases expression with
    | arg | literal => exact ⟨_, rfl⟩
    | binary op left right =>
      have checked := Bool.and_eq_true_iff.mp valid
      obtain ⟨l, lEval⟩ := evalExprWith_total algebra callees args left checked.1
      obtain ⟨r, rEval⟩ := evalExprWith_total algebra callees args right checked.2
      exact ⟨algebra.binary op l r, by rw [evalExprWith, lEval, rEval]; rfl⟩
    | call target arguments =>
      have checked := Bool.and_eq_true_iff.mp valid
      obtain ⟨values, argumentValues, length⟩ := evalArgsWith_total algebra callees args arguments checked.2
      obtain ⟨value, evaluated⟩ := callees target _ (beq_iff_eq.mp checked.1) values length
      exact ⟨value, by rw [evalExprWith, argumentValues]; exact evaluated⟩
  termination_by structural expression

  theorem evalArgsWith_total (algebra : Algebra α) {call : InterpretCall α} {arities : List Nat}
      (callees : TotalCalls arities call) (args : Vector α arity)
      (arguments : List (Expr arity)) (valid : Expr.validArguments arities arguments = true) :
      ∃ values, evalArgsWith algebra call args arguments = some values ∧ values.length = arguments.length := by
    cases arguments with
    | nil => exact ⟨[], rfl, rfl⟩
    | cons expression rest =>
      have checked := Bool.and_eq_true_iff.mp valid
      obtain ⟨value, evaluated⟩ := evalExprWith_total algebra callees args expression checked.1
      obtain ⟨values, restValues, size⟩ := evalArgsWith_total algebra callees args rest checked.2
      exact ⟨value :: values, by rw [evalArgsWith, evaluated, restValues]; rfl, by simp [size]⟩
  termination_by structural arguments
end

theorem evalFunctionWith_total (algebra : Algebra α) {call : InterpretCall α} {arities : List Nat}
    (callees : TotalCalls arities call) (function : Function) (valid : function.body.valid arities = true)
    (args : List α) (fits : args.length = function.arity.val) :
    ∃ value, evalFunctionWith algebra call function args = some value := by
  rw [evalFunctionWith, dite_eq_left fits]
  exact evalExprWith_total algebra callees _ _ valid

private theorem lookup_extend_total (algebra : Algebra α) {previous : List (Meaning α)} {arities : List Nat}
    (sameLength : previous.length = arities.length) (callees : TotalCalls arities (lookup previous))
    (function : Function) (valid : function.body.valid arities = true) :
    TotalCalls (arities ++ [function.arity.val]) (lookup (extend algebra previous function)) := by
  intro index arity signature args fits
  by_cases bounded : index < arities.length
  · rw [lookup_extend_previous _ _ _ _ _ (by simpa [sameLength] using bounded)]
    rw [List.getElem?_append_left bounded] at signature
    exact callees index arity signature args fits
  · have last : index = arities.length := by
      obtain ⟨inside, _⟩ := List.getElem?_eq_some_iff.mp signature
      simp at inside
      omega
    subst index
    have arityExact : arity = function.arity.val := by simpa using signature.symm
    rw [← sameLength, lookup_extend_last]
    exact evalFunctionWith_total algebra callees function valid args (fits.trans arityExact)

/-- All accepted indices can be invoked with any argument list of the
declared length. The proof constructs each callee from preceding ones. -/
theorem evalWith_total (algebra : Algebra α) (program : Module)
    (valid : validFunctions [] program = true) :
    TotalCalls (program.map fun function => function.arity.val) (evalWith algebra program) := by
  have fold (rest : Module) (previous : List (Meaning α)) (arities : List Nat)
      (sameLength : previous.length = arities.length) (callees : TotalCalls arities (lookup previous))
      (valid : validFunctions arities rest = true) :
      TotalCalls (arities ++ rest.map fun function => function.arity.val)
        (lookup (rest.foldl (extend algebra) previous)) := by
    induction rest generalizing previous arities with
    | nil => simpa using callees
    | cons function rest ih =>
      have checked := Bool.and_eq_true_iff.mp valid
      have extended := lookup_extend_total algebra sameLength callees function checked.1
      simpa [List.append_assoc] using ih _ _ (by simpa [extend] using sameLength) extended checked.2
  simpa [evalWith, meaningsWith] using fold program [] [] rfl (by simp [TotalCalls]) valid

theorem accepted_total {source : List UInt8} {program : Module}
    (accepted : checkModule source program = true) :
    TotalCalls (program.map fun function => function.arity.val) (eval program) := by
  have valid : validFunctions [] program = true :=
    (Bool.and_eq_true_iff.mp (Bool.and_eq_true_iff.mp accepted).1).2
  exact evalWith_total wordAlgebra program valid

theorem invoke_correct_index (program : Module) (name : String) (args : List UInt32) (index : Nat)
    (found : exportIndex program name = some index) :
    invoke program name args = eval program index args := by
  simp [invoke, found]

end Dewdrop.DirectCallSource
