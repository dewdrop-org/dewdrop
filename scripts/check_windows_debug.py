"""Check the paired PE/PDB, symbol scopes and unwind for Dew Windows output."""

import argparse
from pathlib import Path
import platform
import re
import shutil
import tempfile

from check_debug_bundle import build_package, bundle, configure_source_breakpoints
from check_debug_probe import run
from check_native_debug import MAIN, BUMP, SOURCES, cli_check, dap_check
from check_native_runtime import check_arrays, check_failure, check_tasks
from debug_runtime_layout import MAGIC
from native_image import debug_image
from link_native import ROOT


def lldb(args, program, *commands):
    options = [part for command in commands for part in ("-o", command)]
    return run(args.lldb, "--batch", "--no-lldbinit", program, *options, capture_output=True, text=True).stdout


def check(args, compiler, kind, work, target, execute):
    program = bundle(compiler, kind, target, work, "debuggee", (MAIN, BUMP))
    data = program.read_bytes()
    if MAGIC not in data:
        raise AssertionError("the PE inspection descriptor was not linked")
    pdb = run(args.pdbutil, "dump", "-summary", "-symbols", "-types", "-l", program.with_suffix(".pdb"),
              capture_output=True, text=True).stdout
    unwind = run(args.readobj, "--unwind", program, capture_output=True, text=True).stdout
    for symbol in ("S_DEFRANGE_REGISTER_REL", "S_LOCAL", "main.dew", "bump.dew", "Has IDs: true"):
        if symbol not in pdb:
            raise AssertionError(f"missing {symbol} in the linked Dew PDB")
    if "RuntimeFunction" not in unwind or ("PUSH_NONVOL" not in unwind and "Prologue [" not in unwind):
        raise AssertionError("the linked PE has no generated runtime unwind records")
    lines = lldb(args, program, "breakpoint set -f main.dew -l 7", "breakpoint set -f bump.dew -l 2")
    for position in ("main.dew:7", "bump.dew:2"):
        if f" at {position}" not in lines:
            raise AssertionError(lines)
    address = re.search(r"Breakpoint 1: .*address = (0x[0-9a-f]+)", lines)
    if address is None:
        raise AssertionError(lines)
    scopes = lldb(args, program, f"image lookup -v -a {address[1]}")
    if scopes.count('name = "total"') != 2 or 'name = "input"' not in scopes or "DW_OP_breg" not in scopes:
        raise AssertionError(scopes)
    configure_source_breakpoints(program)
    directory = work / "checked-values"
    build_package(compiler, kind, target, directory, (SOURCES / "runtime_values.dew",), "--directory")
    values = directory / "checked-values.exe"
    if not debug_image(values.read_bytes())[2]:
        raise AssertionError("the checked type table is absent from the linked PE")
    mismatched = work / "wrong-symbols"
    mismatched.mkdir()
    alien_program = mismatched / program.name
    shutil.copyfile(program, alien_program)
    shutil.copyfile(values.with_suffix(".pdb"), alien_program.with_suffix(".pdb"))
    rejected = lldb(args, alien_program, "breakpoint set -f main.dew -l 7")
    if "no locations" not in rejected:
        raise AssertionError(rejected)
    repeat = work / "rebuild"
    repeat.mkdir()
    bundle(compiler, kind, target, repeat, "debuggee", (MAIN, BUMP))
    if (repeat / "debuggee.zip").read_bytes() != (work / "debuggee.zip").read_bytes():
        raise AssertionError("Windows debug bundle changed across temporary build paths")
    if kind == "dew":
        tasks = bundle(compiler, kind, target, work, "scoped-tasks", (SOURCES / "tasks.dew",))
        stops = lldb(args, tasks, "breakpoint set -f tasks.dew -l 3", "breakpoint set -n dd_debug_task_entry",
                     "breakpoint list 1")
        if "no locations" in stops or "tasks.dew" not in stops or "Breakpoint 2:" not in stops:
            raise AssertionError(stops)
        if execute:
            check_tasks(args.lldb, tasks)
    if execute:
        cli_check(args.lldb, program, columns=False)
        dap_check(args.adapter, program)
        check_arrays(args.lldb, values)
        failure = bundle(compiler, kind, target, work, "checked-failure", (SOURCES / "failure.dew",))
        check_failure(args.lldb, failure)
    print(f"{target} {kind}: PDB ID, source stops, local scopes, checked descriptor and PE unwind passed"
          + ("; native checked inspection passed" if execute else " (cross-link only)"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    executable = ".exe" if platform.system() == "Windows" else ""
    parser.add_argument("--bootstrap", default=ROOT / f"build/dewdrop{executable}", type=Path)
    parser.add_argument("--compiler", default=ROOT / f"build/dewdrop-dew{executable}", type=Path)
    parser.add_argument("--arch", choices=("x86_64", "aarch64"), action="append")
    parser.add_argument("--lldb", default="lldb")
    parser.add_argument("--adapter", default="lldb-dap")
    parser.add_argument("--pdbutil", default="llvm-pdbutil")
    parser.add_argument("--readobj", default="llvm-readobj")
    args = parser.parse_args()
    native = {"AMD64": "x86_64", "ARM64": "aarch64"}.get(platform.machine().upper())
    for arch in args.arch or ("x86_64", "aarch64"):
        for compiler, kind in ((args.bootstrap, "bootstrap"), (args.compiler, "dew")):
            with tempfile.TemporaryDirectory(prefix="dew-windows-debug-") as directory:
                check(args, compiler, kind, Path(directory), f"windows-{arch}",
                      platform.system() == "Windows" and native == arch)


if __name__ == "__main__":
    main()
