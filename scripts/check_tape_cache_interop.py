#!/usr/bin/env python3
"""Compare the production Linux x86-64 tape wrappers and portable Dew codec."""

import argparse
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import tempfile

from native_link import COMPILER_HOT_PATHS, ROOT, assemble_linux, linux_objects


WIDTHS = (0, 1, 2, 4)
EDGES = (0, 1, 255, 256, 65535, 65536, 0xFFFFFFFF)
SPECIAL_TAGS = set(range(4)) | set(range(7, 128, 4)) | set(range(131, 232, 4))
GENERIC_FORMS = {"generic escaped", "generic long", "generic short"}


def kind(word):
    return 0 if not word else 1 if word <= 255 else 2 if word <= 65535 else 3


def half(word):
    return struct.pack("<H", word)


class Tape:
    def __init__(self):
        self.rows = []
        self.restored = []
        self.payload = bytearray()
        self.covered = set()
        self.runs = set()

    @property
    def at(self):
        return 7 * len(self.rows)

    def row(self, op, left=0, right=0, f3=0, f4=0, f5=0, ty=0, *, wire=None, metadata=False):
        words = (op, left, right, f3, f4, f5, ty)
        if wire is None:
            kinds = [kind(word) for word in words]
            tag = sum(value << (2 * slot) for slot, value in enumerate(kinds))
            short = (tag ^ 4096) + 4
            if short < 128 and (short & 3 != 3 or short < 7):
                wire = bytes([short])
                form = "generic short"
            else:
                pair = bytes([(tag & 127) | 128, tag >> 7])
                if self.rows and kinds[0] == 3:
                    wire = b"\xff" + pair
                    form = "generic escaped"
                else:
                    wire = pair
                    form = "generic long"
            wire += b"".join(word.to_bytes(WIDTHS[k], "little") for word, k in zip(words, kinds))
            self.covered.add(form)
        else:
            self.covered.add(wire[0])
        self.rows.append(words)
        self.restored.append((op, 0, 0, 0, 0, 0, 0) if metadata else words)
        self.payload.extend(wire)

    def run(self, op, count):
        assert op in (27, 59) and self.rows
        while count:
            size = min(count, 255)
            if size == 1:
                self.payload.append(23 if op == 27 else 27)
                self.covered.add(self.payload[-1])
            else:
                self.payload.extend((128 if op == 27 else 129, 128, size))
            self.runs.add((op, size))
            # Planner barriers discard their old operands. Tombstone runs
            # require an already empty payload and preserve that empty row.
            spare = 7 if op == 59 else 0
            self.rows.extend([(op, spare, 0, 0, 0, 0, 0)] * size)
            self.restored.extend([(op, 0, 0, 0, 0, 0, 0)] * size)
            count -= size

    def input(self):
        data = bytearray(struct.pack("<II", self.at, len(self.payload)))
        for rows in (self.rows, self.restored):
            data.extend(b"".join(struct.pack("<7I", *row) for row in rows))
        data.extend(self.payload)
        data.extend(bytes(-len(self.payload) % 4))
        return data


