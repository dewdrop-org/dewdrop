#!/usr/bin/env python3
"""Check a fresh self-hosted scalar IR disassembly against its source with Lean."""

import argparse
import subprocess
import tempfile
from pathlib import Path

from check_lean_wasm import compile_source


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/proofs/multi-scalar.dew"


# The certificate checks these declarations and report rows against the staged bytes.
MULTI_SCALAR = """[
  ⟨.named "sum" (by decide +kernel), ⟨2, by decide⟩, .u32,
    .binary .add (.arg ⟨0, by decide⟩) (.arg ⟨1, by decide⟩)⟩,
  ⟨.named "increment" (by decide +kernel), ⟨1, by decide⟩, .u32,
    .binary .add (.arg ⟨0, by decide⟩) (.literal 1)⟩,
  ⟨.named "custom_math" (by decide +kernel), ⟨2, by decide⟩, .bool,
    .compare .lt (.arg ⟨0, by decide⟩) (.arg ⟨1, by decide⟩)⟩,
  ⟨.named "add_outer" (by decide +kernel), ⟨3, by decide⟩, .u32,
    .binary .add (.arg ⟨0, by decide⟩) (.arg ⟨2, by decide⟩)⟩]"""


def lean_bytes(data: bytes) -> str:
    rows = [", ".join(f"0x{byte:02x}" for byte in data[i : i + 16]) for i in range(0, len(data), 16)]
    return "⟨#[" + ",\n  ".join(rows) + "]⟩"


def fingerprint_witness(source: bytes) -> str:
    # The kernel checks every intermediate state. Short folds keep the
    # reduction independent of the size of the complete source expression.
    offset = 14695981039346656037
    state = offset
    chunks = []
    steps = []
    lines = []
    for start in range(0, len(source), 16):
        chunk = source[start : start + 16]
        initial = state
        for byte in chunk:
            state = ((state ^ byte) * 1099511628211) % (1 << 64)
        chunks.append("[" + ", ".join(map(str, chunk)) + "]")
        step = f"fingerprintStep{len(steps)}"
        steps.append(step)
        lines.append(
            f"private theorem {step} : foldFingerprint {initial} {chunks[-1]} = {state} "
            ":= by decide +kernel"
        )
    payload = " ++\n    ".join(chunks)
    lemmas = ", ".join(["foldFingerprint_append", *steps])
    lines.append(f"""
private theorem sourceDigest : foldFingerprint {offset} sourceBytes.data.toList = {state} := by
  change foldFingerprint {offset} ({payload}) = {state}
  simp only [{lemmas}]

private theorem sourceFingerprintGood : sourceFingerprint sourceBytes = "{state:016x}" := by
  unfold sourceFingerprint
  rw [sourceDigest]
  decide +kernel
""")
    return "\n".join(lines)


