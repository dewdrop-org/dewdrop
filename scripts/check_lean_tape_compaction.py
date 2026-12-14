#!/usr/bin/env python3
"""Verify production compaction masks and final-tape row relocations."""

import argparse
from itertools import groupby
from pathlib import Path
import struct
import subprocess
import tempfile

from check_name_resolution import replace_once
from lean_compiler_trace import build_word_trace_compiler
from self_host_matrix import native_host_arch, native_host_os


ROOT = Path(__file__).resolve().parents[1]
SYMBOL = "dh_compaction_word"
MASK_TRACE = 0x44574D4B
# Include the gaps between the scalar, vector, packed-memory, and native-effect families.
OPCODE_COUNT = 613
# Debug kind zero is the header. debug_tape_error accepts kinds 1 through 14 in the body.
DEBUG_KIND_COUNT = 15
TRACE_EXTERN = """
extern "rt" {
    fn compaction_word(word: U32) -> U32 = "dh_compaction_word";
}
"""

TRACE = """
fn trace_compaction(tape: Words, count: U32, result: U32) -> Unit {
    compaction_word(count);
    compaction_word(result);
    var i = 0u32;
    while i < count {
        compaction_word(tape[i]);
        i = i + 1;
    }
}
"""


def mask_trace_source():
    return f"""
fn trace_compaction_masks() -> Unit {{
    compaction_word({MASK_TRACE}u32);
    var op = 0u32;
    while op < {OPCODE_COUNT}u32 {{
        compaction_word(cached_link_mask(op));
        op = op + 1;
    }}
    var kind = 0u32;
    while kind < {DEBUG_KIND_COUNT}u32 {{
        compaction_word(debug_tape_link_mask(kind));
        kind = kind + 1;
    }}
}}
"""


def instrument_source(source, word_writer=None):
    begin = "    row = 7;\n    var dest = 7u32;\n    while row < end {"
    source = replace_once(source, begin,
                          "    trace_compaction_masks();\n    trace_compaction(tape, end, result);\n" + begin)
    no_change = "    if dest == end { return u32_pair(result, end); }"
    source = replace_once(source, no_change, """    if dest == end {
        trace_compaction(tape, end, result);
        trace_compaction(positions, positions.length, 0);
        return u32_pair(result, end);
    }""")
    finish = "    u32_pair(relocate_cached_row(positions, result, end), dest)"
    source = replace_once(source, finish, """    trace_compaction(tape, dest, relocate_cached_row(positions, result, end));
    trace_compaction(positions, positions.length, 0);
""" + finish)
    trace = TRACE + mask_trace_source()
    if word_writer is not None:
        return source + trace.replace("compaction_word(", f"{word_writer}(")
    return source + TRACE_EXTERN + trace


def instrument(directory, compiler, arch, clang):
    path = directory / "module_eval.dew"
    source = (ROOT / "self_host" / "10_frontend" / path.name).read_text()
    path.write_text(instrument_source(source))
    return build_word_trace_compiler(directory, compiler, arch, clang, path, SYMBOL)


def row_literal(row):
    return "⟨" + ",".join(map(str, row)) + "⟩"


def rows_literal(rows):
    return "[\n" + ",\n".join(row_literal(row) for row in rows) + "]"


def read_record(raw, cursor):
    mask_end = cursor + 4 * (1 + OPCODE_COUNT + DEBUG_KIND_COUNT)
    if mask_end > len(raw) or struct.unpack_from("<I", raw, cursor)[0] != MASK_TRACE:
        raise ValueError("missing compaction mask trace")
    masks = struct.unpack_from(f"<{OPCODE_COUNT + DEBUG_KIND_COUNT}I", raw, cursor + 4)
    cursor = mask_end
    blocks = []
    for _ in range(3):
        if cursor + 8 > len(raw):
            raise ValueError("missing compaction block")
        count, result = struct.unpack_from("<2I", raw, cursor)
        cursor += 8
        end = cursor + 4 * count
        if end > len(raw):
            raise ValueError("truncated compaction block")
        blocks.append((result, struct.unpack_from(f"<{count}I", raw, cursor)))
        cursor = end
    return cursor, (masks[:OPCODE_COUNT], masks[OPCODE_COUNT:]), blocks


def records(raw):
    cursor = 0
    while cursor < len(raw):
        cursor, masks, blocks = read_record(raw, cursor)
        yield masks, blocks


def mask_witness(masks):
    cached, debug = masks
    return f"""import Dewdrop.TapeCompaction
import Dewdrop.AxiomAudit
namespace Dewdrop.CompactionMasks
open TapeSpecial (emptyRow scalar)
open TapeCompaction (mask)
set_option maxRecDepth 65536
set_option maxHeartbeats 2000000
private def cached : List Nat := {list(cached)}
private def debug : List Nat := {list(debug)}
-- Production dispatches opcode 16 through the debug-kind function; the
-- ordinary selector's raw fallback for that slot is zero.
theorem cached_agrees : (List.range {OPCODE_COUNT}).map
    (fun op => if op = 16 then 0 else mask (emptyRow op)) = cached := by decide +kernel
theorem debug_agrees : (List.range {DEBUG_KIND_COUNT}).map
    (fun kind => mask (scalar 16 kind 0 0)) = debug := by decide +kernel
end Dewdrop.CompactionMasks
#audit_dewdrop_proofs Dewdrop.CompactionMasks
"""


