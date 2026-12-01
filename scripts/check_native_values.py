"""Check Linux x86-64 Dew values, assignment boundaries, and suspended frames."""

import argparse
from pathlib import Path
import re
import subprocess
import tempfile

from check_native_debug import SETTINGS, SOURCES, build, cli_start, dap_start
from check_debug_probe import DapClient, TIMEOUT, expect, run
from dwarf_elf import Binding, Source, source_scopes, validate_scope
from link_native import ROOT


VALUES = SOURCES / "values.dew"
EXACT = "18446744073709551614"
SCALARS = {
    "a": "2", "b": "3", "c": "4", "d": "5", "e": "6", "f": "7",
    "exact": EXACT, "signed": "-9007199254740993", "negative": "-23",
    "byte_value": "'\\xfb'", "enabled": "true", "single": "-2.5", "double": "17.125", "live": "27",
    "unit_value": "()",
}
VECTORS = {
    "narrow": ["-7"] * 16,
    "words": ["1", "2", "3", "4"],
    "halves": ["0.375", "-2", *(["0"] * 6)],
    "wide": [EXACT, "27"],
    "promoted": ["17.125", "17.125"],
}


def require_values(actual, expected):
    for name, value in expected.items():
        expect(actual.get(name), value)


def signed_byte_lane(value):
    # LLDB can render the same signed-byte lane differently on remote targets.
    rendered = re.fullmatch(r"0x([0-9a-fA-F]{2})|'\\x([0-9a-fA-F]{2})'", value)
    if rendered:
        number = int(rendered[1] or rendered[2], 16)
        return str(number - 256 if number >= 128 else number)
    return value


def range_model():
    outer = Binding("outer", "U32", 4, 7, 0, 1, 104, 150, -8)
    omitted = Binding("omitted", "U32", 4, 7, 0, 2, 0xFFFFFFFF, 150, -16)
    scope = source_scopes(100, 150, ((1, outer, 10, 30), (2, omitted, 11, 20)),
                          [(100, 0), (105, 11), (120, 5), (132, 13), (143, 31)], {1: [110, 135]})
    validate_scope(scope, (Source("test.dew"),), ((100, 150),))
    child, = scope.children
    expect(child.ranges, ((105, 120), (132, 143)))
    expect(child.bindings[0].ranges, ((105, 110), (110, 120), (132, 135), (135, 143)))
    expect(child.children[0].bindings[0].ranges, ())


