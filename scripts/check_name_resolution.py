#!/usr/bin/env python3
"""Exercise self-hosted name lookup with controlled collisions."""

import argparse
from dataclasses import dataclass
from itertools import product
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from self_host_matrix import SELF_HOST_NATIVE_TARGETS, native_host_arch, native_host_os, source_files


ROOT = Path(__file__).resolve().parents[1]
TIMEOUT = 60


def fnv64(spelling):
    value = 14695981039346656037
    for byte in spelling.encode("ascii"):
        value = ((value ^ byte) * 1099511628211) & ((1 << 64) - 1)
    return value


SHORT_KEY = int.from_bytes(b"probeKey", "little")
KEYWORD_COLLISIONS = "\n".join(
    f"const RESOLUTION_KW_{word.upper()}: U64 = {fnv64(word)}u64"
    for word in ("var", "guard", "if", "true")
)

# The 64-bit overrides share a low word, and only the "equal" family shares
# all 64 bits. The 32-bit overrides exercise the record and enum tables'
# folded bucket index, with either equal or distinct hashes in that bucket.
# A 64-bit probe result of zero delegates to the real FNV implementation.
HASH_OVERRIDE = f"""
{KEYWORD_COLLISIONS}
const RESOLUTION_SHORT_KEY_LO: U32 = {SHORT_KEY & 0xFFFFFFFF}u32
const RESOLUTION_SHORT_KEY_HI: U32 = {SHORT_KEY >> 32}u32
const RESOLUTION_PACKED_IF: U64 = {int.from_bytes(b"if", "little")}u64
""" + """
fn resolution_probe_hash(first: U32, stop: U32) -> U64 {
    if first >= stop { return 0u64; }
    if host_name_starts(first, stop, "probe_equal_") { return u32_pair(3235823170u32, 1); }
    if stop - first > 13 && host_name_starts(first, stop, "probe_bucket_") {
        return u32_pair(3235823170u32, source_byte(first + 13));
    }
    if stop - first == 9 && host_name_starts(first, stop, "probeKey") {
        // Two long names have the same fingerprint after setting bit 63.
        // Before tagging, one fingerprint is the exact eight-byte short key.
        let tag = if source_byte(first + 8) == 66 { 2147483648u32 } else { 0u32 };
        return u32_pair(RESOLUTION_SHORT_KEY_LO, RESOLUTION_SHORT_KEY_HI | tag);
    }
    if stop - first == 9 && host_name_starts(first, stop, "ifValueXX") {
        return RESOLUTION_PACKED_IF;
    }
    if stop - first == 3 && host_name_starts(first, stop, "vAr") { return RESOLUTION_KW_VAR; }
    if stop - first == 5 && host_name_starts(first, stop, "gUard") { return RESOLUTION_KW_GUARD; }
    if host_name_starts(first, stop, "probe_keyword_if") { return RESOLUTION_KW_IF; }
    if host_name_starts(first, stop, "probe_keyword_guard") { return RESOLUTION_KW_GUARD; }
    if host_name_starts(first, stop, "probe_keyword_true") { return RESOLUTION_KW_TRUE; }
    0u64
}

fn source_name_hash64(first: U32, stop: U32) -> U64 {
    let forced = resolution_probe_hash(first, stop);
    if forced != 0 { forced } else { resolution_real_name_hash64(first, stop) }
}

fn source_name_hash(first: U32, stop: U32) -> U32 {
    if host_name_starts(first, stop, "probe_equal_") ||
       host_name_starts(first, stop, "Probe_equal_") { return 3235823170u32; }
    if stop - first > 13 && (host_name_starts(first, stop, "probe_bucket_") ||
                            host_name_starts(first, stop, "Probe_bucket_")) {
        // The repeated word cancels in the low bits of h ^ (h >> 16).
        let discriminator = source_byte(first + 13);
        return 3235823170u32 ^ ((discriminator << 16) | discriminator);
    }
    resolution_real_name_hash(first, stop)
}
"""

# Use these same artificial hashes for the simple quoted names in the raw
# platform tests. The production quoted-symbol lookup still decodes its input
# and checks it against the real declaration spans.
RAW_HASH_OVERRIDE = """
    if source_byte(first) == 34 && stop - first > 2 {
        let forced = resolution_probe_hash(first + 1, stop - 1);
        if forced != 0 { return forced; }
    }
"""

INSTANCE_HASH = 0xFFFFFFFE
INSTANCE_HASH_OVERRIDE = f"""
fn type_instance_hash(template: U32, arguments: Words) -> U32 {{
    if arguments.length != 0 {{ return {INSTANCE_HASH}u32; }}
    resolution_real_type_instance_hash(template, arguments)
}}
"""

