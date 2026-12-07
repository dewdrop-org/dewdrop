import Dewdrop.ControlTape
import Dewdrop.ScalarSource

namespace Dewdrop.ControlBranchFamily

open ScalarSource
open ControlTape hiding Ty Value

/-- An operand materialized in the entry block of a scalar diamond. -/
inductive Input (arity : Nat) where
  | argument (index : Fin arity)
  | word (value : UInt32)
  | bit (value : Bool)
  deriving DecidableEq

def Input.ty : Input arity → Ty
  | .argument _ | .word _ => .u32
  | .bit _ => .bool

def Input.expression : (input : Input arity) → Expr arity input.ty
  | .argument index => .arg index
  | .word value => .literal value
  | .bit value => .truth value

def Input.read (args : Env arity) : (input : Input arity) → input.ty.Value
  | .argument index => args[index.val]
  | .word value => value
  | .bit value => value

def tapeValue : (ty : Ty) → ty.Value → ControlTape.Value
  | .u32, value => .u32 value
  | .bool, value => .bool value

structure Binding (arity : Nat) where
  register : Nat
  input : Input arity
  deriving DecidableEq

def Binding.instruction (binding : Binding arity) : Instr :=
  match binding.input with
  | .argument index => .param binding.register index.val
  | .word value => .const binding.register (.u32 value)
  | .bit value => .const binding.register (.bool value)

/-- Both division forms occur in the compiler's tape. An explicit guard and the
    operation itself report the same zero-divisor trap in the tape model. -/
inductive Op : Ty → Type where
  | arithmetic (op : Arithmetic) : Op .u32
  | comparison (op : Comparison) : Op .bool
  | divide (guard : Bool) : Op .u32

private def arithmeticOpcode : Arithmetic → BinOp
  | .add => .add
  | .sub => .sub
  | .mul => .mul

private def comparisonOpcode : Comparison → BinOp
  | .eq => .eq
  | .ne => .ne
  | .lt => .ltU
  | .le => .leU
  | .gt => .gtU
  | .ge => .geU

def Op.instructions (destination left right : Nat) : Op ty → List Instr
  | .arithmetic op => [.bin destination (arithmeticOpcode op) left right]
  | .comparison op => [.bin destination (comparisonOpcode op) left right]
  | .divide guarded =>
    if guarded then [.guardZero right, .bin destination .divU left right]
    else [.bin destination .divU left right]

def Op.expression (left right : Expr arity .u32) : Op ty → Expr arity ty
  | .arithmetic op => .binary op left right
  | .comparison op => .compare op left right
  | .divide _ => .divide left right

def Op.result (left right : UInt32) : Op ty → Except Trap ty.Value
  | .arithmetic op => .ok (op.eval left right)
  | .comparison op => .ok (op.eval left right)
  | .divide _ => if right = 0 then .error .divideByZero else .ok (left / right)

theorem Op.eval_expression (op : Op ty) (args : Env arity) (left right : Expr arity .u32) :
    eval args (op.expression left right) = (do
      let a ← eval args left
      let b ← eval args right
      op.result a b) := by
  cases op <;> rfl

/-- The straight-line expression certificate for an arm or condition. Reads
    refer to entry bindings and the operations retain their actual tape IDs. -/
inductive Plan (arity : Nat) : Ty → Type where
  | read (binding : Binding arity) : Plan arity binding.input.ty
  | apply (register : Nat) (op : Op ty) (left right : Plan arity .u32) : Plan arity ty

def Plan.expression : Plan arity ty → Expr arity ty
  | .read binding => binding.input.expression
  | .apply _ op left right => op.expression left.expression right.expression

def Plan.resultRegister : Plan arity ty → Nat
  | .read binding => binding.register
  | .apply register _ _ _ => register

def Plan.body : Plan arity ty → List Instr
  | .read _ => []
  | .apply register op left right =>
    left.body ++ right.body ++ op.instructions register left.resultRegister right.resultRegister

def Plan.reads : Plan arity ty → List (Binding arity)
  | .read binding => [binding]
  | .apply _ _ left right => left.reads ++ right.reads

def Plan.writes : Plan arity ty → List Nat
  | .read _ => []
  | .apply register _ left right => left.writes ++ right.writes ++ [register]