def tags_case():
    tape = Tape()
    tape.row(2, 0, 11, ty=17)
    for tag, op in enumerate((2, 37, 39, 45)):
        tape.row(op, 1, 2, ty=1, wire=bytes([tag]), metadata=True)
    for tag, op in ((35, 57), (39, 58)):
        tape.row(op, 1, 2, ty=1, wire=bytes([tag]), metadata=True)
    for incoming in range(3):
        tape.row(21, f3=incoming, wire=bytes([7 + 4 * incoming]))
    tape.row(46, wire=b"\x13")
    tape.row(27, f3=1, wire=b"\x1f")
    for literal in (False, True):
        for link in range(4):
            row = tape.at
            value = 0 if literal else row - 7
            next_link = 0 if not link else row + 7 * link
            tag = 43 + (16 if literal else 0) + 4 * link
            payload = (half(value) if literal else b"") + (half(next_link) if link == 3 else b"")
            tape.row(5, value, next_link, wire=bytes([tag]) + payload)
    for link in range(4):
        row = tape.at
        next_link = 0 if not link else row + 7 * link
        payload = half(next_link) if link == 3 else b""
        tape.row(5, row - 14, next_link, wire=bytes([127, 56 + link]) + payload)
    for value in range(1, 11):
        tape.row(0, value, ty=1, wire=bytes([75 + 4 * (value - 1)]))
    tape.row(3, tape.at - 7, ty=5, wire=bytes([115, 7, 5]))
    tape.row(106, tape.at - 7, tape.at - 14, ty=1, wire=bytes([119, 7, 14]))
    tape.run(27, 511)
    tape.run(59, 511)
    tape.row(106, 1, 256, ty=1, wire=bytes([123]) + half(1) + half(256))
    for tag, ty in ((131, 1), (135, 5), (139, 3)):
        row = tape.at
        wire = bytes([tag, 70, 1, 2]) + (bytes([ty]) if tag == 139 else b"")
        tape.row(70, row - 7, row - 14, ty=ty, wire=wire)
    tape.row(70, tape.at - 7 * 256, tape.at - 7, ty=3,
             wire=bytes([143, 70]) + half(256) + half(1) + bytes([3]))
    tape.row(28, 15, tape.at - 7, ty=1, wire=bytes([147, 15, 1]))
    tape.row(28, 15, tape.at - 14, ty=1, wire=bytes([151, 15, 14, 1]))
    tape.row(4, 0x123, tape.at - 7, ty=1, wire=bytes([155]) + half(0x123) + bytes([1]))
    tape.row(4, 0x123, ty=1, wire=bytes([159]) + half(0x123) + bytes([1]))
    tape.row(4, 0x123, tape.at - 14, ty=1, wire=bytes([163]) + half(0x123) + bytes([14, 1]))
    tape.row(22, tape.at - 7, tape.at + 7, ty=tape.at + 14, wire=bytes([167, 7, 7, 14]))
    tape.row(22, tape.at - 7, tape.at + 280, ty=tape.at + 287,
             wire=bytes([171, 7]) + half(280) + half(287))
    tape.row(23, 1, tape.at - 7, wire=bytes([175, 1]) + half(32768 - 7))
    tape.row(23, 1, tape.at - 7, f3=tape.at + 7, f5=tape.at + 14,
             wire=bytes([179, 1, 1, 1]) + half(32768 - 1))
    tape.row(23, tape.at - 7, tape.at + 7, ty=tape.at + 14, wire=bytes([183, 7, 7, 14]))
    bias = 32768 + 1 - tape.at // 7
    tape.row(36, tape.at - 7, tape.at + 7, tape.at - 14, tape.at - 21, 7, tape.at - 28,
             wire=bytes([187, 1, 1, 2, 3]) + half(bias) + bytes([4]))
    tape.row(24, tape.at - 7, tape.at - 14, ty=1, wire=bytes([191, 7, 14, 1]))
    tape.row(0, 11, ty=1, wire=bytes([199, 11, 1]))
    tape.row(0, 256, ty=1, wire=bytes([203]) + half(256))
    tape.row(0, ty=1, wire=bytes([207]))
    tape.row(0, ty=5, wire=bytes([211]))
    tape.row(38, tape.at - 14, tape.at - 7, ty=1,
             wire=bytes([215]) + half(32768 - 14) + bytes([7, 1]))
    tape.row(38, 0, tape.at - 7, ty=1, wire=bytes([215, 0, 0, 7, 1]))
    tape.row(36, wire=bytes([219]))
    tape.row(3, tape.at - 7, ty=1, wire=bytes([223, 1]))
    tape.row(3, tape.at - 7 * 256, ty=1, wire=bytes([227]) + half(256))
    bias = 32768 + 1 - tape.at // 7
    tape.row(36, tape.at - 7 * 256, tape.at + 7, tape.at - 14, tape.at - 21, 7, tape.at - 7 * 257,
             wire=bytes([231]) + half(256) + bytes([1, 2, 3]) + half(bias) + half(257))
    # Also make the wide argument link ineligible for a literal U16 offset.
    tape.run(27, 9376 - tape.at // 7)
    tape.row(5, tape.at - 70, tape.at + 7, wire=bytes([195, 1]) + half(70))
    tape.row(46, wire=bytes([19]))
    return tape


def corpus():
    yield "all special tag families", tags_case()
    markers = Tape()
    markers.row(64, ty=1)
    for op in (27, 59):
        for count in (1, 2, 254, 255, 256, 510, 511):
            markers.run(op, count)
            markers.row(64, ty=1)
    yield "marker lengths", markers
    widths = Tape()
    # The first row can use a wide opcode without the later escape.
    widths.row(*([0xFFFFFFFF] * 7))
    for left in EDGES:
        for right in EDGES:
            widths.row(64, left, right, ty=1)
            widths.row(256, left, right, f3=1, ty=1)
    widths.row(*([0xFFFFFFFF] * 7))
    yield "field width boundaries", widths
    for left in (0, 1, 256, 65536):
        for op in (70, 256):
            tail = Tape()
            tail.row(op, left, ty=1)
            yield f"single final row, op {op}, operand {left}", tail


def link_probe(args, work):
    artifact = work / "probe.o"
    source = ROOT / "fixtures/tape-cache-interop.dew"
    with artifact.open("wb") as output:
        subprocess.run([args.runtime_dew, "-Dtarget=x86_64", "-Dos=linux", source],
                       cwd=ROOT, stdout=output, check=True, timeout=30)
    objects = linux_objects(args, work, "x86_64")
    hot = next(obj for obj in objects if obj.name == "x86_64-compiler_hot_paths.o")
    witnessed_hot = work / "witnessed-hot.o"
    # Only alter the two cold-tail relocations. Direct portable calls made by
    # the bridge still resolve to the production Dew functions through --wrap.
    subprocess.run([args.objcopy,
                    "--redefine-sym=__real_ds_compiler_save_tape=ds_tape_probe_save_fell_back",
                    "--redefine-sym=__real_ds_compiler_load_tape=ds_tape_probe_load_fell_back",
                    hot, witnessed_hot], cwd=ROOT, check=True, timeout=30)
    objects[objects.index(hot)] = witnessed_hot
    bridge = assemble_linux(args.clang, "x86_64", work, (ROOT / "fixtures/tape-cache-interop-x86_64.S",))
    executable = work / "tape-cache-interop"
    subprocess.run([args.lld, "-flavor", "gnu", "-static", "-z", "noexecstack", "--build-id=none",
                    *(f"--wrap={name}" for name in COMPILER_HOT_PATHS),
                    *objects, *bridge, artifact, "-o", executable], cwd=ROOT, check=True, timeout=30)
    return executable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))
    parser.add_argument("--lld", default=os.environ.get("LLD", "lld"))
    parser.add_argument("--objcopy", default=os.environ.get("LLVM_OBJCOPY", "llvm-objcopy"))
    args = parser.parse_args()
    runner = ()
    if platform.system() != "Linux" or platform.machine().lower() not in ("x86_64", "amd64"):
        qemu = shutil.which("qemu-x86_64") or shutil.which("qemu-x86_64-static")
        if not qemu:
            parser.error("qemu-x86_64 is required to run the Linux x86-64 codec on this host")
        runner = (qemu, "-cpu", "max")
    args.runtime_dew = args.compiler.resolve()
    args.runtime_bootstrap = None
    args.compiler_host = True
    args.vectors_enabled = "true"
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    covered, runs, padding = set(), set(), set()
    with tempfile.TemporaryDirectory(dir=build, prefix="tape-cache-interop-") as directory:
        work = Path(directory)
        executable = link_probe(args, work)
        input_file = work / "tape"
        for name, tape in corpus():
            input_file.write_bytes(tape.input())
            with input_file.open("rb") as input_stream:
                result = subprocess.run([*runner, executable], cwd=ROOT, stdin=input_stream,
                                        capture_output=True, timeout=30)
            if (result.returncode, result.stdout, result.stderr) != (42, b"", b""):
                fallback = {97: "save wrapper fell back", 98: "load wrapper fell back"}
                detail = fallback.get(result.returncode, f"exit {result.returncode}")
                raise AssertionError(f"{name}: {detail}, {result.stderr.decode(errors='replace')}")
            covered.update(tape.covered)
            runs.update(tape.runs)
            padding.add(-len(tape.payload) % 4)
            print(f"{name}: {len(tape.rows)} row(s), {len(tape.payload)} packed bytes")
    if covered != SPECIAL_TAGS | GENERIC_FORMS or padding != {0, 1, 2, 3}:
        raise AssertionError(f"incomplete corpus coverage: tags {covered}, padding {padding}")
    print("Verified special wire tags", sorted(SPECIAL_TAGS))
    print("Verified generic forms", sorted(GENERIC_FORMS))
    print("Verified marker payloads", sorted(runs), "and padding lengths", sorted(padding))


if __name__ == "__main__":
    main()
