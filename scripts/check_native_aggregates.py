"""Cross-check Dew's packed aggregate metadata against stopped Linux memory."""

import argparse
import base64
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from check_debug_probe import DapClient, TIMEOUT, expect, run
from check_native_debug import SETTINGS, SOURCES, build
from check_native_values import dap_variables
from dew_debug_types import decode_aggregate, handle_type, read_type_tables
from link_native import ROOT, object_sections


SOURCE = SOURCES / "aggregates.dew"
POINT = {"position": 40, "weight": -9007199254740993}
CHOICE = {"variant": "Found", "tag": 1, "fields": {"point": POINT, "marked": True}}
VALUES = {
    "point": POINT,
    "choice": CHOICE,
    "payload": {"choice": CHOICE, "serial": 18446744073709551614},
    "product": {"0": 42, "1": -2.5, "2": False},
    "absent": {"variant": "Missing", "tag": 0, "fields": {}},
}


def memory(client, address, count):
    if not 0 < address < 1 << 64 or not 0 <= count <= 1024 or address + count > 1 << 64:
        raise AssertionError("invalid address or count in aggregate fixture")
    if count == 0:
        return b""
    result = client.request("readMemory", memoryReference=hex(address), count=count)
    expect(int(result["address"], 16), address)
    payload = base64.b64decode(result["data"], validate=True)
    expect(len(payload), count)
    return payload


def serial_fixture_storage(client, context, handle, size):
    # This fixture uses the task-free Linux owner. These offsets are the
    # pinned runtime storage layout, not the production inspection contract.
    scratch, arena = struct.unpack("<II", memory(client, context, 8))
    if handle & (1 << 31):
        index = handle & ((1 << 31) - 1)
        if not index < arena <= 256:
            raise AssertionError("aggregate fixture has an invalid arena index")
        slot = context + 8704 + index * 32
    else:
        if not 0 <= handle < scratch <= 256:
            raise AssertionError("aggregate fixture has an invalid scratch index")
        slot = context + 512 + handle * 32
    length, _, _, capacity, pointer, _ = struct.unpack("<IIIIQQ", memory(client, slot, 32))
    if length * 4 != size or capacity < length:
        raise AssertionError("aggregate fixture's live slot disagrees with its declared size")
    return memory(client, pointer, size)


def cli_aggregate(lldb, program):
    actions = (*SETTINGS, f'breakpoint set --file "{SOURCE}" --line 19',
               "run", "frame variable", "continue")
    options = [element for action in actions for element in ("-o", action)]
    result = run(lldb, "--no-lldbinit", "--batch", program, *options,
                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    raw = dict((name, handle_type(type_name)) for type_name, name in re.findall(
        r"^\((DewHandle_\w+)\) (\w+) = \d+$", result.stdout, re.MULTILINE))
    if "exited with status = 42" not in result.stdout or set(raw) != set(VALUES) or None in raw.values():
        raise AssertionError(result.stdout)


def dap_aggregates(adapter, nm, program):
    parts = object_sections(program.read_bytes(), 62, kind=2)
    tables = read_type_tables(parts[".debug_dew_types"][1])
    symbols = run(nm, program, stdout=subprocess.PIPE, text=True).stdout
    context = int(re.search(r"^([0-9a-f]+) B dd_checked_state$", symbols, re.MULTILINE)[1], 16)
    with subprocess.Popen((adapter,), stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=ROOT) as process:
        client = DapClient(process)
        try:
            initialized = client.request("initialize", adapterID="lldb-dap", linesStartAt1=True, columnsStartAt1=True)
            expect(initialized["supportsReadMemoryRequest"], True)
            launch = client.send("launch", program=str(program), cwd=str(ROOT), stopOnEntry=False,
                                 disableASLR=False, initCommands=SETTINGS)
            client.event("initialized")
            reply = client.request("setBreakpoints", source={"path": str(SOURCE)},
                                   breakpoints=[{"line": line} for line in (14, 19)])
            expect([(bp["line"], bp["verified"]) for bp in reply["breakpoints"]], [(14, True), (19, True)])
            client.request("configurationDone")
            client.response(launch)

            def stopped_at(row):
                stopped = client.event("stopped")
                expect(stopped["reason"], "breakpoint")
                thread = stopped["threadId"]
                frame = client.request("stackTrace", threadId=thread)["stackFrames"][0]
                expect(frame["line"], row)
                expect(Path(frame["source"]["path"]), SOURCE)
                return thread, dap_variables(client, frame)

            def payload(item):
                namespace, key = handle_type(item["type"])
                layouts = tables[namespace]
                raw = serial_fixture_storage(client, context, int(item["value"]), layouts[key]["size"])
                return layouts, key, raw

            thread, match_scope = stopped_at(14)
            expect(decode_aggregate(*payload(match_scope["selected"])), POINT)
            client.request("continue", threadId=thread)
            thread, values = stopped_at(19)
            for name, expected in VALUES.items():
                expect(decode_aggregate(*payload(values[name])), expected)
            expect(values.get("selected"), None)
            expect(values.get("inspected"), None)
            expect([values[name]["value"] for name in ("count", "bias", "flag", "found")],
                   ["42", "-2.5", "false", "40"])
            layouts, key, raw = payload(values["choice"])
            corrupt = b"\xff\xff\xff\xff" + raw[4:]
            try:
                decode_aggregate(layouts, key, corrupt)
            except ValueError as error:
                expect(str(error), "invalid Dew variant tag 4294967295")
            else:
                raise AssertionError("invalid variant tag was accepted")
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
    parser.add_argument("--nm", default="llvm-nm")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dewdrop-native-aggregates-") as directory:
        for compiler, kind in ((args.bootstrap.resolve(), "bootstrap"), (args.compiler.resolve(), "dew")):
            program = Path(directory) / kind
            build(compiler, kind, program, sources=(SOURCE,))
            result = run(args.dwarfdump, "--verify", program, stdout=subprocess.PIPE, text=True)
            if "No errors." not in result.stdout:
                raise AssertionError(result.stdout)
            cli_aggregate(args.lldb, program)
            dap_aggregates(args.adapter, args.nm, program)
            print(f"{kind}: aggregate layouts, active variants, tuple and pattern bindings, and read-only bytes passed")


if __name__ == "__main__":
    main()
