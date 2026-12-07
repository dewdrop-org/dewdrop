#!/usr/bin/env python3
"""Kernel-check fresh as-lifted Dewdrop branch and loop tape reports."""

import argparse
import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from check_lean_tape import fingerprint_witness, lean_bytes
from check_lean_wasm import FIXTURES, ROOT, replace_once
from lean_control_dump import export_terms, parse_report


def compile_report(compiler: Path, source: Path) -> bytes:
    return subprocess.run(
        [compiler, "--dump-ir", "--no-optimize", "-Dtarget=wasm32-unknown", source],
        check=True,
        stdout=subprocess.PIPE,
    ).stdout


def typing_terms(exports) -> str:
    """Propose the live registers for these U32-parameter, U32-result fixtures."""
    if len(exports) != 1:
        raise ValueError("a control fixture must define exactly one export")
    blocks = exports[0].blocks
    types = {param: "u32" for block in blocks for param in block.params}
    definitions = {}
    used = {}
    for block in blocks:
        local = set(block.params)
        needed = set()
        for operation in block.body:
            reads = () if operation.opcode in {"param", "u32.const", "bool.const"} else operation.operands
            needed.update(reg for reg in reads if reg not in local)
            if operation.dst is not None:
                is_bool = operation.opcode.startswith("u32.cmp.") or operation.opcode in {"bool.const", "u32.eqz"}
                types[operation.dst] = "bool" if is_bool else "u32"
                local.add(operation.dst)
        terminal = block.terminator
        if terminal.opcode in {"branch", "return"}:
            needed.update({terminal.value} - local)
        for edge in terminal.edges:
            needed.update(set(edge.args) - local)
        definitions[block.id] = local
        used[block.id] = needed

    live = {block_id: needed.copy() for block_id, needed in used.items()}
    while True:
        following = {
            block.id: used[block.id] | (
                set().union(*(live[edge.target] for edge in block.terminator.edges)) - definitions[block.id]
            )
            for block in blocks
        }
        if following == live:
            break
        live = following

    rows = []
    for block in blocks:
        params = ", ".join(f".{types[reg]}" for reg in block.params)
        registers = ", ".join(f"({reg}, .{types[reg]})" for reg in sorted(live[block.id]))
        rows.append(f"⟨{block.id}, [{params}], [{registers}]⟩")
    return "[" + ", ".join(rows) + "]"


@dataclass(frozen=True)
class Fixture:
    filename: str
    export: str
    declaration: str
    kind: str
    witness: str
    edge: tuple[bytes, bytes]
    operand: tuple[bytes, bytes]
    source: tuple[bytes, bytes]