# Only the isolated compiler's --dump-ir path reads out the final table.
# Read the same metadata and argument words that type_instance_slot uses.
INSTANCE_TABLE_REPORT = """
fn resolution_dump_instance_table(module: Words) -> Unit {
    let info = module_info(module);
    let first = module[info + 8];
    let capacity = module[info + 9];
    ir_text(";; resolution.instance.table "); ir_u32(capacity);
    ir_byte(32); ir_u32(module[info + 10]); ir_byte(10);
    var slot = 0u32;
    while slot < capacity {
        let row = module[first + slot];
        if row != 0 {
            let metadata = specialization_metadata(module, row);
            let arguments = module[metadata];
            let template = module[metadata + 1];
            let arity = module[template + 22];
            ir_text(";; resolution.instance.row "); ir_u32(slot);
            ir_byte(32); ir_u32(row);
            ir_byte(32); ir_source_name(module[template], module[template + 1]);
            ir_byte(32); ir_u32(template);
            ir_byte(32); ir_u32(module[metadata + 2]);
            ir_byte(32); ir_u32(arity);
            var i = 0u32;
            while i < arity {
                ir_byte(32); ir_u32(module[arguments + i]);
                i = i + 1;
            }
            ir_byte(10);
        }
        slot = slot + 1;
    }
}
"""

BUCKET_CASE = """fn probe_bucket_alpha() -> U32 { 7u32 }
fn probe_bucket_bravo() -> U32 { 11u32 }
fn locals(probe_bucket_alpha: U32, probe_bucket_bravo: U32) -> U32 {
    probe_bucket_alpha * 3u32 + probe_bucket_bravo
}
pub fn main() -> U32 {
    probe_bucket_alpha() * 10u32 + probe_bucket_bravo() + locals(4u32, 6u32)
}
"""

EQUAL_CASE = """fn probe_equal_alpha() -> U32 { 3u32 }
fn probe_equal_bravo() -> U32 { 8u32 }
fn locals(probe_equal_alpha: U32, probe_equal_bravo: U32) -> U32 {
    let inner = if probe_equal_alpha == 3u32 {
        let probe_equal_alpha = 11u32
        let probe_equal_bravo = 5u32
        probe_equal_alpha * 2u32 + probe_equal_bravo * 3u32
    } else { 0u32 }
    probe_equal_alpha + probe_equal_bravo * 2u32 + inner
}
pub fn main() -> U32 {
    probe_equal_alpha() * 10u32 + probe_equal_bravo() + locals(3u32, 7u32)
}
"""

KEYWORD_CASE = """fn probe_keyword_true() -> U32 { 6u32 }
fn probe_keyword_if(value: U32) -> U32 { value + 4u32 }
fn probe_keyword_guard(value: U32) -> U32 { value * 3u32 }
pub fn main() -> U32 {
    probe_keyword_guard(probe_keyword_if(probe_keyword_true()))
}
"""

# These two names fall inside block_items' first-token length range (2–8).
# The assignment starts with the VAR hash, and the call with the GUARD hash.
SHORT_KEYWORD_CASE = """fn gUard(value: U32) -> U32 { value * 3u32 }
pub fn main() -> U32 {
    var vAr = 2u32
    vAr = vAr + 5u32
    gUard(vAr)
}
"""

KEYWORD_PREFIX_CASE = """fn contInue(value: U32) -> U32 { value * 2u32 }
fn continueX(value: U32) -> U32 { value + 4u32 }
fn ifValueXX(value: U32) -> U32 { value }
pub fn main() -> U32 {
    var index = 0u32
    var total = 0u32
    while index < 3u32 {
        index = index + 1u32
        if index == 2u32 { continue; }
        total = total + ifValueXX(continueX(contInue(index)))
    }
    total
}
"""

TAGGED_KEY_CASE = """fn score(probeKey: U32, probeKeyA: U32, probeKeyB: U32) -> U32 {
    probeKey + 3u32 * probeKeyA + 5u32 * probeKeyB
}
pub fn main() -> U32 { score(7u32, 11u32, 13u32) }
"""