def cli_values(lldb, program, connect=None, *, settings=(), windows=False):
    actions = (
        *SETTINGS, *settings,
        "breakpoint set --file values.dew --line 22",
        "breakpoint set --file values.dew --line 31",
        "breakpoint set --file values.dew --line 33",
        *cli_start(connect), "frame variable wide", "next", "frame variable",
        "step", "frame select 1", "frame variable", "frame select 0",
        "finish", "next", "frame variable returned",
        "continue", "frame variable", "continue", "frame variable", "continue",
    )
    options = [element for action in actions for element in ("-o", action)]
    result = run(lldb, "--no-lldbinit", "--batch", program, *options,
                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    output = result.stdout
    if "error:" in output or "exited with status = 42" not in output:
        raise AssertionError(output)
    records = [dict(re.findall(r"^\(.*?\) (\w+) = (\{\n  lanes = [^\n]+\n\}|.+)$", command, re.MULTILINE))
               for command in output.split("(lldb) ") if command.startswith("frame variable")]
    old, before_call, caller, after_return, inner, tail = records
    if windows:
        for values in (old, before_call, caller):
            for name in VECTORS.keys() & values.keys():
                rendered = values[name]
                if name == "narrow":
                    lanes = re.findall(r"\\x([0-9a-fA-F]{2})", rendered)
                    values[name] = "(" + ", ".join(signed_byte_lane(f"0x{lane}") for lane in lanes) + ")"
                else:
                    lanes = re.search(r"lanes = \(([^)]+)\)", rendered)
                    if not lanes:
                        raise AssertionError(rendered)
                    values[name] = "(" + re.sub(r"\[\d+\] = ", "", lanes[1]) + ")"
    expect(old, {"wide": f"({EXACT}, {EXACT})"})
    rendered = {name: f"({', '.join(lanes)})" for name, lanes in VECTORS.items()}
    for values in (before_call, caller):
        narrow = values.get("narrow", "").removeprefix("(").removesuffix(")").split(", ")
        values["narrow"] = f"({', '.join(map(signed_byte_lane, narrow))})"
        require_values(values, SCALARS | rendered)
        expect(values.get("returned"), None)
    expect(after_return, {"returned": "67"})
    require_values(inner, {"taken": "true", "outside": "7", "index": "9"})
    require_values(tail, {"taken": "false", "outside": "10"})
    expect(tail.get("index"), None)


def read_variables(client, reference):
    return client.request("variables", variablesReference=reference)["variables"]


def dap_variables(client, frame):
    return {item["name"]: item
            for scope in client.request("scopes", frameId=frame["id"])["scopes"]
            if scope["name"] in ("Locals", "Arguments")
            for item in read_variables(client, scope["variablesReference"])}


def dap_values(adapter, program, connect=None, *, settings=(), windows=False):
    with subprocess.Popen((adapter,), stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=ROOT) as process:
        client = DapClient(process)
        try:
            client.request("initialize", adapterID="lldb-dap", linesStartAt1=True, columnsStartAt1=True)
            launch = dap_start(client, program, connect, settings)
            client.event("initialized")
            reply = client.request("setBreakpoints", source={"path": str(VALUES)},
                                   breakpoints=[{"line": row} for row in (22, 31, 33)])
            expect([(bp["line"], bp["verified"]) for bp in reply["breakpoints"]],
                   [(22, True), (31, True), (33, True)])
            client.request("configurationDone")
            client.response(launch)
            stop = client.event("stopped")
            expect(stop["reason"], "breakpoint")
            thread = stop["threadId"]

            def move(command, reason="step"):
                client.request(command, threadId=thread)
                expect(client.event("stopped")["reason"], reason)

            def variables(function, row, depth=0):
                frame = client.request("stackTrace", threadId=thread)["stackFrames"][depth]
                name = frame["name"].split("(")[0]
                expect(name.removeprefix("dw_") if windows else name, function)
                expect(frame["line"], row)
                return dap_variables(client, frame)

            def lanes(variable, expected, decode=str):
                children = read_variables(client, variable["variablesReference"])
                if windows:
                    array, = children
                    expect(array["name"], "lanes")
                    children = read_variables(client, array["variablesReference"])
                expect([decode(child["value"]) for child in children], expected)

            def reported_values(current):
                require_values({name: item["value"] for name, item in current.items()}, SCALARS)
                for name, values in VECTORS.items():
                    lanes(current[name], values, signed_byte_lane if name == "narrow" else str)
                expect(current.get("returned"), None)

            original = variables("inspect_values", 22)
            lanes(original["wide"], [EXACT, EXACT])
            move("next")
            reported_values(variables("inspect_values", 23))
            move("stepIn")
            variables("clobber", 2)
            reported_values(variables("inspect_values", 23, depth=1))
            move("stepOut")
            move("next")
            expect(variables("inspect_values", 24)["returned"]["value"], "67")
            move("continue", "breakpoint")
            expect(variables("scoped", 31)["index"]["value"], "9")
            move("continue", "breakpoint")
            tail = variables("scoped", 33)
            expect(tail["outside"]["value"], "10")
            expect(tail.get("index"), None)
            client.request("continue", threadId=thread)
            expect(client.event("exited")["exitCode"], 42)
            client.event("terminated")
            client.request("disconnect")
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=TIMEOUT)
            except subprocess.TimeoutExpired:
                process.kill()
                raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", type=Path, default=ROOT / "build" / "dewdrop")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--lldb", default="lldb")
    parser.add_argument("--adapter", default="lldb-dap")
    parser.add_argument("--dwarfdump", default="llvm-dwarfdump")
    args = parser.parse_args()
    range_model()
    with tempfile.TemporaryDirectory(prefix="dewdrop-native-values-") as directory:
        for compiler, kind in ((args.bootstrap.resolve(), "bootstrap"), (args.compiler.resolve(), "dew")):
            program = Path(directory) / kind
            build(compiler, kind, program, sources=(VALUES,))
            result = run(args.dwarfdump, "--verify", program, stdout=subprocess.PIPE, text=True)
            if "No errors." not in result.stdout:
                raise AssertionError(result.stdout)
            cli_values(args.lldb, program)
            dap_values(args.adapter, program)
            print(f"{kind}: scalar and SIMD values, assignment boundaries, lexical scope, and caller values passed")


if __name__ == "__main__":
    main()
