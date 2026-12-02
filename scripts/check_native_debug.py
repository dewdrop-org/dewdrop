"""Qualify Linux x86-64 Dew source debugging through stock LLDB and lldb-dap."""

import argparse
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from check_debug_probe import DapClient, TIMEOUT, expect, run
from link_native import ROOT


SOURCES = ROOT / "fixtures" / "debug" / "native"
MAIN, BUMP = SOURCES / "main.dew", SOURCES / "bump.dew"
SETTINGS = ["settings set target.disable-aslr false", "settings set symbols.enable-external-lookup false"]


def build(compiler, kind, program, *args, sources=(MAIN, BUMP), platform="linux-x86_64"):
    command = [sys.executable, ROOT / "scripts" / "build_debug.py", "--compiler", compiler,
               "--compiler-kind", kind, "--platform", platform, "--output", program]
    for source in sources:
        command.extend(("--source", source))
    run(*command, *args)


def cli_start(connect):
    return (connect, "continue") if connect else ("run",)


def dap_start(client, program, connect, settings=()):
    common = dict(program=str(program), cwd=str(ROOT), stopOnEntry=False, initCommands=[*SETTINGS, *settings])
    if connect:
        return client.send("attach", **common, attachCommands=[connect])
    return client.send("launch", **common, disableASLR=False)


def cli_check(lldb, program, connect=None, *, columns=True, settings=()):
    actions = (
        *SETTINGS, *settings,
        "breakpoint set -f main.dew -l 2", "breakpoint set -f main.dew -l 6",
        *cli_start(connect), "frame variable",
        "next", "frame variable",
        "continue", "frame variable",
        "next", "frame variable total",
        "step", "thread backtrace", "frame variable",
        "frame select 1", "frame variable total",
        "frame select 0", "next", "frame variable",
        "finish", "next", "frame variable",
        "continue", "frame variable",
        "continue",
    )
    options = [element for action in actions for element in ("-o", action)]
    result = run(lldb, "--no-lldbinit", "--batch", program, *options,
                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    output = result.stdout
    if "error:" in output:
        raise AssertionError(output)
    expected_frames = (
        r"caller\(input=4\) at main.dew:2:5",
        r"caller\(input=4\) at main.dew:3:5",
        r"caller\(input=4\) at main.dew:6:13",
        r"caller\(input=4\) at main.dew:7:13",
        r"bump\(input=8\) at bump.dew:2:5",
        r"frame #1: .*caller\(input=4\) at main.dew:7:13",
        r"bump\(input=8\) at bump.dew:3:5",
        r"stop reason = step out",
        r"caller\(input=4\) at main.dew:9:9",
        r"caller\(input=4\) at main.dew:6:13",
        r"exited with status = 75",
    )
    remaining = output
    for pattern in expected_frames:
        if not columns:
            pattern = re.sub(r":([0-9]+)$", lambda column: rf"(?::{column[1]})?(?!\d)", pattern)
        match = re.search(pattern, remaining)
        if match is None:
            raise AssertionError(f"missing {pattern!r}:\n{output}")
        remaining = remaining[match.end():]

    variables = []
    for command in output.split("(lldb) "):
        if command.startswith("frame variable"):
            variables.append(re.findall(r"^\(.*\) (\w+) = (\d+)$", command, re.MULTILINE))
    expected = (
        {"input": "4"}, {"input": "4", "total": "7"},
        {"index": "0", "total": "7"}, {"total": "8"},
        {"input": "8"}, {"total": "8"}, {"doubled": "16"},
        {"total": "7", "bonus": "17"}, {"total": "24", "index": "1"},
    )
    for actual, required in zip(variables, expected, strict=True):
        values = dict(actual)
        for name, value in required.items():
            expect(values[name], value)
    expect(variables[0], [("input", "4")])
    if any(name == "doubled" for name, _ in variables[4]):
        raise AssertionError("the callee local was visible before initialization")


def dap_check(adapter, program, connect=None, *, settings=()):
    with subprocess.Popen((adapter,), stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=ROOT) as process:
        client = DapClient(process)
        try:
            client.request("initialize", adapterID="lldb-dap", linesStartAt1=True, columnsStartAt1=True)
            launch = dap_start(client, program, connect, settings)
            client.event("initialized")
            reply = client.request("setBreakpoints", source={"path": str(MAIN)},
                                   breakpoints=[{"line": 2}, {"line": 6}])
            expect([(bp["line"], bp["verified"]) for bp in reply["breakpoints"]], [(2, True), (6, True)])
            client.request("configurationDone")
            client.response(launch)
            initial = client.event("stopped")
            expect(initial["reason"], "breakpoint")
            thread_id = initial["threadId"]

            def stack(*expected):
                frames = client.request("stackTrace", threadId=thread_id)["stackFrames"]
                for frame, (function, path, row) in zip(frames[:len(expected)], expected, strict=True):
                    expect(frame["name"].split("(")[0].removeprefix("dw_"), function)
                    expect(Path(frame["source"]["path"]).resolve(), path)
                    expect(frame["line"], row)
                return frames

            def caller(row, **expected):
                frame, *_ = stack(("caller", MAIN, row))
                actual = client.values(frame)
                for name, value in expected.items():
                    expect(actual.get(name), value)
                return actual

            def move(command, reason="step"):
                client.request(command, threadId=thread_id)
                expect(client.event("stopped")["reason"], reason)

            expect(caller(2, input="4").get("total"), None)
            move("next")
            caller(3, total="7")
            move("continue", "breakpoint")
            caller(6, total="7", index="0")
            move("next")
            at_call = caller(7)
            if "8" not in [value for name, value in at_call.items() if name.startswith("total")]:
                raise AssertionError(f"shadowed local was missing at the call: {at_call}")
            move("stepIn")
            callee, parent, *_ = stack(("bump", BUMP, 2), ("caller", MAIN, 7))
            expect(client.values(callee).get("input"), "8")
            expect(client.values(callee).get("doubled"), None)
            in_caller = client.values(parent)
            if "8" not in [value for name, value in in_caller.items() if name.startswith("total")]:
                raise AssertionError(f"shadowed local was missing in the caller frame: {in_caller}")
            move("next")
            expect(client.values(stack(("bump", BUMP, 3))[0]).get("doubled"), "16")
            move("stepOut")
            caller(7)
            move("next")
            caller(9, total="7", bonus="17")
            move("continue", "breakpoint")
            caller(6, total="24", index="1")
            client.request("continue", threadId=thread_id)
            expect(client.event("exited")["exitCode"], 75)
            client.event("terminated")
            client.request("disconnect")
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=TIMEOUT)
            except subprocess.TimeoutExpired:
                process.kill()
                raise


