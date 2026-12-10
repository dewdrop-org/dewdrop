#!/usr/bin/env python3
"""Check record SSA reports and Wasm against the same Dew source."""

import argparse
from pathlib import Path
import re
import subprocess
import tempfile

from check_lean_records import FIXTURE, IDENTIFIER, candidate_terms, quote
from check_lean_tape import fingerprint_witness, lean_bytes
from check_lean_wasm import compile_source, replace_once


ROOT = Path(__file__).resolve().parents[1]
STAGES = {"as-lifted": ".asLifted", "pre-lowering": ".preLowering"}
VALUE = r"\$([0-9]+)"
NAT = r"([0-9]+)"
ROWS = (
    (re.compile(rf"{VALUE} = param {NAT}"), lambda dst, index: f".param {dst} {index}"),
    (re.compile(rf"{VALUE} = u32\.const {NAT}"), lambda dst, word: f".constant {dst} {word}"),
    (re.compile(rf"{VALUE} = u32\.(add|sub|mul) {VALUE}, {VALUE}"),
     lambda dst, opcode, left, right: f".binary {dst} .{opcode} {left} {right}"),
    (re.compile(rf"{VALUE} = object\.alloc {IDENTIFIER} words {NAT}"),
     lambda dst, name, words: f".alloc {dst} {quote(name)} {words}"),
    (re.compile(rf"object\.store {VALUE}, {VALUE}, offset {NAT}"),
     lambda owner, value, offset: f".store {owner} {value} {offset}"),
    (re.compile(rf"{VALUE} = u32\.object\.load {VALUE}, offset {NAT}"),
     lambda dst, owner, offset: f".load {dst} {owner} {offset}"),
)


def row_term(line: str) -> str:
    if line.startswith("  "):
        for pattern, term in ROWS:
            if match := pattern.fullmatch(line[2:]):
                return term(*match.groups())
    raise ValueError(f"unsupported SSA row {line!r}")


def report_terms(report: bytes) -> tuple[str, list[str]]:
    """Propose SSA terms. Lean checks every byte and the typed row semantics."""
    sections = report.decode("ascii").removesuffix("\n").split("\n\n")
    if len(sections) < 5 or not sections[0].endswith("\nimports"):
        raise ValueError("expected a complete IR v1 report without imports")
    declarations = sections[1].splitlines()
    if not declarations or declarations[0] != "exports":
        raise ValueError("missing IR export table")
    entries = []
    for line in declarations[1:]:
        match = re.fullmatch(rf'  export "{IDENTIFIER}" func {NAT}', line)
        if not match:
            raise ValueError(f"unsupported IR export entry {line!r}")
        entries.append(match.groups())
    chunks = sections[3:]
    if not entries or len(chunks) != 2 * len(entries):
        raise ValueError("expected one straight-line function per export")
    terms = []
    for i, (name, index) in enumerate(entries):
        heading, body = chunks[2 * i : 2 * i + 2]
        if heading != f"func {name}:":
            raise ValueError(f"expected function body for {name!r}")
        block, *lines = body.splitlines()
        if block != "block-0:" or not lines:
            raise ValueError(f"expected entry block and scalar return in {name!r}")
        terminal = re.fullmatch(rf"  return {VALUE} ;; {VALUE}", lines[-1])
        if not terminal:
            raise ValueError(f"expected scalar return in {name!r}")
        result, return_id = terminal.groups()
        rows = ",\n      ".join(row_term(line) for line in lines[:-1])
        terms.append(f"⟨{quote(name)}, {index}, ⟨[{rows}], {result}, {return_id}⟩⟩")
    return "[\n  " + ",\n  ".join(terms) + "]", [name for name, _ in entries]


