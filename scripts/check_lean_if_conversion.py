#!/usr/bin/env python3
"""Certify fresh optimized branch reports against the proven lazy graph."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from check_lean_control import FIXTURE_CASES
from check_lean_tape import fingerprint_witness, lean_bytes
from check_lean_wasm import FIXTURES, ROOT, replace_once
from lean_control_dump import export_terms, parse_report


def proposal(report):
    return export_terms(parse_report(report, stage="pre-lowering"))


def report_witness(label, report):
    text = json.dumps(report.decode("ascii"))
    return f"""
private def {label}Text : String := {text}
private def {label}Bytes : ByteArray := {label}Text.toUTF8
private def {label} : List ControlDump.Export := {proposal(report)}

private theorem {label}Rendered :
    ControlDump.renderReportAt .preLowering sourceBytes {label} = some {label}Text := by
  unfold ControlDump.renderReportAt
  rw [sourceFingerprintGood]
  rfl

theorem {label}Good : ControlDump.reportMatchesAt .preLowering sourceBytes {label}Bytes {label} = true := by
  rw [ControlDump.reportMatchesAt, {label}Rendered]
  apply decide_eq_true
  rfl
"""


def witness(case, source, optimized):
    eager = case.declaration == "branch"
    namespace = "Dewdrop.EagerSelectWitness" if eager else "Dewdrop.RetainedBranchWitness"
    lines = [f"""import Dewdrop.ControlArtifact
import Dewdrop.ControlIfConversion
import Dewdrop.AxiomAudit

namespace {namespace}
open Dewdrop ControlArtifact ControlIfConversion ControlBranchFamily ScalarSource ScalarSourceText ScalarTapeDump

set_option maxRecDepth 16000
set_option maxHeartbeats 1600000

private def sourceBytes : ByteArray := {lean_bytes(source)}
{fingerprint_witness(source)}
{case.witness}

private def exportName : ExportName := .named {json.dumps(case.export)} (by decide +kernel)
private def declarations : List Declaration := [branchDeclaration exportName ⟨2, by decide⟩ shape]

theorem sourceGood : sourceMatches sourceBytes declarations = true := by
  simp only [sourceMatches, Bool.and_eq_true, decide_eq_true_eq]
  exact ⟨by rfl, by decide +kernel⟩
""", report_witness("optimized", optimized)]
    program = "eagerProgram shape" if eager else "shape.program"
    lines.append(f"""
private theorem optimizedGraph : optimized.map (·.program) = [{program}] := by decide +kernel

def outcomes (reports : List ControlDump.Export) (args : Env 2) : List ControlTape.Outcome :=
  (reports.map (·.program)).map fun program => ControlTape.run program (tapeArguments args) 3
""")
    if eager:
        changed_result = replace_once(optimized, b"select $5, $9, $12", b"select $5, $12, $9")
        changed_condition = replace_once(optimized, b"u32.cmp.lt_u $1, $3", b"u32.cmp.le_u $1, $3")
        lines.extend([f"private def changedResult : List ControlDump.Export := {proposal(changed_result)}",
                      f"private def changedCondition : List ControlDump.Export := {proposal(changed_condition)}", """
private theorem canSpeculate : eligible shape = true := by decide +kernel

theorem selectMatchesSource (args : Env 2) :
    outcomes optimized args = [ControlTape.run shape.program (tapeArguments args) 3] ∧
    outcomes optimized args = [observe .u32 (eval args shape.expression)] := by
  simp only [outcomes, optimizedGraph, List.map_cons, List.map_nil]
  exact ⟨congrArg (fun value => [value]) (preserves shape args canSpeculate),
    congrArg (fun value => [value]) (eager_sound shape args canSpeculate)⟩

theorem changedResultRejected : changedResult.map (·.program) ≠ [eagerProgram shape] := by decide +kernel
theorem changedConditionRejected : changedCondition.map (·.program) ≠ [eagerProgram shape] := by decide +kernel

theorem mutationsChangeOutcomes :
    outcomes changedResult #v[1, 2] ≠ outcomes optimized #v[1, 2] ∧
    outcomes changedCondition #v[1, 1] ≠ outcomes optimized #v[1, 1] := by decide +kernel
"""])
    else:
        lines.append("""
private theorem wellFormed : shape.valid = true := by decide +kernel

theorem retainedBranchMatchesSource (args : Env 2) :
    outcomes optimized args = [ControlTape.run shape.program (tapeArguments args) 3] ∧
    outcomes optimized args = [observe .u32 (eval args shape.expression)] := by
  simp only [outcomes, optimizedGraph, List.map_cons, List.map_nil]
  exact ⟨True.intro, congrArg (fun value => [value]) (shape.run_sound args wellFormed)⟩

theorem speculativeDivisionRejected : eligible shape = false := by decide +kernel

theorem speculativeDivisionChangesOutcome :
    ControlTape.run shape.program [.u32 9, .u32 0] 3 = .ret (.u32 17) ∧
    ControlTape.run (eagerProgram shape) [.u32 9, .u32 0] 3 = .trap 0 := by decide +kernel
""")
    lines.extend([f"end {namespace}", f"#audit_dewdrop_proofs {namespace}"])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    compiler = parser.parse_args().compiler.resolve()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lean-if-conversion-", dir=build) as directory:
        work = Path(directory)
        for case in FIXTURE_CASES:
            if case.declaration not in {"branch", "lazyDivide"}:
                continue
            source = (FIXTURES / case.filename).read_bytes()
            probe = work / case.filename
            probe.write_bytes(source)
            optimized = subprocess.run(
                [compiler, "--dump-ir", "-Dtarget=wasm32-unknown", probe], check=True, stdout=subprocess.PIPE,
            ).stdout
            lean = work / "IfConversionWitness.lean"
            lean.write_text(witness(case, source, optimized), encoding="utf-8")
            subprocess.run(["lake", "env", "lean", "-DwarningAsError=true", lean],
                           cwd=ROOT / "proofs", check=True)
            print(f"{case.filename}: Lean checked {len(optimized)} optimized IR bytes", flush=True)


if __name__ == "__main__":
    main()