/-- Validate entry reads and reject register overwrites that could change the
    result of a previously computed expression. -/
def Plan.valid (inputs : List (Binding arity)) (plan : Plan arity ty) : Bool :=
  decide plan.writes.Nodup && plan.reads.all (inputs.contains ·) &&
    inputs.all (fun binding => !(plan.writes.contains binding.register))

structure Diamond (arity : Nat) (ty : Ty) where
  inputs : List (Binding arity)
  condition : Plan arity .bool
  yes : Plan arity ty
  no : Plan arity ty
  phi : Nat

def Diamond.expression (diamond : Diamond arity ty) : Expr arity ty :=
  .ite diamond.condition.expression diamond.yes.expression diamond.no.expression

/-- The four-block layout printed for these as-lifted diamonds. Each arm passes
    one edge argument and the return block reads only its phi parameter. -/
def Diamond.program (diamond : Diamond arity ty) : Program :=
  ⟨0, [⟨0, [], diamond.inputs.map Binding.instruction ++ diamond.condition.body,
      .branch diamond.condition.resultRegister ⟨1, []⟩ ⟨2, []⟩⟩,
    ⟨1, [], diamond.yes.body, .jump ⟨3, [diamond.yes.resultRegister]⟩⟩,
    ⟨2, [], diamond.no.body, .jump ⟨3, [diamond.no.resultRegister]⟩⟩,
    ⟨3, [diamond.phi], [], .ret diamond.phi⟩]⟩

def Diamond.valid (diamond : Diamond arity ty) : Bool :=
  decide (diamond.inputs.map Binding.register).Nodup &&
    diamond.condition.valid diamond.inputs && diamond.yes.valid diamond.inputs && diamond.no.valid diamond.inputs

def observe (ty : Ty) : Except Trap ty.Value → Outcome
  | .ok v => .ret (tapeValue ty v)
  | .error .divideByZero => .trap 0

def tapeArguments (args : Env arity) : List ControlTape.Value := args.toList.map .u32

def InputsPresent (args : Env arity) (inputs : List (Binding arity)) (regs : Registers) : Prop :=
  ∀ binding ∈ inputs, lookup regs binding.register = some (tapeValue binding.input.ty (binding.input.read args))

private theorem Input.eval_expression (input : Input arity) (args : Env arity) :
    eval args input.expression = .ok (input.read args) := by cases input <;> rfl

private theorem Binding.eval_instruction (binding : Binding arity) (args : Env arity) (regs : Registers) :
    evalInstr (tapeArguments args) regs binding.instruction =
      .ok (set regs binding.register (tapeValue binding.input.ty (binding.input.read args))) := by
  obtain ⟨register, input⟩ := binding
  cases input with
  | argument index =>
    simp [Binding.instruction, Input.ty, Input.read, tapeArguments, evalInstr, tapeValue, index.isLt]
  | word _ | bit _ => rfl

theorem evaluateInputs (args : Env arity) (inputs : List (Binding arity)) (regs : Registers)
    (distinct : (inputs.map Binding.register).Nodup) :
    ∃ entry, evalBody (tapeArguments args) regs (inputs.map Binding.instruction) = .ok entry ∧
      InputsPresent args inputs entry ∧
      ∀ id ∉ inputs.map Binding.register, lookup entry id = lookup regs id := by
  induction inputs generalizing regs with
  | nil => exact ⟨regs, rfl, by simp [InputsPresent], fun _ _ => rfl⟩
  | cons binding rest ih =>
    obtain ⟨unwritten, restDistinct⟩ := List.nodup_cons.mp distinct
    let state := set regs binding.register (tapeValue binding.input.ty (binding.input.read args))
    obtain ⟨entry, output, present, preserve⟩ := ih state restDistinct
    refine ⟨entry, ?_, ?_, ?_⟩
    · simp only [List.map_cons, evalBody, Binding.eval_instruction, Result.bind_ok]
      exact output
    · intro candidate member
      rcases List.mem_cons.mp member with same | inRest
      · subst candidate
        exact (preserve binding.register unwritten).trans (lookup_set_same _ _ _)
      · exact present candidate inRest
    · intro id outside
      rw [preserve id (fun m => outside (by simp [m]))]
      exact lookup_set_other _ _ _ _ (fun eq => outside (by simp [eq]))

