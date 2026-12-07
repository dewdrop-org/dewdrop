#!/usr/bin/env python3
"""Kernel-check a complete scalar CFG report under declared export signatures."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import subprocess
import tempfile

from check_lean_tape import fingerprint_witness, lean_bytes
from lean_control_dump import Export, Instruction, export_terms, parse_report


ROOT = Path(__file__).resolve().parents[1]
STAGES = {"as-lifted": ".asLifted", "pre-lowering": ".preLowering"}
TYPES = {"U32": "u32", "Bool": "bool"}
NO_REGISTER_READS = {"param", "u32.const", "bool.const"}


@dataclass(frozen=True)
class Signature:
    params: tuple[str, ...]
    result: str

    def lean_term(self) -> str:
        params = ", ".join(f".{value}" for value in self.params)
        return f"⟨[{params}], .{self.result}⟩"


def parse_signature(text: str) -> tuple[str, Signature]:
    matched = re.fullmatch(r"([A-Za-z_][A-Za-z_0-9]*)\s*\(([^()]*)\)\s*->\s*(U32|Bool)", text)
    if matched is None:
        raise argparse.ArgumentTypeError("expected NAME(U32,Bool)->Bool, with U32 or Bool types")
    name, arguments, result = matched.groups()
    params = [part.strip() for part in arguments.split(",")] if arguments.strip() else []
    if len(params) > 32 or any(part not in TYPES for part in params):
        raise argparse.ArgumentTypeError("expected at most 32 U32 or Bool parameter types")
    return name, Signature(tuple(TYPES[part] for part in params), TYPES[result])


def operands(instruction: Instruction) -> tuple[int, ...]:
    return () if instruction.opcode in NO_REGISTER_READS else instruction.operands


def infer_types(entry: Export, signature: Signature) -> dict[int, str]:
    """Resolve equality and scalar-kind constraints before proposing block contexts."""
    blocks = {block.id: block for block in entry.blocks}
    if len(blocks) != len(entry.blocks):
        raise ValueError(f"{entry.name}: duplicate block ID")

    related: dict[int, set[int]] = {}
    fixed: dict[int, str] = {}
    for block in entry.blocks:
        defined = list(block.params) + [row.dst for row in block.body if row.dst is not None]
        for register in defined:
            if register in related:
                raise ValueError(f"{entry.name}: duplicate definition of ${register}")
            related[register] = set()

    def require(register: int) -> None:
        if register not in related:
            raise ValueError(f"{entry.name}: use of undefined ${register}")

    def constrain(register: int, kind: str) -> None:
        require(register)
        if register in fixed and fixed[register] != kind:
            raise ValueError(f"{entry.name}: incompatible types for ${register}")
        fixed[register] = kind

    def equate(left: int, right: int) -> None:
        require(left)
        require(right)
        related[left].add(right)
        related[right].add(left)

    for block in entry.blocks:
        for row in block.body:
            op = row.opcode
            reads = operands(row)
            for register in reads:
                require(register)
            if op == "param":
                ordinal = row.operands[0]
                if ordinal >= len(signature.params):
                    raise ValueError(f"{entry.name}: param {ordinal} exceeds its declared signature")
                constrain(row.dst, signature.params[ordinal])
            elif op in {"u32.const", "bool.const"}:
                constrain(row.dst, op.split(".")[0])
            elif op == "select":
                condition, yes, no = reads
                constrain(condition, "bool")
                equate(row.dst, yes)
                equate(yes, no)
            elif op in {"guard.zero", "guard.true"}:
                constrain(reads[0], "u32" if op == "guard.zero" else "bool")
            else:
                operand_kind = op.split(".")[0]
                for register in reads:
                    constrain(register, operand_kind)
                constrain(row.dst, "bool" if ".cmp." in op else operand_kind)

        terminal = block.terminator
        if terminal.opcode == "branch":
            constrain(terminal.value, "bool")
        elif terminal.opcode == "return":
            constrain(terminal.value, signature.result)
        for edge in terminal.edges:
            target = blocks.get(edge.target)
            if target is None:
                raise ValueError(f"{entry.name}: edge to missing block-{edge.target}")
            if len(target.params) != len(edge.args):
                raise ValueError(
                    f"{entry.name}: edge block-{block.id} → block-{edge.target} passes "
                    f"{len(edge.args)} arguments for {len(target.params)} parameters"
                )
            for parameter, argument in zip(target.params, edge.args):
                equate(parameter, argument)

    types: dict[int, str] = {}
    for register in related:
        if register in types:
            continue
        group = {register}
        pending = [register]
        while pending:
            fresh = related[pending.pop()] - group
            group.update(fresh)
            pending.extend(fresh)
        kinds = {fixed[member] for member in group if member in fixed}
        if len(kinds) > 1:
            raise ValueError(f"{entry.name}: incompatible types across bindings of ${register}")
        # An unconstrained equivalence class admits either scalar type.
        kind = next(iter(kinds), "u32")
        types.update(dict.fromkeys(group, kind))
    return types


def typing_term(entry: Export, signature: Signature) -> str:
    types = infer_types(entry, signature)
    definitions = {}
    used = {}
    for block in entry.blocks:
        local = set(block.params)
        needed = set()
        for row in block.body:
            needed.update(reg for reg in operands(row) if reg not in local)
            if row.dst is not None:
                local.add(row.dst)
        terminal = block.terminator
        if terminal.opcode in {"branch", "return"}:
            needed.update({terminal.value} - local)
        for edge in terminal.edges:
            needed.update(set(edge.args) - local)
        definitions[block.id] = local
        used[block.id] = needed

    live = used
    while True:
        following = {
            block.id: used[block.id] | (
                set().union(*(live[edge.target] for edge in block.terminator.edges)) - definitions[block.id]
            )
            for block in entry.blocks
        }
        if following == live:
            break
        live = following

    rows = []
    for block in entry.blocks:
        params = ", ".join(f".{types[reg]}" for reg in block.params)
        registers = ", ".join(f"({reg}, .{types[reg]})" for reg in sorted(live[block.id]))
        rows.append(f"⟨{block.id}, [{params}], [{registers}]⟩")
    return "[" + ", ".join(rows) + "]"


def witness(source: bytes, report: bytes, stage: str, exports: list[Export],
            signatures: dict[str, Signature]) -> str:
    raw_report = report.decode("ascii")
    digest = report.split(b" ", maxsplit=6)[5].decode("ascii")
    # The shared reader already checked the chunk structure. Keep each exact,
    # unmodified function string so Lean reduces one rendering at a time.
    header, bindings, counts, *chunks = raw_report[:-1].split("\n\n")
    fragments = []
    cursor = 0
    for entry in exports:
        end = cursor + 1 + len(entry.blocks)
        fragments.append("\n" + "\n\n".join(chunks[cursor:end]) + "\n")
        cursor = end
    report_header = "\n\n".join((header, bindings, counts)) + "\n"
    if cursor != len(chunks) or report_header + "".join(fragments) != raw_report:
        raise ValueError("could not partition the exact CFG report into its functions")

    definitions = []
    styled_exports = []
    for index, entry in enumerate(exports):
        signature = signatures[entry.name]
        boolean_rows = ", ".join(str(row.dst) for block in entry.blocks for row in block.body
                                 if row.opcode.startswith("bool.cmp."))
        styled_exports.append(f"(reportEntries[{index}], [{boolean_rows}])")
        definitions.append(f"""private def signature{index} : Signature := {signature.lean_term()}