FIXTURE_CASES = (
    Fixture(
        "control-branch.dew", "branch_compare", "branch", "Branch",
        """private def arg0 : ControlBranchFamily.Binding 2 := ⟨1, .argument 0⟩
private def arg1 : ControlBranchFamily.Binding 2 := ⟨3, .argument 1⟩
private def shape : ControlBranchFamily.Diamond 2 .u32 :=
  ⟨[arg0, arg1],
    .apply 5 (.comparison .lt) (.read arg0) (.read arg1),
    .apply 9 (.arithmetic .add) (.read arg0) (.read arg1),
    .apply 12 (.arithmetic .sub) (.read arg0) (.read arg1),
    15⟩
private def signature := scalarSignature 2 .u32""",
        (b"branch $5, block-1, block-2", b"branch $5, block-2, block-1"),
        (b"u32.sub $1, $3", b"u32.sub $3, $1"),
        (b"n + d", b"n * d"),
    ),
    Fixture(
        "control-lazy-divide.dew", "branch_lazy_divide", "lazyDivide", "Branch",
        """private def arg0 : ControlBranchFamily.Binding 2 := ⟨1, .argument 0⟩
private def arg1 : ControlBranchFamily.Binding 2 := ⟨3, .argument 1⟩
private def zero : ControlBranchFamily.Binding 2 := ⟨5, .word 0⟩
private def fallback : ControlBranchFamily.Binding 2 := ⟨11, .word 17⟩
private def shape : ControlBranchFamily.Diamond 2 .u32 :=
  ⟨[arg0, arg1, zero, fallback],
    .apply 6 (.comparison .eq) (.read arg1) (.read zero),
    .read fallback,
    .apply 15 (.divide false) (.read arg0) (.read arg1),
    18⟩
private def signature := scalarSignature 2 .u32""",
        (b"branch $6, block-1, block-2", b"branch $6, block-2, block-1"),
        (b"u32.div_u $1, $3", b"u32.div_u $3, $1"),
        (b"17u32", b"19u32"),
    ),
    Fixture(
        "counted-loop.dew", "counted", "counted", "Loop",
        """private def ids : ControlLoopFamily.Ids := ⟨0, 1, 2, 3, 4, 1, 3, 23, 13, 17, 24, 15⟩
private def initial : ControlLoopFamily.Initial := .literal 0
private def signature := loopSignature initial""",
        (b"branch $17, block-3, block-2", b"branch $17, block-2, block-3"),
        (b"u32.const 1", b"u32.const 2"),
        (b"i + 1u32", b"i + 2u32"),
    ),
    Fixture(
        "control-loop-start.dew", "counted_from", "countedFrom", "Loop",
        """private def ids : ControlLoopFamily.Ids := ⟨0, 1, 2, 3, 4, 1, 3, 24, 14, 18, 25, 16⟩
private def initial : ControlLoopFamily.Initial := .parameter
private def signature := loopSignature initial""",
        (b"branch $18, block-3, block-2", b"branch $18, block-2, block-3"),
        (b"u32.const 1", b"u32.const 2"),
        (b"i + 1u32", b"i + 2u32"),
    ),
)


def report_definitions(label: str, report: bytes) -> str:
    exports = parse_report(report)
    # ASCII decoding is lossless for compiler reports. The witness uses the
    # UTF-8 bytes of that literal without reducing a second large byte array.
    report_text = json.dumps(report.decode("ascii"))
    return f"""private def {label}Text : String := {report_text}
private def {label}Bytes : ByteArray := {label}Text.toUTF8
private def {label}Exports : List ControlDump.Export := {export_terms(exports)}
private def {label}Candidate : Candidate := ⟨{label}Exports[0], {typing_terms(exports)}⟩
"""


def report_proof(label: str, report: bytes) -> str:
    digest = report.split(b" ", maxsplit=6)[5].decode("ascii")
    return f"""private theorem {label}Good :
    ControlDump.reportMatches sourceBytes {label}Bytes [{label}Candidate.entry] = true := by
  have rendered : ControlDump.renderReportWithFingerprint "{digest}" [{label}Candidate.entry] = some {label}Text := by
    cbv
  rw [ControlDump.reportMatches, ControlDump.renderReport, sourceFingerprintGood, rendered]
  exact decide_eq_true rfl
"""


