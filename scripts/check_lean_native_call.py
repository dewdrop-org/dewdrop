#!/usr/bin/env python3
"""Check a fresh RV64 direct call and both returns against the source fixture."""

import argparse
from pathlib import Path
import subprocess
import tempfile

from check_lean_wasm import replace_once
from lean_native_elf import EM_RISCV, extract_object, lean_bytes


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/proofs/rv64-direct-call.dew"


def witness(source: bytes, object_data: bytes, retargeted: bytes) -> str:
    return f"""import Dewdrop.NativeDirectCall
import Dewdrop.AxiomAudit

namespace Dewdrop.NativeDirectCallWitness
open NativeDirectCall NativeDirectCall.Fixture

set_option maxRecDepth 4096
set_option maxHeartbeats 1000000

def sourceBytes : List UInt8 := {lean_bytes(source)}
def objectBytes : List UInt8 := {lean_bytes(object_data)}
def retargetedBytes : List UInt8 := {lean_bytes(retargeted)}

theorem exactSource : sourceBytes = source.toUTF8.data.toList := by decide +kernel
theorem exactObject : accepted objectBytes := by unfold accepted; decide +kernel

theorem changedTargetRejected :
    (ELFText.extractSummary .riscv64 retargetedBytes).map Prod.snd = some symbols ∧
      ¬ accepted retargetedBytes := by unfold accepted; decide +kernel

theorem emittedCall (regs : RV64.Registers) (memory : ReferenceStorage.Memory)
    (stack : Stack regs mapped) (link : NativeLeaf.aligned (regs 1#5)) :
    runObject objectBytes regs memory = some (finished regs memory) :=
  object_correct exactObject regs memory stack link

end Dewdrop.NativeDirectCallWitness

#audit_dewdrop_proofs Dewdrop.NativeDirectCallWitness
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()
    source = FIXTURE.read_bytes()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lean-native-call-", dir=build) as directory:
        staged = Path(directory) / FIXTURE.name
        staged.write_bytes(source)
        obj = subprocess.run(
            [args.compiler.resolve(), "--target", "riscv64", "--os", "linux", staged],
            stdout=subprocess.PIPE,
            check=True,
        ).stdout
        text, symbols = extract_object(obj, EM_RISCV)
        # Set the JALR displacement to -40 instead of -44, skipping the
        # first callee instruction with no change to symbol offsets or sizes.
        changed_text = replace_once(text, bytes.fromhex("e78040fd"), bytes.fromhex("e78080fd"))
        changed_object = replace_once(obj, text, changed_text)
        proof = staged.with_suffix(".lean")
        proof.write_text(witness(source, obj, changed_object), encoding="utf-8")
        subprocess.run(
            ["lake", "env", "lean", "-DwarningAsError=true", proof], cwd=ROOT / "proofs", check=True
        )
    print(f"Lean checked the resolved RV64 call over {len(text)} text bytes and {len(symbols)} symbols")


if __name__ == "__main__":
    main()