def Plan.WellFormed (inputs : List (Binding arity)) (plan : Plan arity ty) : Prop :=
  plan.writes.Nodup ∧ (∀ binding ∈ plan.reads, binding ∈ inputs) ∧
    ∀ binding ∈ inputs, binding.register ∉ plan.writes

theorem Plan.wellFormed_of_valid {inputs : List (Binding arity)} {plan : Plan arity ty}
    (valid : plan.valid inputs = true) : plan.WellFormed inputs := by
  simpa [Plan.valid, Plan.WellFormed, List.contains_iff_mem, and_assoc] using valid

private theorem Plan.resultOrigin (plan : Plan arity ty) :
    plan.resultRegister ∈ plan.writes ∨ ∃ binding ∈ plan.reads, plan.resultRegister = binding.register := by
  cases plan with
  | read binding => exact .inr ⟨binding, by simp [Plan.reads], rfl⟩
  | apply reg _ _ _ => exact .inl (by simp [Plan.resultRegister, Plan.writes])

/-- A later expression preserves an earlier result if it cannot write any
    register defined by the earlier expression or bound at entry. -/
theorem Plan.result_not_overwritten {inputs : List (Binding arity)} {plan : Plan arity ty}
    {next : Plan arity nextTy} (ready : plan.WellFormed inputs) (later : next.WellFormed inputs)
    (separate : ∀ a ∈ plan.writes, ∀ b ∈ next.writes, a ≠ b) :
    plan.resultRegister ∉ next.writes := by
  rcases plan.resultOrigin with wrote | ⟨binding, member, equal⟩
  · exact fun overwritten => separate _ wrote _ overwritten rfl
  · rw [equal]
    exact later.2.2 binding (ready.2.1 binding member)

private theorem Op.eval_instructions (op : Op ty) (args : List ControlTape.Value) (regs : Registers)
    (dest left right : Nat) (a b : UInt32) (readLeft : lookup regs left = some (.u32 a))
    (readRight : lookup regs right = some (.u32 b)) :
    evalBody args regs (op.instructions dest left right) =
      match op.result a b with
      | .ok value => .ok (set regs dest (tapeValue ty value))
      | .error .divideByZero => .trap 0 := by
  cases op with
  | arithmetic op =>
    cases op <;> simp [Op.instructions, arithmeticOpcode, evalBody, evalInstr, readLeft, readRight, evalBin,
      Op.result, Arithmetic.eval, tapeValue]
  | comparison op =>
    have eq : (a == b) = decide (a = b) := by
      by_cases same : a = b
      · simp [same]
      · rw [decide_eq_false same]
        exact beq_eq_false_iff_ne.mpr same
    have ne : (a != b) = decide (a ≠ b) := by
      change (!(a == b)) = _
      simp [eq]
    cases op <;>
      simp [Op.instructions, comparisonOpcode, evalBody, evalInstr, readLeft, readRight, evalBin,
        Op.result, Comparison.eval, tapeValue, eq, ne]
  | divide guarded =>
    cases guarded <;> by_cases zero : b = 0 <;>
      simp [Op.instructions, evalBody, evalInstr, readLeft, readRight, evalBin, Op.result, tapeValue, zero]

def Plan.Agrees (plan : Plan arity ty) (args : Env arity) (regs : Registers) : Prop :=
  match eval args plan.expression with
  | .error .divideByZero => evalBody (tapeArguments args) regs plan.body = .trap 0
  | .ok value => ∃ output, evalBody (tapeArguments args) regs plan.body = .ok output ∧
      lookup output plan.resultRegister = some (tapeValue ty value) ∧
      ∀ id ∉ plan.writes, lookup output id = lookup regs id

