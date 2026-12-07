#!/usr/bin/env python3
"""Kernel-check complete-lexer scalar parsing against fresh SSA and Wasm."""

import argparse
from pathlib import Path
import re
import subprocess
import tempfile

from check_lean_tape import fingerprint_witness
from check_lean_wasm import byte_array, compile_source


ROOT = Path(__file__).resolve().parents[1]
FREE = b"""freestanding;
export fn add(n: U32, d: U32) -> U32 { (n + d) * 3u32 }
export fn le(n: U32, d: U32) -> Bool { n <= d }
"""
FREE_LAYOUT = (
    b"/*}*/freestanding/**/;\r\n"
    b"export/**/fn add(n:U32,d:U32)->U32{((n)\r\n/*)*/+\r\nd)*3u32}\n"
    b"// between declarations\n"
    b"export fn le(n:U32,d:U32)->Bool{n/**/<=d}\n"
    b"/*EOF*/"
)
CHECKED = b"""/* checked */export fn sum(n:U32,d:U32)->U32{(n/*\n)*/+d)}
export fn fallback(n:U32,d:U32)/**/->U32{if d==/**/0u32{2147483648u32}/**/else{n/d}}
export fn direct_divide(n:U32,d:U32)->U32{n/d}
"""
OUTER_SPLIT = b"export fn add(n:U32,d:U32)->U32{(n+d)\r\n*3u32}\n"
CONDITIONAL_SPLIT = b"export fn test_split(n:U32,d:U32)->U32{(if n\n<d{n}else{d})}\n"
PIPELINE = (
    b"/* } */export fn sum(n:U32,d:U32)->U32{(n\r\n+d)}\n"
    b"export fn le(n:U32,d:U32)->Bool{n/**/<=d}\n"
)
FINGERPRINT = re.compile(rb";; Dewdrop IR v1 module-fnv1a64 ([0-9a-f]{16}) ")

# Propose spans for these fixture spellings. Lean checks the complete scan
# and every original token byte before the parser or artifact is checked.
FIXTURE_TOKENS = re.compile(
    rb"(?P<layout>//[^\r\n]*|/\*.*?\*/|[ \t\r\n]+)|[A-Za-z0-9_]+|->|==|!=|<=|>=|.", re.DOTALL
)


def lexical_witness(name, source):
    tokens = [match for match in FIXTURE_TOKENS.finditer(source) if match.lastgroup != "layout"]
    spans_literal = "[" + ", ".join(f"⟨{match.start()}, {match.end()}⟩" for match in tokens) + "]"
    tokens_literal = "[" + ", ".join(str(list(match.group())) for match in tokens) + "]"
    return f"""
private def {name}Source : ByteArray := {byte_array(source)}
private def {name}SpansExpected : List Lexer.Span := {spans_literal}
private def {name}Tokens : Tokens := {tokens_literal}
private theorem {name}Scanned : sourceSpans {name}Source = {name}SpansExpected := by decide +kernel
private theorem {name}Words : {name}SpansExpected.map (Lexer.tokenBytes (sourceBytes {name}Source)) = {name}Tokens :=
  by decide +kernel
private theorem {name}Layout : layoutAllowed (sourceBytes {name}Source) {name}SpansExpected = true :=
  by decide +kernel
"""


