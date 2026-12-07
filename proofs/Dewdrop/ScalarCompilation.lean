import Dewdrop.ScalarSource
import Dewdrop.WasmScalar

namespace Dewdrop.ScalarCompilation

open ScalarSource
open WasmScalar (Instr Result)

/-!
The reference lowering of typed scalar Dew expressions to i32 WebAssembly.
Unsigned division lowers to `i32.div_u`, which traps on a zero divisor even
without a runtime import. `observe` identifies a required Dew divide-by-zero
trap with a Wasm trap. It does not represent the trap reason passed to a host,
its side effects, or a platform exit status. The production emitter can
include a checked runtime call before `i32.div_u`.
-/

def arithmeticInstr : Arithmetic → Instr
  | .add => .add
  | .sub => .sub
  | .mul => .mul

def comparisonInstr : Comparison → Instr
  | .eq => .eq
  | .ne => .ne
  | .lt => .ltU
  | .le => .leU
  | .gt => .gtU
  | .ge => .geU

/-- The expression code pushes one i32. `if` arms each have block type `[] → [i32]`. -/
def compile : Expr arity ty → List Instr
  | .arg index => [.localGet index.val]
  | .literal value => [.const value]
  | .truth value => [.const (encodeValue (ty := .bool) value)]
  | .binary op left right => compile left ++ compile right ++ [arithmeticInstr op]
  | .divide left right => compile left ++ compile right ++ [.divU]
  | .compare op left right => compile left ++ compile right ++ [comparisonInstr op]
  | .ite condition yes no => compile condition ++ [.ifElse (compile yes) (compile no)]

/-- The observable source behavior at the Wasm i32 boundary. -/
def observe {ty : Ty} (result : Except Trap ty.Value) : Result UInt32 :=
  match result with
  | .ok value => .ok (encodeValue value)
  | .error _ => .trap

private theorem step_arithmetic (locals : List UInt32) (op : Arithmetic)
    (left right : UInt32) (stack : List UInt32) :
    WasmScalar.step locals (arithmeticInstr op) (right :: left :: stack) =
      .ok (op.eval left right :: stack) := by
  cases op <;> simp [arithmeticInstr, Arithmetic.eval, WasmScalar.step, WasmScalar.binary]

private theorem step_compare (locals : List UInt32) (op : Comparison)
    (left right : UInt32) (stack : List UInt32) :
    WasmScalar.step locals (comparisonInstr op) (right :: left :: stack) =
      .ok (encodeValue (ty := .bool) (op.eval left right) :: stack) := by
  cases op <;>
    simp [comparisonInstr, Comparison.eval, encodeValue, WasmScalar.step,
      WasmScalar.binary, WasmScalar.boolWord, beq_iff_eq, bne_iff_ne]

/-- Successful expression evaluation extends any initial stack by one encoded value.
    A taken source division by zero gives a Wasm trap. -/
theorem eval_compile (args : Env arity) (expr : Expr arity ty) (stack : List UInt32) :
    WasmScalar.eval args.toList (compile expr) stack =
      (observe (eval args expr)).bind (fun value => .ok (value :: stack)) := by
  induction expr generalizing stack with
  | arg index =>
    simp [compile, eval, observe, encodeValue, WasmScalar.eval, WasmScalar.step]
  | literal value =>
    simp [compile, eval, observe, encodeValue, WasmScalar.eval, WasmScalar.step]
  | truth value =>
    simp [compile, eval, observe, WasmScalar.eval, WasmScalar.step]
  | binary op left right leftIH rightIH =>
    simp only [compile, eval, WasmScalar.eval_append, leftIH, Result.bind_assoc,
      Result.bind_ok, rightIH]
    cases eval args left with
    | error trap => rfl
    | ok leftValue =>
      cases eval args right with
      | error trap => rfl
      | ok rightValue =>
        simp [observe, encodeValue, WasmScalar.eval, step_arithmetic, WasmScalar.Result.bind] <;> rfl
  | divide left right leftIH rightIH =>
    simp only [compile, eval, WasmScalar.eval_append, leftIH, Result.bind_assoc,
      Result.bind_ok, rightIH]
    cases eval args left with
    | error trap => rfl
    | ok leftValue =>
      cases eval args right with
      | error trap => rfl
      | ok rightValue =>
        by_cases zero : rightValue = 0 <;>
          simp [observe, encodeValue, WasmScalar.eval, WasmScalar.step, WasmScalar.binary,
            WasmScalar.divWord, WasmScalar.Result.bind, bind, Except.bind, zero] <;> rfl
  | compare op left right leftIH rightIH =>
    simp only [compile, eval, WasmScalar.eval_append, leftIH, Result.bind_assoc,
      Result.bind_ok, rightIH]
    cases eval args left with
    | error trap => rfl
    | ok leftValue =>
      cases eval args right with
      | error trap => rfl
      | ok rightValue =>
        simp [observe, encodeValue, WasmScalar.eval, step_compare, WasmScalar.Result.bind] <;> rfl
  | ite condition yes no conditionIH yesIH noIH =>
    simp only [compile, eval, WasmScalar.eval_append, conditionIH, Result.bind_assoc, Result.bind_ok]
    cases eval args condition with
    | error trap => rfl
    | ok conditionValue =>
      cases conditionValue with
      | false =>
        cases h : eval args no <;>
          simp [observe, encodeValue, WasmScalar.eval, WasmScalar.step, WasmScalar.Result.bind,
            WasmScalar.singleResult, noIH, h] <;> rfl
      | true =>
        cases h : eval args yes <;>
          simp [observe, encodeValue, WasmScalar.eval, WasmScalar.step, WasmScalar.Result.bind,
            WasmScalar.singleResult, yesIH, h] <;> rfl

/-- A continuation receives the pushed value if evaluation succeeds. A trap
    stops execution before the continuation runs. -/
theorem eval_compile_append (args : Env arity) (expr : Expr arity ty)
    (stack : List UInt32) (next : List Instr) :
    WasmScalar.eval args.toList (compile expr ++ next) stack =
      (observe (eval args expr)).bind (fun value => WasmScalar.eval args.toList next (value :: stack)) := by
  rw [WasmScalar.eval_append, eval_compile, WasmScalar.Result.bind_assoc]
  simp

theorem run_compile (args : Env arity) (expr : Expr arity ty) :
    WasmScalar.run args.toList (compile expr) = observe (eval args expr) := by
  rw [WasmScalar.run, eval_compile]
  cases observe (eval args expr) <;> rfl

/-- Equality of decoded instructions is enough to attach the proof to a body. -/
theorem run_of_eq_compile (args : Env arity) (expr : Expr arity ty) (code : List Instr)
    (exactCode : code = compile expr) :
    WasmScalar.run args.toList code = observe (eval args expr) := by
  rw [exactCode, run_compile]

end Dewdrop.ScalarCompilation
