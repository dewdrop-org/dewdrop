#!/usr/bin/env python3
"""Replay the production recursive return-fact solver from captured module words."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import struct
import subprocess
import tempfile

from lean_compiler_trace import build_word_trace_compiler
from check_name_resolution import replace_once
from self_host_matrix import SELF_HOST_NATIVE_TARGETS, native_host_arch, native_host_os


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "proofs" / "return-facts.dew"
MAGIC = 0x44575246
START = "    if first == 0 { return 0; }\n\n    // Index each equation"
DEQUEUE = "    var next = 0u32;\n    while next < queue.length {\n        let row = queue[next];"
FINISH = """        module[row + 6] = if module[row + 6] == 5 { 2u32 } else { 3u32 };
        equation = module[equation + 1];
    }
    0
}"""
TRACE = """
extern "rt" {
    fn return_probe_word(word: U32) -> U32 = "dh_return_probe_word";
}

fn return_probe_cell(module: Words, row: U32) -> Unit {
    return_probe_word(row);
    return_probe_word(module[row + 6]);
    return_probe_word(module[row + 7]);
    return_probe_word(module[row + 16]);
}

fn return_probe(module: Words, first: U32, phase: U32) -> Unit {
    return_probe_word(0x44575246u32);
    return_probe_word(phase);
    var equation = first;
    while equation != 0 {
        let row = module[equation];
        return_probe_cell(module, row);
        var dependency = module[row + 17];
        while dependency != 0 {
            return_probe_cell(module, module[dependency]);
            dependency = module[dependency + 1];
        }
        return_probe_word(0);
        equation = module[equation + 1];
    }
    return_probe_word(0);
}

fn return_probe_queue(queue: Words) -> Unit {
    return_probe_word(queue.length);
    var index = 0u32;
    while index < queue.length {
        return_probe_word(queue[index]);
        index = index + 1;
    }
}
"""


@dataclass(frozen=True)
class Cell:
    row: int
    tag: int
    bits: int


@dataclass(frozen=True)
class Equation:
    owner: Cell
    callees: tuple[Cell, ...]


def build_traced_compiler(work, compiler, arch, clang):
    records = work / "return_facts.dew"
    original = (ROOT / "self_host" / "20_midend" / records.name).read_text(encoding="utf-8")
    start = START.replace("\n\n", "\n    return_probe(module, first, 0);\n\n")
    seeded = "    return_probe(module, first, 1);\n    return_probe_queue(&queue);\n" + DEQUEUE
    finish = FINISH.replace("    0\n}", "    return_probe(module, first, 2);\n    0\n}")
    source = replace_once(original, START, start)
    source = replace_once(source, DEQUEUE, seeded)
    source = replace_once(source, FINISH, finish)
    records.write_text(source + TRACE, encoding="utf-8")

    return build_word_trace_compiler(work, compiler, arch, clang, records, "dh_return_probe_word")


def read_trace(raw: bytes) -> tuple[dict[int, list[Equation]], list[int]]:
    if len(raw) % 4:
        raise ValueError("truncated return-fact trace word")
    words = iter(word for word, in struct.iter_unpack("<I", raw))
    traces = {}
    queue = []

    def cell(row):
        tag, low, high = next(words), next(words), next(words)
        return Cell(row, tag, low | (high << 32))

    try:
        for magic in words:
            phase = next(words)
            if magic != MAGIC or phase not in (0, 1, 2) or phase in traces:
                raise ValueError("invalid return-fact trace header")
            equations = []
            while row := next(words):
                owner = cell(row)
                callees = []
                while callee := next(words):
                    callees.append(cell(callee))
                equations.append(Equation(owner, tuple(callees)))
            traces[phase] = equations
            if phase == 1:
                length = next(words)
                for _ in range(length):
                    queue.append(next(words))
    except StopIteration as error:
        raise ValueError("truncated return-fact trace") from error
    if list(traces) != [0, 1, 2] or not traces[0]:
        raise ValueError("expected input, seeded, and published traces from the real solver")
    return traces, queue


def graph(equations):
    result = {}
    for equation in equations:
        row = equation.owner.row
        if row in result:
            raise ValueError(f"duplicate return equation row {row}")
        result[row] = [cell.row for cell in equation.callees]
    return result


def cells(equations):
    result = {}
    for equation in equations:
        for cell in (equation.owner, *equation.callees):
            if cell != result.setdefault(cell.row, cell):
                raise ValueError(f"inconsistent captured facts for row {cell.row}")
    return result


def witness(before, seeded, after, queue):
    deps = graph(before)
    for phase in (seeded, after):
        observed = graph(phase)
        if deps != observed or list(deps) != list(observed):
            raise ValueError("the solver changed its equation graph")
    prior, initial, final = cells(before), cells(seeded), cells(after)
    for row in deps:
        if prior[row].tag not in (3, 4, 5) or initial[row].tag not in (3, 4, 5) or final[row].tag not in (2, 3):
            raise ValueError(f"invalid provisional or published tag at row {row}")
    for row in prior.keys() - deps.keys():
        if prior[row] != initial[row] or prior[row] != final[row]:
            raise ValueError(f"the solver changed non-equation row {row}")

    cycles = {(caller, callee) for caller, callees in deps.items() for callee in callees
              if caller != callee and caller in deps.get(callee, [])}
    agreements = [(a, b) for a, b in cycles if prior[a].tag == 4 and final[a].tag == final[b].tag == 2
                  and final[a].bits == final[b].bits]
    conflicts = [(a, b) for a, b in cycles if prior[a].tag == prior[b].tag == 5
                 and prior[a].bits != prior[b].bits and final[a].tag == final[b].tag == 3]
    if not agreements or not conflicts:
        raise ValueError(f"fixture lacked agreeing and conflicting recursive equations: {before!r} -> {after!r}")
    print("Recursive exact propagation and conflicting seeds both observed.", flush=True)

    def list_term(values):
        return "[" + ", ".join(map(str, values)) + "]"

    def cell_term(cell):
        return f"⟨{cell.tag}, {cell.bits}⟩"

    cells_body = "\n".join(f"  | {row} => {cell_term(cell)}" for row, cell in prior.items())
    deps_body = "\n".join(f"  | {row} => {list_term(callees)}" for row, callees in deps.items())
    def facts_term(observed):
        return list_term(f"({cell_term(observed[row])} : Cell).fact" for row in deps)
    assertions = []
    for row in deps:
        cell = final[row]
        if cell.tag == 2:
            assertions.append(f"""