theorem Plan.sound (plan : Plan arity ty) (args : Env arity) (regs : Registers)
    (inputs : List (Binding arity)) (wellFormed : plan.WellFormed inputs)
    (initial : InputsPresent args inputs regs) : plan.Agrees args regs := by
  induction plan generalizing regs with
  | read binding =>
    unfold Plan.Agrees
    rw [Plan.expression, Input.eval_expression]
    exact ⟨regs, rfl, initial binding (wellFormed.2.1 binding (by simp [Plan.reads])), fun _ _ => rfl⟩
  | apply dest op left right proveLeft proveRight =>
    have joint := (List.nodup_append.mp wellFormed.1).1
    obtain ⟨distinctLeft, distinctRight, separate⟩ := List.nodup_append.mp joint
    have leftReady : left.WellFormed inputs :=
      ⟨distinctLeft, fun b mem => wellFormed.2.1 b (by simp [Plan.reads, mem]),
        fun b mem collision => wellFormed.2.2 b mem (by simp [Plan.writes, collision])⟩
    have rightReady : right.WellFormed inputs :=
      ⟨distinctRight, fun b mem => wellFormed.2.1 b (by simp [Plan.reads, mem]),
        fun b mem collision => wellFormed.2.2 b mem (by simp [Plan.writes, collision])⟩
    have leftKept := Plan.result_not_overwritten leftReady rightReady separate
    have leftSound := proveLeft regs leftReady initial
    unfold Plan.Agrees at leftSound ⊢
    rw [Plan.expression, Op.eval_expression]
    cases leftEval : eval args left.expression with
    | error trap =>
      cases trap
      rw [leftEval] at leftSound
      change evalBody (tapeArguments args) regs left.body = .trap 0 at leftSound
      simp [Bind.bind, Except.bind, Plan.body, List.append_assoc, evalBody_append, leftSound]
    | ok a =>
      rw [leftEval] at leftSound
      obtain ⟨leftRegs, leftRun, valueLeft, preserveLeft⟩ := leftSound
      have afterLeft : InputsPresent args inputs leftRegs := fun b mem =>
        (preserveLeft _ (leftReady.2.2 b mem)).trans (initial b mem)
      have rightSound := proveRight leftRegs rightReady afterLeft
      unfold Plan.Agrees at rightSound
      cases rightEval : eval args right.expression with
      | error trap =>
        cases trap
        rw [rightEval] at rightSound
        change evalBody (tapeArguments args) leftRegs right.body = .trap 0 at rightSound
        simp [Bind.bind, Except.bind, Plan.body, List.append_assoc,
          evalBody_append, leftRun, rightSound]
      | ok b =>
        rw [rightEval] at rightSound
        obtain ⟨rightRegs, rightRun, valueRight, preserveRight⟩ := rightSound
        have valueLeftAfterRight := (preserveRight _ leftKept).trans valueLeft
        have operation := op.eval_instructions (tapeArguments args) rightRegs dest _ _ a b
          valueLeftAfterRight valueRight
        simp only [Bind.bind, Except.bind]
        cases opEval : op.result a b with
        | error trap =>
          cases trap
          rw [opEval] at operation
          simp [Plan.body, List.append_assoc, evalBody_append, leftRun, rightRun, operation]
        | ok value =>
          rw [opEval] at operation
          refine ⟨set rightRegs dest (tapeValue _ value), ?_, lookup_set_same _ _ _, ?_⟩
          · simp [Plan.body, List.append_assoc, evalBody_append, leftRun, rightRun, operation]
          · intro id outside
            exact (lookup_set_other _ _ _ _ (fun eq => outside (by simp [Plan.writes, eq]))).trans
              ((preserveRight id (fun m => outside (by simp [Plan.writes, m]))).trans
                (preserveLeft id (fun m => outside (by simp [Plan.writes, m]))))

private theorem Diamond.runArm (diamond : Diamond arity ty) (args : Env arity) (regs : Registers)
    (bit : Bool) (initial : InputsPresent args diamond.inputs regs)
    (ready : (if bit then diamond.yes else diamond.no).WellFormed diamond.inputs) :
    runFuel 2 diamond.program (tapeArguments args) ⟨if bit then 1 else 2, regs⟩ =
      observe ty (eval args (if bit then diamond.yes else diamond.no).expression) := by
  let arm := if bit then diamond.yes else diamond.no
  let armBlock := if bit then 1 else 2
  have atArm : findBlock diamond.program armBlock =
      some ⟨armBlock, [], arm.body, .jump ⟨3, [arm.resultRegister]⟩⟩ := by
    cases bit <;> rfl
  have atJoin : findBlock diamond.program 3 = some ⟨3, [diamond.phi], [], .ret diamond.phi⟩ := rfl
  change runFuel 2 diamond.program (tapeArguments args) ⟨armBlock, regs⟩ = observe ty (eval args arm.expression)
  have sound := arm.sound args regs diamond.inputs ready initial
  unfold Plan.Agrees at sound
  cases armEval : eval args arm.expression with
  | error trap =>
    cases trap
    rw [armEval] at sound
    change evalBody (tapeArguments args) regs arm.body = .trap 0 at sound
    simp [runFuel, step, atArm, sound, observe]
  | ok value =>
    rw [armEval] at sound
    obtain ⟨after, armBody, armResult, _⟩ := sound
    simp [runFuel, step, atArm, armBody, evalTerm, transfer, atJoin, readArgs, armResult,
      writeParams, evalBody, observe]