def publication_check(compiler, kind, program):
    invalid = program.with_name("invalid.dew")
    invalid.write_text("pub fn invalid(\n")
    existing = program.read_bytes()
    result = subprocess.run((
        sys.executable, ROOT / "scripts" / "build_debug.py", "--compiler", compiler,
        "--compiler-kind", kind, "--platform", "linux-x86_64", "--source", invalid,
        "--output", program,
    ), cwd=ROOT, capture_output=True, timeout=TIMEOUT)
    if not result.returncode or program.read_bytes() != existing:
        raise AssertionError("a failed debug build changed the published executable")
    original = invalid.read_bytes()
    result = subprocess.run((
        sys.executable, ROOT / "scripts" / "build_debug.py", "--compiler", compiler,
        "--compiler-kind", kind, "--platform", "linux-x86_64", "--source", invalid, "--output", invalid,
    ), cwd=ROOT, capture_output=True, timeout=TIMEOUT)
    if not result.returncode or invalid.read_bytes() != original:
        raise AssertionError("a debug build overwrote its source input")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", type=Path, default=ROOT / "build" / "dewdrop")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--lldb", default="lldb")
    parser.add_argument("--adapter", default="lldb-dap")
    parser.add_argument("--dwarfdump", default="llvm-dwarfdump")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dewdrop-native-debug-") as directory:
        work = Path(directory)
        for compiler, kind in ((args.bootstrap.resolve(), "bootstrap"), (args.compiler.resolve(), "dew")):
            program = work / kind
            build(compiler, kind, program)
            verified = run(args.dwarfdump, "--verify", program, stdout=subprocess.PIPE, text=True)
            if "No errors." not in verified.stdout:
                raise AssertionError(verified.stdout)
            cli_check(args.lldb, program)
            dap_check(args.adapter, program)
            publication_check(compiler, kind, program)
            print(f"{kind}: DWARF verification, LLDB, lldb-dap, and atomic publication passed")


if __name__ == "__main__":
    main()
