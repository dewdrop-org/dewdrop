"""Check an ELF fixture's exact source, exports, and .text against a Lean model."""

import argparse
from pathlib import Path
import subprocess
import tempfile

from check_lean_wasm import replace_once
from lean_native_elf import extract_object, lean_bytes


ROOT = Path(__file__).resolve().parents[1]
FIXTURE_MODELS = {"aarch64": (183, "AArch64", 30), "riscv64": (243, "RV64", 1)}


def witness(
    target: str, source: bytes, changed_source: bytes, object_data: bytes, changed_object: bytes | None
) -> str:
    _, isa, link_register = FIXTURE_MODELS[target]
    frontend = isa.lower()
    fixture = f"{isa}Fixture"
    function_model = f"""private def fixtureFunction (kind : {fixture}.Export) : NativeArtifactWords.Function :=
  ⟨(NativeSource.{frontend} kind).name, {fixture}.code kind⟩"""
    return_proof = f"exact {fixture}.correct kind regs validLink"
    if target == "riscv64":
        if changed_object is None:
            raise ValueError("RV64 witness requires an instruction mutation")
        function_model = f"""private def functionFor (encoding : RV64Fixture.Encoding) (kind : RV64Fixture.Export) :
    NativeArtifactWords.Function :=
  ⟨(NativeSource.rv64 kind).name, RV64Fixture.codeFor encoding kind⟩

private def matchesEncoding (bytes : List UInt8) (encoding : RV64Fixture.Encoding) : Bool :=
  let functions := NativeSource.rv64Exports.map (functionFor encoding)
  decide (ELFText.extractSummary .riscv64 bytes = some (expectedText functions, expectedSymbols functions 0))

private def fixtureEncoding : RV64Fixture.Encoding :=
  if matchesEncoding objectBytes .coalesced then .coalesced else .expanded

private def fixtureFunction := functionFor fixtureEncoding

private def changedObjectBytes : List UInt8 := {lean_bytes(changed_object)}

theorem changedObjectRejected :
    (ELFText.extractSummary .riscv64 changedObjectBytes).isSome = true ∧
    matchesEncoding changedObjectBytes .expanded = false ∧
    matchesEncoding changedObjectBytes .coalesced = false := by decide +kernel"""
        return_proof = """simpa only [fixtureFunction, functionFor, Option.bind_some, Option.map_some] using
      RV64Fixture.correctFor fixtureEncoding kind regs validLink"""
    return f"""import Dewdrop.NativeSource
import Dewdrop.NativeArtifactWords
import Dewdrop.NativeLeafRegisters
import Dewdrop.AxiomAudit

namespace Dewdrop.NativeArtifactWitness

open NativeArtifactWords NativeLeaf

set_option maxRecDepth 4096
set_option maxHeartbeats 1000000

private def sourceBytes : List UInt8 := {lean_bytes(source)}
private def changedSourceBytes : List UInt8 := {lean_bytes(changed_source)}
private def objectBytes : List UInt8 := {lean_bytes(object_data)}

private def sourceDeclarations := NativeSource.{frontend}Exports.map NativeSource.{frontend}

{function_model}

private def fixtureFunctions := NativeSource.{frontend}Exports.map fixtureFunction

theorem stagedSourceMatches :
    NativeSource.checkModule sourceBytes sourceDeclarations = true := by decide +kernel

theorem changedSourceRejected :
    NativeSource.checkModule changedSourceBytes sourceDeclarations = false := by decide +kernel

theorem emittedObjectMatches :
    ELFText.extractSummary .{target} objectBytes =
      some (expectedText fixtureFunctions, expectedSymbols fixtureFunctions 0) := by decide +kernel

theorem emittedLeafReturns (kind : {fixture}.Export) (regs : Registers)
    (validLink : aligned ({isa}.read regs {link_register}#5)) :
    (∃ text, NativeSource.ModuleSpells sourceDeclarations text ∧
      sourceBytes = text.toUTF8.data.toList) ∧
    NativeSource.{frontend} kind ∈ sourceDeclarations ∧
    ∃ textOffset relative,
      ("dw_" ++ (NativeSource.{frontend} kind).name, relative, (fixtureFunction kind).size) ∈
        expectedSymbols fixtureFunctions 0 ∧
      textOffset + relative + (fixtureFunction kind).size ≤ objectBytes.length ∧
      (decodeWords ((objectBytes.drop (textOffset + relative)).take (fixtureFunction kind).size)).bind
        (fun words => runLeaf {isa}.runWords {fixture}.finish words regs) =
          (NativeSource.eval{isa} (NativeSource.{frontend} kind) regs).map
            (fun value => ({isa}.read regs {link_register}#5, value)) := by
  have covered : kind ∈ NativeSource.{frontend}Exports := by
    cases kind <;> simp [NativeSource.{frontend}Exports]
  have selected : fixtureFunction kind ∈ fixtureFunctions :=
    List.mem_map.mpr ⟨kind, covered, rfl⟩
  obtain ⟨textOffset, relative, symbol, fits, decoded⟩ :=
    emittedWords emittedObjectMatches (fixtureFunction kind) selected
  refine ⟨NativeSource.checkModule_sound stagedSourceMatches, ?_, textOffset, relative, symbol, fits, ?_⟩
  · exact List.mem_map.mpr ⟨kind, covered, rfl⟩
  · rw [decoded, NativeSource.{frontend}_result]
    {return_proof}

private theorem fixtureRegistersChecked :
    NativeSource.{frontend}Exports.all
      (fun kind => NativeLeafRegisters.{frontend}LeafSafe (fixtureFunction kind).instructions) = true :=
  by decide +kernel

theorem emittedRegistersPreserved (kind : {fixture}.Export) (regs : Registers) :
    ∃ textOffset relative words after,
      ("dw_" ++ (NativeSource.{frontend} kind).name, relative, (fixtureFunction kind).size) ∈
        expectedSymbols fixtureFunctions 0 ∧
      textOffset + relative + (fixtureFunction kind).size ≤ objectBytes.length ∧
      decodeWords ((objectBytes.drop (textOffset + relative)).take (fixtureFunction kind).size) =
        some words ∧
      {isa}.runWords words.dropLast regs = some after ∧
      ∀ reg : {isa}.Reg, reg.toNat ∉ NativeCallingConvention.callerSavedGP .{frontend} →
        after reg = regs reg := by
  have covered : kind ∈ NativeSource.{frontend}Exports := by
    cases kind <;> simp [NativeSource.{frontend}Exports]
  have selected : fixtureFunction kind ∈ fixtureFunctions := List.mem_map.mpr ⟨kind, covered, rfl⟩
  obtain ⟨textOffset, relative, symbol, fits, decoded⟩ :=
    emittedWords emittedObjectMatches (fixtureFunction kind) selected
  obtain ⟨after, executed, preserved⟩ := NativeLeafRegisters.{frontend}LeafSafe_sound
    (List.all_eq_true.mp fixtureRegistersChecked kind covered) regs
  exact ⟨textOffset, relative, (fixtureFunction kind).instructions, after,
    symbol, fits, decoded, executed, preserved⟩

end Dewdrop.NativeArtifactWitness

#audit_dewdrop_proofs Dewdrop.NativeArtifactWitness
"""