def witness(source: bytes, report: bytes, wasm: bytes) -> str:
    return f"""import Dewdrop.ScratchTrace
import Dewdrop.NativeLiveAllocation
import Dewdrop.AxiomAudit

namespace Dewdrop.TapeWitness
open Dewdrop
open ScalarSource ScalarSourceText ScalarTape ScalarTapeDump

set_option cbv.warning false
set_option cbv.maxSteps 400000
set_option maxRecDepth 16000
set_option maxHeartbeats 3000000

def sourceBytes : ByteArray := {lean_bytes(source)}
def reportBytes : ByteArray := {lean_bytes(report)}
def wasmBytes : ByteArray := {lean_bytes(wasm)}

{fingerprint_witness(source)}

def declarations : List Declaration := {MULTI_SCALAR}

def sumTape : Tape :=
  ⟨[⟨1, .param 0⟩, ⟨3, .param 1⟩, ⟨5, .binary .add 1 3⟩], 6, 5⟩

def reportExports : List Export :=
  [⟨"sum", 2, sumTape⟩,
   ⟨"increment", 3, ⟨[⟨1, .param 0⟩, ⟨3, .literal 1⟩, ⟨4, .binary .add 1 3⟩], 5, 4⟩⟩,
   ⟨"custom_math", 4, ⟨[⟨1, .param 0⟩, ⟨3, .param 1⟩, ⟨5, .compare .lt 1 3⟩], 6, 5⟩⟩,
   ⟨"add_outer", 5, ⟨[⟨1, .param 0⟩, ⟨3, .param 1⟩, ⟨5, .param 2⟩, ⟨7, .binary .add 1 5⟩], 8, 7⟩⟩]

def checkedModule : Option (List CheckedExport) :=
  checkAgainst sourceBytes reportBytes declarations reportExports

theorem sourceGood : sourceMatches sourceBytes declarations = true := by
  simp only [sourceMatches, Bool.and_eq_true, decide_eq_true_eq]
  exact ⟨by first | rfl | cbv, by decide +kernel⟩

theorem reportGood : reportMatches sourceBytes reportBytes reportExports = true := by
  simp only [reportMatches, Bool.and_eq_true, decide_eq_true_eq]
  refine ⟨?_, by decide +kernel⟩
  rw [renderReport, sourceFingerprintGood]
  first | rfl | cbv

theorem checkedNames :
    checkedModule.map (List.map (·.entry.name)) =
      some ["sum", "increment", "custom_math", "add_outer"] := by
  simp only [checkedModule, checkAgainst, sourceGood, reportGood, Bool.and_self, ite_true]
  decide +kernel

theorem checkedBody :
    checkedModule.isSome = true := by
  have names := checkedNames
  cases result : checkedModule with
  | none => simp [result] at names
  | some _ => rfl

def certifiedExports : List CheckedExport := checkedModule.get checkedBody

theorem emittedPipelineCorrect :
    ScalarPipeline.Certificate sourceBytes reportBytes wasmBytes declarations certifiedExports :=
  ScalarPipeline.checkAgainst_checked_sound (exports := reportExports) (Option.some_get checkedBody).symm
    (by first | decide +kernel | cbv)

theorem emittedPackedScratch (position : Nat) (item : CheckedExport)
    (selected : certifiedExports[position]? = some item)
    (args : Env item.declaration.arity.val) (hook : ScratchRestore.ReleaseHook)
    (state : ScratchRestore.State) :
    ∃ value, item.entry.tape.run args item.declaration.result = some value ∧
      eval args item.declaration.body = .ok value ∧
      ScratchTrace.invoke wasmBytes declarations position args.toList hook state =
        some (.returned (encodeValue value)
          [.mark (ScratchTrace.markValue state), .restore (ScratchTrace.markValue state)],
          .finished state) :=
  ScratchTrace.pipeline_execution emittedPipelineCorrect selected args hook state

open NativeLiveAllocation NativeAllocation

theorem checkedSumTape :
    (checkedModule.bind fun items => items[0]?.map (·.entry.tape)) = some sumTape := by
  simp only [checkedModule, checkAgainst, sourceGood, reportGood, Bool.and_self, ite_true]
  rfl

theorem sumOperandCoverage : coversVisible sumTape = true := by decide +kernel

private def permit (_ _ : Nat) := true

theorem sumRegisterChoices :
    ((projectedRange sumTape).assign [8, 9, 10] permit [7, 21, 35]).choices =
      [(7, .register 8), (21, .register 9), (35, .register 10)] := by decide +kernel

theorem sumSpillChoice :
    ((projectedRange sumTape).assign [8, 9] permit [7, 21, 35]).choices =
      [(7, .register 8), (21, .register 9), (35, .spill)] := by decide +kernel

theorem sumWritePreserves (tape : Tape)
    (checked : (checkedModule.bind fun items => items[0]?.map (·.entry.tape)) = some tape)
    (before : Nat → UInt64) (value : UInt64) :
    ((projectedRange tape).assign [8, 9, 10] permit [7, 21, 35]).choices =
        [(7, .register 8), (21, .register 9), (35, .register 10)] ∧
      writeRegister before 10 value 8 = before 8 ∧ writeRegister before 10 value 9 = before 9 := by
  rw [checkedSumTape] at checked
  cases checked
  refine ⟨sumRegisterChoices, ?_, ?_⟩
  · apply visible_write_preserves sumTape sumOperandCoverage [8, 9, 10] permit [7, 21, 35]
      before value (written := 35) (live := 7) (row := 35) (consumer := 35)
    all_goals first | decide +kernel | exact ⟨by decide, by decide⟩
  · apply visible_write_preserves sumTape sumOperandCoverage [8, 9, 10] permit [7, 21, 35]
      before value (written := 35) (live := 21) (row := 35) (consumer := 35)
    all_goals first | decide +kernel | exact ⟨by decide, by decide⟩

end Dewdrop.TapeWitness
#audit_dewdrop_proofs Dewdrop.TapeWitness
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()

    source = FIXTURE.read_bytes()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lean-tape-", dir=build) as tmp:
        tmp = Path(tmp)
        probe = tmp / FIXTURE.name
        probe.write_bytes(source)
        compiler = args.compiler.resolve()
        reports = {
            target: subprocess.run(
                [compiler, "--dump-ir", "--no-optimize", f"-Dtarget={target}", probe],
                stdout=subprocess.PIPE,
                check=True,
            ).stdout
            for target in ("x86_64", "wasm32-wasi")
        }
        if reports["x86_64"] != reports["wasm32-wasi"]:
            raise SystemExit("Scalar witness x86-64 and Wasm SSA reports differ")
        wasm = compile_source(compiler, probe)
        proof = tmp / "EmittedScalarTape.lean"
        proof.write_text(witness(source, reports["x86_64"], wasm), encoding="utf-8")
        subprocess.run(
            ["lake", "env", "lean", "-DwarningAsError=true", proof],
            cwd=ROOT / "proofs",
            check=True,
        )

    print(
        f"Lean checked {len(reports['x86_64'])} shared SSA report bytes, {len(wasm)} Wasm bytes, "
        f"and the sum allocation replay from {FIXTURE.name}"
    )


if __name__ == "__main__":
    main()
