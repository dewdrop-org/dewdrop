import Dewdrop.ControlDump
import Dewdrop.ControlDCE
import Dewdrop.ScalarSource

namespace Dewdrop.DeadResultArtifact

open ControlTape

inductive Kind where
  | product | quotient
  deriving DecidableEq

def Kind.name : Kind → String
  | .product => "dead_product"
  | .quotient => "dead_quotient"

def Kind.expr : Kind → ScalarSource.Expr 2 .u32
  | .product => .binary .mul (.arg 0) (.arg 1)
  | .quotient => .divide (.arg 0) (.arg 1)

def declaration (kind : Kind) : String :=
  "export fn " ++ kind.name ++ "(n: U32, d: U32) -> U32 {\n  let unused = n " ++
    (if kind = .product then "*" else "/") ++ " d;\n  n\n}\n"

def sourceText := declaration .product ++ declaration .quotient

/-- A let binding evaluates its initializer before execution continues,
including when the next expression does not read that binding. -/
def sourceResult (kind : Kind) (n d : UInt32) : Outcome :=
  match ScalarSource.eval #v[n,d] kind.expr with
  | .ok _ => .ret (.u32 n)
  | .error .divideByZero => .trap 0

@[simp] theorem source_product (n d : UInt32) : sourceResult .product n d = .ret (.u32 n) := rfl

@[simp] theorem source_quotient (n d : UInt32) :
    sourceResult .quotient n d = if d = 0 then .trap 0 else .ret (.u32 n) := by
  change (match (if d = 0 then Except.error ScalarSource.Trap.divideByZero else Except.ok (n/d)) with
    | .ok _ => Outcome.ret (.u32 n) | .error .divideByZero => .trap 0) = _
  by_cases zero : d = 0 <;> simp [zero]

def graph (stage : ControlDump.Stage) (kind : Kind) : Program :=
  let params := [Instr.param 1 0, .param 3 1]
  let guardRows := if kind = .quotient then [Instr.guardZero 3] else []
  let dead := match stage, kind with
    | .asLifted, .product => [Instr.bin 5 .mul 1 3]
    | .asLifted, .quotient => [Instr.bin 6 .divU 1 3]
    | .preLowering, _ => []
  ⟨0, [⟨0, [], params ++ guardRows ++ dead, .ret 1⟩]⟩

private theorem asLifted_correct (kind : Kind) (n d : UInt32) (fuel : Nat) :
    run (graph .asLifted kind) [.u32 n, .u32 d] (fuel + 1) = sourceResult kind n d := by
  cases kind <;> by_cases zero : d = 0 <;>
    simp [graph, run, runFuel, findBlock, step, evalBody, evalInstr, evalTerm, evalBin, ControlTape.set, lookup, List.filter, zero]

/-- The pass certified for arbitrary control flow produces the pre-lowering
graphs seen here, including the guard on the discarded quotient. -/
theorem optimization_matches (k : Kind) :
    ControlDCE.optimize (graph .asLifted k) [1, 3] = graph .preLowering k := by cases k <;> rfl

theorem every_input (kind : Kind) (stage : ControlDump.Stage) (n d : UInt32) (fuel : Nat) :
    run (graph stage kind) [.u32 n, .u32 d] (fuel + 1) = sourceResult kind n d := by
  cases stage with
  | asLifted => exact asLifted_correct kind n d fuel
  | preLowering =>
    rw [← optimization_matches]
    have same := ControlDCE.optimize_run_eq ⟨[.u32, .u32], .u32⟩ (graph .asLifted kind)
      [⟨0, [], []⟩] [1, 3] [.u32 n, .u32 d] (fuel + 1)
      (by cases kind <;> decide) (by cases kind <;> decide) rfl
    exact same.trans (asLifted_correct kind n d fuel)

theorem removing_guard_changes_observation (n : UInt32) :
    run (graph .preLowering .product) [.u32 n, .u32 0] 1 ≠
      run (graph .preLowering .quotient) [.u32 n, .u32 0] 1 := by
  rw [every_input, every_input]
  simp

def entries (stage : ControlDump.Stage) : List ControlDump.Export :=
  [⟨Kind.product.name, 3, graph stage .product, [7]⟩,
   ⟨Kind.quotient.name, 4, graph stage .quotient, [8]⟩]

/-- One exact source and two independent, stage-labelled IR byte strings. -/
structure Certificate (source before after : ByteArray) : Prop where
  sourceExact : source = sourceText.toUTF8
  beforeExact : ∃ text, ControlDump.renderReportAt .asLifted source (entries .asLifted) = some text ∧
    text.toUTF8.data = before.data
  afterExact : ∃ text, ControlDump.renderReportAt .preLowering source (entries .preLowering) = some text ∧
    text.toUTF8.data = after.data
  semantic : ∀ k n d fuel, run (graph .asLifted k) [.u32 n, .u32 d] (fuel+1) = sourceResult k n d ∧
    run (graph .preLowering k) [.u32 n, .u32 d] (fuel+1) = sourceResult k n d

theorem certify (spelling : source = sourceText.toUTF8)
    (beforeOk : ControlDump.reportMatchesAt .asLifted source before (entries .asLifted) = true)
    (afterOk : ControlDump.reportMatchesAt .preLowering source after (entries .preLowering) = true) :
    Certificate source before after :=
  ⟨spelling, ControlDump.reportMatchesAt_sound _ _ _ _ beforeOk,
    ControlDump.reportMatchesAt_sound _ _ _ _ afterOk,
    fun k n d fuel => ⟨every_input k _ n d fuel, every_input k _ n d fuel⟩⟩

end Dewdrop.DeadResultArtifact
