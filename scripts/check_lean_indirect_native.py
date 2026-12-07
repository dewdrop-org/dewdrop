#!/usr/bin/env python3
"""Check RV64 indirect-call bytes, typed return, and misaligned-target fault."""

import argparse
from pathlib import Path
import subprocess
import tempfile

from check_lean_wasm import replace_once
from lean_native_elf import EM_RISCV, extract_object, lean_bytes


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/proofs/indirect-native-rv64.dew"


def witness(source_bytes: bytes, obj: bytes, changed_obj: bytes) -> str:
    return f"""import Dewdrop.IndirectCallNative
import Dewdrop.AxiomAudit

namespace Dewdrop.IndirectCallNativeWitness
open IndirectCallNative IndirectCallNative.Fixture

set_option maxRecDepth 4096
set_option maxHeartbeats 1000000

def sourceBytes : List UInt8 := {lean_bytes(source_bytes)}
def objectBytes : List UInt8 := {lean_bytes(obj)}
def changedObject : List UInt8 := {lean_bytes(changed_obj)}

theorem exactSource : sourceBytes = source.toUTF8.data.toList := by decide +kernel
theorem exactObject : accepted objectBytes := by unfold accepted; decide +kernel

theorem changedScratchRejected :
    (ELFText.extractSummary .riscv64 changedObject).map Prod.snd = some symbols ∧
      ¬ accepted changedObject := by unfold accepted; decide +kernel

theorem incompatibleSignatureRejected :
    resolve ⟨[1], 3⟩ [targetBinding] (pc 0) = none := by decide +kernel

theorem emittedCall (regs : RV64.Registers) (memory : ReferenceStorage.Memory)
    (typed : typedPointer (RV64.read regs 10#5)) :
    runObject objectBytes regs memory = some (finished regs memory) :=
  object_correct exactObject regs memory typed

theorem emittedFault (regs : RV64.Registers) (memory : ReferenceStorage.Memory)
    (unaligned : (RV64.read regs 10#5).getLsbD 1 = true) :
    jalr (dispatch regs memory) 1 5 0 =
      .misaligned (jalrTarget (RV64.read regs 10#5) 0) (dispatch regs memory) ∧
    runObject objectBytes regs memory = none :=
  object_misaligned exactObject regs memory unaligned

def exampleRegisters : RV64.Registers :=
  RV64.write (RV64.write (fun _ => 0) 10#5 (pc 0)) 11#5 34#64

theorem emittedExample (memory : ReferenceStorage.Memory) :
    ∃ after, runObject objectBytes exampleRegisters memory = some after ∧ after.regs 10#5 = 42#64 := by
  have typed : typedPointer (RV64.read exampleRegisters 10#5) := by
    simpa [exampleRegisters, RV64.read, RV64.write] using target_is_typed
  refine ⟨finished exampleRegisters memory, emittedCall exampleRegisters memory typed, ?_⟩
  rw [(observation exampleRegisters memory).2.2.2.1]
  decide +kernel

end Dewdrop.IndirectCallNativeWitness

#audit_dewdrop_proofs Dewdrop.IndirectCallNativeWitness
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()
    command = [args.compiler.resolve(), "--target", "riscv64", "--os", "linux"]
    source = FIXTURE.read_bytes()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="lean-indirect-native-", dir=build) as directory:
        staged = Path(directory) / FIXTURE.name
        staged.write_bytes(source)
        obj = subprocess.run([*command, staged], stdout=subprocess.PIPE, check=True).stdout
        text, symbols = extract_object(obj, EM_RISCV)

        # Encode JALR with t1 instead of t0 while retaining the ELF layout.
        changed_text = replace_once(text, bytes.fromhex("e7800200"), bytes.fromhex("e7000300"))
        changed_obj = replace_once(obj, text, changed_text)

        bad_signature = staged.with_name("wrong-signature.dew")
        bad_signature.write_bytes(replace_once(source, b"fn(U64) -> U64", b"fn(U32) -> U64"))
        rejected = subprocess.run(
            [*command, bad_signature], stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        if rejected.returncode <= 0 or rejected.stdout:
            raise SystemExit("RV64 compiler did not reject the mismatched function-pointer argument type")

        proof = staged.with_suffix(".lean")
        proof.write_text(witness(source, obj, changed_obj), encoding="utf-8")
        subprocess.run(
            ["lake", "env", "lean", "-DwarningAsError=true", proof], cwd=ROOT / "proofs", check=True
        )
    print(f"Lean checked the RV64 indirect call over {len(text)} text bytes and {len(symbols)} symbols")


if __name__ == "__main__":
    main()