RECORD_CASE = """struct Fields {
    mut probe_equal_alpha: U32; probe_equal_bravo: U32;
    probe_bucket_alpha: U32; mut probe_bucket_bravo: U32;
}
fn field_score(value: Fields) -> U32 {
    value.probe_equal_alpha = value.probe_equal_bravo + 1u32;
    value.probe_bucket_bravo = value.probe_bucket_alpha + 2u32;
    value.probe_equal_alpha + 2u32 * value.probe_equal_bravo +
        3u32 * value.probe_bucket_alpha + 4u32 * value.probe_bucket_bravo
}
pub fn main() -> U32 {
    field_score(Fields::{
        probe_bucket_bravo: 10u32; probe_equal_bravo: 5u32;
        probe_bucket_alpha: 7u32; probe_equal_alpha: 2u32;
    })
}
"""

ENUM_CASE = """enum Choice {
    Probe_equal_alpha(U32); Probe_equal_bravo(U32);
    Probe_bucket_alpha(U32); Probe_bucket_bravo(U32);
}
fn variant_score(value: Choice) -> U32 {
    match value {
        Probe_equal_bravo(n) => n * 2u32;
        Probe_bucket_bravo(n) => n * 4u32;
        Probe_equal_alpha(n) => n;
        Probe_bucket_alpha(n) => n * 3u32;
    }
}
pub fn main() -> U32 {
    variant_score(Choice::Probe_equal_alpha(2u32)) +
        variant_score(Choice::Probe_equal_bravo(3u32)) +
        variant_score(Choice::Probe_bucket_alpha(5u32)) +
        variant_score(Choice::Probe_bucket_bravo(7u32))
}
"""

REJECT_CASES = {
    "missing-global-equal-hash": (
        """freestanding;
fn probe_equal_alpha() -> U32 { 1u32 }
pub fn main() -> U32 { probe_equal_delta() }
""",
        b"`probe_equal_delta` is not defined",
    ),
    "missing-local-equal-hash": (
        """freestanding;
fn sample(probe_equal_alpha: U32) -> U32 { probe_equal_delta }
pub fn main() -> U32 { sample(1u32) }
""",
        b"`probe_equal_delta` is not defined",
    ),
    "missing-global-same-bucket": (
        """freestanding;
fn probe_bucket_alpha() -> U32 { 1u32 }
pub fn main() -> U32 { probe_bucket_delta() }
""",
        b"`probe_bucket_delta` is not defined",
    ),
    "missing-local-same-bucket": (
        """freestanding;
fn sample(probe_bucket_alpha: U32) -> U32 { probe_bucket_delta }
pub fn main() -> U32 { sample(1u32) }
""",
        b"`probe_bucket_delta` is not defined",
    ),
    "missing-local-tagged-hash": (
        """freestanding;
fn sample(probeKeyA: U32, probeKeyB: U32) -> U32 { probeKeyC }
pub fn main() -> U32 { sample(1u32, 2u32) }
""",
        b"`probeKeyC` is not defined",
    ),
    "missing-local-singleton-tagged-hash": (
        """freestanding;
fn sample(probeKeyA: U32) -> U32 { probeKeyC }
pub fn main() -> U32 { sample(1u32) }
""",
        b"`probeKeyC` is not defined",
    ),
    "missing-keyword-hash": (
        """freestanding;
pub fn main() -> U32 { probe_keyword_if }
""",
        b"`probe_keyword_if` is not defined",
    ),
    "duplicate-global": (
        """freestanding;
fn probe_equal_alpha() -> U32 { 1u32 }
fn probe_equal_bravo() -> U32 { 2u32 }
fn probe_equal_alpha() -> U32 { 3u32 }
pub fn main() -> U32 { probe_equal_alpha() }
""",
        b"duplicate declaration `probe_equal_alpha`",
    ),
    "duplicate-parameter": (
        """freestanding;
fn sample(probe_equal_alpha: U32, probe_equal_bravo: U32, probe_equal_alpha: U32) -> U32 { 1u32 }
pub fn main() -> U32 { sample(1u32, 2u32, 3u32) }
""",
        b"unsupported or invalid source",
    ),
    "missing-record-field-equal-hash": (
        """struct Fields { mut probe_equal_alpha: U32; probe_equal_bravo: U32 }
pub fn main() -> U32 {
    let value = Fields::{ probe_equal_alpha: 1u32; probe_equal_bravo: 2u32 };
    value.probe_equal_delta
}
""",
        b"unknown field `probe_equal_delta`",
    ),
    "immutable-record-field-equal-hash": (
        """struct Fields { mut probe_equal_alpha: U32; probe_equal_bravo: U32 }
pub fn main() -> U32 {
    let value = Fields::{ probe_equal_alpha: 1u32; probe_equal_bravo: 2u32 };
    value.probe_equal_bravo = 3u32;
    value.probe_equal_bravo
}
""",
        b"cannot assign to immutable field `probe_equal_bravo`",
    ),
    "duplicate-record-field-equal-hash": (
        """struct Fields { probe_equal_alpha: U32; mut probe_equal_bravo: U32; probe_equal_bravo: U32 }
pub fn main() -> U32 { 1u32 }
""",
        b"unsupported or invalid source",
    ),
    "missing-enum-variant-equal-hash": (
        """enum Choice { Probe_equal_alpha; Probe_equal_bravo }
fn choice() -> Choice { Choice::Probe_equal_delta }
pub fn main() -> U32 { if choice() is Probe_equal_bravo { 2u32 } else { 1u32 } }
""",
        b"unknown variant `Probe_equal_delta`",
    ),
    "duplicate-enum-variant-equal-hash": (
        """enum Choice { Probe_equal_alpha; Probe_equal_bravo; Probe_equal_bravo(U32) }
pub fn main() -> U32 { 1u32 }
""",
        b"unsupported or invalid source",
    ),
}

