#!/usr/bin/env python3
"""Check the production retained-tape tag tables against the Lean dispatcher."""

import argparse
from pathlib import Path
import re
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
DEW = ROOT / "runtime" / "driver" / "tape.dew"
X86 = ROOT / "runtime" / "linux" / "compiler_hot_paths.S"

# Keep the wire numbers in the production sources. This table relates names
# that already exist independently in the runtime and the Lean codec.
DELTA = {
    "DELTA_BIN_U32": ("binU32", "bin8_u32"),
    "DELTA_BIN_BOOL": ("binBool", "bin8_bool"),
    "DELTA_BIN_TY": ("binTy", "bin8_emit"),
    "DELTA_BIN16_TY": ("bin16Ty", "bin16_emit"),
    "DELTA_RT_PREV": ("runtimePrev", "rt_prev"),
    "DELTA_RT_NEAR": ("runtimeNear", "rt_call"),
    "DELTA_CALL_PREV": ("callPrev", "call_prev"),
    "DELTA_CALL_NONE": ("callNone", "call_none"),
    "DELTA_CALL_NEAR": ("callNear", "call"),
    "DELTA_BRANCH8": ("branch8", "branch"),
    "DELTA_BRANCH16": ("branch16", "branch16"),
    "DELTA_EDGE_JMP": ("edgeJump", "edge"),
    "DELTA_EDGE_MV": ("edgeMoves", "edge_mv"),
    "DELTA_EDGE_PHI": ("edgePhi", "edge_phi"),
    "DELTA_MOVE": ("move8", "mv_b5_ok"),
    "DELTA_PHI": ("phi", "phi"),
    "DELTA_ARG16": ("arg16", "arg_d16_emit"),
    "CONST_BYTE": ("constByte", "const_byte_chk"),
    "CONST_U16": ("constU16", "const_u16_chk"),
    "CONST_ZERO_U32": ("constZeroU32", "const_z_u32"),
    "CONST_ZERO_BOOL": ("constZeroBool", "const_z_bool"),
    "DELTA_MPHI": ("mutablePhi", "mphi_emit"),
    "ZERO_EDGE_MOVE": ("zeroEdgeMove", "zero_edge_move"),
    "DELTA_ALIAS_U32": ("alias8", "alias"),
    "DELTA_ALIAS16_U32": ("alias16", "alias_d16"),
    "DELTA_MOVE16": ("move16", "mv_wide"),
}

SAVE_HANDLERS = {
    0: "const", 2: "meta_2", 3: "alias", 4: "call", 5: "arg_link",
    21: "block", 22: "branch", 23: "edge", 24: "phi", 27: "nop", 28: "rt_call",
    36: "edge_move", 37: "meta_37", 38: "mphi", 39: "meta_39", 45: "meta_45",
    46: "ret_void", 57: "meta_57", 58: "meta_58", 59: "tombstone",
}


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def constants(pattern, source):
    pairs = re.findall(pattern, source, re.MULTILINE)
    result = {key: int(value, 0) for key, value in pairs}
    require(len(result) == len(pairs), "duplicate tape tag constant")
    return result


def labels(source):
    parts = re.split(r"^\.(L(?:load|save)_[a-z0-9_]+):[ \t]*$", source, flags=re.MULTILINE)
    return {key: body for key, body in zip(parts[1::2], parts[2::2], strict=True)}


def jump_table(name, body):
    entries = []
    repeat = None
    for line in body.splitlines():
        line = line.strip()
        if not line or line.startswith((".p2align ", ".section ")):
            continue
        if match := re.fullmatch(r"\.rept (\d+)", line):
            require(repeat is None, f"nested repetition in {name}")
            repeat = len(entries), int(match[1])
        elif line == ".endr":
            require(repeat is not None, f"unmatched repetition in {name}")
            start, count = repeat
            entries[start:] *= count
            repeat = None
        elif match := re.fullmatch(r"\.long \.(L[a-z0-9_]+) - \." + name, line):
            entries.append(match[1])
        else:
            raise ValueError(f"unsupported directive in {name}: {line}")
    require(repeat is None and len(entries) == 256, f"{name} must contain 256 table slots")
    return entries


def expected_load_handler(low, delta, threshold, escape):
    if low >= threshold:
        if low % 4 != 3:
            return "generic_2byte"
        if low == escape:
            return "wide_generic"
        return delta.get(low, "delta_invalid")
    if low < 4:
        return "meta"
    if low % 4 == 3:
        if low <= 39:
            return "fixed_ctrl"
        if low <= 71:
            return "arg_short"
        if low <= 111:
            return "const_small"
        return {115: "alias_near", 119: "add_near", 123: "add_u16", 127: "arg_nearby"}[low]
    if low <= 65 and low % 4 == 1:
        return "short_scalar"
    return "short_3field"


