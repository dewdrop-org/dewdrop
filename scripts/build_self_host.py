"""Build the Dew-written compiler for a native host."""

import argparse
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from self_host_matrix import HOST_PLATFORMS

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "self_host" / "sources.txt"
PLATFORMS = HOST_PLATFORMS


def source_files(executable=False):
    for name in SOURCES.read_text(encoding="utf-8").splitlines():
        path = SOURCES.with_name(name)
        if executable or path.name != "main.dew":
            yield path


def combined_source(executable=False):
    return "\n".join(path.read_text(encoding="utf-8") for path in source_files(executable))


def write_debug_source_package(sources, combined, source_map):
    """Write the bootstrap input and its byte-for-byte original source map."""
    sources = tuple(sources)
    if not sources:
        raise ValueError("a debug source package needs at least one source file")
    with combined.open("wb") as body, source_map.open("wb") as mapping:
        mapping.write(struct.pack("<8sI", b"DEWSRCS1", len(sources)))
        for index, path in enumerate(sources):
            contents = path.read_bytes()
            name = path.as_posix().encode("utf-8")
            if index:
                body.write(b"\n")
            body.write(contents)
            mapping.write(struct.pack("<II", len(contents), len(name)))
            mapping.write(name)


def build(compiler, platform, output, self_hosted=False, *, tools=(), opt="release",
          debug_info="none", debug_runtime="off", debug_prefix_map=()):
    os_name, arch = platform.split("-", 1)
    options = [f"-Dtarget={arch}", f"-Dos={os_name}"]
    if opt != "release" or debug_info != "none" or debug_runtime != "off" or debug_prefix_map:
        options.extend((f"--opt={opt}", f"--debug-info={debug_info}", f"--debug-runtime={debug_runtime}"))
        options.extend(f"--debug-prefix-map={mapping}" for mapping in debug_prefix_map)
    with tempfile.TemporaryDirectory(prefix="dewdrop-self-host-") as directory:
        source = Path(directory) / "compiler.dew"
        source_map = Path(directory) / "compiler.sources"
        obj = Path(directory) / "compiler.o"
        output.parent.mkdir(parents=True, exist_ok=True)
        sources = tuple(source_files(executable=True))
        if self_hosted:
            with obj.open("wb") as made:
                subprocess.run((compiler, *options, *sources),
                               stdout=made, cwd=ROOT, check=True)
        else:
            if debug_info != "none":
                write_debug_source_package(sources, source, source_map)
                subprocess.run((compiler, *options, "--debug-source-map", source_map, source, obj),
                               cwd=ROOT, check=True)
            else:
                source.write_bytes(combined_source(executable=True).encode())
                subprocess.run((compiler, *options, source, obj), cwd=ROOT, check=True)
        runtime = "--runtime-dew" if self_hosted else "--runtime-bootstrap"
        link_tools = list(tools)
        for mapping in debug_prefix_map:
            link_tools.extend(("--debug-prefix-map", mapping))
        subprocess.run((sys.executable, ROOT / "scripts" / "link_native.py", platform, obj,
                        output, "--compiler-host", runtime, compiler, *link_tools), cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=PLATFORMS)
    parser.add_argument("output", type=Path)
    compilers = parser.add_mutually_exclusive_group()
    compilers.add_argument("--compiler", default=ROOT / "build" / "dewdrop", help="Goose bootstrap")
    compilers.add_argument("--dew-compiler", type=Path, help="build with an existing Dew compiler")
    parser.add_argument("--opt", choices=("debug", "release"), default="release")
    parser.add_argument("--debug-info", choices=("none", "line", "full"), default="none")
    parser.add_argument("--debug-runtime", choices=("off", "inspect"), default="off")
    parser.add_argument("--debug-prefix-map", action="append", default=[], metavar="OLD=NEW")
    parser.add_argument("--macos-sdk", type=Path)
    parser.add_argument("--clang")
    parser.add_argument("--lld")
    parser.add_argument("--llvm-dlltool")
    parser.add_argument("--emit-macos-objects", action="store_true")
    args = parser.parse_args()
    compiler = args.dew_compiler.resolve() if args.dew_compiler else args.compiler
    tools = []
    for option in ("macos_sdk", "clang", "lld", "llvm_dlltool"):
        value = getattr(args, option)
        if value is not None:
            tools.extend(("--" + option.replace("_", "-"), value))
    if args.emit_macos_objects:
        tools.append("--emit-macos-objects")
    build(compiler, args.platform, args.output.resolve(), args.dew_compiler is not None, tools=tools,
          opt=args.opt, debug_info=args.debug_info, debug_runtime=args.debug_runtime,
          debug_prefix_map=args.debug_prefix_map)


if __name__ == "__main__":
    main()
