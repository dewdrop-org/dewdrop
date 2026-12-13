#!/usr/bin/env python3
"""Check production retained-tape bytes against the Lean writer and reader."""

import argparse
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import struct
import subprocess
import tempfile

import check_lean_tape_compaction as compaction
from lean_compiler_trace import build_word_trace_compiler
from self_host_matrix import SELF_HOST_NATIVE_TARGETS, native_host_arch, native_host_os


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "proofs" / "tape-cache.dew"
SAVE = 0x44575453
LOAD = 0x4457544C
PRE_SAVE = 0x44575450
PUBLISH = 0x44575449
PRE_SAVE_HEADER = struct.Struct("<4I")
PUBLISH_HEADER = struct.Struct("<3I")
TRACE_HEADER = struct.Struct("<6I")
CACHE_HEADER = struct.Struct("<3I")
STRIDE = 7
METADATA = frozenset((2, 37, 39, 45, 57, 58, 59))

TRACE = f"""
extern "rt" {{
    fn tape_probe_word(word: U32) -> U32 = "dh_tape_probe_word";
}}

fn tape_probe_words(view: Words, first: U32, count: U32) -> Unit {{
    var offset = 0u32;
    while offset < count {{
        tape_probe_word(view[first + offset]);
        offset = offset + 1;
    }}
}}

fn tape_probe(kind: U32, cache: Words, extent: U64, tape: Words, position: U32, info: U64) -> Unit {{
    let start = u32_low(extent);
    let stop = u32_high(extent);
    let count = u32_high(info);
    tape_probe_word(kind);
    tape_probe_word(start);
    tape_probe_word(stop);
    tape_probe_word(u32_low(info));
    tape_probe_word(position);
    tape_probe_word(count);
    tape_probe_words(cache, start, stop - start);
    tape_probe_words(tape, position, count);
}}

fn save_body_words(cache: Words, tape: Words, result: U32, count: U32) -> U32 {{
    tape_probe_word({PRE_SAVE}u32);
    tape_probe_word(cache.length);
    tape_probe_word(result);
    tape_probe_word(count);
    tape_probe_words(tape, 0, count);
    let start = tape_probe_save(cache, tape, result, count);
    tape_probe({SAVE}u32, cache, u32_pair(start, cache.length), tape, 0, u32_pair(result, count));
    start
}}

fn load_body_extent(cache: Words, start: U32, tape: Words) -> U64 {{
    let position = tape.length;
    let loaded = tape_probe_load(cache, start, tape);
    tape_probe({LOAD}u32, cache, u32_pair(start, u32_high(loaded)), tape, position,
        u32_pair(u32_low(loaded), tape.length - position));
    loaded
}}
"""


@dataclass(frozen=True)
class SaveInput:
    start: int
    result: int
    words: tuple[int, ...]


@dataclass(frozen=True)
class Compacted:
    blocks: list[tuple[int, tuple[int, ...]]]


@dataclass(frozen=True)
class Publication:
    declaration: int
    start: int


@dataclass(frozen=True)
class Entry:
    kind: int
    start: int
    end: int
    result: int
    position: int
    wire: bytes
    words: tuple[int, ...]

    @property
    def rows(self):
        return tuple(self.words[i:i + STRIDE] for i in range(0, len(self.words), STRIDE))

    @property
    def key(self):
        return self.start, self.end, self.wire


@dataclass(frozen=True)
class SaveLoad:
    saved: Entry
    loaded: Entry
    compacted: Compacted | None
    publication: Publication | None

    @property
    def identity(self):
        return self.saved.key, self.saved.words, self.loaded.words


