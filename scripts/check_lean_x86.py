#!/usr/bin/env python3
"""Check the fresh x86-64 scalar ELF object and its source with Lean."""

import argparse
import subprocess
import tempfile
from pathlib import Path
from check_lean_wasm import replace_once
from lean_native_elf import Symbol, extract_object, lean_bytes


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/proofs/x86-scalar.dew"


def witness(source: bytes, changed_source: bytes, object_data: bytes, text: bytes, symbols: list[Symbol]) -> str:
    entries = ", ".join(f'⟨"{entry.name}", {entry.offset}, {entry.size}⟩' for entry in symbols)
    return f"""import Dewdrop.NativeSource
import Dewdrop.ELFText
import Dewdrop.AxiomAudit

namespace Dewdrop.NativeArtifactWitness

open Dewdrop.X86Scalar

set_option maxRecDepth 4096
set_option maxHeartbeats 1000000

def sourceBytes : List UInt8 := {lean_bytes(source)}
def changedSourceBytes : List UInt8 := {lean_bytes(changed_source)}
def objectBytes : List UInt8 := {lean_bytes(object_data)}
def textBytes : List UInt8 := {lean_bytes(text)}
def exportedSymbols : List Symbol := [{entries}]

def symbolTriples : List (String × Nat × Nat) :=
  exportedSymbols.map fun symbol => (symbol.name, symbol.offset, symbol.size)

theorem emittedObjectMatches :
    ELFText.extractSummary .x86_64 objectBytes = some (textBytes, symbolTriples) := by decide +kernel

theorem accepted : acceptsFixture sourceBytes textBytes exportedSymbols = true := by decide +kernel

theorem changedSourceRejected : acceptsFixture changedSourceBytes textBytes exportedSymbols = false := by
  decide +kernel

theorem sourceSpells :
    ∃ text, ScalarSourceText.ModuleSpells fixtureDeclarations text ∧
      sourceBytes = ("freestanding;\\n" ++ text).toUTF8.data.toList :=
  NativeSource.x86_spelling (acceptsFixture_sound sourceBytes textBytes exportedSymbols accepted).1

theorem emittedFunctionBytes (op : Operation) :
    ∃ textOffset, textOffset + op.symbol.offset + op.symbol.size ≤ objectBytes.length ∧
      symbolBytes textBytes op.symbol =
        (objectBytes.drop (textOffset + op.symbol.offset)).take op.symbol.size := by
  have symbolsMatch := (acceptsFixture_sound sourceBytes textBytes exportedSymbols accepted).2.1
  have member : (op.symbol.name, op.symbol.offset, op.symbol.size) ∈ symbolTriples := by
    unfold symbolTriples
    rw [symbolsMatch]
    apply List.mem_map.mpr
    refine ⟨op.symbol, ?_, rfl⟩
    exact List.mem_map.mpr ⟨op, by cases op <;> simp [fixtureOperations], rfl⟩
  obtain ⟨offset, _, _, _, _, _, each⟩ := ELFText.extractSummary_substrings emittedObjectMatches
  obtain ⟨_, fits, bytes⟩ := each _ _ _ member
  exact ⟨offset, fits, bytes⟩

theorem emittedScalarCorrect (op : Operation) (initial : State) (left right : UInt64) :
    (∃ text, ScalarSourceText.ModuleSpells fixtureDeclarations text ∧
      sourceBytes = ("freestanding;\\n" ++ text).toUTF8.data.toList) ∧
      ∃ textOffset, textOffset + op.symbol.offset + op.symbol.size ≤ objectBytes.length ∧
        runFunction (callState initial left right)
          ((objectBytes.drop (textOffset + op.symbol.offset)).take op.symbol.size) =
          NativeSource.evalX86 op.declaration #v[left.toUInt32, right.toUInt32] := by
  obtain ⟨offset, fits, bytes⟩ := emittedFunctionBytes op
  refine ⟨sourceSpells, offset, fits, ?_⟩
  rw [← bytes, NativeSource.x86_result]
  exact runFixture_sound sourceBytes textBytes exportedSymbols accepted op initial left right

theorem emittedScalarReturns (op : Operation) (initial : State) (left right : UInt64)
    (memory : Memory) (entry caller : UInt64)
    (returnSlot : stackReturnAddress memory (initial.regs 4#4) = some caller)
    (callerExecutable : memory.executable caller = true) :
    (∃ text, ScalarSourceText.ModuleSpells fixtureDeclarations text ∧
      sourceBytes = ("freestanding;\\n" ++ text).toUTF8.data.toList) ∧
      ∃ textOffset, textOffset + op.symbol.offset + op.symbol.size ≤ objectBytes.length ∧
        (fetchRegion memory entry op.symbol.size =
          some ((objectBytes.drop (textOffset + op.symbol.offset)).take op.symbol.size) →
        runLoadedFunction (callState initial left right) memory entry op.symbol.size =
          (NativeSource.evalX86 op.declaration #v[left.toUInt32, right.toUInt32]).map
            (fun value => ⟨caller, initial.regs 4#4 + 8, value⟩)) := by
  obtain ⟨offset, fits, bytes⟩ := emittedFunctionBytes op
  refine ⟨sourceSpells, offset, fits, ?_⟩
  rw [← bytes, NativeSource.x86_result]
  intro loaded
  exact runLoadedFixture_sound sourceBytes textBytes exportedSymbols accepted op initial left right
    memory entry caller loaded returnSlot callerExecutable

end Dewdrop.NativeArtifactWitness

#audit_dewdrop_proofs Dewdrop.NativeArtifactWitness
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()

    source = FIXTURE.read_bytes()
    changed_source = replace_once(source, b"n + d", b"n - d")
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lean-x86-", dir=build) as tmp:
        tmp = Path(tmp)
        probe = tmp / FIXTURE.name
        probe.write_bytes(source)
        compiled = subprocess.run(
            [args.compiler.resolve(), "--target", "x86_64", "--os", "linux", probe],
            stdout=subprocess.PIPE,
            check=True,
        )
        try:
            text, symbols = extract_object(compiled.stdout, expected_machine=62)
        except ValueError as error:
            parser.exit(1, f"x86-64 object extraction failed: {error}\n")
        proof = tmp / "EmittedX86Scalar.lean"
        proof.write_text(witness(source, changed_source, compiled.stdout, text, symbols), encoding="utf-8")
        subprocess.run(
            ["lake", "env", "lean", "-DwarningAsError=true", proof],
            cwd=ROOT / "proofs",
            check=True,
        )

    print(f"Lean checked {len(source)} source bytes and {len(text)} x86-64 .text bytes "
          f"across {len(symbols)} exports from {FIXTURE.name}")


if __name__ == "__main__":
    main()