private def contexts{index} : ControlTyping.Certificate := {typing_term(entry, signature)}
private theorem verified{index} :
    verify signature{index} reportEntries[{index}].program contexts{index} = true := by decide +kernel
private def checked{index} : CheckedExport :=
  ⟨reportEntries[{index}], signature{index}, contexts{index}, verified{index}⟩
private theorem booleanRows{index} : checked{index}.booleanRows = [{boolean_rows}] := by decide +kernel
private def functionText{index} : String := {json.dumps(fragments[index])}
private theorem functionRendering{index} :
    ControlDump.renderFunctionRows [{boolean_rows}] reportEntries[{index}] = some functionText{index} := by
  first | rfl | cbv
""")
    checked = ", ".join(f"checked{index}" for index in range(len(exports)))
    row_facts = ", ".join(f"booleanRows{index}" for index in range(len(exports)))
    texts = ", ".join(f"functionText{index}" for index in range(len(exports)))
    renderings = ", ".join(f"functionRendering{index}" for index in range(len(exports)))
    return f"""import Dewdrop.TypedDump
import Dewdrop.AxiomAudit

namespace Dewdrop.CfgWitness
open ControlTyping TypedDump
open ScalarTapeDump (foldFingerprint foldFingerprint_append sourceFingerprint)

set_option maxRecDepth 16000
set_option maxHeartbeats 3000000
set_option cbv.warning false
set_option cbv.maxSteps 400000

def sourceBytes : ByteArray := {lean_bytes(source)}
{fingerprint_witness(source)}
private def reportEntries : List ControlDump.Export := {export_terms(exports)}

