"""Build the Dew-written compiler with the Goose bootstrap for a native host."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ("lexer.dew", "scalar_types.dew", "scalar_wasm.dew", "scalar_tape.dew", "records.dew", "tuples.dew",
           "enums.dew", "control.dew", "wasm_runtime.dew", "type_syntax.dew", "arrays.dew", "byte_sequences.dew",
           "variables.dew", "loops.dew", "match.dew", "native_bytes.dew", "x86.dew", "aarch64.dew", "native_machine.dew", "native_tape.dew",
           "elf.dew", "module.dew")
PLATFORMS = ("linux-x86_64", "linux-aarch64", "macos-aarch64", "macos-x86_64", "windows-x86_64")


def combined_source(executable=False):
    names = (*SOURCES, "main.dew") if executable else SOURCES
    return "\n".join((ROOT / "self_host" / name).read_text() for name in names)


def build(compiler, platform, output, zig):
    arch = platform.split("-", 1)[1]
    with tempfile.TemporaryDirectory(prefix="dewdrop-self-host-") as directory:
        source = Path(directory) / "compiler.dew"
        obj = Path(directory) / "compiler.o"
        source.write_text(combined_source(executable=True))
        output.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run((compiler, arch, source, obj), cwd=ROOT, check=True)
        subprocess.run((sys.executable, ROOT / "scripts" / "link_native.py", platform, obj,
                        output, "--zig", zig, "--compiler-host"), cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=PLATFORMS)
    parser.add_argument("output", type=Path)
    parser.add_argument("--compiler", default=ROOT / "build" / "dewdrop")
    parser.add_argument("--zig", default="zig")
    args = parser.parse_args()
    build(args.compiler, args.platform, args.output.resolve(), args.zig)


if __name__ == "__main__":
    main()