def build_traced(work, compiler, arch, clang):
    table = work / "module_table.dew"
    table_src = (ROOT / "self_host" / "00_schema" / table.name).read_text(encoding="utf-8")
    for original, replacement in (
        ("fn save_body_words(cache: Words, tape: Words, result: U32, count: U32) -> U32 = \"ds_compiler_save_tape\";",
         "fn tape_probe_save(cache: Words, tape: Words, result: U32, count: U32) -> U32 = \"ds_compiler_save_tape\";"),
        ("fn load_body_extent(cache: Words, start: U32, tape: Words) -> U64 = \"ds_compiler_load_tape\";",
         "fn tape_probe_load(cache: Words, start: U32, tape: Words) -> U64 = \"ds_compiler_load_tape\";"),
    ):
        if table_src.count(original) != 1:
            raise ValueError("expected exactly one production tape-cache binding")
        table_src = table_src.replace(original, replacement)
    table.write_text(table_src + TRACE, encoding="utf-8")

    module = work / "module_eval.dew"
    source = (ROOT / "self_host" / "10_frontend" / module.name).read_text(encoding="utf-8")
    published = "        module[row + 11] = save_final_body(module, tape, result_node);"
    if source.count(published) != 2:
        raise ValueError("expected both final-tape publication sites")
    source = source.replace(published, published + f"\n        tape_probe_word({PUBLISH}u32);"
                            "\n        tape_probe_word(row);\n        tape_probe_word(module[row + 11]);")
    source = compaction.instrument_source(source, word_writer="tape_probe_word")
    module.write_text(source, encoding="utf-8")
    return build_word_trace_compiler(work, compiler, arch, clang, [table, module], "dh_tape_probe_word")


def trace_entries(raw):
    offset = 0
    while offset < len(raw):
        if len(raw) - offset < 4:
            raise ValueError("truncated tape-cache trace marker")
        marker, = struct.unpack_from("<I", raw, offset)
        if marker == compaction.MASK_TRACE:
            offset, _, blocks = compaction.read_record(raw, offset)
            yield Compacted(blocks)
            continue
        if marker == PUBLISH:
            if len(raw) - offset < PUBLISH_HEADER.size:
                raise ValueError("truncated tape-cache publication")
            _, declaration, start = PUBLISH_HEADER.unpack_from(raw, offset)
            yield Publication(declaration, start)
            offset += PUBLISH_HEADER.size
            continue
        if marker == PRE_SAVE:
            if len(raw) - offset < PRE_SAVE_HEADER.size:
                raise ValueError("truncated tape-cache save input")
            _, start, result, count = PRE_SAVE_HEADER.unpack_from(raw, offset)
            offset += PRE_SAVE_HEADER.size
            limit = offset + 4 * count
            if not count or count % STRIDE or limit > len(raw):
                raise ValueError("invalid pre-save tape-cache trace")
            yield SaveInput(start, result, struct.unpack_from(f"<{count}I", raw, offset))
            offset = limit
            continue
        if len(raw) - offset < TRACE_HEADER.size:
            raise ValueError("truncated tape-cache trace header")
        kind, start, end, result, position, count = TRACE_HEADER.unpack_from(raw, offset)
        offset += TRACE_HEADER.size
        if kind not in (SAVE, LOAD) or end < start + 3 or not count or count % STRIDE:
            raise ValueError("invalid tape-cache trace header")
        body = offset + 4 * (end - start)
        limit = body + 4 * count
        if limit > len(raw):
            raise ValueError("truncated tape-cache trace payload")
        wire = raw[offset:body]
        saved_result, saved_count, byte_count = CACHE_HEADER.unpack_from(wire)
        if (saved_result, saved_count) != (result, count):
            raise ValueError("production cache header disagrees with retained-body extent")
        if byte_count == 0 or (byte_count + 3) // 4 + 3 != end - start:
            raise ValueError("production cache header disagrees with packed byte extent")
        if any(wire[CACHE_HEADER.size + byte_count:]):
            raise ValueError("nonzero tape-cache padding")
        words = struct.unpack_from(f"<{count}I", raw, body)
        yield Entry(kind, start, end, result, position, wire, words)
        offset = limit


def canonical_rows(entry):
    return tuple((row[0], 0, 0, 0, 0, 0, 0) if i and row[0] in METADATA else row
                 for i, row in enumerate(entry.rows))


