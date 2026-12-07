#!/usr/bin/env python3
"""Check a fresh 32-operand direct-call tape report with Lean."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ("x86_64", "aarch64", "riscv64")


def source() -> bytes:
    names = [f"a{ordinal}" for ordinal in range(32)]
    parameters = ", ".join(f"{name}: U64" for name in names)
    body = " - ".join(names)
    passed = ", ".join(reversed(names))
    return (
        "freestanding;\n"
        f"fn combine({parameters}) -> U64 {{ {body} }}\n"
        f"pub fn reorder({parameters}) -> U64 {{ combine({passed}) }}\n"
    ).encode()


MODEL = r"""
import Dewdrop.CallArguments
import Dewdrop.AxiomAudit

namespace Dewdrop.CallArgumentWitness

set_option maxRecDepth 20000
set_option maxHeartbeats 3000000

private def names : List String := (List.range 32).map fun ordinal => "a" ++ toString ordinal

private def fixtureSource : String :=
  let parameters := String.intercalate ", " (names.map (· ++ ": U64"))
  "freestanding;\nfn combine(" ++ parameters ++ ") -> U64 { " ++
    String.intercalate " - " names ++ " }\npub fn reorder(" ++ parameters ++
    ") -> U64 { combine(" ++ String.intercalate ", " names.reverse ++ ") }\n"
"""

DECODER = """
private abbrev Line := List Nat

private def splitMarker (marker : Line) : Line → Option (Line × Line)
  | [] => none
  | b :: bs =>
    if (b :: bs).take marker.length == marker then some ([], (b :: bs).drop marker.length)
    else (splitMarker marker bs).map (fun (left, right) => (b :: left, right))

private def decimal (text : Line) : Option Nat :=
  if text.isEmpty then none else
    text.foldlM (fun acc digit => if 48 ≤ digit && digit ≤ 57 then
      some (10 * acc + digit - 48) else none) 0

private def nodeId (text : Line) : Option Nat :=
  match text with
  | 36 :: id => decimal id
  | _ => none

private def parseParam (line : Line) : Option (Nat × Nat) := do
  let (lhs, ordinal) ← splitMarker paramMarker (line.drop 2)
  return (← nodeId lhs, ← decimal ordinal)

private def splitOperands : Nat → Line → Option (List Nat)
  | 0, _ => none
  | fuel + 1, text =>
    match splitMarker commaMarker text with
    | none => (nodeId text).map (fun node => [node])
    | some (operand, suffix) => do
      return (← nodeId operand) :: (← splitOperands fuel suffix)

private def parseCall (line : Line) : Option (List Nat) := do
  let (lhs, operands) ← splitMarker callMarker (line.drop 2)
  let _ ← nodeId lhs
  splitOperands 32 operands

private def callerArguments (report : List Line) : Option (List Nat × List Nat) := do
  let _ :: lines := report.dropWhile (· != callerHeader) | none
  let params := lines.filterMap parseParam
  let [operands] := lines.filterMap parseCall | none
  let ordinals ← operands.mapM fun node => (params.find? (fun param => param.1 == node)).map Prod.snd
  return (params.map Prod.snd, ordinals)
"""


def ascii_list(data: bytes) -> str:
    return "[" + ", ".join(map(str, data)) + "]"


def witness(staged: bytes, reports: dict[str, bytes]) -> str:
    source_literal = json.dumps(staged.decode("ascii"))
    markers = {
        "callerHeader": b"func reorder:",
        "paramMarker": b" = param ",
        "callMarker": b" = call.direct combine, ",
        "commaMarker": b", ",
    }
    proof = [MODEL]
    proof.extend(f"private def {name} : List Nat := {ascii_list(data)}" for name, data in markers.items())
    proof.extend([DECODER, f"private def sourceText : String := {source_literal}"])
    proof.append("""
theorem exactSource : sourceText = fixtureSource := by decide +kernel
""")
    for target, report in reports.items():
        # Split only framing bytes. Lean parses the complete preserved text lines.
        lines = ",\n  ".join(ascii_list(line) for line in report.split(b"\n"))
        proof.append(f"""
private def report_{target} : List Line := [
  {lines}]
theorem argumentOrder_{target} :
    callerArguments report_{target} = some (List.range 32, (List.range 32).reverse) := by
  decide +kernel
""")
    proof.append("end Dewdrop.CallArgumentWitness\n#audit_dewdrop_proofs Dewdrop.CallArgumentWitness\n")
    return "\n".join(proof)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lean-call-arguments-", dir=build) as temporary:
        directory = Path(temporary)
        staged = source()
        fixture = directory / "wide_direct_call.dew"
        fixture.write_bytes(staged)
        reports = {}
        for target in TARGETS:
            process = subprocess.run(
                [args.compiler.resolve(), "--dump-ir", "--no-optimize", "--target", target, fixture],
                capture_output=True,
            )
            if process.returncode:
                parser.exit(1, process.stderr.decode(errors="replace"))
            reports[target] = process.stdout
        proof = directory / "DirectCallArguments.lean"
        proof.write_text(witness(staged, reports), encoding="utf-8")
        subprocess.run(
            ["lake", "env", "lean", "-DwarningAsError=true", proof],
            cwd=ROOT / "proofs",
            check=True,
        )
    print("Lean checked the 32 direct-call operands in x86-64, AArch64, and RV64 tape reports")


if __name__ == "__main__":
    main()
