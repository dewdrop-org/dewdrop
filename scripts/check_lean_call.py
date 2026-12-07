"""Certify the fresh internal-call fixture and reject altered artifacts."""

import argparse
from pathlib import Path
import subprocess
import tempfile

from check_lean_wasm import ROOT, byte_array, change_export_index, replace_once


def check(compiler, directory):
    source = (ROOT / "fixtures" / "proofs" / "scalar-call.dew").read_bytes()
    staged = directory / "scalar-call.dew"
    staged.write_bytes(source)
    original = subprocess.run(
        [compiler, "--no-optimize", "-Dtarget=wasm32-unknown", staged],
        check=True,
        stdout=subprocess.PIPE,
    ).stdout

    call = bytes.fromhex("20 01 20 00 10 00 22 02")
    callee = bytes.fromhex("00 20 00 20 01 6b 0f 0b")
    mutations = {
        "outOfRangeCall": replace_once(original, call, bytes.fromhex("20 01 20 00 10 02 22 02")),
        "wrongCallTarget": replace_once(original, call, bytes.fromhex("20 01 20 00 10 01 22 02")),
        "reversedArguments": replace_once(original, call, bytes.fromhex("20 00 20 01 10 00 22 02")),
        "changedCallee": replace_once(original, callee, bytes.fromhex("00 20 00 20 01 6a 0f 0b")),
        "exportedCallee": change_export_index(original, b"use_internal", 0),
    }
    lines = [
        "import Dewdrop.CallArtifact",
        "import Dewdrop.AxiomAudit",
        "namespace Dewdrop.CallWitness",
        "open Dewdrop.ScalarSource",
        f"private def source : ByteArray := {byte_array(source)}",
        f"private def emitted : ByteArray := {byte_array(original)}",
        "theorem accepted : CallArtifact.accepts source emitted = true := by decide +kernel",
        "theorem certified : source = CallArtifact.sourceText.toUTF8 ∧",
        "    (∀ args : Env 2, CallArtifact.invoke emitted CallArtifact.exportName args =",
        "      ScalarCompilation.observe (ty := .u32) (CallArtifact.sourceEval args)) ∧",
        "    (∀ args : Env 2, CallArtifact.invoke emitted CallArtifact.privateName args = .invalid) :=",
        "  CallArtifact.accepted_pair_sound accepted",
    ]
    for name, wasm in mutations.items():
        lines.extend([
            f"private def {name} : ByteArray := {byte_array(wasm)}",
            f"theorem {name}Rejected : CallArtifact.accepts source {name} = false := by decide +kernel",
        ])
    lines.extend(["end Dewdrop.CallWitness", "#audit_dewdrop_proofs Dewdrop.CallWitness"])

    witness = directory / "CallWitness.lean"
    witness.write_text("\n".join(lines) + "\n")
    subprocess.run(["lake", "env", "lean", "-DwarningAsError=true", witness],
                   cwd=ROOT / "proofs", check=True)
    print(f"scalar-call.dew: kernel-certified {len(original)} emitted bytes and {len(mutations)} rejections")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    args = parser.parse_args()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build, prefix="lean-call-") as directory:
        check(args.compiler.resolve(), Path(directory))


if __name__ == "__main__":
    main()