def capture(compiler, traced, source, flags, magic):
    command = [*flags, source]
    normal = subprocess.run([compiler, *command], cwd=ROOT, capture_output=True, timeout=60)
    if normal.returncode != 0:
        raise ValueError(f"ordinary compiler failed: {normal.stderr!r}")
    measured = subprocess.run([traced, *command], cwd=ROOT, capture_output=True, timeout=60)
    if measured.returncode != 0:
        raise ValueError(f"instrumented compiler failed: {measured.stderr!r}")
    if not normal.stdout.startswith(magic) or normal.stdout != measured.stdout:
        raise ValueError("instrumented and ordinary compiler artifacts differ")

    saved, published, pairs = {}, {}, []
    pending, compacted, last_save = None, None, None
    for entry in trace_entries(measured.stderr):
        if isinstance(entry, Publication):
            if last_save is None or entry.start != last_save.start:
                raise ValueError("declaration published a different tape-cache start")
            published[last_save.key] = entry
            last_save = None
            continue
        last_save = None
        if isinstance(entry, Compacted):
            if pending is not None or compacted is not None:
                raise ValueError("compaction did not lead to a tape-cache save")
            compacted = entry
            continue
        if isinstance(entry, SaveInput):
            if pending is not None:
                raise ValueError("unpaired save inputs in tape-cache trace")
            if compacted is not None and compacted.blocks[1] != (entry.result, entry.words):
                raise ValueError("tape-cache save did not use the compacted result and rows")
            pending = entry
            continue
        if entry.kind == SAVE:
            if entry.position != 0 or pending != SaveInput(entry.start, entry.result, entry.words):
                raise ValueError("save altered its input or returned a different cache start")
            saved[entry.key] = (entry, compacted)
            published.pop(entry.key, None)
            last_save = entry
            pending = None
            compacted = None
        else:
            if pending is not None or compacted is not None or entry.key not in saved:
                raise ValueError("cache load has no matching save")
            original, reordered = saved[entry.key]
            if entry.rows != canonical_rows(original):
                raise ValueError("cache load disagrees with canonicalized source or saved wire extent")
            pairs.append(SaveLoad(original, entry, reordered, published.get(entry.key)))
    if pending is not None or compacted is not None or not pairs:
        raise ValueError("fixture produced no production tape-cache save/load pairs")
    return normal.stdout, pairs


def lean_list(values):
    return "[" + ", ".join(map(str, values)) + "]"


def lean_rows(rows):
    cells = ("⟨" + ", ".join(map(str, row)) + "⟩" for row in rows)
    return "[\n  " + ",\n  ".join(cells) + "]"


def retained_compaction(pair):
    if pair.compacted is None or pair.publication is None:
        return False
    (result, before), (relocated, after), _ = pair.compacted.blocks
    return (len(after) < len(before) and result != relocated and
            STRIDE <= result < len(before) and STRIDE <= relocated < len(after) and
            result % STRIDE == relocated % STRIDE == 0 and before[result] not in METADATA)