theorem row{row}Exact :
    solve rows dependencies seed {row} = .exact {cell.bits} := by decide +kernel

theorem row{row}Returns (bits : UInt64) (value : Returns seed (reverseUsers rows dependencies) {row} bits) :
    bits = {cell.bits} :=
  solve_exact_sound row{row}Exact value
""")
    chosen = agreements[0][0]
    assertions.append(f"""
theorem rejectsChangedExact :
    solve rows dependencies seed {chosen} ≠ .exact {final[chosen].bits ^ 1} := by decide +kernel
""")

    return f"""import Dewdrop.ReturnFacts
import Dewdrop.AxiomAudit

namespace Dewdrop.ReturnFactsWitness
open ReturnFacts
set_option maxRecDepth 8192
set_option maxHeartbeats 2000000

private def before : Nat → Cell
{cells_body}
  | _ => ⟨0, 0⟩

private def dependencies : Edges
{deps_body}
  | _ => []

private def seed : Table := fun row => (before row).fact
private def rows : List Nat := {list_term(deps)}

theorem seededFactsReplay :
    rows.map (seedWork rows dependencies seed).facts = {facts_term(initial)} := by decide +kernel

theorem seededQueueReplay :
    (seedWork rows dependencies seed).pending = {list_term(queue)} := by decide +kernel

theorem publicationReplay :
    rows.map (solve rows dependencies seed) = {facts_term(final)} := by decide +kernel

{''.join(assertions)}
end Dewdrop.ReturnFactsWitness

#audit_dewdrop_proofs Dewdrop.ReturnFactsWitness
"""


def check(work, compiler, arch, clang):
    traced = build_traced_compiler(work, compiler, arch, clang)
    flags = ["--target", "wasm32-unknown", FIXTURE]
    ordinary = subprocess.check_output([compiler, *flags], cwd=ROOT, timeout=60)
    captured = subprocess.run([traced, *flags], cwd=ROOT, timeout=60, capture_output=True)
    if captured.returncode != 0:
        raise ValueError(f"instrumented compile failed: {captured.stderr!r}")
    if captured.stdout != ordinary or not ordinary.startswith(b"\x00asm"):
        raise ValueError("instrumented compiler changed the portable artifact")
    snapshots, queue = read_trace(captured.stderr)
    proof = work / "ReturnFactsWitness.lean"
    proof.write_text(witness(snapshots[0], snapshots[1], snapshots[2], queue), encoding="utf-8")
    subprocess.run(
        ["lake", "env", "lean", "-DwarningAsError=true", proof],
        cwd=ROOT / "proofs", check=True, timeout=120,
    )
    print(f"{len(snapshots[0])} return equations replayed, {len(ordinary)} byte-identical Wasm bytes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--clang", default="clang")
    args = parser.parse_args()
    arch = native_host_arch()
    if native_host_os() != "linux" or arch not in SELF_HOST_NATIVE_TARGETS:
        parser.error("the isolated return-fact probe requires a supported native Linux host")
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(dir=build, prefix="lean-return-facts-") as directory:
            check(Path(directory), args.compiler.resolve(), arch, args.clang)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