RAW_SOURCE = """freestanding;
extern "dew.platform" {{ fn platform_call() -> U32 = "{import_name}"; }}
export fn {local_name}() -> U32 {{ 7u32 }}
export fn raw_probe() -> U32 {{ platform_call() }}
"""

TYPE_WORDS = {"U8": 6, "U32": 1, "U64": 3}
GENERIC_CASES = [
    *(("ProbeOne", (ty,)) for ty in TYPE_WORDS),
    *(("ProbeTwin", (ty,)) for ty in TYPE_WORDS),
    *(("ProbeTwo", args) for args in product(TYPE_WORDS, repeat=2)),
    *(("ProbeThree", args) for args in product(("U8", "U64"), repeat=3)),
]


def generic_case():
    lines = [
        "struct ProbeOne<a> { first: a; marker: U32 }",
        "struct ProbeTwin<a> { marker: U32; first: a }",
        "struct ProbeTwo<a, b> { first: a; second: b; marker: U32 }",
        "enum ProbeThree<a, b, c> { Empty; Full { first: a; second: b; third: c; marker: U32 } }",
        "pub fn main() -> U32 {",
    ]
    # Reuse early keys after the table has grown. Values differ per argument
    # and U64 values have a nonzero high word.
    cases = GENERIC_CASES + GENERIC_CASES[:2] + GENERIC_CASES[6:7]
    for index, (template, arguments) in enumerate(cases):
        name = f"value{index}"
        fields = ("first", "second", "third")[:len(arguments)] + ("marker",)
        types = arguments + ("U32",)
        values = []
        for field, ty in enumerate(types):
            base = {"U8": 7, "U32": 513, "U64": 1 << 32}[ty]
            values.append(f"{base + 4 * index + field}{ty.lower()}")
        spelling = f"{template}<{', '.join(arguments)}>"
        initializer = "; ".join(f"{field}: {value}" for field, value in zip(fields, values))
        constructed = "ProbeThree::Full::" if template == "ProbeThree" else ""
        lines.append(f"    let {name}: {spelling} = {constructed}{{ {initializer} }};")
        if template == "ProbeThree":
            comparison = " && ".join(f"{field} == {value}" for field, value in zip(fields, values))
            lines.append(f"    let ok{index} = match {name} {{")
            lines.append(f"        Full {{ {'; '.join(fields)} }} => {comparison};")
            lines.append("        Empty => false;")
            lines.append("    };")
            condition = f"ok{index}"
        else:
            condition = " && ".join(f"{name}.{field} == {value}" for field, value in zip(fields, values))
        lines.append(f"    if !({condition}) {{ return {index + 50}u32; }}")
    return "\n".join(lines + ["    42u32", "}"]) + "\n"


def growth_case():
    # The initial local table has 1024 buckets and grows above 512 live names.
    # An inner binding shadows an outer spelling before growth. Read both
    # early and late bindings, then restore the outer scope.
    bindings = "\n".join(
        f"        let probe_equal_g{index:03} = {index % 31}u32" for index in range(520)
    )
    return f"""fn growth(probe_equal_alpha: U32) -> U32 {{
    let inner = if probe_equal_alpha == 7u32 {{
        let probe_equal_alpha = 11u32
        let probe_bucket_alpha = 2u32
{bindings}
        probe_equal_alpha + probe_bucket_alpha + probe_equal_g000 +
            probe_equal_g513 * 2u32 + probe_equal_g519 * 3u32
    }} else {{ 0u32 }}
    probe_equal_alpha + inner
}}
pub fn main() -> U32 {{ growth(7u32) }}
"""


