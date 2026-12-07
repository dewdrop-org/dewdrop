import Dewdrop.ScalarCompilation
import Dewdrop.ScalarFolding

namespace Dewdrop.ScalarValidation

open ScalarSource
open ScalarCompilation (compile observe)
open WasmScalar (Instr)

mutual
  private def sameCode (left right : List Instr) : Bool :=
    match left, right with
    | [], [] => true
    | lhs :: leftRest, rhs :: rightRest => sameInstr lhs rhs && sameCode leftRest rightRest
    | _, _ => false
  termination_by sizeOf left

  private def sameInstr (left right : Instr) : Bool :=
    match left, right with
    | .localGet i, .localGet j => i == j
    | .const a, .const b => a == b
    | .eq, .eq | .ne, .ne | .ltU, .ltU | .leU, .leU | .gtU, .gtU | .geU, .geU
    | .eqz, .eqz | .add, .add | .sub, .sub | .mul, .mul | .divU, .divU
    | .select, .select | .unreachable, .unreachable => true
    | .ifElse lyes lno, .ifElse ryes rno => sameCode lyes ryes && sameCode lno rno
    | .guardTrap lreason lfunc, .guardTrap rreason rfunc => lreason == rreason && lfunc == rfunc
    | _, _ => false
  termination_by sizeOf left
end

mutual
  private theorem sameCode_sound (left right : List Instr) (equal : sameCode left right = true) :
      left = right := by
    cases left with
    | nil => cases right <;> simp [sameCode] at equal ⊢
    | cons lhs leftRest =>
      cases right with
      | nil => simp [sameCode] at equal
      | cons rhs rightRest =>
        have both := Bool.and_eq_true_iff.mp (by simpa only [sameCode] using equal)
        have sameHead := sameInstr_sound lhs rhs both.1
        have sameTail := sameCode_sound leftRest rightRest both.2
        simp [sameHead, sameTail]
  termination_by sizeOf left

  private theorem sameInstr_sound (left right : Instr) (equal : sameInstr left right = true) :
      left = right := by
    cases left <;> cases right <;> simp [sameInstr] at equal ⊢
    all_goals try assumption
    case ifElse.ifElse lyes lno ryes rno =>
      exact ⟨sameCode_sound lyes ryes equal.1, sameCode_sound lno rno equal.2⟩
  termination_by sizeOf left
end

/-- Check decoded instructions against the expression's reference lowering and
    validate for its parameter count without host imports. -/
def validCode (expr : Expr arity ty) (code : List Instr) : Bool :=
  sameCode code (compile expr) && WasmScalar.validate arity none code

private theorem validCode_checks (expr : Expr arity ty) (code : List Instr)
    (accepted : validCode expr code = true) :
    code = compile expr ∧ WasmScalar.validate arity none code = true := by
  have both := Bool.and_eq_true_iff.mp accepted
  exact ⟨sameCode_sound _ _ both.1, both.2⟩

theorem validCode_sound (args : Env arity) (expr : Expr arity ty) (code : List Instr)
    (accepted : validCode expr code = true) :
    WasmScalar.run args.toList code = observe (eval args expr) :=
  ScalarCompilation.run_of_eq_compile args expr code (validCode_checks expr code accepted).1

/-- Recognize an extracted body that decodes to the compiled expression and
    validates for its parameter count without host imports. The containing
    module, export, and function signature must be checked separately. -/
def validBody (expr : Expr arity ty) (bytes : List UInt8) : Bool :=
  match WasmScalar.decodeBody bytes with
  | some code => validCode expr code
  | none => false

theorem validBody_decode (expr : Expr arity ty) (bytes : List UInt8)
    (accepted : validBody expr bytes = true) :
    WasmScalar.decodeBody bytes = some (compile expr) ∧
      WasmScalar.validate arity none (compile expr) = true := by
  cases decoded : WasmScalar.decodeBody bytes with
  | none => simp [validBody, decoded] at accepted
  | some code =>
    obtain ⟨same, valid⟩ := validCode_checks expr code (by simpa [validBody, decoded] using accepted)
    exact ⟨congrArg some same, same ▸ valid⟩

theorem validBody_canonical (expr : Expr arity ty) (bytes : List UInt8)
    (accepted : validBody expr bytes = true) :
    WasmScalar.encodeBody (compile expr) = bytes :=
  WasmScalar.decodeBody_sound (validBody_decode expr bytes accepted).1

theorem validBody_sound (args : Env arity) (expr : Expr arity ty) (bytes : List UInt8)
    (accepted : validBody expr bytes = true) :
    WasmScalar.runBody args.toList none bytes = observe (eval args expr) := by
  have checked := validBody_decode expr bytes accepted
  have valid : WasmScalar.validate args.toList.length none (compile expr) = true := by
    simpa using checked.2
  rw [WasmScalar.runBody_of_valid_decode args.toList none checked.1 valid, ScalarCompilation.run_compile]

/-- Accept the same instruction sequences as `validCode`, plus the reference
    lowering of the expression after proven source folds. -/
def validOptimizedCode (expr : Expr arity ty) (code : List Instr) : Bool :=
  (sameCode code (compile expr) || sameCode code (compile (ScalarFolding.fold expr))) &&
    WasmScalar.validate arity none code