def compaction_declarations(blocks):
    (result, before), (answer, after), (_, positions) = blocks
    if len(before) % 7 or len(after) % 7 or not 7 <= len(after) <= len(before):
        raise ValueError("invalid compaction extent")
    old = [before[i:i + 7] for i in range(0, len(before), 7)]
    new = [after[i:i + 7] for i in range(0, len(after), 7)]
    # The production table gains a one-past-end slot only when it shrinks.
    if len(after) == len(before):
        if len(positions) != len(old):
            raise ValueError("unexpected identity relocation extent")
        positions = (*positions, len(after))
    if len(positions) != len(old) + 1 or positions[0] or positions[-1] != len(after):
        raise ValueError("invalid position table")
    plan = []
    for pos, group in groupby(enumerate(positions[1:-1], start=1), key=lambda item: item[1]):
        indices = [i for i, _ in group]
        if pos != 7 * (len(plan) + 1):
            raise ValueError("nonconsecutive destination")
        if len(indices) == 1:
            plan.append(f".keep {row_literal(old[indices[0]])}")
        elif len(indices) >= 5:
            plan.append(f".gap {len(indices) - 5}")
        else:
            raise ValueError("a short run was collapsed")
    return f"""private def pieces : Plan := [{','.join(plan)}]
private def old : List Row := {rows_literal(old[1:])}
private def newRows : List Row := {rows_literal(new[1:])}
private def header : Row := {row_literal(old[0])}
theorem greedy_partition : build header {result} old = pieces := by decide +kernel
theorem source_partition : original pieces = old := by
  rw [← greedy_partition, build_source]
theorem pins : (demands header {result} pieces).all (keepsDemand pieces) = true := by decide +kernel
theorem output_agrees : compact pieces = newRows ∧ fixHeader pieces header = {row_literal(new[0])} ∧
    relocate pieces {result} = {answer} := by decide +kernel
theorem positions_agree :
    (List.range {len(old)}).map (fun i => relocate pieces (address i)) =
      {list(positions[1:])} := by decide +kernel
theorem demand_resolves (i : Nat) (r : Row) (used : address i ∈ demands header {result} pieces)
    (sourceRow : old[i]? = some r) :
    relocate pieces (address i) = address (dest pieces i) ∧
      newRows[dest pieces i]? = some (fixRow pieces r) := by
  rw [← source_partition] at sourceRow
  rw [← output_agrees.1]
  exact demand_fetch pins used sourceRow
"""


def witness(blocks):
    return f"""import Dewdrop.TapeCompaction
import Dewdrop.AxiomAudit
namespace Dewdrop.CompactionWitness
open TapeSpecial (Row)
open TapeCompaction
set_option maxRecDepth 65536
set_option maxHeartbeats 2000000
{compaction_declarations(blocks)}
end Dewdrop.CompactionWitness
#audit_dewdrop_proofs Dewdrop.CompactionWitness
"""


def compaction_fixture(directory):
    source = directory / "compacted.dew"
    loops = "\n".join(f"    var i{i} = 0u32; while i{i} < 5u32 {{ i{i} = i{i} + 1; }}" for i in range(8))
    source.write_text(f"export fn shift(x: U8) -> U8 {{\n{loops}\n    x / 8u8\n}}\n")
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--clang", default="clang")
    args = parser.parse_args()
    compiler = args.compiler.resolve(strict=True)
    arch = native_host_arch()
    if native_host_os() != "linux":
        parser.error("compaction tracing requires a Linux compiler host")
    with tempfile.TemporaryDirectory(dir=ROOT / "build", prefix="compact-tape-") as temp:
        directory = Path(temp)
        traced = instrument(directory, compiler, arch, args.clang)
        source = compaction_fixture(directory)
        witnessed_masks = None
        for target in (arch, "wasm32-unknown"):
            flags = [f"--target={target}", source]
            plain = subprocess.run([compiler, *flags], capture_output=True, check=True, timeout=60)
            run = subprocess.run([traced, *flags], capture_output=True, check=True, timeout=60)
            if not plain.stdout or plain.stderr or plain.stdout != run.stdout:
                raise ValueError(f"{target}: trace changed compiler output")
            shrank = False
            for masks, blocks in records(run.stderr):
                if witnessed_masks is None:
                    proof = directory / "CompactionMasks.lean"
                    proof.write_text(mask_witness(masks))
                    subprocess.run(["lake", "env", "lean", "-DwarningAsError=true", proof],
                                   cwd=ROOT / "proofs", check=True, timeout=120)
                    witnessed_masks = masks
                    print(f"checked production masks for {OPCODE_COUNT} opcodes and {DEBUG_KIND_COUNT} debug kinds",
                          flush=True)
                elif masks != witnessed_masks:
                    raise ValueError(f"{target}: inconsistent production mask trace")
                proof = directory / "CompactionWitness.lean"
                proof.write_text(witness(blocks))
                subprocess.run(["lake", "env", "lean", "-DwarningAsError=true", proof],
                               cwd=ROOT / "proofs", check=True, timeout=120)
                old, new = (len(block[1]) // 7 for block in blocks[:2])
                shrank |= new < old
                print(f"{target}: replayed {old} → {new} rows, {len(plain.stdout)} identical artifact bytes",
                      flush=True)
            if not shrank:
                raise ValueError(f"{target}: fixture did not exercise compaction")


if __name__ == "__main__":
    main()
