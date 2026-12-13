"""Build the Dew-written compiler for a native host."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from native_link import bootstrap_link_linux, dewlink_command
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


def build(compiler, platform, output, self_hosted=True, *, tools=(), opt="release",
          debug_info="none", debug_runtime="off", debug_prefix_map=()):
    del self_hosted
    os_name, arch = platform.split("-", 1)
    options = [f"-Dtarget={arch}", f"-Dos={os_name}"]
    if opt != "release" or debug_info != "none" or debug_runtime != "off" or debug_prefix_map:
        options.extend((f"--opt={opt}", f"--debug-info={debug_info}", f"--debug-runtime={debug_runtime}"))
        options.extend(f"--debug-prefix-map={mapping}" for mapping in debug_prefix_map)
    with tempfile.TemporaryDirectory(prefix="dewdrop-self-host-") as directory:
        obj = Path(directory) / "compiler.o"
        output.parent.mkdir(parents=True, exist_ok=True)
        sources = tuple(source_files(executable=True))
        with obj.open("wb") as made:
            subprocess.run((compiler, *options, *sources),
                           stdout=made, cwd=ROOT, check=True)
        link_tools = list(tools)
        for mapping in debug_prefix_map:
            link_tools.extend(("--debug-prefix-map", mapping))
        local_dewlink = ROOT / "build" / ("dewlink.exe" if os.name == "nt" else "dewlink")
        if (
            os_name == "linux"
            and not link_tools
            and debug_info == "none"
            and debug_runtime == "off"
            and not os.environ.get("DEWLINK")
            and not (local_dewlink.is_file() and os.access(local_dewlink, os.X_OK))
        ):
            bootstrap_link_linux(arch, obj, output, compiler, compiler_host=True)
        else:
            subprocess.run(dewlink_command(platform, obj, output,
                                           "--compiler-host", "--compiler", compiler, *link_tools),
                           cwd=ROOT, env={**os.environ, "DEW_ROOT": str(ROOT)}, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=PLATFORMS)
    parser.add_argument("output", type=Path)
    compilers = parser.add_mutually_exclusive_group()
    compilers.add_argument("--compiler", type=Path, help="Dew compiler executable (default: build/dewdrop-dew)")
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
    compiler = (args.dew_compiler or args.compiler or (ROOT / "build" / "dewdrop-dew")).resolve()
    tools = []
    for option in ("macos_sdk", "clang", "lld", "llvm_dlltool"):
        value = getattr(args, option)
        if value is not None:
            tools.extend(("--" + option.replace("_", "-"), value))
    if args.emit_macos_objects:
        tools.append("--emit-macos-objects")
    build(compiler, args.platform, args.output.resolve(), tools=tools,
          opt=args.opt, debug_info=args.debug_info, debug_runtime=args.debug_runtime,
          debug_prefix_map=args.debug_prefix_map)


if __name__ == "__main__":
    main()