def witness(case: Fixture, source: bytes, report: bytes) -> str:
    namespace = "Dewdrop.ControlWitness." + case.declaration
    changed = replace_once(source, *case.source)
    wrong_edge = replace_once(report, *case.edge)
    wrong_operand = replace_once(report, *case.operand)
    if case.kind == "Branch":
        specification = "name 2"
        suffix = " shape"
        source_check = "sourceMatches changedSource [branchDeclaration name 2 shape]"
        program = "shape.program"
        certification = """theorem certified :
    sourceBytes = (renderModule [branchDeclaration name 2 shape]).toUTF8 ∧
    ReportBinding sourceBytes originalBytes originalCandidate ∧
    ∀ args : ScalarSource.Env 2,
      ControlTape.run originalCandidate.entry.program (ControlBranchFamily.tapeArguments args) 3 =
        ControlBranchFamily.observe .u32 (ScalarSource.eval args shape.expression) :=
  branch_sound accepted"""
    else:
        specification = "name"
        suffix = " ids initial"
        source_check = "decide (changedSource.data = (loopSource name initial).toUTF8.data)"
        program = "ControlLoopFamily.loop ids initial"
        certification = """theorem certified :
    sourceBytes = (loopSource name initial).toUTF8 ∧
    ReportBinding sourceBytes originalBytes originalCandidate ∧
    ∀ (bound arg : UInt32) (fuel : Nat),
      StructuredControl.Executes (StructuredLoopRefinement.command initial)
        (StructuredLoopRefinement.initialEnv bound arg)
        (.done (StructuredLoopRefinement.finalEnv initial bound arg)) ∧
      ControlTape.run originalCandidate.entry.program (initial.inputs bound arg) fuel =
        if ControlLoopFamily.fuelNeeded (initial.resolve arg) bound ≤ fuel then
          .ret (.u32 (StructuredLoopRefinement.counter (StructuredLoopRefinement.finalEnv initial bound arg)))
        else .timeout :=
  loop_structured_sound accepted"""
    return f"""import Dewdrop.ControlArtifact
import Dewdrop.AxiomAudit

namespace {namespace}
open Dewdrop ControlArtifact ScalarSourceText ScalarTapeDump

set_option maxRecDepth 16000
set_option maxHeartbeats 3000000
set_option cbv.warning false
set_option cbv.maxSteps 400000

private def sourceBytes : ByteArray := {lean_bytes(source)}
private def changedSource : ByteArray := {lean_bytes(changed)}
private def name : ExportName := .named "{case.export}" (by decide +kernel)

{fingerprint_witness(source)}
{case.witness}
{report_definitions("original", report)}
{report_definitions("edge", wrong_edge)}
{report_definitions("operand", wrong_operand)}

{report_proof("original", report)}
{report_proof("edge", wrong_edge)}
{report_proof("operand", wrong_operand)}

private theorem accepted :
    check{case.kind} sourceBytes originalBytes {specification} originalCandidate{suffix} = true := by
  simp only [check{case.kind}, checkReport, originalGood]
  decide +kernel

{certification}

theorem changedGraphStillWellTyped :
    ControlTyping.verify signature edgeCandidate.entry.program edgeCandidate.typing = true ∧
    ControlTyping.verify signature operandCandidate.entry.program operandCandidate.typing = true := by
  decide +kernel

theorem rejectsChangedEdge :
    check{case.kind} sourceBytes edgeBytes {specification} edgeCandidate{suffix} = false := by
  have wrong : decide (edgeCandidate.entry.program = {program}) = false := by decide +kernel
  simp only [check{case.kind}, wrong, Bool.and_false, Bool.false_and]

theorem rejectsChangedOperand :
    check{case.kind} sourceBytes operandBytes {specification} operandCandidate{suffix} = false := by
  have wrong : decide (operandCandidate.entry.program = {program}) = false := by decide +kernel
  simp only [check{case.kind}, wrong, Bool.and_false, Bool.false_and]

theorem rejectsChangedSource (report : ByteArray) :
    check{case.kind} changedSource report {specification} originalCandidate{suffix} = false := by
  have wrong : {source_check} = false := by decide +kernel
  simp only [check{case.kind}, wrong, Bool.false_and]

end {namespace}
#audit_dewdrop_proofs {namespace}
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    args = parser.parse_args()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build, prefix="lean-control-") as directory:
        stage = Path(directory)
        for case in FIXTURE_CASES:
            source = (FIXTURES / case.filename).read_bytes()
            staged_source = stage / case.filename
            staged_source.write_bytes(source)
            report = compile_report(args.compiler.resolve(), staged_source)
            proof = stage / f"{case.declaration}.lean"
            proof.write_text(witness(case, source, report), encoding="utf-8")
            subprocess.run(
                ["lake", "env", "lean", "-DwarningAsError=true", proof],
                cwd=ROOT / "proofs",
                check=True,
            )
            print(f"{case.filename}: checked {len(report)} compiler-report bytes for every input", flush=True)


if __name__ == "__main__":
    main()
