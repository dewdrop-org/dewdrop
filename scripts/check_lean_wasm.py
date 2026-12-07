"""Certify fresh Dew source and Wasm bytes, and exercise rejection controls."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "proofs"

@dataclass(frozen=True)
class Case:
    description: str
    source: bytes
    wasm: bytes
    accept: bool = True


def byte_array(data):
    return "⟨#[" + ", ".join(map(str, data)) + "]⟩"


def compile_source(compiler, path):
    return subprocess.run(
        [compiler, "-Dtarget=wasm32-wasi", path], check=True, stdout=subprocess.PIPE,
    ).stdout


def read_uleb(data, start):
    value = 0
    for index in range(5):
        byte = data[start + index]
        value |= (byte & 127) << (7 * index)
        if byte < 128:
            return value, start + index + 1
    raise ValueError("fixture does not have a complete u32 LEB128 field")


def change_export_index(wasm, name, replacement):
    position = 8
    while position < len(wasm):
        tag = wasm[position]
        size, payload = read_uleb(wasm, position + 1)
        position = payload + size
        if tag != 7:
            continue
        count, entry = read_uleb(wasm, payload)
        for _ in range(count):
            name_size, start = read_uleb(wasm, entry)
            kind = start + name_size
            index_start = kind + 1
            index, entry = read_uleb(wasm, index_start)
            if wasm[start:kind] == name and wasm[kind] == 0:
                if entry != index_start + 1 or index == replacement or not 0 <= replacement < 128:
                    raise ValueError("fixture export index replacement is not one distinct byte")
                return wasm[:index_start] + bytes([replacement]) + wasm[entry:]
        break
    raise ValueError(f"fixture has no function export {name!r}")


def replace_once(data, old, new):
    if data.count(old) != 1:
        raise ValueError(f"fixture must have one occurrence of {old!r}")
    return data.replace(old, new, 1)


def fixture_cases(compiler, directory):
    def staged_fixture(name, source):
        path = directory / name
        path.write_bytes(source)
        return Case(name, source, compile_source(compiler, path))

    def fixture(name):
        return staged_fixture(name, (FIXTURES / name).read_bytes())

    division = fixture("checked-scalar.dew")
    free = fixture("free-scalar.dew")
    folded = fixture("free-folded.dew")
    multi = fixture("multi-scalar.dew")
    free_multi = staged_fixture("multi-scalar-free.dew", b"freestanding;\n" + multi.source)
    mixed = fixture("multi-checked-division.dew")
    guarded = staged_fixture("multi-checked-division-guarded.dew",
                             b"".join(mixed.source.splitlines(keepends=True)[:2]))

    changed_source = replace_once(free.source, b" < ", b" <= ")
    changed_body = staged_fixture("changed-comparison.dew", changed_source).wasm
    changed_fallback = staged_fixture("changed-guard-fallback.dew",
                                     replace_once(guarded.source, b"2147483648u32", b"2147483649u32")).wasm
    if changed_body == free.wasm or changed_fallback == guarded.wasm:
        raise ValueError("changed source compiled to the original artifact")

    return [
        division, free, folded, multi, free_multi, mixed, guarded,
        Case("checked module with trailing bytes", division.source, division.wasm + b"\0", False),
        Case("different checked source result", replace_once(division.source, b"17u32", b"18u32"),
             division.wasm, False),
        Case("different runtime import", division.source,
             replace_once(division.wasm, b"numeric_trap", b"numeric_test"), False),
        Case("freestanding module with trailing bytes", free.source, free.wasm + b"\0", False),
        Case("different freestanding comparison", changed_source, free.wasm, False),
        Case("different decoded body", free.source, changed_body, False),
        Case("different function export index", multi.source, change_export_index(multi.wasm, b"sum", 4), False),
        Case("different mixed numeric-trap import", mixed.source,
             replace_once(mixed.wasm, b"numeric_trap", b"numeric_test"), False),
        Case("different guarded fallback body", guarded.source, changed_fallback, False),
    ]


def candidate_terms(cases, directory):
    positive = [(index, case) for index, case in enumerate(cases) if case.accept]
    inputs = []
    for index, case in positive:
        source = directory / f"candidate-{index}.dew"
        wasm = directory / f"candidate-{index}.wasm"
        source.write_bytes(case.source)
        wasm.write_bytes(case.wasm)
        inputs.extend([source, wasm])
    result = subprocess.run(
        ["lake", "env", "lean", "-DwarningAsError=true", "--run", "WasmCandidates.lean", *inputs],
        cwd=ROOT / "proofs", capture_output=True, encoding="utf-8",
    )
    if result.returncode:
        raise SystemExit(result.stderr or result.stdout)
    rows = result.stdout.splitlines()
    if len(rows) != len(positive):
        raise SystemExit("Lean candidate producer returned an unexpected number of results")
    candidates = {}
    for (index, case), row in zip(positive, rows):
        profile, _, declarations = row.partition(" ")
        if profile == "unsupported":
            raise SystemExit(f"{case.description}: source or Wasm profile is outside the supported scalar subset")
        if profile == "mismatch":
            raise SystemExit(f"{case.description}: Wasm does not match the supported lowering of this source")
        if row != "division" and (profile not in {"free", "checked"} or not declarations):
            raise SystemExit(f"{case.description}: invalid Lean candidate response")
        candidates[index] = (profile, declarations)
    return candidates


def check(cases, directory):
    candidates = candidate_terms(cases, directory)
    witness = directory / "WasmWitness.lean"
    lines = [
        "import Dewdrop.ArtifactCertificate",
        "import Dewdrop.AxiomAudit",
        "namespace Dewdrop.ArtifactWitness",
        "open Dewdrop.ScalarSource Dewdrop.ScalarSourceText",
        "set_option cbv.warning false",
        "set_option maxRecDepth 16000",
        "set_option maxHeartbeats 3000000",
        "set_option cbv.maxSteps 400000",
    ]
    for index, case in enumerate(cases):
        lines.extend([
            f"private def src{index} : ByteArray := {byte_array(case.source)}",
            f"private def wasm{index} : ByteArray := {byte_array(case.wasm)}",
        ])
        if case.accept:
            profile, declarations = candidates[index]
            if profile == "division":
                lines.extend([
                    f"theorem certified{index} : ArtifactCertificate src{index} wasm{index} :=",
                    "  ArtifactCertificate.ofDivision (by first | decide +kernel | cbv)",
                ])
            else:
                certify = "ofFreeDeclarations" if profile == "free" else "ofCheckedDeclarations"
                lines.extend([
                    f"private def declarations{index} : List Declaration := {declarations}",
                    f"theorem certified{index} : ArtifactCertificate src{index} wasm{index} :=",
                    f"  ArtifactCertificate.{certify} declarations{index}",
                    "    (by first | rfl | cbv) (by decide +kernel) (by first | decide +kernel | cbv)",
                ])
        expected = "true" if case.accept else "false"
        message = json.dumps(f"unexpected validator result for {case.description}", ensure_ascii=False)
        lines.extend([
            "#eval (show IO Unit from do",
            f"  if Artifact.accepts src{index} wasm{index} != {expected} then",
            f"    throw <| IO.userError {message})",
        ])
    lines.extend(["end Dewdrop.ArtifactWitness", "#audit_dewdrop_proofs Dewdrop.ArtifactWitness"])
    witness.write_text("\n".join(lines) + "\n")
    lean = subprocess.run(["lake", "env", "lean", "-DwarningAsError=true", witness],
                          cwd=ROOT / "proofs")
    if lean.returncode:
        raise SystemExit(lean.returncode)
    for case in cases:
        result = "kernel-certified" if case.accept else "rejected by compiled validator"
        print(f"{case.description}: {result}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--source", type=Path, help="Check this source in place of the proof fixtures")
    parser.add_argument("--wasm", type=Path, help="Check an existing artifact for --source")
    args = parser.parse_args()
    if args.wasm and not args.source:
        parser.error("--wasm requires --source")
    compiler = args.compiler.resolve()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build, prefix="lean-wasm-") as directory:
        work = Path(directory)
        if args.source:
            source = args.source.read_bytes()
            if args.wasm:
                wasm = args.wasm.read_bytes()
            else:
                probe = work / args.source.name
                probe.write_bytes(source)
                wasm = compile_source(compiler, probe)
            cases = [Case(args.source.name, source, wasm)]
        else:
            cases = fixture_cases(compiler, work)
        check(cases, work)


if __name__ == "__main__":
    main()
