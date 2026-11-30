"""Build the Dew-written compiler for a native host."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / "self_host" / "compiler.dew"
PLATFORMS = ("linux-x86_64", "linux-aarch64", "macos-aarch64", "macos-x86_64", "windows-x86_64")


def source_files(executable=False):
    for line in ENTRY.read_text(encoding="utf-8").splitlines():
        prefix, quote, name = line.partition('"')
        if prefix != "import " or not quote or not name.endswith('";'):
            raise ValueError(f"malformed bootstrap import {line!r}")
        path = ENTRY.with_name(name[:-2])
        if executable or path.name != "main.dew":
            yield path


def combined_source(executable=False):
    return "\n".join(path.read_text(encoding="utf-8") for path in source_files(executable))


def build(compiler, platform, output, zig, self_hosted=False):
    arch = platform.split("-", 1)[1]
    with tempfile.TemporaryDirectory(prefix="dewdrop-self-host-") as directory:
        source = Path(directory) / "compiler.dew"
        obj = Path(directory) / "compiler.o"
        output.parent.mkdir(parents=True, exist_ok=True)
        if self_hosted:
            with obj.open("wb") as made:
                subprocess.run((compiler, f"--target={arch}", ENTRY), stdout=made, cwd=ROOT, check=True)
        else:
            source.write_bytes(combined_source(executable=True).encode())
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