theorem validOptimizedCode_sound (args : Env arity) (expr : Expr arity ty) (code : List Instr)
    (accepted : validOptimizedCode expr code = true) :
    WasmScalar.run args.toList code = observe (eval args expr) := by
  rcases Bool.or_eq_true_iff.mp (Bool.and_eq_true_iff.mp accepted).1 with exactCode | foldedCode
  · exact ScalarCompilation.run_of_eq_compile args expr code (sameCode_sound _ _ exactCode)
  · rw [ScalarCompilation.run_of_eq_compile args (ScalarFolding.fold expr) code
      (sameCode_sound _ _ foldedCode), ScalarFolding.eval_fold]

/-- Decode the body and accept either reference lowering. -/
def validOptimizedBody (expr : Expr arity ty) (bytes : List UInt8) : Bool :=
  match WasmScalar.decodeBody bytes with
  | some code => validOptimizedCode expr code
  | none => false

theorem validOptimizedBody_sound (args : Env arity) (expr : Expr arity ty) (bytes : List UInt8)
    (accepted : validOptimizedBody expr bytes = true) :
    WasmScalar.runBody args.toList none bytes = observe (eval args expr) := by
  cases decoded : WasmScalar.decodeBody bytes with
  | none => simp [validOptimizedBody, decoded] at accepted
  | some code =>
    have acceptedCode : validOptimizedCode expr code = true := by
      simpa [validOptimizedBody, decoded] using accepted
    have valid : WasmScalar.validate args.toList.length none code = true := by
      simpa using (Bool.and_eq_true_iff.mp acceptedCode).2
    rw [WasmScalar.runBody_of_valid_decode args.toList none decoded valid]
    exact validOptimizedCode_sound args expr code acceptedCode

-- Canonical encodings at the signed i32 endpoints and all-ones U32.
example : validBody (.literal 0x7fffffff : Expr 0 .u32)
    [0x00, 0x41, 0xff, 0xff, 0xff, 0xff, 0x07, 0x0f, 0x0b] = true := by decide +kernel
example : validBody (.literal 0x80000000 : Expr 0 .u32)
    [0x00, 0x41, 0x80, 0x80, 0x80, 0x80, 0x78, 0x0f, 0x0b] = true := by decide +kernel
example : validBody (.literal 0xffffffff : Expr 0 .u32)
    [0x00, 0x41, 0x7f, 0x0f, 0x0b] = true := by decide +kernel

-- A padded signed encoding and bytes for a different immediate both fail.
example : validBody (.literal 0xffffffff : Expr 0 .u32)
    [0x00, 0x41, 0xff, 0x7f, 0x0f, 0x0b] = false := by decide +kernel
example : validBody (.literal 0xffffffff : Expr 0 .u32)
    [0x00, 0x41, 0x00, 0x0f, 0x0b] = false := by decide +kernel

private def conditionalDivision : Expr 2 .u32 :=
  .ite (.compare .eq (.arg 0) (.literal 0)) (.literal 17) (.divide (.arg 0) (.arg 1))

private def conditionalBody : List UInt8 :=
  [0x00, 0x20, 0x00, 0x41, 0x00, 0x46, 0x04, 0x7f, 0x41, 0x11, 0x05,
    0x20, 0x00, 0x20, 0x01, 0x6e, 0x0b, 0x0f, 0x0b]

example : validBody conditionalDivision conditionalBody = true := by decide +kernel
example : WasmScalar.runBody [0, 0] none conditionalBody = .ok 17 := by decide +kernel
example : WasmScalar.runBody [1, 0] none conditionalBody = .trap := by decide +kernel
example : WasmScalar.runBody [0xffffffff, 2] none conditionalBody = .ok 0x7fffffff := by decide +kernel

-- Dewdrop emits `local.get 0; return` for `(x + (7u32 * 6u32 - 42u32)) / 1u32`.
private def foldedIdentity : Expr 1 .u32 :=
  .divide (.binary .add (.arg 0)
    (.binary .sub (.binary .mul (.literal 7) (.literal 6)) (.literal 42))) (.literal 1)

example : validBody foldedIdentity [0, 0x20, 0, 0x0f, 0x0b] = false := by decide +kernel
example : validOptimizedBody foldedIdentity [0, 0x20, 0, 0x0f, 0x0b] = true := by decide +kernel

private def constantBranch (left : UInt32) : Expr 0 .u32 :=
  .ite (.compare .lt (.literal left) (.literal 2))
    (.divide (.literal 42) (.literal 6)) (.divide (.literal 1) (.literal 0))

example : validOptimizedBody (constantBranch 1) [0, 0x41, 7, 0x0f, 0x0b] = true := by decide +kernel
example : validOptimizedBody (constantBranch 2) [0, 0x41, 7, 0x0f, 0x0b] = false := by decide +kernel
example : validOptimizedBody (constantBranch 2)
    [0, 0x41, 1, 0x41, 0, 0x6e, 0x0f, 0x0b] = true := by decide +kernel

example : validOptimizedBody
    (.binary .mul (.literal 0) (.divide (.literal 1) (.literal 0)) : Expr 0 .u32)
    [0, 0x41, 0, 0x0f, 0x0b] = false := by decide +kernel

end Dewdrop.ScalarValidation