def witness(source: bytes, report: bytes, candidate: str, exports: str, stage: str) -> str:
    return f"""import Dewdrop.RecordSSA
import Dewdrop.AxiomAudit

namespace Dewdrop.RecordSSAWitness
open ScalarTapeDump (foldFingerprint foldFingerprint_append sourceFingerprint)

set_option maxRecDepth 8192
set_option maxHeartbeats 3000000

def sourceBytes : ByteArray := {lean_bytes(source)}
def reportBytes : ByteArray := {lean_bytes(report)}

{fingerprint_witness(source)}

{candidate}

def entries : List RecordSSA.Export := {exports}
def stage : ScalarTapeDump.Stage := {STAGES[stage]}

theorem sourceChecked : RecordSource.checkModule sourceBytes.data.toList program = true :=
  by decide +kernel

theorem reportChecked : RecordSSA.reportMatches sourceBytes reportBytes stage entries = true := by
  simp only [RecordSSA.reportMatches, Bool.and_eq_true, decide_eq_true_eq]
  refine ⟨?_, by decide +kernel⟩
  rw [RecordSSA.renderReport, sourceFingerprintGood]
  rfl

theorem entriesChecked : RecordSSA.checkEntries program.functions entries = true :=
  by decide +kernel

theorem ssaChecked : RecordSSA.checkPair sourceBytes reportBytes stage program entries = true := by
  simp [RecordSSA.checkPair, sourceChecked, reportChecked, entriesChecked]

theorem emittedSSACorrect :
    (∃ text, RecordSource.ModuleSpells program text ∧ sourceBytes.data.toList = text.toUTF8.data.toList) ∧
    (RecordSSA.renderReport sourceBytes stage entries).toUTF8.data = reportBytes.data ∧
    ∀ position (fn : RecordSource.Function program.schema), program.functions[position]? = some fn →
      ∃ entry, entries[position]? = some entry ∧ entry.name = fn.name.spelling ∧
        ∀ (args : ScalarSource.Env fn.arity.val) (scratchTop : Nat), scratchTop + entry.tape.scratchSlots ≤ 256 →
          RecordSSA.invoke program entries position args.toList scratchTop =
            some ⟨RecordSource.eval fn args, scratchTop⟩ :=
  RecordSSA.checkPair_sound ssaChecked

def validateFiles (sourcePath reportPath : String) : IO Unit := do
  let source ← IO.FS.readBinFile sourcePath
  let report ← IO.FS.readBinFile reportPath
  unless source.data == sourceBytes.data && report.data == reportBytes.data do
    throw (IO.userError "input bytes differ from the kernel witness")

end Dewdrop.RecordSSAWitness

#audit_dewdrop_proofs Dewdrop.RecordSSA
#audit_dewdrop_proofs Dewdrop.RecordSSAWitness

def main : List String → IO Unit
  | [source, report] => Dewdrop.RecordSSAWitness.validateFiles source report
  | _ => throw (IO.userError "expected source and IR paths")
"""


def pipeline_report(report: bytes, names: list[str], stem: str, stage: str) -> str:
    terms, reported_names = report_terms(report)
    if names != reported_names:
        raise ValueError("IR export names and order differ from the staged source")
    return f"""def {stem}Bytes : ByteArray := {lean_bytes(report)}
def {stem}Entries : List RecordSSA.Export := {terms}

theorem {stem}Matched : RecordSSA.reportMatches sourceBytes {stem}Bytes {stage} {stem}Entries = true := by
  simp only [RecordSSA.reportMatches, Bool.and_eq_true, decide_eq_true_eq]
  refine ⟨?_, by decide +kernel⟩
  rw [RecordSSA.renderReport, sourceFingerprintGood]
  rfl

theorem {stem}RowsChecked : RecordSSA.checkEntries program.functions {stem}Entries = true := by
  decide +kernel

theorem {stem}Checked : RecordSSA.checkPair sourceBytes {stem}Bytes {stage} program {stem}Entries = true := by
  simp [RecordSSA.checkPair, sourceChecked, {stem}Matched, {stem}RowsChecked]
"""


def rejection_witness(lifted: bytes, optimized: bytes, wasm: bytes, names: list[str]) -> str:
    lifted_terms, lifted_names = report_terms(lifted)
    optimized_terms, optimized_names = report_terms(optimized)
    if lifted_names != names or optimized_names != names:
        raise ValueError("mismatch fixture must preserve the export names and order")
    return f"""def changedLiftedBytes : ByteArray := {lean_bytes(lifted)}
def changedOptimizedBytes : ByteArray := {lean_bytes(optimized)}
def changedWasmBytes : ByteArray := {lean_bytes(wasm)}
def changedLiftedEntries : List RecordSSA.Export := {lifted_terms}
def changedOptimizedEntries : List RecordSSA.Export := {optimized_terms}

theorem changedLiftedRowsRejected : RecordSSA.checkEntries program.functions changedLiftedEntries = false := by
  decide +kernel

theorem changedOptimizedRowsRejected : RecordSSA.checkEntries program.functions changedOptimizedEntries = false := by
  decide +kernel

theorem changedWasmRejected : RecordArtifact.checkWasm changedWasmBytes program = false := by
  decide +kernel

theorem mismatchedLiftedRejected :
    RecordPipeline.check sourceBytes changedLiftedBytes optimizedBytes wasmBytes program
      changedLiftedEntries optimizedEntries = false := by
  simp [RecordPipeline.check, RecordSSA.checkPair, changedLiftedRowsRejected]

theorem mismatchedOptimizedRejected :
    RecordPipeline.check sourceBytes liftedBytes changedOptimizedBytes wasmBytes program
      liftedEntries changedOptimizedEntries = false := by
  simp [RecordPipeline.check, RecordSSA.checkPair, changedOptimizedRowsRejected]

theorem mismatchedWasmRejected :
    RecordPipeline.check sourceBytes liftedBytes optimizedBytes changedWasmBytes program
      liftedEntries optimizedEntries = false := by
  simp [RecordPipeline.check, changedWasmRejected]

def validateMismatches (liftedPath optimizedPath wasmPath : String) : IO Unit := do
  let lifted ← IO.FS.readBinFile liftedPath
  let optimized ← IO.FS.readBinFile optimizedPath
  let wasm ← IO.FS.readBinFile wasmPath
  unless lifted.data == changedLiftedBytes.data && optimized.data == changedOptimizedBytes.data &&
      wasm.data == changedWasmBytes.data do
    throw (IO.userError "mismatch input bytes differ from the kernel witness")
"""