def short_key_growth_case():
    # All 520 short spellings use the same low four bytes. The probed names
    # also include a short/long boundary and two colliding long fingerprints.
    bindings = "\n".join(f"        let key_{index:04} = {index % 31}u32" for index in range(520))
    return f"""fn growth(key_0000: U32) -> U32 {{
    let probeKey = 2u32
    let inner = if key_0000 == 7u32 {{
        let probeKey = 3u32
        let probeKeyA = 5u32
        let probeKeyB = 11u32
{bindings}
        key_0000 + key_0001 + 2u32 * key_0513 + 3u32 * key_0519 +
            probeKey + probeKeyA + probeKeyB
    }} else {{ 0u32 }}
    key_0000 + 2u32 * probeKey + inner
}}
pub fn main() -> U32 {{ growth(7u32) }}
"""


def run(command, expected=0, diagnostic=None):
    result = subprocess.run(command, cwd=ROOT, timeout=TIMEOUT, capture_output=True)
    if result.returncode != expected or (diagnostic is not None and diagnostic not in result.stderr):
        raise AssertionError(
            f"{command} exited {result.returncode}, expected {expected}"
            f"{f' with {diagnostic!r}' if diagnostic is not None else ''}\n"
            f"{result.stderr.decode(errors='replace')}"
        )
    return result.stdout


def replace_once(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f"expected one injection point for {before!r}")
    return source.replace(before, after)


def compilation_command(compiler, arch, sources):
    return [compiler, f"--target={arch}", "--os=linux", *sources]


def link(platform, artifact, destination, runtime_compiler, *, compiler_host=False):
    from native_link import dewlink_command
    command = dewlink_command(platform, artifact, destination, "--compiler", runtime_compiler)
    if compiler_host:
        command.append("--compiler-host")
    run(command)


def build_collision_compiler(work, compiler, arch, platform):
    module = work / "module_eval.dew"
    original = (ROOT / "self_host" / "10_frontend" / module.name).read_text(encoding="utf-8")
    for suffix, word_type in (("", "U32"), ("64", "U64")):
        declaration = f'fn source_name_hash{suffix}(first: U32, stop: U32) -> {word_type} = "dh_source_name_hash{suffix}";'
        original = replace_once(original, declaration, declaration.replace("fn source_", "fn resolution_real_", 1))
    module.write_text(original + HASH_OVERRIDE, encoding="utf-8")

    freestanding = work / "freestanding.dew"
    original = (ROOT / "self_host" / "10_frontend" / freestanding.name).read_text(encoding="utf-8")
    raw_declaration = "fn raw_symbol_hash64(first: U32, stop: U32) -> U64 {"
    freestanding.write_text(replace_once(original, raw_declaration, raw_declaration + RAW_HASH_OVERRIDE),
                            encoding="utf-8")

    generics = work / "generic_types.dew"
    original = (ROOT / "self_host" / "10_frontend" / generics.name).read_text(encoding="utf-8")
    hash_declaration = "fn type_instance_hash(template: U32, arguments: Words) -> U32 {"
    generics.write_text(replace_once(original, hash_declaration,
                                    hash_declaration.replace("fn ", "fn resolution_real_", 1))
                        + INSTANCE_HASH_OVERRIDE, encoding="utf-8")

    dump = work / "ir_dump.dew"
    original = (ROOT / "self_host" / "20_midend" / dump.name).read_text(encoding="utf-8")
    dump_declaration = "fn emit_ir(module: Words, routines: Words, root_end: U32, user_source_end: U32, show_guards: Bool) -> U32 {"
    dump.write_text(replace_once(original, dump_declaration,
                                dump_declaration + "\n    resolution_dump_instance_table(module);")
                    + INSTANCE_TABLE_REPORT, encoding="utf-8")

    replacements = {path.name: path for path in (module, freestanding, generics, dump)}
    sources = [replacements.get(path.name, path) for path in source_files(executable=True)]
    artifact = work / "collision-compiler.o"
    artifact.write_bytes(run(compilation_command(compiler, arch, sources)))
    executable = work / "collision-compiler"
    link(platform, artifact, executable, compiler, compiler_host=True)
    return executable


