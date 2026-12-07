"""Certify freestanding Dew direct calls against actual Wasm code."""

import argparse
from pathlib import Path
import subprocess
import tempfile

from check_lean_wasm import ROOT, byte_array, change_export_index, replace_once
from lean_direct_call_source import candidate_terms


FIXTURE = ROOT / "fixtures/proofs/direct-calls.dew"


def emit(compiler, source, output):
    wasm = subprocess.check_output([compiler, "--no-optimize", "-Dtarget=wasm32-unknown", source])
    output.write_bytes(wasm)
    return output


def check(source_path, wasm_path, negatives, proof):
    source, wasm = source_path.read_bytes(), wasm_path.read_bytes()
    candidates, exports = candidate_terms(source)
    rejected = []
    negative_paths = []
    for i, (path, valid_container) in enumerate(negatives):
        negative_paths.append(path)
        rejected.extend([
            f"private def changed{i} : ByteArray := {byte_array(path.read_bytes())}",
            f"theorem changed{i}Rejected : DirectCallWasm.accepts sourceBytes changed{i} program = false :=",
            "  by decide +kernel",
            f"theorem changed{i}Container : (DirectCallWasm.decodeModule changed{i} program).isSome = "
            f"{str(valid_container).lower()} := by decide +kernel",
        ])
    negatives_term = ", ".join(f"changed{i}" for i in range(len(negatives)))
    controls = "\n".join(rejected)
    proof.write_text(f"""import Dewdrop.DirectCallWasm
import Dewdrop.AxiomAudit

namespace Dewdrop.DirectCallWitness

set_option maxRecDepth 8192
set_option maxHeartbeats 3000000

private def sourceBytes : ByteArray := {byte_array(source)}
private def wasmBytes : ByteArray := {byte_array(wasm)}

{candidates}

private theorem sourceChecked : DirectCallSource.checkModule sourceBytes.data.toList program = true :=
  by decide +kernel

private theorem wasmChecked : DirectCallWasm.checkWasm wasmBytes program = true := by decide +kernel

theorem certified : DirectCallWasm.Certificate sourceBytes wasmBytes program :=
  DirectCallWasm.accepts_sound (Bool.and_eq_true_iff.mpr ⟨sourceChecked, wasmChecked⟩)

{controls}

private def matchesFiles : List String → List ByteArray → IO Unit
  | [], [] => pure ()
  | path :: paths, expected :: following => do
    let original ← IO.FS.readBinFile path
    unless original.data == expected.data do
      throw (IO.userError s!"input bytes differ from the kernel witness: {{path}}")
    matchesFiles paths following
  | _, _ => throw (IO.userError "unexpected number of input files")

def verify (paths : List String) : IO Unit :=
  matchesFiles paths ([sourceBytes, wasmBytes] ++ [{negatives_term}])

end Dewdrop.DirectCallWitness

#audit_dewdrop_proofs Dewdrop.DirectCallWasm
#audit_dewdrop_proofs Dewdrop.DirectCallWitness

def main : List String → IO Unit := Dewdrop.DirectCallWitness.verify
""", encoding="utf-8")
    subprocess.run(
        ["lake", "env", "lean", "-DwarningAsError=true", "--run", proof, source_path, wasm_path, *negative_paths],
        cwd=ROOT / "proofs", check=True,
    )
    print(f"Lean certified {', '.join(exports)} and {len(negatives)} artifact rejections", flush=True)


def fixture_mutations(wasm_path, stage):
    original = wasm_path.read_bytes()
    outer_call = bytes.fromhex("20 03 20 04 10 00 22 04")
    nested_call = bytes.fromhex("20 01 20 00 10 00 21 02")
    outcomes = [
        ("wrong-callee", replace_once(original, outer_call, bytes.fromhex("20 03 20 04 10 01 22 04")), True),
        ("wrong-argument-order", replace_once(original, outer_call, bytes.fromhex("20 04 20 03 10 00 22 04")), True),
        ("recursive-call", replace_once(original, nested_call, bytes.fromhex("20 01 20 00 10 05 21 02")), True),
        ("wrong-export", change_export_index(original, b"chain", 3), False),
    ]
    negatives = []
    for name, data, valid_container in outcomes:
        path = stage / f"{name}.wasm"
        path.write_bytes(data)
        negatives.append((path, valid_container))
    return negatives


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="canonical source file; default checks the fixture and mutations")
    parser.add_argument("--wasm", type=Path, help="existing object for --source")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()
    if args.wasm and not args.source:
        parser.error("--wasm requires --source")
    source = args.source.resolve() if args.source else FIXTURE
    compiler = args.compiler.resolve()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(dir=build, prefix="lean-direct-call-") as directory:
            stage = Path(directory)
            artifact = args.wasm.resolve() if args.wasm else emit(compiler, source, stage / "direct-calls.wasm")
            if args.source:
                check(source, artifact, [], stage / "DirectCallsWitness.lean")
            else:
                changed_source = stage / "different-helper.dew"
                changed_source.write_bytes(replace_once(source.read_bytes(), b"n - d", b"n + d"))
                changed_artifact = emit(compiler, changed_source, stage / "different-helper.wasm")
                if artifact.read_bytes() == changed_artifact.read_bytes():
                    raise ValueError("the modified helper emitted identical Wasm bytes")
                negatives = fixture_mutations(artifact, stage) + [(changed_artifact, True)]
                check(source, artifact, negatives, stage / "DirectCallsWitness.lean")
                check(changed_source, changed_artifact, [(artifact, True)], stage / "DifferentHelperWitness.lean")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
