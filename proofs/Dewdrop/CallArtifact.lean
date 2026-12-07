import Dewdrop.ScalarSourceText
import Dewdrop.ScalarValidation
import Dewdrop.WasmModule

/-!
Translation validation for one freestanding two-function Dew module. The
scalar callee is private, the caller is the only exported function, and the
export and `call` indices are checked separately. The executable model covers
the actual direct-call, `local.tee`, addition, and return sequence used by this
fixture. There are no host functions or modeled effects outside the Wasm
locals and operand stack.
-/

namespace Dewdrop.CallArtifact

open ScalarSource ScalarSourceText WasmModule

private inductive Symbol where
  | callee
  | caller

private def Symbol.spelling : Symbol → String
  | .callee => "subtract"
  | .caller => "use_internal"

private def Symbol.index : Symbol → Nat
  | .callee => 0
  | .caller => 1

def privateName : String := Symbol.callee.spelling
def exportName : String := Symbol.caller.spelling

private def firstArgument : Fin 2 := 1
private def secondArgument : Fin 2 := 0
private def increment : UInt32 := 1

def calleeExpr : Expr 2 .u32 := .binary .sub (.arg 0) (.arg 1)

def sourceText : String :=
  "freestanding;\nfn " ++ privateName ++ "(" ++ parameterList 2 ++ ") -> U32 { " ++
    renderExpr .expression calleeExpr ++ " }\nexport fn " ++ exportName ++ "(" ++ parameterList 2 ++
    ") -> U32 { " ++ privateName ++ "(" ++ parameterName firstArgument.val ++ ", " ++
    parameterName secondArgument.val ++ ") + " ++ renderExpr .expression (.literal (arity := 2) increment) ++ " }\n"

private def calleeArguments (args : Env 2) : Env 2 :=
  #v[args[firstArgument.val], args[secondArgument.val]]

/-- The source caller evaluates its two parameter expressions in source order,
    binds them to the named callee's parameters, and adds one to the result. -/
def sourceEval (args : Env 2) : Except Trap UInt32 := do
  let result ← eval (calleeArguments args) calleeExpr
  return result + increment

/-- Execute one direct call. The type table supplies the selected function's
    arity. The top operands are reversed into parameter order, while the
    caller's remaining stack stays below the returned value. -/
def callStep (arities : List Nat) (bodies : List Bytes) (target : Nat) (stack : List UInt32) :
    WasmScalar.Result (List UInt32) :=
  match arities[target]?, bodies[target]? with
  | some arity, some body =>
    if arity ≤ stack.length then
      (WasmScalar.runBody (stack.take arity).reverse none (body.map UInt8.ofNat)).bind fun value =>
        .ok (value :: stack.drop arity)
    else .invalid
  | _, _ => .invalid

/-- Any validated scalar callee can be used here. A callee trap propagates
    before the caller continuation runs. -/
theorem callStep_correct (arities : List Nat) (bodies : List Bytes) (target : Nat) (body : Bytes)
    (expression : Expr arity ty) (args : Env arity) (stack : List UInt32)
    (signature : arities[target]? = some arity) (resolved : bodies[target]? = some body)
    (accepted : ScalarValidation.validBody expression (body.map UInt8.ofNat) = true) :
    callStep arities bodies target (args.toList.reverse ++ stack) =
      (ScalarCompilation.observe (eval args expression)).bind (fun value => .ok (value :: stack)) := by
  have size : args.toList.reverse.length = arity := by simp
  have enough : arity ≤ (args.toList.reverse ++ stack).length := by simp
  have taken : (args.toList.reverse ++ stack).take arity = args.toList.reverse := by
    calc
      _ = (args.toList.reverse ++ stack).take args.toList.reverse.length :=
        congrArg (fun count => (args.toList.reverse ++ stack).take count) size.symm
      _ = _ := List.take_left
  have dropped : (args.toList.reverse ++ stack).drop arity = stack := by
    calc
      _ = (args.toList.reverse ++ stack).drop args.toList.reverse.length :=
        congrArg (fun count => (args.toList.reverse ++ stack).drop count) size.symm
      _ = _ := List.drop_left
  simp only [callStep, signature, resolved, ite_eq_left enough, taken, List.reverse_reverse, dropped]
  rw [ScalarValidation.validBody_sound args expression _ accepted]

private def arities : List Nat := [2, 2]

private def prefixSections : List Section :=
  [⟨1, vector [funcType 2]⟩, ⟨2, vector []⟩, ⟨3, vector [uleb 0, uleb 0]⟩,
    ⟨5, vector [[0, 1], [0, 1]]⟩,
    ⟨7, vector [exportEntry exportName 0 Symbol.caller.index, exportEntry "memory" 2 0,
      exportEntry "$application" 2 1]⟩]

private def readBodies (wasm : ByteArray) : Option (Bytes × Bytes) := do
  let [callee, caller] ← extractBodies wasm prefixSections arities.length | none
  return (callee, caller)

private structure CallerCode where
  first : Nat
  second : Nat
  target : Nat
  localIndex : Nat
  increment : UInt32
  deriving DecidableEq

private def expectedCaller : CallerCode :=
  ⟨firstArgument.val, secondArgument.val, Symbol.callee.index, 2, increment⟩

private def readOperand (opcode : Nat) : Bytes → Option (Nat × Bytes)
  | byte :: rest => do
    if byte != opcode then none else
      let (index, tail) ← readSize 5 rest
      if index < 2 ^ 32 ∧ rest = uleb index ++ tail then some (index, tail) else none
  | [] => none

