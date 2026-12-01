"""Build a Dew executable with Linux x86-64 source debugging information."""

import argparse
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace

from build_self_host import write_debug_source_package
from debug_runtime_layout import MAGIC as RUNTIME_DEBUG_MAGIC
from link_native import ROOT, named_providers, object_sections, protect_output


def build(args):
    compiler = args.compiler.resolve(strict=True)
    sources = [path.resolve(strict=True) for path in args.source]
    extras = [path.resolve(strict=True) for path in args.link_object]
    lockfile = args.lockfile.resolve(strict=True) if args.lockfile else None
    output = args.output.resolve()
    protect_output(output, (compiler, *sources, *extras, lockfile))
    output.parent.mkdir(parents=True, exist_ok=True)
    flags = [
        "-Dtarget=x86_64", "-Dos=linux", "--opt=debug",
        f"--debug-info={args.debug_info}", f"--debug-runtime={args.debug_runtime}",
        *(f"--debug-prefix-map={mapping}" for mapping in args.debug_prefix_map),
    ]
    with tempfile.TemporaryDirectory(prefix=".dewdrop-debug-", dir=output.parent) as directory:
        work = Path(directory)
        artifact = work / "program.o"
        if args.compiler_kind == "bootstrap":
            source, mapping = work / "package.dew", work / "package.sources"
            write_debug_source_package(sources, source, mapping)
            subprocess.run((compiler, *flags, "--debug-source-map", mapping, source, artifact), check=True)
        else:
            with artifact.open("wb") as stream:
                subprocess.run((compiler, *flags, *sources), stdout=stream, check=True)

        parts = object_sections(artifact.read_bytes(), 62)
        if ".dew.debug" not in parts:
            raise ValueError("compiler emitted an object without a native debug model")
        providers = named_providers(parts, SimpleNamespace(lockfile=lockfile, platform=args.platform))
        protect_output(output, providers)
        program = work / output.name
        runtime = "--runtime-bootstrap" if args.compiler_kind == "bootstrap" else "--runtime-dew"
        command = [sys.executable, ROOT / "scripts" / "link_native.py", args.platform, artifact, program, runtime, compiler]
        for item in extras:
            command.extend(("--link-object", item))
        if lockfile:
            command.extend(("--lockfile", lockfile))
        for mapping in args.debug_prefix_map:
            command.extend(("--debug-prefix-map", mapping))
        subprocess.run(command, check=True)
        linked = object_sections(program.read_bytes(), 62, kind=2)
        required = (".debug_info", ".debug_line", ".debug_frame", ".note.gnu.build-id")
        if any(name not in linked or not linked[name][1] for name in required):
            raise ValueError("linked ELF is missing native debug sections or its build ID")
        note = linked[".note.gnu.build-id"][1]
        if len(note) != 36 or struct.unpack_from("<III4s", note) != (4, 20, 3, b"GNU\0"):
            raise ValueError("linked ELF has an invalid GNU build ID")
        if args.debug_runtime == "inspect" and RUNTIME_DEBUG_MAGIC not in linked[".rodata"][1]:
            raise ValueError("linked ELF is missing its Dew runtime inspection descriptor")
        os.replace(program, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--compiler-kind", choices=("dew", "bootstrap"), default="dew",
                        help="compiler driver to invoke (default: dew)")
    parser.add_argument("--platform", choices=("linux-x86_64",), required=True)
    parser.add_argument("--source", action="append", required=True, type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--debug-info", choices=("line", "full"), default="full")
    parser.add_argument("--debug-runtime", choices=("off", "inspect"), default="off")
    parser.add_argument("--debug-prefix-map", action="append", default=[], metavar="OLD=NEW")
    parser.add_argument("--link-object", action="append", type=Path, default=[])
    parser.add_argument("--lockfile", type=Path)
    args = parser.parse_args()
    try:
        build(args)
    except (OSError, ValueError, subprocess.CalledProcessError, struct.error) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