def pipeline_witness(source: bytes, lifted: bytes, optimized: bytes, wasm: bytes,
                     changed: tuple[bytes, bytes, bytes] | None = None) -> str:
    candidate, names = candidate_terms(source)
    mismatches = rejection_witness(*changed, names) if changed else ""
    check_mismatches = """  | [source, lifted, optimized, wasm, changedLifted, changedOptimized, changedWasm] => do
    Dewdrop.RecordSSAWitness.validateFiles source lifted optimized wasm
    Dewdrop.RecordSSAWitness.validateMismatches changedLifted changedOptimized changedWasm
""" if changed else ""
    return f"""import Dewdrop.RecordPipeline
import Dewdrop.AxiomAudit

namespace Dewdrop.RecordSSAWitness
open ScalarTapeDump (foldFingerprint foldFingerprint_append sourceFingerprint)

set_option maxRecDepth 8192
set_option maxHeartbeats 3000000

def sourceBytes : ByteArray := {lean_bytes(source)}
def wasmBytes : ByteArray := {lean_bytes(wasm)}

{fingerprint_witness(source)}

{candidate}

theorem sourceChecked : RecordSource.checkModule sourceBytes.data.toList program = true :=
  by decide +kernel

{pipeline_report(lifted, names, "lifted", ".asLifted")}
{pipeline_report(optimized, names, "optimized", ".preLowering")}
theorem wasmChecked : RecordArtifact.checkWasm wasmBytes program = true := by decide +kernel

theorem pipelineChecked : RecordPipeline.check sourceBytes liftedBytes optimizedBytes wasmBytes program
    liftedEntries optimizedEntries = true := by
  simp [RecordPipeline.check, liftedChecked, optimizedChecked, wasmChecked]

theorem emittedPipelineCorrect :
    (∃ text, RecordSource.ModuleSpells program text ∧ sourceBytes.data.toList = text.toUTF8.data.toList) ∧
    (RecordSSA.renderReport sourceBytes .asLifted liftedEntries).toUTF8.data = liftedBytes.data ∧
    (RecordSSA.renderReport sourceBytes .preLowering optimizedEntries).toUTF8.data = optimizedBytes.data ∧
    ∀ position (fn : RecordSource.Function program.schema), program.functions[position]? = some fn →
      ∃ early late, liftedEntries[position]? = some early ∧ optimizedEntries[position]? = some late ∧
        early.name = fn.name.spelling ∧ late.name = fn.name.spelling ∧
        ∀ (args : ScalarSource.Env fn.arity.val) (top : Nat),
          top + early.tape.scratchSlots ≤ 256 → top + late.tape.scratchSlots ≤ 256 → top < 256 →
          let value := RecordSource.eval fn args
          RecordSSA.invoke program liftedEntries position args.toList top = some ⟨value, top⟩ ∧
          RecordSSA.invoke program optimizedEntries position args.toList top = some ⟨value, top⟩ ∧
          RecordArtifact.invoke wasmBytes program position args.toList top = some ⟨value, top⟩ :=
  RecordPipeline.sound pipelineChecked

theorem emittedRuntime : RecordPipeline.RuntimeCorrect sourceBytes liftedBytes optimizedBytes wasmBytes
    program liftedEntries optimizedEntries :=
  RecordPipeline.runtime_sound pipelineChecked

{mismatches}

def validateFiles (sourcePath liftedPath optimizedPath wasmPath : String) : IO Unit := do
  let source ← IO.FS.readBinFile sourcePath
  let lifted ← IO.FS.readBinFile liftedPath
  let optimized ← IO.FS.readBinFile optimizedPath
  let wasm ← IO.FS.readBinFile wasmPath
  unless source.data == sourceBytes.data && lifted.data == liftedBytes.data &&
      optimized.data == optimizedBytes.data && wasm.data == wasmBytes.data do
    throw (IO.userError "input bytes differ from the kernel witness")

end Dewdrop.RecordSSAWitness

#audit_dewdrop_proofs Dewdrop.RecordSSA
#audit_dewdrop_proofs Dewdrop.RecordPipeline
#audit_dewdrop_proofs Dewdrop.RecordFieldMemory
#audit_dewdrop_proofs Dewdrop.RecordScratch
#audit_dewdrop_proofs Dewdrop.RecordSSAWitness

def main : List String → IO Unit
{check_mismatches}  | [source, lifted, optimized, wasm] =>
    Dewdrop.RecordSSAWitness.validateFiles source lifted optimized wasm
  | _ => throw (IO.userError "expected source, as-lifted IR, pre-lowering IR, and Wasm paths")
"""


