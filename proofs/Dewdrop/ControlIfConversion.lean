import Dewdrop.ControlBranchFamily

namespace Dewdrop.ControlIfConversion

open ScalarSource ControlBranchFamily
open ControlTape hiding Ty Value

/-- Reads, arithmetic, and comparisons are safe to execute speculatively.
    This check conservatively leaves every division in its original arm. -/
def speculatable : Plan arity ty → Bool
  | .read _ => true
  | .apply _ (.divide _) _ _ => false
  | .apply _ _ lhs rhs => speculatable lhs && speculatable rhs

theorem returns_of_speculatable (plan : Plan arity ty) (args : Env arity)
    (safe : speculatable plan = true) : ∃ value, eval args plan.expression = .ok value := by
  induction plan with
  | read binding =>
    cases binding with
    | mk id input => cases input <;> exact ⟨_, rfl⟩
  | apply id op lhs rhs leftIH rightIH =>
    cases op with
    | divide guarded => simp [speculatable] at safe
    | arithmetic op | comparison op =>
      obtain ⟨leftSafe, rightSafe⟩ := Bool.and_eq_true_iff.mp safe
      obtain ⟨left, leftResult⟩ := leftIH leftSafe
      obtain ⟨right, rightResult⟩ := rightIH rightSafe
      refine ⟨op.eval left right, ?_⟩
      simp [Plan.expression, Op.eval_expression, Op.result, leftResult, rightResult, Bind.bind, Except.bind]

/-- Eager order is condition, true arm, false arm, then select. While the phi
    consumes an edge argument, the select reads all three SSA operands. -/
def eagerBody (diamond : Diamond arity ty) : List Instr :=
  diamond.inputs.map Binding.instruction ++ (diamond.condition.body ++
    (diamond.yes.body ++ (diamond.no.body ++
      [.select diamond.phi diamond.condition.resultRegister diamond.yes.resultRegister diamond.no.resultRegister])))

def eagerProgram (diamond : Diamond arity ty) : Program :=
  ⟨0, [⟨0, [], eagerBody diamond, .ret diamond.phi⟩]⟩

/-- In addition to the original diamond's checks, the eager form needs both
    arms to return and the formerly disjoint block writes to stay independent. -/
def eligible (diamond : Diamond arity ty) : Bool :=
  diamond.valid && speculatable diamond.yes && speculatable diamond.no &&
    decide (diamond.condition.writes ++ diamond.yes.writes ++ diamond.no.writes).Nodup

private theorem run_eager (diamond : Diamond arity ty) (args : List ControlTape.Value) :
    run (eagerProgram diamond) args 3 =
      match evalBody args [] (eagerBody diamond) with
      | .ok regs => match lookup regs diamond.phi with
        | some v => .ret v
        | none => .invalid
      | .trap reason => .trap reason
      | .invalid => .invalid := by
  simp only [eagerProgram, run, findBlock, List.find?_cons, List.find?_nil, beq_self_eq_true,
    ite_true, List.isEmpty_nil, runFuel, step]
  cases evaluated : evalBody args [] (eagerBody diamond) with
  | ok regs => cases value : lookup regs diamond.phi <;> simp [evalTerm, value]
  | trap reason => rfl
  | invalid => rfl

private theorem evalSelect (args : List ControlTape.Value) (regs : Registers) (condition yes no dst : Nat)
    (bit : Bool) (y n : ty.Value) (condRead : lookup regs condition = some (.bool bit))
    (yesRead : lookup regs yes = some (tapeValue ty y)) (noRead : lookup regs no = some (tapeValue ty n)) :
    evalBody args regs [.select dst condition yes no] = .ok (set regs dst (tapeValue ty (if bit then y else n))) := by
  cases ty <;> cases bit <;>
    simp [evalBody, evalInstr, condRead, yesRead, noRead, tapeValue, ControlTape.Value.ty]

/-- If both arms return for these arguments and their writes do not overlap,
    evaluating them eagerly around the select preserves the source result. -/