def check_fixture(
    *, target: str, fixture: str, mutation: tuple[bytes, bytes], instruction_mutation: tuple[int, int] | None = None
) -> None:
    fixture_path = ROOT / fixture
    parser = argparse.ArgumentParser(description=f"Check freshly emitted {target} fixture object")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()

    source = fixture_path.read_bytes()
    changed_source = replace_once(source, *mutation)
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"lean-{target}-", dir=build) as tmp:
        tmp_path = Path(tmp)
        probe = tmp_path / fixture_path.name
        probe.write_bytes(source)
        compiled = subprocess.run(
            [args.compiler.resolve(), "--target", target, "--os", "linux", probe],
            stdout=subprocess.PIPE,
            check=True,
        )
        try:
            text, symbols = extract_object(compiled.stdout, FIXTURE_MODELS[target][0])
        except ValueError as error:
            parser.exit(1, f"{target} object extraction failed: {error}\n")
        if not text or len(text) % 4:
            raise SystemExit(f"{target} fixture .text must contain whole 32-bit instructions")
        changed_object = None
        if instruction_mutation is not None:
            before, after = (word.to_bytes(4, "little") for word in instruction_mutation)
            changed_text = replace_once(text, before, after)
            changed_object = replace_once(compiled.stdout, text, changed_text)
        # The compiler sees the exact source bytes embedded in the witness.
        # Lean parses its entire output object and compares against the model.
        proof = tmp_path / "EmittedText.lean"
        proof.write_text(witness(target, source, changed_source, compiled.stdout, changed_object), encoding="utf-8")
        subprocess.run(
            ["lake", "env", "lean", "-DwarningAsError=true", proof],
            cwd=ROOT / "proofs",
            check=True,
        )

    print(f"Lean checked {len(source)} source bytes and {len(text) // 4} {target} instruction words "
          f"across {len(symbols)} exports from {fixture_path.name}")