def certificate(name, freestanding, source, artifact, exports):
    mode = "true" if freestanding else "false"
    if freestanding:
        result = f"""∀ (position : Nat) (d : Declaration), {name}Declarations[position]? = some d →
      ∀ args : ScalarSource.Env d.arity.val,
        MultiArtifact.invokeFree {name}Artifact {name}Declarations position args.toList =
          some (ScalarCompilation.observe (ScalarSource.eval args d.body))"""
        theorem = "validateFree_sound"
    else:
        result = f"""∀ (position : Nat) (d : Declaration), {name}Declarations[position]? = some d →
      ∀ (args : ScalarSource.Env d.arity.val) (scratchTop : UInt32),
        MultiArtifact.invokeChecked {name}Artifact {name}Declarations position args.toList scratchTop =
          some (MultiArtifact.checkedExpected d args scratchTop)"""
        theorem = "validateChecked_sound"
    expected_names = "[" + ", ".join(f'"{export}"' for export in exports) + "]"
    return lexical_witness(name, source) + f"""
private def {name}Artifact : ByteArray := {byte_array(artifact)}
private def {name}Result := validateTokens {mode} {name}Tokens {name}Artifact
private theorem {name}Accepted : {name}Result.isSome = true := by decide +kernel
private def {name}Declarations := {name}Result.get {name}Accepted
private theorem {name}Acceptance : validate {mode} {name}Source {name}Artifact = some {name}Declarations := by
  rw [validate_tokenized _ _ _ _ {name}Scanned, ite_eq_left {name}Layout, {name}Words]
  exact (Option.some_get {name}Accepted).symm
theorem {name}Names : exportNames {name}Declarations = {expected_names} := by decide +kernel
theorem {name}Spans :
    ∃ spans, LexerComplete.Covers (sourceBytes {name}Source) {name}Source.size 0 spans ∧
      layoutAllowed (sourceBytes {name}Source) spans = true ∧
      ParsedModule {mode} (spans.map (Lexer.tokenBytes (sourceBytes {name}Source))) {name}Declarations :=
  validate_source_spans {name}Acceptance
theorem {name}Execution : {result} := ({theorem} {name}Acceptance).2
"""


