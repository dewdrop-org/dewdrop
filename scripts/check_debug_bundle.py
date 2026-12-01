"""Verify that an extracted debug package restores source and values."""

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
from self_host_matrix import BOOTSTRAP_NATIVE_TARGETS, native_host_arch, native_host_os


def build_package(compiler, kind, platform, output, sources, mode, *options):
    command = [sys.executable, ROOT / "scripts/build_debug.py", "--compiler", compiler,
               "--compiler-kind", kind, "--platform", platform, "--output", output,
               mode, "--debug-runtime", "inspect", *options]
    for source in sources:
        command.extend(("--source", source))
    run(*command)


def bundle(compiler, kind, platform, work, name, sources, *options):
    output = work / f"{name}.zip"
    build_package(compiler, kind, platform, output, sources, "--bundle", *options)
    return unpack_bundle(output, work / name, platform)


def unpack_bundle(output, extracted, platform):
    name = output.stem
    windows = platform.startswith("windows-")
    program = extracted / (f"{name}.exe" if windows else name)
    with ZipFile(output) as archive:
        if windows:
            expect(sorted(archive.namelist()), [f"{name}.exe", f"{name}.pdb"])
        elif platform.startswith("macos-"):
            contents = f"{name}.dSYM/Contents"
            expected = {name, f"{contents}/Info.plist", f"{contents}/Resources/DWARF/{name}"}
            if expected - set(archive.namelist()):
                raise AssertionError(f"debug bundle is missing its executable or dSYM: {archive.namelist()}")
        expect(archive.testzip(), None)
        archive.extractall(extracted)
    program.chmod(0o755)
    return program


def configure_source_breakpoints(program, source_map=(), *, execute=False):
    command = (sys.executable, "-m", "debugger.adapter")
    with subprocess.Popen(command, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        client = DapClient(process)
        try:
            client.request("initialize", adapterID="dewdrop", linesStartAt1=True, columnsStartAt1=True)
            client.request("launch", program=str(program), sourceMap=list(source_map))
            client.event("initialized")
            for source, line in ((MAIN, 7), (BUMP, 2)):
                result = client.request("setBreakpoints", source={"path": str(source)}, breakpoints=[{"line": line}])
                actual, = result["breakpoints"]
                expect((actual["verified"], actual.get("line")), (True, line))
            if execute:
                client.request("configurationDone")
                stopped = client.event("stopped")
                expect((stopped["reason"], stopped["allThreadsStopped"]), ("breakpoint", True))
                thread = stopped["threadId"]
                frame, = client.request("stackTrace", threadId=thread, levels=1)["stackFrames"]
                expect((Path(frame["source"]["path"]).resolve(), frame["line"]), (MAIN, 7))
                total = client.request("evaluate", expression="total", context="watch", frameId=frame["id"])
                expect(total["result"], "8")
                for source in (MAIN, BUMP):
                    client.request("setBreakpoints", source={"path": str(source)}, breakpoints=[])
                client.request("continue", threadId=thread)
                expect(client.event("exited")["exitCode"], 75)
                client.event("terminated")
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
    host = native_host_os()
    arch = native_host_arch()
    windows = host == "windows"
    suffix = ".exe" if windows else ""
    parser.add_argument("--compiler", type=Path, default=ROOT / f"build/dewdrop-dew{suffix}")
    parser.add_argument("--compiler-kind", choices=("dew", "bootstrap"), default="dew")
    parser.add_argument("--lldb", default="lldb")
    parser.add_argument("--adapter", default="lldb-dap")
    parser.add_argument("--objcopy", default="llvm-objcopy")
    args = parser.parse_args()
    desktop = (("windows", "x86_64"), ("macos", "x86_64"), ("macos", "aarch64"))
    if (host, arch) not in desktop and (host != "linux" or arch not in BOOTSTRAP_NATIVE_TARGETS):
        parser.error("the bundle check requires a supported Linux or macOS target or Windows x86-64")
    if arch == "riscv64" and args.compiler_kind != "bootstrap":
        parser.error("the RV64 bundle check requires --compiler-kind bootstrap and a Bootstrap compiler")
    platform = f"{host}-{arch}"
    options = ("--objcopy", args.objcopy)
    with tempfile.TemporaryDirectory(prefix="dew-debug-bundle-") as directory:
        work = Path(directory)
        program = bundle(args.compiler, args.compiler_kind, platform, work, "debuggee", (MAIN, BUMP), *options)
        configure_source_breakpoints(program, execute=True)
        cli_check(args.lldb, program, columns=not windows)
        dap_check(args.adapter, program)
        values = bundle(args.compiler, args.compiler_kind, platform, work, "arrays",
                        (SOURCES / "runtime_values.dew",), *options)
        check_arrays(args.lldb, values)
        directory = work / "staged"
        recorded = "/dew-bundle-fixtures"
        build_package(args.compiler, args.compiler_kind, platform, directory, (MAIN, BUMP), "--directory",
                      *options, "--debug-prefix-map", f"{SOURCES}={recorded}")
        staged = directory / f"{directory.name}{suffix}"
        mappings = ((recorded, SOURCES.as_posix()),)
        settings = (f'settings set target.source-map "{recorded}" "{SOURCES.as_posix()}"',)
        configure_source_breakpoints(staged, mappings, execute=True)
        cli_check(args.lldb, staged, columns=not windows, settings=settings)
        dap_check(args.adapter, staged, settings=settings)
    print("Extracted debug symbols restored full source stepping and checked array inspection")


if __name__ == "__main__":
    main()
