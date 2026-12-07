import Dewdrop.ProductionDecode
import Dewdrop.CheckedWrapper
import Dewdrop.ScalarCompilation
import Dewdrop.ScalarSourceText

namespace Dewdrop.CheckedDivisionFamily

open ScalarSource ScalarSourceText
open ProductionWasm (Outcome)

deriving instance DecidableEq for ProductionWasm.Op, ProductionWasm.Code, ProductionWasm.Function

private inductive Form where
  | checked
  | guarded (fallback : UInt32)

private def Form.source : Form → Expr 2 .u32
  | .checked => .divide (.arg 0) (.arg 1)
  | .guarded fallback =>
    .ite (.compare .eq (.arg 1) (.literal 0)) (.literal fallback) (.divide (.arg 0) (.arg 1))

private def Form.target : Form → ProductionWasm.Function
  | .checked => ProductionWasm.divide
  | .guarded fallback => ProductionWasm.guardedQuotient fallback

private def Form.numeric : Form → Bool
  | .checked => true
  | .guarded _ => false

private def Form.result (form : Form) (n d top : UInt32) : Outcome :=
  if d = 0 then
    match form with
    | .checked => .trapped (.numericTrap 0) [.mark top, .numericTrap 0]
    | .guarded fallback => .returned fallback [.mark top, .restore top]
  else .returned (n / d) [.mark top, .restore top]

private def recognizeExpr : (expr : Expr 2 .u32) → Option {form : Form // expr = form.source}
  | .divide (.arg ⟨0, _⟩) (.arg ⟨1, _⟩) => some ⟨.checked, rfl⟩
  | .ite (.compare .eq (.arg ⟨1, _⟩) (.literal zero)) (.literal fallback)
      (.divide (.arg ⟨0, _⟩) (.arg ⟨1, _⟩)) =>
    if checked : zero = 0 then some ⟨.guarded fallback, by rw [checked]; rfl⟩ else none
  | _ => none

private def recognize : Declaration → Option Form
  | ⟨_, arity, .u32, expr⟩ =>
    if count : arity.val = 2 then
      (recognizeExpr (count ▸ expr)).map Subtype.val
    else none
  | ⟨_, _, .bool, _⟩ => none

/-- An accepted plain division needs import 2, the numeric-trap function.
    The guarded form reaches only imports 0 and 1. -/
def needsNumericTrap (declaration : Declaration) : Bool :=
  (recognize declaration).any Form.numeric

/-- Check a decoded code-section body against its two-argument source form. -/
def checkBody (declaration : Declaration) (body : List Nat) : Bool :=
  match recognize declaration, ProductionWasm.decodeBody body with
  | some form, some actual => decide (actual = form.target)
  | _, _ => false

def invokeBody (body : List Nat) (args : List UInt32) (top : UInt32) : Option Outcome :=
  ProductionWasm.executeBody body args top

private def observe (numeric : Bool) (top : UInt32) {ty : Ty} : Except Trap ty.Value → Outcome
  | .ok value => .returned (encodeValue value) [.mark top, .restore top]
  | .error .divideByZero =>
    if numeric then .trapped (.numericTrap 0) [.mark top, .numericTrap 0]
    else .trapped .integerDivideByZero [.mark top]

def expected (declaration : Declaration) (args : Env declaration.arity.val) (top : UInt32) : Outcome :=
  observe (needsNumericTrap declaration) top (eval args declaration.body)

theorem expected_without_numeric (declaration : Declaration) (args : Env declaration.arity.val)
    (top : UInt32) (noNumeric : needsNumericTrap declaration = false) :
    expected declaration args top =
      CheckedWrapper.wrapResult top (ScalarCompilation.observe (eval args declaration.body)) := by
  unfold expected
  rw [noNumeric]
  cases eval args declaration.body with
  | ok value => rfl
  | error trap => cases trap <;> rfl

private theorem sourceResult (args : Env 2) (top : UInt32) (form : Form) :
    observe form.numeric top (eval args form.source) = form.result args[0] args[1] top := by
  cases form <;> by_cases zero : args[1] = 0 <;>
    simp [Form.source, Form.numeric, Form.result, observe, eval, Comparison.eval, encodeValue,
      bind, Except.bind, pure, Except.pure, throw, zero] <;> rfl

private theorem pairArgs (args : Env 2) : args.toList = [args[0], args[1]] := by
  apply List.ext_getElem
  · simp
  · intro index leftBound rightBound
    have small : index = 0 ∨ index = 1 := by simp at leftBound; omega
    rcases small with rfl | rfl <;> simp

private theorem recognizedResult (declaration : Declaration) (args : Env declaration.arity.val)
    (top : UInt32) (form : Form) (found : recognize declaration = some form) :
    ∃ n d, args.toList = [n, d] ∧ expected declaration args top = form.result n d top := by
  cases declaration with
  | mk name arity result expr =>
    cases result with
    | bool => simp [recognize] at found
    | u32 =>
      cases arity with
      | mk count fits =>
        by_cases two : count = 2
        · subst count
          cases shape : recognizeExpr expr with
          | none => simp [recognize, shape] at found
          | some certified =>
            obtain ⟨parsed, denotes⟩ := certified
            have same : parsed = form := by simpa [recognize, shape] using found
            subst form
            refine ⟨args[0], args[1], pairArgs args, ?_⟩
            simp only [expected, needsNumericTrap, found, Option.any_some]
            rw [denotes]
            exact sourceResult args top parsed
        · simp [recognize, two] at found

private theorem targetResult (form : Form) (n d top : UInt32) :
    ProductionWasm.execute form.target [n, d] top = form.result n d top := by
  cases form with
  | checked =>
    by_cases zero : d = 0 <;> simp [Form.target, ProductionWasm.divide_correct, Form.result, zero]
  | guarded fallback =>
    by_cases zero : d = 0 <;> simp [Form.target, ProductionWasm.guardedQuotient_correct, Form.result, zero]

/-- Every accepted body agrees with the independently evaluated source. The
    result includes the numeric-trap reason and the runtime call trace. -/
theorem checkBody_sound (declaration : Declaration) (body : List Nat)
    (args : Env declaration.arity.val) (top : UInt32)
    (accepted : checkBody declaration body = true) :
    invokeBody body args.toList top = some (expected declaration args top) := by
  cases found : recognize declaration with
  | none => simp [checkBody, found] at accepted
  | some form =>
    cases decoded : ProductionWasm.decodeBody body with
    | none => simp [checkBody, found, decoded] at accepted
    | some actual =>
      have same : actual = form.target := by simpa [checkBody, found, decoded] using accepted
      obtain ⟨n, d, arguments, result⟩ := recognizedResult declaration args top form found
      simp [invokeBody, ProductionWasm.executeBody, decoded, same, arguments, result, targetResult]

end Dewdrop.CheckedDivisionFamily