{"".join(definitions)}
def checkedExports : List CheckedExport := [{checked}]
private def annotatedExports : List (ControlDump.Export × List Nat) := [{", ".join(styled_exports)}]
private def reportBodies : List String := [{texts}]
private def reportHeader : String := {json.dumps(report_header)}
def reportText : String := reportHeader ++ String.join reportBodies
def reportBytes : ByteArray := reportText.toUTF8
private theorem comparisonSpellings :
    (checkedExports.map fun entry => (entry.entry, entry.booleanRows)) =
      annotatedExports := by
  simp only [checkedExports, List.map_cons, List.map_nil, {row_facts}]
  rfl

private theorem renderedBodies :
    annotatedExports.mapM (fun (entry, rows) => ControlDump.renderFunctionRows rows entry) =
      some reportBodies := by
  simp [annotatedExports, reportBodies, {renderings}]

private theorem renderedHeader :
    ScalarTapeDump.renderEnvelopeAt {STAGES[stage]} "{digest}"
      (annotatedExports.map fun pair => (pair.1.name, pair.1.index)) annotatedExports.length =
      reportHeader := by
  first | rfl | cbv

private theorem rendered :
    TypedDump.renderReportWithFingerprintAt {STAGES[stage]} "{digest}" checkedExports = some reportText := by
  rw [TypedDump.renderReportWithFingerprintAt, comparisonSpellings,
    ControlDump.renderReportWithFingerprintAtRows_of_bodies _ _ annotatedExports reportBodies
      (by decide +kernel) (by decide +kernel) (by decide +kernel) renderedBodies,
    renderedHeader] <;> rfl

theorem certified : ReportCertificate {STAGES[stage]} sourceBytes reportBytes checkedExports := by
  refine certifyRendering _ _ _ _ reportText ?_ rfl
  rw [TypedDump.renderReportAt, sourceFingerprintGood, rendered]

end Dewdrop.CfgWitness
#audit_dewdrop_proofs Dewdrop.CfgWitness
"""


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Signatures are supplied assumptions about the source interface. "
               "Lean verifies the reported CFGs against them and checks the source fingerprint. "
               "The supported report contains only scalar exported functions and no imports.",
    )
    parser.add_argument("source", type=Path)
    parser.add_argument("--report", type=Path, help="check this complete dump instead of compiling")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew",
                        help="self-hosted compiler for a fresh dump, default build/dewdrop-dew")
    parser.add_argument("--stage", choices=STAGES, default="as-lifted", help="default: as-lifted")
    parser.add_argument("--signature", action="append", required=True, type=parse_signature,
                        metavar="'NAME(U32,Bool)->Bool'", help="repeat for every reported export")
    parser.add_argument("--witness", type=Path, help="save the checked Lean witness to a new file")
    args = parser.parse_args()
    signatures = dict(args.signature)
    if len(signatures) != len(args.signature):
        parser.error("duplicate signature")
    if args.witness and args.witness.exists():
        parser.error("--witness must name a new file")

    try:
        source = args.source.read_bytes()
        if not source:
            raise ValueError("source is empty")
        build = ROOT / "build"
        build.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="lean-cfg-", dir=build) as directory:
            directory = Path(directory)
            if args.report:
                report = args.report.read_bytes()
            else:
                staged = directory / args.source.name
                staged.write_bytes(source)
                command = [args.compiler.resolve(), "--dump-ir", "-Dtarget=wasm32-unknown"]
                if args.stage == "as-lifted":
                    command.append("--no-optimize")
                report = subprocess.check_output([*command, staged])
            exports = parse_report(report, stage=args.stage)
            names = {entry.name for entry in exports}
            if names != signatures.keys():
                missing = ", ".join(sorted(names - signatures.keys())) or "none"
                extra = ", ".join(sorted(signatures.keys() - names)) or "none"
                raise ValueError(f"signatures must match the report exports (missing {missing}, extra {extra})")

            proof = directory / "CfgWitness.lean"
            proof_text = witness(source, report, args.stage, exports, signatures)
            proof.write_text(proof_text, encoding="utf-8")
            subprocess.run(["lake", "env", "lean", "-DwarningAsError=true", proof],
                           cwd=ROOT / "proofs", check=True)
            if args.witness:
                with args.witness.open("x", encoding="utf-8") as output:
                    output.write(proof_text)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"CFG check failed: {error}\n")

    print(f"Lean certified {args.stage} CFGs under the declared signatures for "
          f"{', '.join(entry.name for entry in exports)}")


if __name__ == "__main__":
    main()
