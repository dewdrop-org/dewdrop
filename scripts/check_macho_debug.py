"""Check DWARF, dSYM pairing and source stops on Dew Mach-O output."""

import argparse
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile

from build_self_host import write_debug_source_package
from check_debug_bundle import bundle, configure_source_breakpoints
from check_debug_probe import expect, run
from check_native_debug import MAIN, BUMP, SOURCES, cli_check, dap_check
from check_native_runtime import check_arrays, check_failure, check_tasks
from debug_runtime_layout import MAGIC
from link_native import ROOT


def check(args, work, compiler, kind, arch, native):
    target = f"macos-{arch}"
    artifact = work / "application.o"
    flags = (f"-Dtarget={arch}", "-Dos=macos", "--opt=debug", "--debug-info=full", "--debug-runtime=inspect")
    if kind == "bootstrap":
        package, mapping = work / "package.dew", work / "package.sources"
        write_debug_source_package((MAIN, BUMP), package, mapping)
        run(compiler, *flags, "--debug-source-map", mapping, package, artifact)
    else:
        with artifact.open("wb") as output:
            run(compiler, *flags, MAIN, BUMP, stdout=output)

    program = work / "debuggee"
    symbols = program.with_name(program.name + ".dSYM")
    runtime = "--runtime-bootstrap" if kind == "bootstrap" else "--runtime-dew"
    link = (sys.executable, ROOT / "scripts/link_native.py", target, artifact)
    if native:
        run(*link, program, runtime, compiler, "--dsymutil", args.dsymutil)
    else:
        objects = work / "objects"
        run(*link, objects, runtime, compiler, "--emit-macos-objects")
        for name in ("program.obj", "runtime.obj"):
            verified = run(args.dwarfdump, "--verify", objects / name, capture_output=True, text=True)
            if "No errors." not in verified.stdout:
                raise AssertionError(verified.stdout)
        # Cross-link-only witness. The macOS SDK and runtime are needed to execute it.
        linker_arch = "arm64" if arch == "aarch64" else arch
        run(args.ld64, "-arch", linker_arch, "-platform_version", "macos", "12.0", "12.0",
            "-undefined", "dynamic_lookup", "-o", program, *sorted(objects.glob("*.obj")))
        run(args.dsymutil, program, "-o", symbols)

    verified = run(args.dwarfdump, "--verify", symbols, capture_output=True, text=True)
    if "No errors." not in verified.stdout:
        raise AssertionError(verified.stdout)
    uuid = run(args.dwarfdump, "--uuid", program, symbols, capture_output=True, text=True).stdout
    ids = re.findall(r"^UUID: ([0-9a-f-]+)", uuid, flags=re.I | re.M)
    expect(len(ids), 2)
    expect(ids[0], ids[1])
    values = run(args.dwarfdump, "--debug-info", "--name=total", symbols, capture_output=True, text=True).stdout
    if values.count("DW_TAG_variable") != 2 or values.count("DW_OP_fbreg") < 2:
        raise AssertionError(values)
    unwind = run(args.dwarfdump, "--eh-frame", program, capture_output=True, text=True).stdout
    if "FDE" not in unwind or "DW_CFA_def_cfa" not in unwind:
        raise AssertionError(unwind)
    if MAGIC not in program.read_bytes():
        raise AssertionError("the Mach-O inspection descriptor was not linked")
    lldb = run(args.lldb, "--batch", "--no-lldbinit", program,
               "-o", "breakpoint set -f main.dew -l 7", "-o", "breakpoint set -f bump.dew -l 2",
               capture_output=True, text=True).stdout
    for position in ("main.dew:7:13", "bump.dew:2:5"):
        if f" at {position}" not in lldb:
            raise AssertionError(lldb)
    configure_source_breakpoints(program)
    if native:
        cli_check(args.lldb, program)
        dap_check(args.adapter, program)
        values = bundle(compiler, kind, target, work, "checked-values", (SOURCES / "runtime_values.dew",))
        check_arrays(args.lldb, values)
        failure = bundle(compiler, kind, target, work, "checked-failure", (SOURCES / "failure.dew",))
        check_failure(args.lldb, failure)
        if kind == "dew":
            tasks = bundle(compiler, kind, target, work, "scoped-tasks", (SOURCES / "tasks.dew",))
            check_tasks(args.lldb, tasks)
    print(f"{target} {kind}: Mach-O DWARF, dSYM UUID, locations, unwind and breakpoint resolution passed"
          + ("; native LLDB and DAP execution passed" if native else " (cross-link only)"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", default=ROOT / "build/dewdrop", type=Path)
    parser.add_argument("--compiler", default=ROOT / "build/dewdrop-dew", type=Path)
    parser.add_argument("--arch", choices=("x86_64", "aarch64"), action="append")
    parser.add_argument("--ld64", default="ld64.lld")
    parser.add_argument("--dsymutil", default="dsymutil")
    parser.add_argument("--dwarfdump", default="llvm-dwarfdump")
    parser.add_argument("--lldb", default="lldb")
    parser.add_argument("--adapter", default="lldb-dap")
    args = parser.parse_args()
    native_arch = {"x86_64": "x86_64", "arm64": "aarch64"}.get(platform.machine())
    for arch in args.arch or ("x86_64", "aarch64"):
        native = platform.system() == "Darwin" and native_arch == arch
        for compiler, kind in ((args.bootstrap, "bootstrap"), (args.compiler, "dew")):
            with tempfile.TemporaryDirectory(prefix="dewdrop-macho-debug-") as directory:
                check(args, Path(directory), compiler.resolve(), kind, arch, native)


if __name__ == "__main__":
    main()