def classify(handler, first):
    if handler in ("meta", "fixed_ctrl"):
        return "marker"
    if handler.startswith("arg_"):
        return "argument"
    if handler in ("const_small", "alias_near", "add_near", "add_u16"):
        return "small"
    if handler.startswith("generic_") or handler.startswith("short_") or handler == "wide_generic":
        return "generic"
    return "generic" if first else "delta"


def numeric_row(body, directive):
    match = re.search(r"^\s*\." + directive + r" ([^\n]+)", body, re.MULTILINE)
    require(match is not None, f"missing .{directive} table data")
    return [int(value.strip(), 0) for value in match[1].split(",")]


def check_sources(dew, x86):
    dew = re.sub(r"//[^\n]*|/\*.*?\*/", "", dew, flags=re.DOTALL)
    x86 = re.sub(r"/\*.*?\*/", "", x86, flags=re.DOTALL)
    number = r"(0x[0-9a-fA-F]+|[0-9]+)"
    dew_constants = constants(r"^const TAG_(\w+): U32 = " + number + r"\s*$", dew)
    x86_constants = constants(r"^\.equ TAG_(\w+), " + number + r"\s*$", x86)
    require(set(dew_constants) == set(DELTA) | {"DELTA_MIN", "WIDE_GENERIC_ESCAPE"},
            "unexpected portable tag set")
    require(set(x86_constants) == set(DELTA), "unexpected native named tag set")
    threshold = dew_constants["DELTA_MIN"]
    escape = dew_constants["WIDE_GENERIC_ESCAPE"]
    require(threshold == 128 and escape == 255, "portable delta threshold or escape changed")

    load_code = dew[dew.index("fn load_delta_row("):dew.index("export fn ds_compiler_save_tape(")]
    save_code = dew[dew.index("fn save_delta_row("):dew.index("fn load_delta_row(")]
    save_code += dew[dew.index("export fn ds_compiler_save_tape("):dew.index("export fn ds_compiler_load_tape(")]
    require(set(re.findall(r"\blow\s*==\s*TAG_(\w+)", load_code)) == set(DELTA),
            "portable delta decoder no longer references the same named tags")
    require(set(re.findall(r"\bTAG_(\w+)", save_code)) == set(DELTA) | {"WIDE_GENERIC_ESCAPE"},
            "portable writer no longer references the same named tags")

    blocks = labels(x86)
    delta = {}
    for name, (_, emitter) in DELTA.items():
        tag = dew_constants[name]
        require(x86_constants[name] == tag, f"TAG_{name} differs between Dew and x86")
        require(threshold <= tag < escape and tag % 4 == 3 and tag not in delta,
                f"TAG_{name} is outside the unique delta slots")
        delta[tag] = name.lower()
        emitted = re.findall(r"\bmovb \$TAG_(\w+), \(%r13\)", blocks[f"Lsave_{emitter}"])
        require(emitted == [name], f"x86 {emitter} emitter no longer writes TAG_{name}")
    wide = f"movb ${escape}, (%r13)"
    require(wide in blocks["Lsave_gen_2b"], "x86 generic escape emitter differs from Dew")

    expected_first = ["test %r15d, %r15d", "jz .Lload_generic_2byte"]
    for handler in (*delta.values(), "wide_generic"):
        body = blocks[f"Lload_{handler}"].strip().splitlines()
        require([line.strip() for line in body[:2]] == expected_first,
                f"x86 {handler} handler lost its first-row generic tag override")
    invalid = blocks["Lload_delta_invalid"].strip().splitlines()
    require([line.strip() for line in invalid] ==
            ["test %r15d, %r15d", "jnz .Lload_abort", "jmp .Lload_generic_2byte"],
            "x86 unassigned delta slots differ from the first-row rule")

    load = jump_table("Lload_jt", blocks["Lload_jt"])
    save = jump_table("Lsave_jt", blocks["Lsave_jt"])
    for index, (load_label, save_label) in enumerate(zip(load, save, strict=True)):
        handler = expected_load_handler(index, delta, threshold, escape)
        require(load_label == f"Lload_{handler}", f"x86 load slot {index}: {load_label}, expected {handler}")
        writer = SAVE_HANDLERS.get(index, "bin_op" if index >= 65 else "common_row")
        require(save_label == f"Lsave_{writer}", f"x86 save slot {index}: {save_label}, expected {writer}")

    meta = numeric_row(blocks["Lload_meta_ops"], "byte")
    control = re.findall(r"^\s*\.byte ([^\n]+)", blocks["Lload_ctrl_ops"], re.MULTILINE)
    require(len(meta) == 4 and len(control) == 2, "invalid x86 marker table shape")
    ops, incoming = [[int(value.strip(), 0) for value in row.split(",")] for row in control]
    require(len(ops) == len(incoming) == 9, "invalid x86 control table shape")
    markers = [(tag, op, 0) for tag, op in enumerate(meta)]
    markers.extend((7 + 4 * index, op, count) for index, (op, count) in
                   enumerate(zip(ops, incoming, strict=True)))
    widths = numeric_row(blocks["Lload_widths"], "byte")
    masks = numeric_row(blocks["Lload_widths"], "long")
    require(len(widths) == len(masks) == 4, "invalid x86 field width table shape")
    require(masks == [2**(8 * width) - 1 for width in widths], "x86 field masks do not match widths")
    dew_runs = re.search(r"raw_store16\(data, if op == 27 \{ (\d+)u32 \} else \{ (\d+)u32 \}\)", save_code)
    require(dew_runs is not None, "missing portable run writer prefixes")
    runs = {}
    for kind, handler, dew_prefix in zip(("tombstone", "plannerBarrier"),
            ("nop_rle_end", "tomb_rle_end"), dew_runs.groups(), strict=True):
        native_prefix = re.search(r"\bmovw \$(\d+), \(%r13\)", blocks[f"Lsave_{handler}"])
        require(native_prefix is not None and native_prefix[1] == dew_prefix,
                f"{kind} run writer prefix differs between Dew and x86")
        runs[kind] = int(dew_prefix).to_bytes(2, "little")
    return dew_constants, load, markers, widths, runs


