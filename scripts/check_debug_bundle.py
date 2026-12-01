"""Verify that an extracted Linux debug package restores source and values."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from check_debug_probe import DapClient, TIMEOUT, expect, run
from check_native_debug import MAIN, BUMP, SOURCES, cli_check, dap_check
from check_native_runtime import check_arrays
from link_native import ROOT


def build_package(compiler, kind, platform, output, sources, mode):
    command = [sys.executable, ROOT / "scripts/build_debug.py", "--compiler", compiler,
               "--compiler-kind", kind, "--platform", platform, "--output", output,
               mode, "--debug-runtime", "inspect"]
    for source in sources:
        command.extend(("--source", source))
    run(*command)


def bundle(compiler, kind, platform, work, name, sources):
    output = work / f"{name}.zip"
    build_package(compiler, kind, platform, output, sources, "--bundle")
    extracted = work / name
    with ZipFile(output) as archive:
        expect(archive.testzip(), None)
        archive.extractall(extracted)
    program = extracted / (f"{name}.exe" if platform.startswith("windows-") else name)
    program.chmod(0o755)
    return program


def configure_source_breakpoints(program):
    command = (sys.executable, "-m", "debugger.adapter")
    with subprocess.Popen(command, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        client = DapClient(process)
        try:
            client.request("initialize", adapterID="dewdrop", linesStartAt1=True, columnsStartAt1=True)
            client.request("launch", program=str(program))
            client.event("initialized")
            for source, line in ((MAIN, 7), (BUMP, 2)):
                result = client.request("setBreakpoints", source={"path": str(source)}, breakpoints=[{"line": line}])
                actual, = result["breakpoints"]
                expect((actual["verified"], actual.get("line")), (True, line))
            client.request("disconnect")
        finally:
            process.stdin.close()
            try:
                expect(process.wait(timeout=TIMEOUT), 0)
            except subprocess.TimeoutExpired:
                process.kill()
                raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--lldb", default="lldb")
    parser.add_argument("--adapter", default="lldb-dap")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dew-debug-bundle-") as directory:
        work = Path(directory)
        program = bundle(args.compiler, "dew", "linux-x86_64", work, "debuggee", (MAIN, BUMP))
        configure_source_breakpoints(program)
        cli_check(args.lldb, program)
        dap_check(args.adapter, program)
        values = bundle(args.compiler, "dew", "linux-x86_64", work, "arrays", (SOURCES / "runtime_values.dew",))
        check_arrays(args.lldb, values)
        directory = work / "staged"
        build_package(args.compiler, "dew", "linux-x86_64", directory, (MAIN, BUMP), "--directory")
        cli_check(args.lldb, directory / directory.name)
    print("Extracted split ELF symbols restored full source stepping and checked array inspection")


if __name__ == "__main__":
    main()