def check_window_boundaries(work, compiler, arch, platform, runtime_compiler):
    # Place every declaration and use across a physical scanner window.
    def before_boundary(offset, tail):
        return " " * ((-tail - offset) % 32768)

    # Every name in the forced-hash compiler has the same full fingerprint.
    prefix = "probe_equal_"
    names = [prefix + "x" * (length - len(prefix) - 1) + suffix
             for length in (63, 64, 65) for suffix in ("a", "b")]
    declarations = ""
    for value, name in enumerate(names, 1):
        declarations += before_boundary(len(declarations) + len("fn "), 3)
        declarations += f"fn {name}() -> U32 {{ {value}u32 }}\n"
    first = work / "boundary-declarations.dew"
    first.write_text(declarations, encoding="ascii")

    caller = "pub fn main() -> U32 {\n"
    # Asymmetric weights detect a wrong same-length match in either direction.
    for value, name in enumerate(names, 1):
        if value > 1:
            caller += " +\n"
        caller += before_boundary(len(caller), 5) + f"{name}() * {value}u32"
    second = work / "boundary-caller.dew"
    second.write_text(caller + "\n}\n", encoding="ascii")
    artifact = work / "window-boundaries.o"
    executable = work / "window-boundaries"
    artifact.write_bytes(run(compilation_command(compiler, arch, [first, second])))
    link(platform, artifact, executable, runtime_compiler)
    run([executable], 91)
    missing = names[-1][:-1] + "c"
    second.write_text(f"pub fn main() -> U32 {{ {missing}() }}\n", encoding="ascii")
    diagnostic = f"`{missing}` is not defined".encode()
    rejected = run(compilation_command(compiler, arch, [first, second]), 1, diagnostic)
    if rejected:
        raise AssertionError("missing long name emitted an artifact")
    print("  cross-window 63/64/65-byte names returned 91, long missing name rejected", flush=True)


def check_short_key_boundaries(work, compiler, arch, platform, runtime_compiler):
    # Exercise one- through eight-byte keys plus the nine-byte tagged path.
    # The two eight-byte names differ only in the last byte. Keep one complete
    # spelling in the last eight bytes of a window and split the other.
    names = ["abcdefgh"[:size] for size in range(1, 9)] + ["abcdefgi", "abcdefghi"]
    source = "pub fn main() -> U32 {\n    let z = 9u32\n"
    for value, name in enumerate(names, 1):
        source += "    let "
        remaining = 8 if name == "abcdefgh" else max(1, min(7, len(name) - 1))
        source += " " * ((-remaining - len(source)) % 32768)
        source += f"{name} = {value}u32\n"
    expected = 9
    for value, name in enumerate(names, 1):
        source += "    (" if value == 1 else " +\n    ("
        remaining = min(7, len(name))
        source += " " * ((-remaining - len(source)) % 32768)
        weight = value % 3 + 1
        source += f"{name}) * {weight}u32"
        expected += value * weight
    # The one-byte final identifier has only one byte available after it.
    source += " + z}"
    path = work / "short-key-boundaries.dew"
    path.write_text(source, encoding="ascii")
    artifact = path.with_suffix(".o")
    executable = path.with_suffix("")
    artifact.write_bytes(run(compilation_command(compiler, arch, [path])))
    link(platform, artifact, executable, runtime_compiler)
    run([executable], expected)
    print(f"  short keys at window boundaries and EOF returned {expected}", flush=True)


@dataclass(frozen=True)
class InstanceRow:
    slot: int
    row: int
    name: str
    template: int
    hash: int
    arguments: tuple[int, ...]


def read_instance_table(report):
    lines = report.decode("ascii").splitlines()
    headers = [line for line in lines if line.startswith(";; resolution.instance.table ")]
    if len(headers) != 1:
        raise AssertionError(f"expected one instance table header, got {headers}")
    capacity, count = map(int, headers[0].split()[2:])
    rows = []
    for line in lines:
        if not line.startswith(";; resolution.instance.row "):
            continue
        match = re.fullmatch(
            r";; resolution\.instance\.row (\d+) (\d+) ([A-Za-z][A-Za-z0-9_]*) (\d+) (\d+) (\d+)((?: \d+)*)",
            line,
        )
        if match is None:
            raise AssertionError(f"invalid instance row {line!r}")
        slot, row, name, template, cached_hash, arity, arguments = match.groups()
        words = tuple(map(int, arguments.split()))
        if len(words) != int(arity):
            raise AssertionError(f"arity differs from stored argument count in {line!r}")
        rows.append(InstanceRow(int(slot), int(row), name, int(template), int(cached_hash), words))
    if len(rows) != count:
        raise AssertionError(f"instance table reports {count} entries but has {len(rows)} rows")
    return capacity, rows


