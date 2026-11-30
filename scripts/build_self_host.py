"""Build the Dew-written compiler for a native host."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ("lexer.dew", "scalar_types.dew", "float_bits.dew", "simd.dew", "scalar_wasm.dew", "scalar_tape.dew", "records.dew", "tuples.dew",
           "enums.dew", "control.dew", "wasm_runtime.dew", "type_syntax.dew", "generic_types.dew", "generic_routines.dew", "arrays.dew", "byte_sequences.dew",
           "variables.dew", "loops.dew", "match.dew", "native_bytes.dew", "x86.dew", "aarch64.dew", "native_machine.dew", "native_simd.dew", "native_tape.dew",
           "elf.dew", "module.dew")
PLATFORMS = ("linux-x86_64", "linux-aarch64", "macos-aarch64", "macos-x86_64", "windows-x86_64")


def combined_source(executable=False):
    names = (*SOURCES, "main.dew") if executable else SOURCES
    return "\n".join((ROOT / "self_host" / name).read_text() for name in names)


def build(compiler, platform, output, zig, self_hosted=False):
    arch = platform.split("-", 1)[1]
    with tempfile.TemporaryDirectory(prefix="dewdrop-self-host-") as directory:
        source = Path(directory) / "compiler.dew"
        obj = Path(directory) / "compiler.o"
        source.write_bytes(combined_source(executable=True).encode())
        output.parent.mkdir(parents=True, exist_ok=True)
        if self_hosted:
            with source.open("rb") as given, obj.open("wb") as made:
                subprocess.run((compiler, f"--target={arch}"), stdin=given, stdout=made, cwd=ROOT, check=True)
        else:
            subprocess.run((compiler, arch, source, obj), cwd=ROOT, check=True)
        subprocess.run((sys.executable, ROOT / "scripts" / "link_native.py", platform, obj,
                        output, "--zig", zig, "--compiler-host"), cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=PLATFORMS)
    parser.add_argument("output", type=Path)
    compilers = parser.add_mutually_exclusive_group()
    compilers.add_argument("--compiler", default=ROOT / "build" / "dewdrop", help="Goose bootstrap")
    compilers.add_argument("--dew-compiler", type=Path, help="build with an existing Dew compiler")
    parser.add_argument("--zig", default="zig")
    args = parser.parse_args()
    compiler = args.dew_compiler.resolve() if args.dew_compiler else args.compiler
    build(compiler, args.platform, args.output.resolve(), args.zig, args.dew_compiler is not None)


if __name__ == "__main__":
    main()