theorem eager_sound_of_total (diamond : Diamond arity ty) (args : Env arity)
    (valid : diamond.valid = true)
    (independent : (diamond.condition.writes ++ diamond.yes.writes ++ diamond.no.writes).Nodup)
    (yesReturns : ∃ value, eval args diamond.yes.expression = .ok value)
    (noReturns : ∃ value, eval args diamond.no.expression = .ok value) :
    run (eagerProgram diamond) (tapeArguments args) 3 = observe ty (eval args diamond.expression) := by
  have checks : (diamond.inputs.map Binding.register).Nodup ∧
      diamond.condition.valid diamond.inputs = true ∧ diamond.yes.valid diamond.inputs = true ∧
      diamond.no.valid diamond.inputs = true := by
    simpa [Diamond.valid, and_assoc] using valid
  obtain ⟨unique, condValid, yesValid, noValid⟩ := checks
  have condReady := Plan.wellFormed_of_valid condValid
  have yesReady := Plan.wellFormed_of_valid yesValid
  have noReady := Plan.wellFormed_of_valid noValid
  obtain ⟨joint, _, outsideNo⟩ := List.nodup_append.mp independent
  have outsideYes := (List.nodup_append.mp joint).2.2
  have condKeptByYes := Plan.result_not_overwritten condReady yesReady outsideYes
  have condKeptByNo := Plan.result_not_overwritten condReady noReady (fun id member =>
    outsideNo id (List.mem_append_left _ member))
  have yesKeptByNo := Plan.result_not_overwritten yesReady noReady (fun id member =>
    outsideNo id (List.mem_append_right _ member))
  obtain ⟨entry, initialized, present, _⟩ := evaluateInputs args diamond.inputs [] unique
  have headResult := diamond.condition.sound args entry diamond.inputs condReady present
  unfold Plan.Agrees at headResult
  rw [run_eager, eagerBody, evalBody_append, initialized, Result.bind_ok, evalBody_append]
  cases condEval : eval args diamond.condition.expression with
  | error trap =>
    cases trap
    rw [condEval] at headResult
    change evalBody (tapeArguments args) entry diamond.condition.body = .trap 0 at headResult
    simp [headResult, Diamond.expression, eval, condEval, Bind.bind, Except.bind, observe]
  | ok bit =>
    rw [condEval] at headResult
    obtain ⟨afterCond, condBody, condValue, keepInput⟩ := headResult
    have yesInputs : InputsPresent args diamond.inputs afterCond := fun b mem =>
      (keepInput _ (condReady.2.2 b mem)).trans (present b mem)
    obtain ⟨y, sourceYes⟩ := yesReturns
    obtain ⟨n, sourceNo⟩ := noReturns
    have yesAgrees := diamond.yes.sound args afterCond diamond.inputs yesReady yesInputs
    unfold Plan.Agrees at yesAgrees
    rw [sourceYes] at yesAgrees
    obtain ⟨afterYes, yesBody, yesValue, keepAfterCond⟩ := yesAgrees
    have noInputs : InputsPresent args diamond.inputs afterYes := fun b mem =>
      (keepAfterCond _ (yesReady.2.2 b mem)).trans (yesInputs b mem)
    have noAgrees := diamond.no.sound args afterYes diamond.inputs noReady noInputs
    unfold Plan.Agrees at noAgrees
    rw [sourceNo] at noAgrees
    obtain ⟨afterNo, noBody, noValue, keepAfterYes⟩ := noAgrees
    have condRead := (keepAfterYes _ condKeptByNo).trans ((keepAfterCond _ condKeptByYes).trans condValue)
    have yesRead := (keepAfterYes _ yesKeptByNo).trans yesValue
    have selectBody := evalSelect (tapeArguments args) afterNo _ _ _ diamond.phi bit y n condRead yesRead noValue
    simp [condBody, evalBody_append, yesBody, noBody, selectBody, Diamond.expression, eval, condEval,
      Bind.bind, Except.bind, sourceYes, sourceNo, observe]
    cases bit <;> rfl

/-- The executable speculation check proves the totality premises for every
    argument assignment. -/
theorem eager_sound (diamond : Diamond arity ty) (args : Env arity) (good : eligible diamond = true) :
    run (eagerProgram diamond) (tapeArguments args) 3 = observe ty (eval args diamond.expression) := by
  have checks : diamond.valid = true ∧ speculatable diamond.yes = true ∧
      speculatable diamond.no = true ∧
      (diamond.condition.writes ++ diamond.yes.writes ++ diamond.no.writes).Nodup := by
    simpa [eligible, and_assoc] using good
  obtain ⟨valid, safeYes, safeNo, independent⟩ := checks
  exact eager_sound_of_total diamond args valid independent
    (returns_of_speculatable diamond.yes args safeYes) (returns_of_speculatable diamond.no args safeNo)

/-- The checked eager select and the checked lazy diamond agree for all inputs. -/
theorem preserves (diamond : Diamond arity ty) (args : Env arity) (good : eligible diamond = true) :
    run (eagerProgram diamond) (tapeArguments args) 3 = run diamond.program (tapeArguments args) 3 := by
  have original : diamond.valid = true := by
    simp [eligible] at good
    exact good.1.1.1
  rw [eager_sound diamond args good, diamond.run_sound args original]

end Dewdrop.ControlIfConversion