def dump_ir(compiler: Path, source: Path, stage: str) -> bytes:
    command = [compiler, "--dump-ir", "-Dtarget=wasm32-wasi"]
    if stage == "as-lifted":
        command.append("--no-optimize")
    return subprocess.check_output([*command, source], cwd=ROOT)


def stage_pipeline(compiler: Path, source: Path) -> tuple[Path, Path, Path]:
    lifted = source.with_suffix(".lifted.ir")
    optimized = source.with_suffix(".optimized.ir")
    wasm = source.with_suffix(".wasm")
    lifted.write_bytes(dump_ir(compiler, source, "as-lifted"))
    optimized.write_bytes(dump_ir(compiler, source, "pre-lowering"))
    wasm.write_bytes(compile_source(compiler, source))
    return lifted, optimized, wasm


def check_proof(proof: Path, text: str, paths: tuple[Path, ...]) -> None:
    proof.write_text(text, encoding="utf-8")
    subprocess.run(
        ["lake", "env", "lean", "-DwarningAsError=true", "--run", proof, *paths],
        cwd=ROOT / "proofs", check=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="canonical named U32 record source (default: record-update.dew)")
    parser.add_argument("--report", type=Path, help="existing full report instead of fresh compiler output")
    parser.add_argument("--stage", choices=STAGES, help="check one report instead of the complete pipeline")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()
    if args.report and not args.stage:
        parser.error("--report requires --stage")
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    try:
        source_path = args.source or FIXTURE
        source = source_path.read_bytes()
        compiler = args.compiler.resolve()
        with tempfile.TemporaryDirectory(prefix="lean-record-ssa-", dir=build) as directory:
            directory = Path(directory)
            staged_source = directory / source_path.name
            staged_source.write_bytes(source)
            candidate, source_names = candidate_terms(source)
            proof = directory / "RecordSSAWitness.lean"
            if args.stage:
                report = args.report.read_bytes() if args.report else dump_ir(compiler, staged_source, args.stage)
                staged_report = directory / "report.ir"
                staged_report.write_bytes(report)
                exports, report_names = report_terms(report)
                if source_names != report_names:
                    raise ValueError("IR export names and order differ from the staged source")
                check_proof(proof, witness(source, report, candidate, exports, args.stage),
                            (staged_source, staged_report))
            else:
                original = stage_pipeline(compiler, staged_source)
                outputs = tuple(path.read_bytes() for path in original)
                changed_paths = ()
                changed = None
                if args.source is None:
                    changed_source = directory / "record-changed.dew"
                    changed_source.write_bytes(
                        replace_once(source, b"pair.left * pair.right", b"pair.left * pair.left")
                    )
                    changed_paths = stage_pipeline(compiler, changed_source)
                    changed = tuple(path.read_bytes() for path in changed_paths)
                    check_proof(directory / "ChangedRecordWitness.lean",
                                pipeline_witness(changed_source.read_bytes(), *changed),
                                (changed_source, *changed_paths))
                check_proof(proof, pipeline_witness(source, *outputs, changed=changed),
                            (staged_source, *original, *changed_paths))
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
    mode = f"{args.stage} record SSA" if args.stage else "record SSA and Wasm"
    print(f"Lean verified {mode} for {len(source_names)} exports: {', '.join(source_names)}")
    if args.source is None and not args.stage:
        print("Lean accepted the changed source pipeline and rejected each substituted artifact")


if __name__ == "__main__":
    main()