def compaction_witness(pair, index):
    (result, before), (relocated, _), _ = pair.compacted.blocks
    original_index, relocated_index = result // STRIDE - 1, relocated // STRIDE - 1
    row = compaction.row_literal(before[result:result + STRIDE])
    declaration, start = pair.publication.declaration, pair.publication.start
    return f"""
section
open TapeCompaction

{compaction.compaction_declarations(pair.compacted.blocks)}

-- The trace read word {declaration + 11} of the module immediately after publication.
private def publishedStart : Nat := {start}
private def originalDefinition : Row := {row}

theorem compacted_writer_rows : fixHeader pieces header :: compact pieces = input{index} := by
  rw [output_agrees.2.1, output_agrees.1]
  rfl

theorem published_compacted_bytes :
    packRecord publishedStart (relocate pieces {result})
      (fixHeader pieces header :: compact pieces) = some wire{index} := by
  rw [compacted_writer_rows, output_agrees.2.2]
  exact encode_actual_{index}

private def rawMemory : TapeCompactionCopy.Memory := fun word =>
  TapeCompactionCopy.rowWord ((header :: old)[word / 7]?.getD (emptyRow 0)) (word % 7)

private theorem readCapturedRow (i : Nat) :
    TapeCompactionCopy.readRow rawMemory (7 * i) = (header :: old)[i]?.getD (emptyRow 0) := by
  have cell (field : Nat) (bound : field < 7) :
      rawMemory (7 * i + field) =
        TapeCompactionCopy.rowWord ((header :: old)[i]?.getD (emptyRow 0)) field := by
    have index : (7 * i + field) / 7 = i := by omega
    have lane : (7 * i + field) % 7 = field := by omega
    simp only [rawMemory, index, lane]
  simp only [TapeCompactionCopy.readRow, cell 0 (by decide), cell 1 (by decide), cell 2 (by decide),
    cell 3 (by decide), cell 4 (by decide), cell 5 (by decide), cell 6 (by decide)]
  cases (header :: old)[i]?.getD (emptyRow 0)
  rfl

theorem raw_compaction_published_bytes :
    let stored := TapeRetention.finalizeTape rawMemory old.length {result}
    packRecord publishedStart stored.result stored.rows = some wire{index} := by
  have head : TapeCompactionCopy.readRow rawMemory 0 = header := by
    simpa only [Nat.mul_zero, List.getElem?_cons_zero, Option.getD_some] using readCapturedRow 0
  have body : TapeCompactionCopy.readRows rawMemory 0 old.length = old := by
    apply List.ext_getElem
    · simp [TapeCompactionCopy.readRows]
    · intro i _ inside
      simp only [TapeCompactionCopy.readRows, List.getElem_map, List.getElem_range, Nat.zero_add]
      rw [show address i = 7 * (i + 1) by simp [address, Nat.mul_comm], readCapturedRow,
        List.getElem?_cons_succ, List.getElem?_eq_getElem inside, Option.getD_some]
  have enabled : ¬ TapeCompactionEntry.earlyBypass header old := by decide +kernel
  have run : ¬ TapeCompactionEntry.preflight 0 old < 5 := by decide +kernel
  have shrank : address pieces.length ≠ address old.length := by decide +kernel
  have active : TapeCompactionEntry.activePlan header {result} old = some pieces := by
    simp only [TapeCompactionEntry.activePlan, enabled, run, greedy_partition, shrank, ↓reduceIte]
  have encoded := TapeRetention.finalizeTape_packRecord rawMemory old.length {result} publishedStart
  dsimp only at encoded
  rw [head, body, TapeCompactionEntry.execute, active] at encoded
  exact encoded.trans published_compacted_bytes

theorem decoded_relocated_definition :
    (decodeRecord wire{index}).bind (fun (record, _) => record.rows[record.result / 7]?) =
      some (fixRow pieces originalDefinition) := by
  have used : address {original_index} ∈ demands header {result} pieces := by decide +kernel
  have readSource : old[{original_index}]? = some originalDefinition := by decide +kernel
  have destination : dest pieces {original_index} = {relocated_index} := by decide +kernel
  have moved := (demand_resolves {original_index} originalDefinition used readSource).2
  rw [destination] at moved
  have readDecoded : result{index}.rows[result{index}.result / 7]? = newRows[{relocated_index}]? := by
    decide +kernel
  rw [decode_actual_{index}]
  exact readDecoded.trans moved

theorem replay_relocated_definition :
    (packRecord publishedStart (relocate pieces {result}) (fixHeader pieces header :: compact pieces)).bind
      (fun bytes => (decodeRecord bytes).bind (fun (record, _) => record.rows[record.result / 7]?)) =
      some (fixRow pieces originalDefinition) := by
  rw [published_compacted_bytes]
  exact decoded_relocated_definition

end
"""


def witness(pairs, compacted):
    parts = ["""import Dewdrop.TapeRetention
import Dewdrop.AxiomAudit

namespace Dewdrop.TapeCacheWitness
open TapeStream TapeSpecial
set_option maxRecDepth 8192
set_option maxHeartbeats 4000000
"""]
    indices = {}
    for pair in pairs:
        if pair.identity in indices:
            continue
        i = len(indices)
        indices[pair.identity] = i
        before, after = pair.saved, pair.loaded
        _, count, byte_count = CACHE_HEADER.unpack_from(before.wire)
        parts.append(f"""
private def wire{i} : List Nat := {lean_list(before.wire)}

private def input{i} : List Row := {lean_rows(before.rows)}

private def output{i} : List Row := {lean_rows(after.rows)}

private def result{i} : TapeStream.Record := ⟨{after.result}, {count}, {byte_count}, output{i}⟩

theorem encode_actual_{i} : packRecord {before.start} {before.result} input{i} = some wire{i} :=
  by decide +kernel

theorem decode_actual_{i} : decodeRecord wire{i} = some (result{i}, []) := by decide +kernel

theorem normalize_actual_{i} : normalizeRows true input{i} = result{i}.rows := by decide +kernel

theorem extent_actual_{i} : {after.start} + result{i}.cacheWords = {after.end} := by decide +kernel
""")
    parts.append(compaction_witness(compacted, indices[compacted.identity]))
    wire = pairs[0].saved.wire
    result, _, byte_count = CACHE_HEADER.unpack_from(wire)
    invalid_count = CACHE_HEADER.pack(result, 1, byte_count) + wire[CACHE_HEADER.size:]
    truncated = wire[:CACHE_HEADER.size + byte_count - 1]
    parts.append(f"""
theorem invalid_count : decodeRecord {lean_list(invalid_count)} = none := by decide +kernel

theorem truncated_body : decodeRecord {lean_list(truncated)} = none := by decide +kernel

end Dewdrop.TapeCacheWitness

#audit_dewdrop_proofs Dewdrop.TapeCacheWitness
""")
    return "".join(parts)


