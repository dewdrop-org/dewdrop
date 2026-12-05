"""Check x86 loop alignment and the workload-based build decision."""

import argparse
import re
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

from check_register_spills import ROOT, compile_object
from dwarf_elf import DebugElf
from tune_loop_alignment import select_alignment
from self_host_matrix import native_host_arch, native_host_os


def sections(artifact):
    elf = DebugElf(artifact)
    return {name: bytes(elf.contents(i)) for name, i in elf.by_name.items()
            if name not in ("", ".dew.debug", ".shstrtab")}


def backedge(artifact, directory):
    obj = directory / "loop.o"
    obj.write_bytes(artifact)
    assembly = subprocess.check_output(["llvm-objdump", "-d", "--no-show-raw-insn", obj], text=True)
    branches = re.findall(r"^\s*([0-9a-f]+):\s+j\w+\s+0x([0-9a-f]+)\s+<", assembly, re.M)
    targets = [int(dest, 16) for pc, dest in branches if int(dest, 16) < int(pc, 16)]
    target, = targets
    return target


def check_emitter(compiler, directory):
    source = directory / "loop.dew"
    selected_source = None
    for bound, positive in (("4096u32", True), ("64u32", False), ("n", True)):
        # The emitter sees two induction steps per iteration after unrolling.
        body = f"""export fn kernel(x: U32, n: U32) -> U32 {{
    var i = 0u32; var a = x;
    while i < {bound} {{ a = (a ^ i) * 1664525u32 + 1013904223u32; i = i + 1; }}
    a
}}
"""
        changed = 0
        for prefix in range(8):
            source.write_text("".join(f"export fn pad{i}() -> U32 {{ {i + 1}u32 }}\n"
                                      for i in range(prefix)) + body)
            base, _ = compile_object(compiler, source, "x86_64")
            trial, _ = compile_object(compiler, source, "x86_64", "-Dalign_loops=auto")
            before = sections(base)[".text"]
            after = sections(trial)[".text"]
            if after != before:
                assert positive and 1 <= len(after) - len(before) <= 7
                old = backedge(base, directory)
                new = backedge(trial, directory)
                assert new % 16 == 0 and new - old == len(after) - len(before)
                changed += 1
                if selected_source is None:
                    selected_source = source.read_text()
            if prefix == 0:
                for level in ("line", "full"):
                    dbg, _ = compile_object(compiler, source, "x86_64", "-Dalign_loops=auto",
                                            "--opt=release", "--debug-info=" + level)
                    assert sections(trial) == sections(dbg)
        assert (changed > 0) == positive, (bound, changed)

    for target, flags in (("aarch64", ()), ("riscv64", ()), ("wasm32-wasi", ()),
                          ("x86_64", ("--opt=debug", "--debug-info=full"))):
        assert compile_object(compiler, source, target, *flags) == compile_object(
            compiler, source, target, *flags, "-Dalign_loops=auto")

    if (native_host_arch(), native_host_os()) == ("x86_64", "linux"):
        executable = directory / "program"
        cmd = [ROOT / "dew", "build", "--compiler", compiler, "--tune-loop-alignment",
               "-o", executable, source]
        main = "export fn main() -> U32 { 7u32 }\n"
        source.write_text(main)
        run = subprocess.run(cmd, capture_output=True, check=True)
        assert b"identical objects" in run.stderr
        previous = executable.read_bytes()
        source.write_text(selected_source + main)
        run = subprocess.run(cmd, capture_output=True)
        assert run.returncode and b"training exited with status 7" in run.stderr
        assert executable.read_bytes() == previous


def check_selector(directory):
    base, trial = directory / "base", directory / "trial"
    base.write_bytes(b"base")
    trial.write_bytes(b"trial")
    for times, winner in (([97] * 8 + [101] * 2, trial), ([90] * 7 + [101] * 3, base),
                          ([99] * 10, base)):
        ticks = []
        for pair, duration in enumerate([100, *times]):
            for elapsed in ([100, duration] if pair % 2 == 0 else [duration, 100]):
                ticks.extend((1000, 1000 + elapsed))
        with patch("tune_loop_alignment.time.perf_counter_ns", side_effect=ticks), \
             patch("tune_loop_alignment.subprocess.run", return_value=subprocess.CompletedProcess([], 0)):
            assert select_alignment(base, trial, []) == winner


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compiler", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as directory:
        check_emitter(args.compiler.resolve(), Path(directory))
        check_selector(Path(directory))
    print("Loop alignment selection, debug identity and training thresholds passed")
