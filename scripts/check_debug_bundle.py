"""Verify that an extracted Linux debug package restores source and values."""

import argparse
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

from check_debug_probe import expect, run
from check_native_debug import MAIN, BUMP, cli_check, dap_check
from check_native_runtime import check_arrays
from check_native_debug import SOURCES
from link_native import ROOT


def bundle(compiler, kind, platform, work, name, sources):
    output = work / f"{name}.zip"
    command = [sys.executable, ROOT / "scripts/build_debug.py", "--compiler", compiler,
               "--compiler-kind", kind, "--platform", platform, "--output", output,
               "--bundle", "--debug-runtime", "inspect"]
    for source in sources:
        command.extend(("--source", source))
    run(*command)
    extracted = work / name
    with ZipFile(output) as archive:
        expect(archive.testzip(), None)
        archive.extractall(extracted)
    program = extracted / (f"{name}.exe" if platform.startswith("windows-") else name)
    program.chmod(0o755)
    return program


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--lldb", default="lldb")
    parser.add_argument("--adapter", default="lldb-dap")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dew-debug-bundle-") as directory:
        work = Path(directory)
        program = bundle(args.compiler, "dew", "linux-x86_64", work, "debuggee", (MAIN, BUMP))
        cli_check(args.lldb, program)
        dap_check(args.adapter, program)
        values = bundle(args.compiler, "dew", "linux-x86_64", work, "arrays", (SOURCES / "runtime_values.dew",))
        check_arrays(args.lldb, values)
    print("Extracted split ELF symbols restored full source stepping and checked array inspection")


if __name__ == "__main__":
    main()