def check_instance_table(work, compiler, arch, lean):
    source = work / "generic-instance-growth.dew"
    report = run(compilation_command(compiler, arch, ["--dump-ir", "--no-optimize", source]))
    capacity, rows = read_instance_table(report)
    expected_keys = {(name, tuple(TYPE_WORDS[ty] for ty in args)) for name, args in GENERIC_CASES}
    actual_keys = {(row.name, row.arguments) for row in rows}
    if len(rows) != len(expected_keys) or actual_keys != expected_keys:
        raise AssertionError(f"generic keys differ: missing {expected_keys - actual_keys}, extra {actual_keys - expected_keys}")
    slots = [row.slot for row in rows]
    if slots != sorted(set(slots)) or not 0 <= slots[0] < slots[-1] < capacity:
        raise AssertionError(f"invalid physical instance slots {slots} for {capacity} cells")
    if len({row.row for row in rows}) != len(rows) or any(row.row == 0 for row in rows):
        raise AssertionError("distinct generic keys must have distinct live row addresses")
    template_ids = {row.name: row.template for row in rows}
    if any(template_ids[row.name] != row.template or row.template == 0 for row in rows):
        raise AssertionError(f"template shape addresses are inconsistent: {template_ids}")
    if len(set(template_ids.values())) != len(template_ids):
        raise AssertionError(f"distinct templates share a row address: {template_ids}")
    expected_capacity = 16
    while len(expected_keys) > expected_capacity // 2:
        expected_capacity *= 2
    if capacity != expected_capacity or capacity == 16:
        raise AssertionError(f"generic table capacity is {capacity}, expected grown capacity {expected_capacity}")
    if any(row.hash != INSTANCE_HASH for row in rows) or slots[0] != 0 or slots[-1] != capacity - 1:
        raise AssertionError("generic instance rows must share the forced hash and wrap around slot zero")
    print(f"  {len(rows)} exact generic keys, one forced hash, table grew from 16 to {capacity} cells", flush=True)
    if lean:
        check_instance_kernel(work, capacity, rows, template_ids, expected_keys)


def lean_words(words):
    return "[" + ", ".join(map(str, words)) + "]"


def check_instance_kernel(work, capacity, rows, templates, expected_keys):
    def entry(row):
        return f"⟨{row.row}, ⟨{row.template}, {lean_words(row.arguments)}⟩, {row.hash}⟩"

    keys = ", ".join(f"({templates[name]}, {lean_words(args)})" for name, args in sorted(expected_keys))
    observed = ",\n  ".join(f"({row.slot}, {entry(row)})" for row in rows)
    arrival_slots = lean_words(row.slot for row in sorted(rows, key=lambda row: row.row))
    width = capacity.bit_length() - 1
    witness = work / "GenericInstanceWitness.lean"
    witness.write_text(f"""import Dewdrop.GenericTypeTable
import Dewdrop.AxiomAudit

namespace Dewdrop.GenericInstanceWitness
open GenericTypes GenericTypeTable

private def observed : Slots := [
  {observed}]
private def arrivals : List Entry :=
  ({arrival_slots} : List Word).filterMap (cells observed)
private def expectedKeys : List (Word × List Word) := [{keys}]

-- New rows are appended, so their word offsets give insertion order.
theorem insertionOrder :
    arrivals.length = observed.length ∧ (arrivals.map Entry.row).Pairwise (· < ·) := by decide +kernel

private def replay : List Entry → Nat → Slots → Option (Nat × Slots)
  | [], width, slots => some (width, slots)
  | entry :: rest, width, slots => do
    if slots.length ≥ capacity width / 2 then
      let bigger ← grow width (cells slots)
      let next ← reinsert (width + 1) bigger entry
      replay rest (width + 1) next
    else
      let next ← reinsert width slots entry
      replay rest width next

private def fields (slot : Word) (entry : Entry) : Word × Word × Word × List Word × Word :=
  (slot, entry.row, entry.key.template, entry.key.arguments, entry.hash)

private def orderedFields (width : Nat) (slots : Slots) : List (Word × Word × Word × List Word × Word) :=
  (List.range (capacity width)).filterMap fun i =>
    let slot := UInt32.ofNat i
    (cells slots slot).map (fields slot)

theorem physicalRows :
    (replay arrivals 4 []).map (fun (width, slots) => (width, orderedFields width slots)) =
      some ({width}, observed.map (fun (slot, entry) => fields slot entry)) := by rfl

theorem exactArgumentWords :
    let actual := observed.map (fun (_, entry) => (entry.key.template, entry.key.arguments))
    actual.length = expectedKeys.length ∧
      actual.all expectedKeys.contains = true ∧ expectedKeys.all actual.contains = true := by decide +kernel

private def mockedMatch (query : Key) (entry : Entry) : Bool :=
  entry.hash == {INSTANCE_HASH} && entry.key.template == query.template &&
    sameArguments entry.key.arguments query.arguments

theorem exactLookupAfterGrowth :
    observed.all (fun (slot, entry) =>
      walk (mockedMatch entry.key) (cells observed) (mask {width}) {capacity}
        (({INSTANCE_HASH} : Word) &&& mask {width}) == some slot) = true := by decide +kernel

end Dewdrop.GenericInstanceWitness
#audit_dewdrop_proofs Dewdrop.GenericInstanceWitness
""", encoding="utf-8")
    subprocess.run(["lake", "build", "Dewdrop.GenericTypeTable", "Dewdrop.AxiomAudit"],
                   cwd=ROOT / "proofs", check=True, timeout=TIMEOUT)
    subprocess.run(["lake", "env", "lean", "-DwarningAsError=true", witness],
                   cwd=ROOT / "proofs", check=True, timeout=TIMEOUT)
    print("  kernel replay matched physical slots, exact argument words and exact lookups", flush=True)


