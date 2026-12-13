#!/usr/bin/env python3
"""Check the actual recursion graph and verdict before native code emission."""

import argparse
from pathlib import Path
import struct
import subprocess
import tempfile

from check_name_resolution import replace_once
from lean_compiler_trace import build_word_trace_compiler
from self_host_matrix import SELF_HOST_NATIVE_TARGETS, native_host_arch, native_host_os


ROOT = Path(__file__).resolve().parents[1]
VALIDATE = "    let recursion_error = verify_recursion(module);"
TRACE = """
extern "rt" {
    fn graph_probe_word(word: U32) -> U32 = "dh_graph_probe_word";
}

fn graph_probe(module: Words) -> Unit {
    graph_probe_word(0x44475246u32);
    graph_probe_word(module.length);
    var index = 0u32;
    while index < module.length {
        graph_probe_word(module[index]);
        index = index + 1;
    }
}
"""
CASES = {
    "known-targets": False, "late-cycle": True, "cutpoint": False, "separate-signatures": False,
    "known-cycle": True, "merged-cycle": True, "guarded-cycle": True, "generic": False,
}


def project(words):
    """Propose the root and edge lists for the kernel to check."""

    def read(index):
        if not 0 <= index < len(words):
            raise ValueError(f"graph read outside module at {index}")
        return words[index]

    stop = read(0)
    info = stop + read(1)
    if stop < 2 or (stop - 2) % 23 or stop > len(words):
        raise ValueError("invalid declaration range")
    roots = [r for r in range(2, stop, 23) if read(r + 3) < 2]
    extra = read(info + 11)
    extra_seen = set()
    while extra:
        if extra in extra_seen:
            raise ValueError("repeated specialized routine link")
        extra_seen.add(extra)
        roots.append(extra)
        extra = read(extra + 26)

    pending = list(reversed(roots))
    graph = {}
    while pending:
        row = pending.pop()
        if row in graph:
            continue
        targets = []
        link = read(row + 10)
        seen = set()
        while link:
            if link <= 1 or link in seen:
                raise ValueError("invalid initial recursion edge cursor")
            seen.add(link)
            targets.append(read(link))
            link = read(link + 1)
        graph[row] = targets
        pending.extend(reversed(targets))
    return roots, graph


def witness(words, case, rejected):
    roots, graph = project(words)
    unknown = set(graph).difference(roots)
    if case == "generic" and not any(r >= words[0] for r in roots):
        raise ValueError("missing specialized routine in the production root scan")
    if case in ("late-cycle", "merged-cycle") and not unknown:
        raise ValueError("indirect cycle did not traverse a shared signature node")
    table = "[" + ", ".join(f"({row}, {targets})" for row, targets in graph.items()) + "]"
    memory = ",\n  ".join(", ".join(map(str, words[i:i + 32])) for i in range(0, len(words), 32))
    observed = "true" if rejected else "false"
    result = """
theorem wholeTable : Acyclic (tableCalls table) := by
  apply checked_table_acyclic (roots := roots)
    (fuel := traversalBound (tableCalls table) vertices roots)
  · decide +kernel
  · decide +kernel
""" if not rejected else """
theorem hasCycle : ∃ r, CycleAt (tableCalls table) r := by
  have verdict := observedVerdict
  cases observed : run (tableCalls table) (traversalBound (tableCalls table) vertices roots)
      (initial roots) with
  | none => simp [observed, didReject] at verdict
  | some result =>
    cases result with
    | accept => simp [observed, didReject] at verdict
    | reject r => exact ⟨r, run_rejects_cycle (initial_valid _ _) observed⟩
"""
    return f"""import Dewdrop.CallGraphSnapshot
import Dewdrop.AxiomAudit
namespace Dewdrop.GraphWitness
open CallGraph
set_option maxRecDepth 8192
private def raw : Array UInt32 := #[
  {memory}]
private def vertices : List Row := {list(graph)}
private def roots : List Row := {roots}
private def table : List (Row × List Row) := {table}
theorem rootsFromModule : snapshotRoots raw {len(roots)} = some roots := by decide +kernel
theorem edgesFromModule : readTable raw {max(map(len, graph.values()), default=0)} vertices =
    some table := by decide +kernel
private def didReject : Option Verdict → Option Bool
  | some .accept => some false
  | some (.reject _) => some true
  | none => none
theorem observedVerdict : didReject (run (tableCalls table)
    (traversalBound (tableCalls table) vertices roots) (initial roots)) = some {observed} := by decide +kernel
{result}
end Dewdrop.GraphWitness
#audit_dewdrop_proofs Dewdrop.GraphWitness
"""


def check(work, compiler, arch, clang):
    module = work / "module.dew"
    original = (ROOT / "self_host" / "40_driver" / module.name).read_text()
    instrumented = "    graph_probe(module);\n" + VALIDATE + "\n    graph_probe_word(recursion_error);"
    module.write_text(replace_once(original, VALIDATE, instrumented) + TRACE)
    traced = build_word_trace_compiler(work, compiler, arch, clang, module, "dh_graph_probe_word")
    for case, rejected in CASES.items():
        source = ROOT / "fixtures" / "proofs" / f"indirect-{case}.dew"
        options = ["--target", arch, "--os", "linux", "--no-optimize", source]
        original = subprocess.run([compiler, *options], capture_output=True, timeout=60, cwd=ROOT)
        traced_run = subprocess.run([traced, *options], capture_output=True, timeout=60, cwd=ROOT)
        raw = traced_run.stderr
        if len(raw) < 12:
            raise ValueError(f"{case}: missing recursion trace: {raw!r}")
        magic, count = struct.unpack_from("<II", raw)
        end = 8 + count * 4
        if magic != 0x44475246 or end + 4 > len(raw):
            raise ValueError(f"{case}: truncated recursion graph")
        words = struct.unpack_from(f"<{count}I", raw, 8)
        error, = struct.unpack_from("<I", raw, end)
        if (original.returncode != int(rejected) or traced_run.returncode != original.returncode
                or (error != 0) != rejected or original.stderr != raw[end + 4:]
                or original.stdout != traced_run.stdout):
            raise ValueError(f"{case}: traced and ordinary compiler verdict or output mismatch")
        if (rejected and (original.stdout or b"recursive fn" not in original.stderr)
                or not rejected and not original.stdout.startswith(b"\x7fELF")):
            raise ValueError(f"{case}: unexpected compiler output")
        proof = work / "CallGraphWitness.lean"
        proof.write_text(witness(words, case, rejected))
        subprocess.run(["lake", "env", "lean", "-DwarningAsError=true", proof], cwd=ROOT / "proofs",
                       check=True, timeout=120)
        print(f"{case}: replayed {len(words)} packed words and observed {'rejection' if rejected else 'acceptance'}",
              flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--clang", default="clang")
    args = parser.parse_args()
    arch = native_host_arch()
    if native_host_os() != "linux" or arch not in SELF_HOST_NATIVE_TARGETS:
        parser.error("the word-trace gate requires a supported Linux compiler host")
    with tempfile.TemporaryDirectory(dir=ROOT / "build", prefix="graph-replay-") as work:
        check(Path(work), args.compiler.resolve(strict=True), arch, args.clang)


if __name__ == "__main__":
    main()