def verify(compiler, work, arch, clang):
    traced = build_traced(work, compiler, arch, clang)
    modes = (
        ("optimized Wasm", ("--target", "wasm32-unknown"), b"\x00asm"),
        ("debug ELF", ("--target", "x86_64", "--os", "linux", "--no-optimize", "--debug-info=full"), b"\x7fELF"),
    )
    seen = []
    source_bytes = len(FIXTURE.read_bytes())
    for name, flags, magic in modes:
        artifact, pairs = capture(compiler, traced, FIXTURE, flags, magic)
        ops = Counter(row[0] for pair in pairs for row in pair.saved.rows[1:])
        canonicalized = sum(a != b for pair in pairs
                            for a, b in zip(pair.saved.rows, pair.loaded.rows, strict=True))
        spans = sum(row[0] == 16 and 0 <= row[2] < row[3] <= source_bytes
                    for pair in pairs for row in pair.loaded.rows[1:])
        if not {0, 4, 5, 21, 22, 23}.issubset(ops) or not canonicalized:
            raise ValueError(f"fixture no longer exercises mixed rows and canonicalization in {name}")
        if name == "debug ELF" and not spans:
            raise ValueError("fixture no longer retains source spans in the debug tape")
        print(f"{name}: {len(artifact)} identical bytes, {len(pairs)} save/load pairs, "
              f"{sum(ops.values())} body rows, {canonicalized} canonicalized rows, {spans} source spans",
              flush=True)
        seen.extend(pairs)

    source = compaction.compaction_fixture(work)
    artifact, pairs = capture(compiler, traced, source, ("--target", "wasm32-unknown"), b"\x00asm")
    compacted = next((pair for pair in pairs if retained_compaction(pair)), None)
    if compacted is None:
        raise ValueError("fixture did not relocate a result across a published cache record")
    (result, before), (relocated, after), _ = compacted.compacted.blocks
    print(f"compacted Wasm: {len(artifact)} identical bytes, {len(before) // STRIDE} → {len(after) // STRIDE} rows, "
          f"result word {result} → {relocated}, {len(compacted.saved.wire)} cached bytes", flush=True)
    return [*seen, compacted], compacted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--clang", default="clang")
    parser.add_argument("--witness", type=Path, help="keep the generated Lean witness at this path")
    args = parser.parse_args()
    arch = native_host_arch()
    if native_host_os() != "linux" or arch not in SELF_HOST_NATIVE_TARGETS:
        parser.error("the tape-cache trace requires a supported native Linux compiler host")
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lean-tape-cache-", dir=build) as directory:
        work = Path(directory)
        pairs, compacted = verify(args.compiler.resolve(), work, arch, args.clang)
        proof = (args.witness or work / "TapeCacheWitness.lean").resolve()
        proof.write_text(witness(pairs, compacted), encoding="utf-8")
        subprocess.run(["lake", "build", "Dewdrop.TapeRetention", "Dewdrop.AxiomAudit"],
                       cwd=ROOT / "proofs", check=True, timeout=180)
        subprocess.run(["lake", "env", "lean", "-DwarningAsError=true", proof],
                       cwd=ROOT / "proofs", check=True, timeout=120)


if __name__ == "__main__":
    main()
