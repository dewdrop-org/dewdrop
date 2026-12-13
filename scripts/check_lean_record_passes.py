#!/usr/bin/env python3
"""Replay the production overwritten-store and region-extent passes on packed tapes."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import struct
import subprocess
import tempfile

from lean_compiler_trace import build_word_trace_compiler
from self_host_matrix import SELF_HOST_NATIVE_TARGETS, native_host_arch, native_host_os


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "proofs"
OVERWRITE = 0x44574F53
REGION = 0x44575247
TARGET = "wasm32-unknown"
PASS_CALL = "        drop_overwritten_stores(tape);"
EXTENT_CALL = "                let extent = observed_region_extent(tape, at, result);"

TRACE = """
extern "rt" {
    fn overwrite_probe_word(word: U32) -> U32 = "dh_overwrite_probe_word";
}

fn record_probe(tape: Words, kind: U32, first: U32, second: U32, third: U32) -> Unit {
    overwrite_probe_word(kind);
    overwrite_probe_word(first);
    overwrite_probe_word(second);
    overwrite_probe_word(third);
    overwrite_probe_word(tape.length);
    var index = 0u32;
    while index < tape.length {
        overwrite_probe_word(tape[index]);
        index = index + 1;
    }
    var row = 7u32;
    while row < tape.length {
        overwrite_probe_word(cached_link_mask(tape[row]));
        row = row + 7;
    }
}
"""

@dataclass(frozen=True)
class PackedTape:
    tape: tuple[int, ...]
    masks: tuple[int, ...]


@dataclass(frozen=True)
class OverwriteSnapshot:
    phase: int
    caller: int
    packed: PackedTape


@dataclass(frozen=True)
class RegionSnapshot:
    copy: int
    function_result: int
    extent: int
    packed: PackedTape


def build_instrumented(work, compiler, arch, clang):
    records = work / "records.dew"
    original = (ROOT / "self_host" / "10_frontend" / records.name).read_text(encoding="utf-8")
    if original.count(PASS_CALL) != 1 or original.count(EXTENT_CALL) != 1:
        raise ValueError("expected a single production call site for each record pass")
    invocation = (
        f"        record_probe(tape, {OVERWRITE}u32, 0, caller, 0);\n"
        f"{PASS_CALL}\n"
        f"        record_probe(tape, {OVERWRITE}u32, 1, caller, 0);"
    )
    extent = (
        f"{EXTENT_CALL}\n"
        f"                record_probe(tape, {REGION}u32, at, result, extent);"
    )
    source = original.replace(PASS_CALL, invocation).replace(EXTENT_CALL, extent)
    records.write_text(source + TRACE, encoding="utf-8")

    return build_word_trace_compiler(work, compiler, arch, clang, records, "dh_overwrite_probe_word")


def snapshots(raw):
    offset = 0
    while offset < len(raw):
        if len(raw) - offset < 20:
            raise ValueError("truncated record trace header")
        kind, first, second, third, count = struct.unpack_from("<5I", raw, offset)
        offset += 20
        if count < 7 or count % 7 != 0:
            raise ValueError("invalid packed tape length in record trace")
        mask_count = count // 7 - 1
        end = offset + 4 * (count + mask_count)
        if end > len(raw):
            raise ValueError("truncated record tape or operand masks")
        words = struct.unpack_from(f"<{count + mask_count}I", raw, offset)
        packed = PackedTape(words[:count], words[count:])
        if kind == OVERWRITE and first in (0, 1) and second > 0 and third == 0:
            yield OverwriteSnapshot(first, second, packed)
        elif kind == REGION and 0 < first < count and first % 7 == 0 and words[first] == 47:
            yield RegionSnapshot(first, second, third, packed)
        else:
            raise ValueError("invalid record trace header")
        offset = end


def capture(compiler, instrumented, source):
    options = ["--target", TARGET, source]
    ordinary = subprocess.check_output([compiler, *options], cwd=ROOT, timeout=60)
    traced = subprocess.run(
        [instrumented, *options], cwd=ROOT, capture_output=True, timeout=60,
    )
    if traced.returncode != 0:
        raise ValueError(f"instrumented compile failed for {source.name}: {traced.stderr!r}")
    if traced.stdout != ordinary or not ordinary.startswith(b"\x00asm"):
        raise ValueError(f"portable artifact differs from normal compiler for {source.name}")
    pairs, regions = [], []
    before = None
    for snapshot in snapshots(traced.stderr):
        if isinstance(snapshot, RegionSnapshot) and before is None:
            regions.append(snapshot)
        elif isinstance(snapshot, OverwriteSnapshot) and snapshot.phase == 0 and before is None:
            before = snapshot
        elif (isinstance(snapshot, OverwriteSnapshot) and snapshot.phase == 1 and before is not None
              and before.caller == snapshot.caller
              and len(before.packed.tape) == len(snapshot.packed.tape)):
            pairs.append((before.packed, snapshot.packed))
            before = None
        else:
            raise ValueError(f"unpaired or resized overwritten-store traces for {source.name}")
    if before is not None or not (pairs or regions):
        raise ValueError(f"expected complete record traces for {source.name}")
    return ordinary, pairs, regions


def changes(before, after):
    removed = []
    for index, (left, right) in enumerate(zip(before.tape, after.tape, strict=True)):
        if left != right:
            if index < 7 or index % 7 or (left, right) != (12, 27):
                raise ValueError("overwrite pass replaced a word other than a store opcode")
            removed.append(index)
    return removed


def lean_numbers(words):
    return ", ".join(map(str, words))


def tape_witness(name, packed):
    return f"""