/-- Every accepted four-block diamond evaluates only its selected arm. A
    selected zero divisor traps before the phi. A returned value is passed on
    that arm's edge and becomes the return block's phi value. -/
theorem Diamond.run_sound (diamond : Diamond arity ty) (args : Env arity)
    (valid : diamond.valid = true) :
    run diamond.program (tapeArguments args) 3 = observe ty (eval args diamond.expression) := by
  have validFields : (diamond.inputs.map Binding.register).Nodup ∧
      diamond.condition.valid diamond.inputs = true ∧ diamond.yes.valid diamond.inputs = true ∧
      diamond.no.valid diamond.inputs = true := by
    simpa [Diamond.valid, and_assoc] using valid
  obtain ⟨unique, validCond, validYes, validNo⟩ := validFields
  have condReady := Plan.wellFormed_of_valid validCond
  obtain ⟨entry, initialized, present, _⟩ := evaluateInputs args diamond.inputs [] unique
  have condSound := diamond.condition.sound args entry diamond.inputs condReady present
  let first : Block := ⟨0, [], diamond.inputs.map Binding.instruction ++ diamond.condition.body,
    .branch diamond.condition.resultRegister ⟨1, []⟩ ⟨2, []⟩⟩
  have atEntry : findBlock diamond.program 0 = some first := rfl
  have atYes : findBlock diamond.program 1 = some ⟨1, [], diamond.yes.body,
      .jump ⟨3, [diamond.yes.resultRegister]⟩⟩ := rfl
  have atNo : findBlock diamond.program 2 = some ⟨2, [], diamond.no.body,
      .jump ⟨3, [diamond.no.resultRegister]⟩⟩ := rfl
  unfold Plan.Agrees at condSound
  cases evaluated : eval args diamond.condition.expression with
  | error trap =>
    cases trap
    rw [evaluated] at condSound
    change evalBody (tapeArguments args) entry diamond.condition.body = .trap 0 at condSound
    change (match findBlock diamond.program 0 with
      | some block => if block.params.isEmpty then runFuel 3 diamond.program (tapeArguments args) ⟨0, []⟩
                        else .invalid
      | none => .invalid) = _
    simp [atEntry, first, runFuel, step, evalBody_append, initialized, condSound,
      Diamond.expression, eval, evaluated, Bind.bind, Except.bind, observe]
  | ok bit =>
    rw [evaluated] at condSound
    obtain ⟨after, condBody, condValue, preserve⟩ := condSound
    have armInputs : InputsPresent args diamond.inputs after := fun binding member =>
      (preserve _ (condReady.2.2 binding member)).trans (present binding member)
    have armReady : (if bit then diamond.yes else diamond.no).WellFormed diamond.inputs := by
      cases bit
      · exact Plan.wellFormed_of_valid validNo
      · exact Plan.wellFormed_of_valid validYes
    have selected := diamond.runArm args after bit armInputs armReady
    change (match findBlock diamond.program 0 with
      | some block => if block.params.isEmpty then runFuel 3 diamond.program (tapeArguments args) ⟨0, []⟩
                        else .invalid
      | none => .invalid) = _
    cases bit <;>
      simpa [atEntry, first, runFuel, step, evalBody_append, initialized, condBody, condValue, tapeValue,
        evalTerm, transfer, atYes, atNo, readArgs, writeParams, Diamond.expression, eval, evaluated,
        Bind.bind, Except.bind] using selected

end Dewdrop.ControlBranchFamily
