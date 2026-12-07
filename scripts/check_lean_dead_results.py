"""Certify the as-lifted and pre-lowering reports for discarded scalar results."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from check_lean_tape import fingerprint_witness, lean_bytes
from check_lean_wasm import FIXTURES, ROOT, replace_once


def report_lemma(stage, name, report):
    text = json.dumps(report.decode("ascii"))
    digest = report.split(b" ", maxsplit=6)[5].decode("ascii")
    return f"""
private def {name} : ByteArray := {text}.toUTF8
private theorem {name}Rendering :
    ControlDump.renderReportWithFingerprintAt .{stage} "{digest}" (entries .{stage}) = some {text} := by
  first | rfl | cbv
private theorem {name}Matches :
    ControlDump.reportMatchesAt .{stage} sourceBytes {name} (entries .{stage}) = true := by
  rw [ControlDump.reportMatchesAt, ControlDump.renderReportAt, sourceFingerprintGood, {name}Rendering]
  apply decide_eq_true
  first | rfl | cbv
"""


def check(compiler, directory):
    source = (FIXTURES / "dead-results.dew").read_bytes()
    staged = directory / "dead-results.dew"
    staged.write_bytes(source)
    command = [compiler, "--dump-ir", "--target", "wasm32-unknown"]
    before = subprocess.check_output([*command, "--no-optimize", staged])
    after = subprocess.check_output([*command, staged])
    missing_guard = replace_once(after, b"  guard.zero $3\n", b"")

    proof = directory / "DeadResults.lean"
    proof.write_text(
        f"""import Dewdrop.DeadResultArtifact
import Dewdrop.AxiomAudit

namespace Dewdrop.DeadResultWitness
open Dewdrop.ScalarTapeDump Dewdrop.DeadResultArtifact

set_option maxRecDepth 16000
set_option maxHeartbeats 3000000
set_option cbv.warning false
set_option cbv.maxSteps 400000

private def sourceBytes : ByteArray := {lean_bytes(source)}
{fingerprint_witness(source)}
{report_lemma("asLifted", "before", before)}
{report_lemma("preLowering", "after", after)}

theorem certified : Certificate sourceBytes before after :=
  certify (by rfl) beforeMatches afterMatches

private def guardRemoved : ByteArray := {json.dumps(missing_guard.decode("ascii"))}.toUTF8
theorem rejectsGuardRemoval :
    ControlDump.reportMatchesAt .preLowering sourceBytes guardRemoved (entries .preLowering) = false := by
  rw [ControlDump.reportMatchesAt, ControlDump.renderReportAt, sourceFingerprintGood, afterRendering]
  apply decide_eq_false
  intro equalBytes
  have equalSizes := congrArg Array.size equalBytes
  revert equalSizes
  decide +kernel
end Dewdrop.DeadResultWitness

#audit_dewdrop_proofs Dewdrop.DeadResultWitness
""",
        encoding="utf-8",
    )
    subprocess.run(["lake", "env", "lean", "-DwarningAsError=true", proof], cwd=ROOT / "proofs", check=True)
    print("Lean certified both dead-result exports before and after optimization, including the divide-by-zero guard")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build, prefix="lean-dead-results-") as directory:
        check(args.compiler.resolve(), Path(directory))


if __name__ == "__main__":
    main()