private def decodeCaller (raw : Bytes) : Option CallerCode := do
  let 1 :: 1 :: 0x7f :: operands := raw | none
  let (first, remaining) ← readOperand 0x20 operands
  let (second, remaining) ← readOperand 0x20 remaining
  let (target, remaining) ← readOperand 0x10 remaining
  let (localIndex, remaining) ← readOperand 0x22 remaining
  let [.const value, .add] ← WasmScalar.decodeBody (0 :: remaining.map UInt8.ofNat) | none
  return ⟨first, second, target, localIndex, value⟩

private def bodyCheck (wasm : ByteArray) : Bool :=
  match readBodies wasm with
  | some (callee, caller) =>
    ScalarValidation.validBody calleeExpr (callee.map UInt8.ofNat) &&
      decide (decodeCaller caller = some expectedCaller)
  | none => false

/-- Bind the exact source spelling to the complete container, both code bodies,
    the public export index, and the private `call` index. -/
def accepts (source wasm : ByteArray) : Bool :=
  decide (source.data = sourceText.toUTF8.data) && bodyCheck wasm

private def finishCaller (code : CallerCode) (locals stack : List UInt32) : WasmScalar.Result UInt32 :=
  match locals[code.localIndex]?, stack with
  | some _, value :: rest =>
    let localsAfterTee := locals.set code.localIndex value
    (WasmScalar.eval localsAfterTee [.const code.increment, .add] (value :: rest)).bind WasmScalar.singleResult
  | _, _ => .invalid

private def runCaller (bodies : List Bytes) (code : CallerCode) (args : List UInt32) : WasmScalar.Result UInt32 :=
  let locals := args ++ [0]
  (WasmScalar.eval locals [.localGet code.first, .localGet code.second] []).bind fun operands =>
    (callStep arities bodies code.target operands).bind (finishCaller code locals)

/-- Interpret the independently decoded public body against the extracted
    private body. The private source name does not resolve as a Wasm export. -/
def invoke (wasm : ByteArray) (name : String) (args : Env 2) : WasmScalar.Result UInt32 :=
  if name = exportName then
    match readBodies wasm with
    | some (callee, caller) =>
      match decodeCaller caller with
      | some code => runCaller [callee, caller] code args.toList
      | none => .invalid
    | none => .invalid
  else .invalid

private theorem argsList (args : Env 2) : args.toList = [args[0], args[1]] := by
  apply List.ext_getElem
  · simp
  · intro index bound _
    have fits : index < 2 := by simpa using bound
    have cases : index = 0 ∨ index = 1 := by omega
    rcases cases with rfl | rfl <;> simp

private theorem runCaller_correct (callee caller : Bytes) (args : Env 2)
    (accepted : ScalarValidation.validBody calleeExpr (callee.map UInt8.ofNat) = true) :
    runCaller [callee, caller] expectedCaller args.toList =
      ScalarCompilation.observe (ty := .u32) (sourceEval args) := by
  have operands : WasmScalar.eval (args.toList ++ [0])
      [.localGet expectedCaller.first, .localGet expectedCaller.second] [] =
      .ok ((calleeArguments args).toList.reverse ++ []) := by
    rw [argsList args]
    simp [expectedCaller, firstArgument, secondArgument, calleeArguments, WasmScalar.eval, WasmScalar.step]
  rw [runCaller, operands, WasmScalar.Result.bind_ok,
    callStep_correct arities [callee, caller] expectedCaller.target callee calleeExpr (calleeArguments args)
      [] (by rfl) (by rfl) accepted]
  cases result : eval (calleeArguments args) calleeExpr with
  | error trap => cases trap <;> simp [sourceEval, result, ScalarCompilation.observe, WasmScalar.Result.bind] <;> rfl
  | ok value =>
    rw [argsList args]
    simp [sourceEval, result, ScalarCompilation.observe, encodeValue, finishCaller, expectedCaller,
      WasmScalar.eval, WasmScalar.step, WasmScalar.binary, WasmScalar.singleResult, increment] <;> rfl

theorem accepted_pair_sound {source wasm : ByteArray} (accepted : accepts source wasm = true) :
    source = sourceText.toUTF8 ∧
    (∀ args : Env 2, invoke wasm exportName args = ScalarCompilation.observe (ty := .u32) (sourceEval args)) ∧
    (∀ args : Env 2, invoke wasm privateName args = .invalid) := by
  obtain ⟨sourceMatches, bodiesMatch⟩ := Bool.and_eq_true_iff.mp accepted
  have exactBytes : source.data = sourceText.toUTF8.data := of_decide_eq_true sourceMatches
  refine ⟨?_, ?_, fun _ => ite_eq_right (by decide)⟩
  · cases source
    generalize sourceText.toUTF8 = encoded at exactBytes ⊢
    cases encoded
    exact congrArg ByteArray.mk exactBytes
  · intro args
    cases extracted : readBodies wasm with
    | none => simp [bodyCheck, extracted] at bodiesMatch
    | some functions =>
      rcases functions with ⟨callee, caller⟩
      have checks : ScalarValidation.validBody calleeExpr (callee.map UInt8.ofNat) = true ∧
          decodeCaller caller = some expectedCaller := by
        simpa [bodyCheck, extracted, Bool.and_eq_true] using bodiesMatch
      simp [invoke, extracted, checks.2, runCaller_correct callee caller args checks.1]

end Dewdrop.CallArtifact
