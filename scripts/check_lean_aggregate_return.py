#!/usr/bin/env python3
"""Check both fresh SSA reports for the projected aggregate return fixture."""

import argparse
from pathlib import Path
import subprocess
import tempfile

from check_lean_record_ssa import check_proof, dump_ir
from check_lean_tape import fingerprint_witness, lean_bytes


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/proofs/aggregate-return.dew"


def witness(source: bytes, lifted: bytes, optimized: bytes) -> str:
    return f"""import Dewdrop.AggregateReturn
import Dewdrop.AxiomAudit

namespace Dewdrop.AggregateReturnWitness
open AggregateReturn
open ScalarTapeDump (foldFingerprint foldFingerprint_append sourceFingerprint)

set_option maxRecDepth 8192
set_option maxHeartbeats 3000000

def sourceBytes : ByteArray := {lean_bytes(source)}
def liftedBytes : ByteArray := {lean_bytes(lifted)}
def optimizedBytes : ByteArray := {lean_bytes(optimized)}

{fingerprint_witness(source)}

theorem emittedProjection : sourceBytes.data = fixtureSource.toUTF8.data ∧
    liftedBytes.data = (fixtureReport .asLifted (sourceFingerprint sourceBytes)).toUTF8.data ∧
    optimizedBytes.data = (fixtureReport .preLowering (sourceFingerprint sourceBytes)).toUTF8.data ∧
    fixtureRun = some (42, 0) := by
  refine ⟨rfl, ?_, ?_, fixture_returns⟩ <;> rw [sourceFingerprintGood] <;> rfl

def validateFiles (sourcePath liftedPath optimizedPath : String) : IO Unit := do
  let source ← IO.FS.readBinFile sourcePath
  let lifted ← IO.FS.readBinFile liftedPath
  let optimized ← IO.FS.readBinFile optimizedPath
  unless source.data == sourceBytes.data && lifted.data == liftedBytes.data &&
      optimized.data == optimizedBytes.data do
    throw (IO.userError "input bytes differ from the kernel witness")

end Dewdrop.AggregateReturnWitness

#audit_dewdrop_proofs Dewdrop.AggregateReturn
#audit_dewdrop_proofs Dewdrop.AggregateReturnWitness

def main : List String → IO Unit
  | [source, lifted, optimized] => Dewdrop.AggregateReturnWitness.validateFiles source lifted optimized
  | _ => throw (IO.userError "expected source and both IR report paths")
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    try:
        source = FIXTURE.read_bytes()
        compiler = args.compiler.resolve()
        with tempfile.TemporaryDirectory(prefix="lean-aggregate-return-", dir=build) as directory:
            directory = Path(directory)
            staged = directory / FIXTURE.name
            staged.write_bytes(source)
            lifted = dump_ir(compiler, staged, "as-lifted")
            optimized = dump_ir(compiler, staged, "pre-lowering")
            lifted_path = directory / "as-lifted.ir"
            optimized_path = directory / "pre-lowering.ir"
            lifted_path.write_bytes(lifted)
            optimized_path.write_bytes(optimized)
            check_proof(directory / "AggregateReturnWitness.lean", witness(source, lifted, optimized),
                        (staged, lifted_path, optimized_path))
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
    print("Lean checked both aggregate return reports and replayed the caller-owned result")


if __name__ == "__main__":
    main()