private def {name} : Tape := #[{lean_numbers(packed.tape)}]

theorem {name}Masks :
    (List.range {len(packed.masks)}).map (fun row => cachedMask (word {name} ((row + 1) * 7))) =
      [{lean_numbers(packed.masks)}] := by decide +kernel
"""


def branch_witness(index, before, after):
    rows = changes(before, after)
    if len(rows) != 1:
        raise ValueError("expected one branch-guarded store removal")
    store = rows[0]
    tape = before.tape
    branch = next((pc for pc in range(store + 7, len(tape), 7) if tape[pc] == 22), None)
    if branch is None:
        raise ValueError("removed branch-fixture store has no following branch")
    yes, no = tape[branch + 2] + 7, tape[branch + 6] + 7
    return f"""
private def branchProjection{index} := decode before{index} cachedMask {tape[store + 1]} {tape[store + 6]}

theorem branchDecision{index} :
    eligible before{index} {store} = true ∧
    (List.range {(branch - store) // 7 - 1}).all (fun i =>
      let pc := {store} + (i + 1) * 7
      decide (branchProjection{index} pc = .independent (pc + 7) ∨ branchProjection{index} pc = .nop)) = true ∧
    branchProjection{index} {branch} = .branch {yes} {no} ∧
    check branchProjection{index} (before{index}.size / 7) 5 {yes} = true ∧
    check branchProjection{index} (before{index}.size / 7) 5 {no} = true := by decide +kernel
"""


def read_witness(index, before, after):
    tape = before.tape
    for row in range(7, len(tape) - 7, 7):
        read = row + 7
        if (tape[row] == after.tape[row] == 12 and tape[read] in (13, 53)
                and tape[row + 1] == tape[read + 1] and tape[row + 6] == tape[read + 2]):
            return f"""
theorem interveningRead{index} :
    word before{index} {row} = 12 ∧ word after{index} {row} = 12 ∧
    word before{index} {read} = {tape[read]} ∧ word after{index} {read} = {tape[read]} ∧
    decode before{index} cachedMask {tape[row + 1]} {tape[row + 6]} {read} = .stop ∧
    eligible before{index} {row} = false ∧
    eligible (before{index}.setIfInBounds {read} 27) {row} = true := by decide +kernel
"""
    raise ValueError("read fixture lacks a retained store immediately followed by a same-slot load")


def extent_kind(region):
    original = region.packed.tape[region.copy + 6]
    if original >> 18 == 0:
        raise ValueError("original record region is empty")
    if region.extent == 0:
        return "empty"
    if region.extent == original:
        return "full"
    if 0 < region.extent >> 18 < original >> 18:
        return "narrowed"
    raise ValueError("production region descriptor changed without narrowing")


def extent_witness(index, region):
    kind = extent_kind(region)
    tape = f"region{index}"
    replay = f"RegionObservation.packedExtent {tape} {region.copy} {region.function_result}"
    original = f"word {tape} {region.copy + 6}"
    if kind == "empty":
        condition = f"{replay} = 0"
    elif kind == "full":
        condition = f"({replay}).toNat = {original}"
    else:
        width = f"({replay}).toNat / 262144"
        condition = f"0 < {width} ∧ {width} < ({original}) / 262144"
    return tape_witness(tape, region.packed) + f"""
theorem extentReplay{index} :
    word {tape} {region.copy} = 47 ∧ {replay} = {region.extent} := by decide +kernel

theorem extent{kind.capitalize()}{index} :
    0 < ({original}) / 262144 ∧ {condition} := by decide +kernel
"""


def witness(named_pairs, regions):
    parts = ["""import Dewdrop.RecordOverwrite
import Dewdrop.RegionObservation
import Dewdrop.AxiomAudit

namespace Dewdrop.RecordPassWitness
open RecordOverwrite ScopeFacts
set_option maxRecDepth 8192
set_option maxHeartbeats 2000000
"""]
    for index, (name, before, after) in enumerate(named_pairs):
        parts.append(tape_witness(f"before{index}", before))
        parts.append(tape_witness(f"after{index}", after))
        parts.append(f"""
theorem replay{index} : packedPass before{index} = after{index} := by decide +kernel
""")
        for row in changes(before, after):
            parts.append(f"""
theorem removed{index}_{row} :
    word before{index} {row} = 12 ∧ word after{index} {row} = 27 := by decide +kernel
""")
        if name == "overwrite-branch":
            parts.append(branch_witness(index, before, after))
        elif name == "overwrite-read":
            parts.append(read_witness(index, before, after))
    for index, region in enumerate(regions):
        parts.append(extent_witness(index, region))
    parts.append("""
end Dewdrop.RecordPassWitness

#audit_dewdrop_proofs Dewdrop.RecordPassWitness
""")
    return "".join(parts)


def verify(compiler, work, arch, clang):
    instrumented = build_instrumented(work, compiler, arch, clang)
    named_pairs, regions = [], []
    for name in ("overwrite-branch", "overwrite-read", "overwrite-regions"):
        artifact, pairs, extent_calls = capture(compiler, instrumented, FIXTURES / f"{name}.dew")
        count = sum(len(changes(before, after)) for before, after in pairs)
        if name in ("overwrite-branch", "overwrite-read") and count == 0:
            raise ValueError(f"the production pass erased no stores in {name}")
        print(f"{name}: {len(artifact)} identical Wasm bytes, {len(pairs)} trace pairs, {count} stores removed",
              flush=True)
        if extent_calls:
            totals = {kind: 0 for kind in ("empty", "narrowed", "full")}
            for region in extent_calls:
                totals[extent_kind(region)] += 1
            print("  region extents: " + ", ".join(f"{count} {kind}" for kind, count in totals.items()),
                  flush=True)
        if name == "overwrite-regions" and {extent_kind(region) for region in extent_calls} != {
            "empty", "narrowed", "full"
        }:
            raise ValueError("the region fixture must remove, narrow, and retain actual copies")
        named_pairs.extend((name, before, after) for before, after in pairs)
        regions.extend(extent_calls)

    proof = work / "RecordPassWitness.lean"
    proof.write_text(witness(named_pairs, regions), encoding="utf-8")
    subprocess.run(
        ["lake", "env", "lean", "-DwarningAsError=true", proof], cwd=ROOT / "proofs",
        check=True, timeout=120,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--clang", default="clang")
    args = parser.parse_args()
    arch = native_host_arch()
    if native_host_os() != "linux" or arch not in SELF_HOST_NATIVE_TARGETS:
        parser.error("the isolated record pass probe requires a supported native Linux host")
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(dir=build, prefix="lean-record-passes-") as directory:
            verify(args.compiler.resolve(), Path(directory), arch, args.clang)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