def pipeline_certificate(source, report, artifact, wrong_report, wrong_artifact):
    fingerprint = FINGERPRINT.match(report)
    wrong_fingerprint = FINGERPRINT.match(wrong_report)
    if not fingerprint or not wrong_fingerprint or fingerprint[1] == wrong_fingerprint[1] or artifact == wrong_artifact:
        raise ValueError("alternate pipeline fixture did not change the report fingerprint and Wasm")
    rebound = wrong_report[:wrong_fingerprint.start(1)] + fingerprint[1] + wrong_report[wrong_fingerprint.end(1):]
    digest = fingerprint_witness(source).replace("sourceBytes", "pipelineSource")
    return lexical_witness("pipeline", source) + f"""
open ScalarTapeDump

private def pipelineReport : ByteArray := {byte_array(report)}
private def pipelineArtifact : ByteArray := {byte_array(artifact)}
private def swappedReport : ByteArray := {byte_array(wrong_report)}
private def reboundReport : ByteArray := {byte_array(rebound)}
private def swappedArtifact : ByteArray := {byte_array(wrong_artifact)}

{digest}

private def entries (op : ScalarSource.Arithmetic) : List Export :=
  [⟨"sum", 2, ⟨[⟨1, .param 0⟩, ⟨3, .param 1⟩, ⟨5, .binary op 1 3⟩], 6, 5⟩⟩,
   ⟨"le", 3, ⟨[⟨1, .param 0⟩, ⟨3, .param 1⟩, ⟨5, .compare .le 1 3⟩], 6, 5⟩⟩]

private def typed := parseTokens false pipelineTokens
private theorem parsed : typed.isSome = true := by decide +kernel
private def declarations := typed.get parsed
private theorem parsedSource : parse false pipelineSource = some declarations := by
  rw [parse_tokenized _ _ _ pipelineScanned, ite_eq_left pipelineLayout, pipelineWords]
  exact (Option.some_get parsed).symm

theorem originalSourceIsNoncanonical : sourceMatches pipelineSource declarations = false := by decide +kernel

private theorem checkSource (report wasm : ByteArray) (rows : List Export) :
    LexerScalarPipeline.checkAgainst pipelineSource report wasm rows =
      LexerScalarPipeline.checkAgainstParsed pipelineSource report wasm declarations rows := by
  simp [LexerScalarPipeline.checkAgainst, parsedSource]

private theorem reportGood : reportMatches pipelineSource pipelineReport (entries .add) = true := by
  simp only [reportMatches, Bool.and_eq_true, decide_eq_true_eq]
  refine ⟨?_, by decide +kernel⟩
  rw [renderReport, sourceFingerprintGood]
  first | rfl | cbv

private def outcome := LexerScalarPipeline.checkAgainstParsed pipelineSource pipelineReport pipelineArtifact
  declarations (entries .add)
private theorem accepted : outcome.isSome = true := by
  simp only [outcome, LexerScalarPipeline.checkAgainstParsed_exactReport reportGood]
  decide +kernel
private def certified := outcome.get accepted
theorem emittedPipeline : LexerScalarPipeline.Certificate pipelineSource pipelineReport pipelineArtifact certified :=
  LexerScalarPipeline.against_sound ((checkSource _ _ _).trans (Option.some_get accepted).symm)

theorem swappedDumpRejected :
    (LexerScalarPipeline.checkAgainst pipelineSource swappedReport pipelineArtifact (entries .sub)).isNone = true := by
  have mismatch : reportMatches pipelineSource swappedReport (entries .sub) = false := by
    simp only [reportMatches, renderReport, sourceFingerprintGood]
    decide +kernel
  simp [checkSource, LexerScalarPipeline.checkAgainstParsed, mismatch]

theorem reboundDumpRecognized : reportMatches pipelineSource reboundReport (entries .sub) = true := by
  simp only [reportMatches, Bool.and_eq_true, decide_eq_true_eq]
  refine ⟨?_, by decide +kernel⟩
  rw [renderReport, sourceFingerprintGood]
  first | rfl | cbv

theorem reboundDumpRejected :
    (LexerScalarPipeline.checkAgainst pipelineSource reboundReport pipelineArtifact (entries .sub)).isNone = true := by
  simp only [checkSource, LexerScalarPipeline.checkAgainstParsed_exactReport reboundDumpRecognized]
  decide +kernel

theorem swappedBodyRuns : MultiArtifact.invokeChecked swappedArtifact declarations 0 [7, 2] 19 =
    some (.returned 5 [.mark 19, .restore 19]) := by decide +kernel

theorem swappedWasmRejected :
    (LexerScalarPipeline.checkAgainst pipelineSource pipelineReport swappedArtifact (entries .add)).isNone = true := by
  simp only [checkSource, LexerScalarPipeline.checkAgainstParsed_exactReport reportGood]
  decide +kernel

-- Independently exercise the executable report reader on the same bytes.
private def checkExecutable : IO Unit := do
  unless (LexerScalarPipeline.check pipelineSource pipelineReport pipelineArtifact).isSome do
    throw (IO.userError "executable report checker rejected the emitted pipeline")
  unless (readReport pipelineSource reboundReport).isSome do
    throw (IO.userError "executable report reader rejected the rebound report bytes")
  unless (LexerScalarPipeline.check pipelineSource swappedReport pipelineArtifact).isNone &&
      (LexerScalarPipeline.check pipelineSource reboundReport pipelineArtifact).isNone &&
      (LexerScalarPipeline.check pipelineSource pipelineReport swappedArtifact).isNone do
    throw (IO.userError "executable report checker accepted a swapped pipeline")

#eval checkExecutable
"""


def kernel_check(lake, path, body):
    path.write_text("""import Dewdrop.LexerScalarPipeline
import Dewdrop.AxiomAudit

namespace Dewdrop.LexerScalarWitness
open LexerScalarSource ScalarSourceText
set_option maxRecDepth 65536
set_option maxHeartbeats 10000000
""" + body + """
end Dewdrop.LexerScalarWitness
#audit_dewdrop_proofs Dewdrop.LexerScalarWitness
""")
    subprocess.run([lake, "env", "lean", "-DwarningAsError=true", path], cwd=ROOT / "proofs",
                   check=True, timeout=120)