def lean_witness(tags, load, markers, widths, runs):
    def lean_list(items):
        return "[" + ", ".join(items) + "]"

    facts = ["""import Dewdrop.TapeDispatch
open Dewdrop TapeDispatch TapeSpecial TapePacking

set_option maxRecDepth 4096
set_option maxHeartbeats 3000000
"""]
    deltas = lean_list(f"({tags[name]}, .{ctor})" for name, (ctor, _) in DELTA.items())
    facts.append(f"""private def sourceDelta : List (Nat × DeltaTag) := {deltas}
example : sourceDelta.all (fun (tag, kind) =>
    tag == kind.byte && DeltaTag.fromByte tag == some kind) = true := by decide +kernel
""")
    rows = lean_list(f"({tag}, {op}, {count})" for tag, op, count in markers)
    facts.append(f"""private def sourceMarkers : List (Nat × Nat × Nat) := {rows}
example : sourceMarkers.all (fun (tag, op, count) =>
    decide (decodeMarker [tag] = some (block op count, []))) = true := by decide +kernel
example : (List.range 4).map fieldWidth = {lean_list(map(str, widths))} := by decide +kernel
""")
    for kind, prefix in runs.items():
        triple = lean_list(map(str, prefix + b"\x02"))
        facts.append(f"""example : encodeRun .{kind} 2 = {triple} ∧
    dispatch true {triple} = some .run ∧ dispatch false {triple} = some .run := by decide +kernel
""")
    for first in (True, False):
        partition = lean_list("." + classify(label.removeprefix("Lload_"), first) for label in load)
        flag = str(first).lower()
        facts.append(f"""private def sourcePartition_{flag} : List ChunkKind := {partition}
example : (List.range 256).map (fun tag => dispatch {flag} [tag]) =
    sourcePartition_{flag}.map some := by decide +kernel
""")
    return "\n".join(facts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dew-source", type=Path, default=DEW)
    parser.add_argument("--x86-source", type=Path, default=X86)
    parser.add_argument("--lake", default="lake")
    args = parser.parse_args()
    try:
        evidence = check_sources(args.dew_source.read_text(), args.x86_source.read_text())
    except (KeyError, ValueError) as error:
        parser.exit(1, f"retained tape dispatch: {error}\n")
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    subprocess.run([args.lake, "-d", "proofs", "build", "Dewdrop.TapeDispatch"], cwd=ROOT, check=True)
    with tempfile.TemporaryDirectory(prefix="check-tape-dispatch-", dir=build) as directory:
        witness = Path(directory) / "TapeDispatchWitness.lean"
        witness.write_text(lean_witness(*evidence), encoding="utf-8")
        subprocess.run([args.lake, "-d", "proofs", "env", "lean", witness], cwd=ROOT, check=True)
    print("Checked 26 named tags, both 256-slot x86 tables, and both Lean first-byte partitions")


if __name__ == "__main__":
    main()
