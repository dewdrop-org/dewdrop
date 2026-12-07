"""Kernel-check the counted-loop fixture against fresh Dewdrop Wasm output."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from check_lean_wasm import FIXTURES, ROOT, byte_array, change_export_index, replace_once


def compile_source(compiler, source):
    return subprocess.run(
        [compiler, "--no-optimize", "-Dtarget=wasm32-unknown", source],
        check=True, stdout=subprocess.PIPE,
    ).stdout


def check(compiler, directory):
    original = directory / "counted-loop.dew"
    source = (FIXTURES / original.name).read_bytes()
    original.write_bytes(source)
    wasm = compile_source(compiler, original)

    changed_source = directory / "changed-step.dew"
    changed_source.write_bytes(replace_once(source, b"i + 1u32", b"i + 2u32"))
    changed_wasm = compile_source(compiler, changed_source)
    if wasm == changed_wasm:
        raise ValueError("changed loop step compiled to the original artifact")

    witness = directory / "LoopWitness.lean"
    wrong_export = change_export_index(wasm, b"counted", 1)
    witness.write_text(
        f"""import Dewdrop.LoopArtifact
import Dewdrop.AxiomAudit

namespace Dewdrop.LoopWitness
open Dewdrop.LoopArtifact

private def source : ByteArray := {byte_array(source)}
private def wasm : ByteArray := {byte_array(wasm)}
private def changedSource : ByteArray := {byte_array(changed_source.read_bytes())}
private def changedCode : ByteArray := {byte_array(changed_wasm)}
private def changedExport : ByteArray := {byte_array(wrong_export)}

private theorem accepted : accepts source wasm = true := by decide +kernel

theorem certified : source = canonicalSource.toUTF8 ∧
    ∀ input : UInt32, invoke wasm input = some (evalSource input) :=
  accepted_pair_sound accepted

theorem certifiedTrips : source = canonicalSource.toUTF8 ∧
    ∀ input : UInt32, invokeWithTrips wasm input = some (evalSource input, input.toNat) :=
  accepted_pair_trips accepted

theorem rejectsChangedSource : accepts changedSource wasm = false := by decide +kernel
theorem rejectsChangedCode : accepts source changedCode = false := by decide +kernel
theorem rejectsChangedExport : accepts source changedExport = false := by decide +kernel

end Dewdrop.LoopWitness
#audit_dewdrop_proofs Dewdrop.LoopWitness
""",
        encoding="utf-8",
    )
    subprocess.run(["lake", "env", "lean", "-DwarningAsError=true", witness],
                   cwd=ROOT / "proofs", check=True)
    print("counted-loop.dew: result and trip count kernel-certified for every U32 input", flush=True)
    print("changed source, loop body and export were rejected by the kernel-checked validator", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    args = parser.parse_args()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build, prefix="lean-loop-") as directory:
        check(args.compiler.resolve(), Path(directory))


if __name__ == "__main__":
    main()