def check_suite(work, compiler, arch, platform, runtime_compiler):
    for name, source, expected in (
        ("same-bucket", BUCKET_CASE, 99),
        ("equal-hash", EQUAL_CASE, 92),
        ("keyword-hashes", KEYWORD_CASE, 30),
        ("short-keyword-hashes", SHORT_KEYWORD_CASE, 21),
        ("keyword-prefix-keys", KEYWORD_PREFIX_CASE, 16),
        ("tagged-long-keys", TAGGED_KEY_CASE, 105),
        ("record-field-hashes", RECORD_CASE, 73),
        ("enum-variant-hashes", ENUM_CASE, 51),
        ("generic-instance-growth", generic_case(), 42),
        ("local-growth", growth_case(), 123),
        ("short-key-local-growth", short_key_growth_case(), 134),
    ):
        path = work / f"{name}.dew"
        artifact = path.with_suffix(".o")
        executable = work / name
        path.write_text(source, encoding="utf-8")
        artifact.write_bytes(run(compilation_command(compiler, arch, [path])))
        link(platform, artifact, executable, runtime_compiler)
        run([executable], expected)
        print(f"  {name} returned {expected}", flush=True)

    check_window_boundaries(work, compiler, arch, platform, runtime_compiler)
    check_short_key_boundaries(work, compiler, arch, platform, runtime_compiler)

    for name, (source, diagnostic) in REJECT_CASES.items():
        path = work / f"{name}.dew"
        path.write_text(source, encoding="utf-8")
        output = run(compilation_command(compiler, arch, [path]), 1, diagnostic)
        if output:
            raise AssertionError(f"{name} emitted an artifact on rejection")
        print(f"  {name} rejected", flush=True)

    for label, local_name, local_import, external_import, external_symbol in (
        ("long", "probe_equal_alpha", r"probe_equal_alph\x61", r"probe_equal_delt\x61", b"probe_equal_delta\0"),
        ("short", "probeKey", r"probeKe\x79", r"probeKe\x78", b"probeKex\0"),
    ):
        external = work / f"quoted-{label}-external.dew"
        external.write_text(RAW_SOURCE.format(local_name=local_name, import_name=external_import), encoding="utf-8")
        artifact = run(compilation_command(compiler, arch, [external]))
        if not artifact.startswith(b"\x7fELF") or external_symbol not in artifact:
            raise AssertionError(f"expected a native object for a distinct {label} quoted external symbol")

        local = work / f"quoted-{label}-local.dew"
        local.write_text(RAW_SOURCE.format(local_name=local_name, import_name=local_import), encoding="utf-8")
        run(compilation_command(compiler, arch, [local]), 1,
            b"platform symbol resolves back into this freestanding unit")
        print(f"  distinct {label} quoted external accepted, exact local import rejected", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew",
                        help="normal native self-hosted compiler used to build the test compiler")
    parser.add_argument("--lean", action="store_true", help="also replay the observed generic table in the Lean kernel")
    args = parser.parse_args()
    arch = native_host_arch()
    if native_host_os() != "linux" or arch not in SELF_HOST_NATIVE_TARGETS:
        parser.error("the collision compiler and execution probes require a supported native Linux host")
    compiler = args.compiler.resolve()
    platform = f"linux-{arch}"
    output = ROOT / "build"
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="name-resolution-", dir=output) as directory:
        work = Path(directory)
        print("Normal compiler", flush=True)
        check_suite(work, compiler, arch, platform, compiler)
        print("Isolated collision compiler", flush=True)
        colliding = build_collision_compiler(work, compiler, arch, platform)
        check_suite(work, colliding, arch, platform, compiler)
        check_instance_table(work, colliding, arch, args.lean)


if __name__ == "__main__":
    main()