def check(compiler, lake, directory):
    def fresh(name, source):
        probe = directory / f"{name}.dew"
        probe.write_bytes(source)
        return compile_source(compiler, probe)

    free = fresh("ordinary", FREE)
    laid_out = fresh("layout", FREE_LAYOUT)
    checked = fresh("checked", CHECKED)
    checked_same_line = fresh("checked-same-line", CHECKED.replace(b"/*\n)*/", b""))
    changed = fresh("changed", FREE.replace(b"n + d", b"n - d"))
    if free != laid_out or checked != checked_same_line or free == changed:
        raise ValueError("unexpected compiler artifacts for layout and arithmetic controls")

    modules = [
        certificate("ordinary", True, FREE, free, ("add", "le")),
        certificate("commented", True, FREE_LAYOUT, laid_out, ("add", "le")),
        certificate("guarded", False, CHECKED, checked, ("sum", "fallback", "direct_divide")),
    ]
    bad_sources = {
        "unclosedComment": ("true", FREE_LAYOUT + b" /* unclosed"),
        "splitOperator": ("true", FREE.replace(b"<= d", b"< /* gap */ = d")),
        "badOperandType": ("true", FREE.replace(b"n + d", b"n + true")),
    }
    outer_splits = {
        "freeOuterSplit": ("true", b"freestanding;\n" + OUTER_SPLIT),
        "checkedOuterSplit": ("false", OUTER_SPLIT.replace(b"\r\n", b"/*\n*/")),
        "conditionalTestSplit": ("false", CONDITIONAL_SPLIT),
    }
    for name, (_, source) in outer_splits.items():
        probe = directory / f"{name}.dew"
        probe.write_bytes(source)
        run = subprocess.run([compiler, "-Dtarget=wasm32-wasi", probe], capture_output=True, timeout=60)
        if run.returncode != 1 or run.stdout or not run.stderr:
            raise ValueError(f"{name}: compiler accepted an outer expression line break")
    bad_sources.update(outer_splits)
    failures = [f"theorem {name} : (parse {mode} {byte_array(source)}).isNone = true := by decide +kernel\n"
                for name, (mode, source) in bad_sources.items()]
    failures.append(
        f"theorem wrongArtifact : (validate true {byte_array(FREE)} {byte_array(changed)}).isNone = true := by decide +kernel\n"
    )
    for index, witness in enumerate(modules, start=1):
        kernel_check(lake, directory / f"LexerScalarWitness{index}.lean", witness)
    kernel_check(lake, directory / "LexerScalarRejections.lean", "".join(failures))

    def fresh_pipeline(name, source):
        probe = directory / f"{name}.dew"
        probe.write_bytes(source)
        report = subprocess.run([compiler, "--dump-ir", "--no-optimize", "-Dtarget=wasm32-wasi", probe],
                                stdout=subprocess.PIPE, check=True, timeout=60).stdout
        return report, compile_source(compiler, probe)

    report, artifact = fresh_pipeline("pipeline", PIPELINE)
    wrong_report, wrong_artifact = fresh_pipeline("swapped", PIPELINE.replace(b"+d", b"-d", 1))
    kernel_check(lake, directory / "LexerScalarPipelineWitness.lean",
                 pipeline_certificate(PIPELINE, report, artifact, wrong_report, wrong_artifact))
    print(f"kernel-checked ordinary and commented Wasm ({len(free)} bytes each) and checked Wasm ({len(checked)} bytes)")
    print(f"rejected {len(bad_sources)} malformed or unsupported sources and a mismatched Wasm artifact")
    print(f"kernel-checked the same lexer source, SSA ({len(report)} bytes), and checked Wasm ({len(artifact)} bytes)")
    print("rejected the swapped dump, fingerprint-rebound dump with a different body, and swapped Wasm")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--lake", default="lake")
    args = parser.parse_args()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build, prefix="lean-lexer-scalar-") as directory:
        check(args.compiler.resolve(strict=True), args.lake, Path(directory))


if __name__ == "__main__":
    main()
